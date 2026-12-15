from typing import List, Optional, Dict, Any
from datetime import datetime
from backend.models.schemas import TaskCreate, TaskUpdate, TaskResponse
from backend.database.client import DatabaseManager
from backend.config import get_settings
from loguru import logger

class TaskService:
    """Service layer for task management"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
    
    async def create_task(self, task: TaskCreate) -> TaskResponse:
        """Create a new task - optimized"""
        try:
            # Only log in debug mode for performance
            if get_settings().DEBUG:
                logger.info(f"TaskService: Creating task '{task.title}'")
            task_data = task.model_dump()
            
            # Convert datetime objects to ISO format strings for JSON serialization
            if 'due_date' in task_data and task_data['due_date'] is not None:
                if isinstance(task_data['due_date'], datetime):
                    task_data['due_date'] = task_data['due_date'].isoformat()
            
            # Ensure estimated_hours is included even if 0
            if 'estimated_hours' not in task_data or task_data['estimated_hours'] is None:
                task_data['estimated_hours'] = 0.0
            
            result = await self.db_manager.supabase.create_task(task_data)
            
            if not result:
                logger.error("Database returned None for task creation")
                raise Exception("Task creation failed: No data returned from database")
            
            # Add to ChromaDB asynchronously (don't block on this)
            try:
                content = f"{result['title']}. {result.get('description', '')}"
                self.db_manager.chroma.add_task_embedding(
                    result["id"],
                    content,
                    {"priority": result["priority"], "status": result["status"]}
                )
            except Exception as chroma_error:
                # Log warning but don't fail the request
                logger.warning(f"Failed to add embedding to ChromaDB: {chroma_error}")
            
            return result
        except Exception as e:
            logger.error(f"Error in TaskService.create_task: {str(e)}")
            raise
    
    async def get_task(self, task_id: str) -> Optional[TaskResponse]:
        """Get a specific task"""
        return await self.db_manager.supabase.get_task(task_id)
    
    async def list_tasks(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[TaskResponse]:
        """List tasks with optional filtering - normalizes priority/status to lowercase"""
        # Normalize status and priority to lowercase for case-insensitive matching
        if status:
            status = status.lower()
        if priority:
            priority = priority.lower()
        
        return await self.db_manager.supabase.list_tasks(
            status=status,
            priority=priority,
            limit=limit,
            offset=offset
        )
    
    async def update_task(self, task_id: str, task_update: TaskUpdate) -> Optional[TaskResponse]:
        """Update a task"""
        updates = task_update.model_dump(exclude_unset=True)
        
        # Convert datetime objects to ISO format strings for JSON serialization
        if 'due_date' in updates and updates['due_date'] is not None:
            if isinstance(updates['due_date'], datetime):
                updates['due_date'] = updates['due_date'].isoformat()
        
        result = await self.db_manager.supabase.update_task(task_id, updates)
        
        # Update ChromaDB
        if result:
            content = f"{result['title']}. {result.get('description', '')}"
            self.db_manager.chroma.update_task_embedding(
                task_id,
                content,
                {"priority": result["priority"], "status": result["status"]}
            )
        
        return result
    
    async def delete_task(self, task_id: str) -> bool:
        """Delete a task"""
        success = await self.db_manager.supabase.delete_task(task_id)
        if success:
            self.db_manager.chroma.delete_task_embedding(task_id)
        return success
    
    def search_tasks(self, query: str) -> Dict[str, Any]:
        """Search tasks using semantic search"""
        return self.db_manager.chroma.search_tasks(query)

    async def search_tasks_with_sync(self, query: str, n_results: int = 10) -> Dict[str, Any]:
        """
        Semantic vector search that verifies IDs against Supabase in one batch query,
        prunes stale orphaned ChromaDB embeddings, and returns hydrated tasks in score order.
        """
        raw = self.db_manager.chroma.search_tasks(query, n_results=max(n_results * 2, 20))
        ids_nested = raw.get("ids") or [[]]
        candidate_ids = ids_nested[0] if ids_nested else []
        if not candidate_ids:
            return {"results": raw, "tasks": []}

        existing_tasks = await self.db_manager.supabase.get_tasks_by_ids(candidate_ids)
        by_id = {t["id"]: t for t in existing_tasks if "id" in t}

        stale_ids = [tid for tid in candidate_ids if tid not in by_id]
        if stale_ids:
            logger.info(f"Pruning {len(stale_ids)} stale ChromaDB embeddings missing from Supabase")
            self.db_manager.chroma.delete_task_embeddings(stale_ids)

        keep_indices = [
            i for i, tid in enumerate(candidate_ids) if tid in by_id
        ][:n_results]

        filtered_raw = dict(raw)
        for field in ("ids", "documents", "metadatas", "distances"):
            nested = raw.get(field)
            if isinstance(nested, list) and nested and isinstance(nested[0], list):
                seq = nested[0]
                filtered_raw[field] = [[seq[i] for i in keep_indices if i < len(seq)]]

        ordered_tasks = [by_id[candidate_ids[i]] for i in keep_indices]
        return {"results": filtered_raw, "tasks": ordered_tasks}

