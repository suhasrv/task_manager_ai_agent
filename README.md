# ⚡ Task Manager Agent Studio — Autonomous LangGraph Orchestrator & Vector Search System

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.4+-FF6F00?style=for-the-badge&logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![NVIDIA NIM](https://img.shields.io/badge/NVIDIA_NIM-Nemotron--3-76B900?style=for-the-badge&logo=nvidia&logoColor=white)](https://build.nvidia.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_Store-FF4B4B?style=for-the-badge&logo=databricks&logoColor=white)](https://www.trychroma.com/)
[![Supabase](https://img.shields.io/badge/Supabase-PostgreSQL-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Pytest](https://img.shields.io/badge/Pytest-42_Passed_(100%25)-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org/)

**An enterprise-grade, autonomous task intelligence system engineered at the intersection of Agentic AI, Information Retrieval (Vector Search), and Production ML Systems.**

[Key AI/DS Capabilities](#-key-artificial-intelligence--data-science-highlights) • [Architecture](#-system-architecture--agentic-graph) • [Vector Retrieval](#-information-retrieval--vector-embeddings-math) • [LLMOps & Evals](#-llm-evaluation-benchmarking--prompt-engineering) • [Job Interview Talking Points](#-career-impact--interview-talking-points-for-ai--ds-roles) • [🛠️ Setup Guide](HOW_TO_SETUP.md)

</div>

---

## 🎯 Project Overview & Objective

Modern enterprise task planning requires more than static CRUD databases—it requires **autonomous agentic reasoning**, **natural language context grounding**, and **dense semantic retrieval**. 

This system replaces brittle rule-based schedulers with a **compiled Directed Cyclic Graph (LangGraph `StateGraph`)** powered by **NVIDIA Nemotron-3**, structured **Pydantic v2 tool-calling**, **ChromaDB vector space embeddings**, and **Supabase relational persistence**.

### Key AI & Data Science Problem Statements Addressed:
1. **Agentic Decision Making vs. Brittle Prompting**: Transitioning from monolithic prompt chains to a modular StateGraph with explicit state nodes, conditional edges, retry loops, and failover fallbacks.
2. **Dense Vector Space Retrieval**: Implementing vector semantic search over task context to solve vocabulary mismatch and capture high-dimensional conceptual intent.
3. **Structured Tool Grounding**: Preventing hallucinated parameters via Pydantic v2 schemas and strict regex normalization.
4. **Empirical Evaluation & LLMOps**: Evaluating the frozen `v2.0.0` LangGraph agent across three honest splits—**Dev (n=40, used for tuning)**, **Held-out (n=35)**, and **Tricky/Adversarial (n=18)**—with 95% Wilson confidence intervals, per-prompt token/latency CSV telemetry, and a tracked failure taxonomy.

---

## 🧠 Key Artificial Intelligence & Data Science Highlights

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                               AI & DATA SCIENCE STACK                                   │
├───────────────────────────┬────────────────────────────┬───────────────────────────────┤
│    Agentic Orchestration  │    Information Retrieval   │      LLMOps & Evaluation      │
├───────────────────────────┼────────────────────────────┼───────────────────────────────┤
│ • LangGraph StateGraph    │ • Dense 384-dim Embeddings │ • Dev (n=40) + Held-out (n=35)│
│ • State-Machine Routing   │ • Cosine Distance Metric   │ • Tricky/Adversarial (n=18)   │
│ • Pydantic Tool Schemas   │ • ChromaDB Vector Index    │ • 95% Wilson CIs & CSV Traces │
│ • Dynamic 4-Tier Failover │ • Real-Time Vector Sync    │ • Failure Taxonomy & Eval Log │
└───────────────────────────┴────────────────────────────┴───────────────────────────────┘
```

---

## 🏗️ System Architecture & Agentic Graph

The system features a **hybrid persistence and dual-layer architecture**: the asynchronous FastAPI engine handles data access and graph execution, while the frontend provides an interactive, transparent AI cockpit.

```mermaid
flowchart TD
    subgraph ClientLayer ["Frontend UI/UX (Streamlit AI Studio)"]
        UI1[app.py Single-Router Shell] --> UI2[AI Agent Studio]
        UI1 --> UI3[Interactive Kanban & Board]
        UI1 --> UI4[Schedule & Deadlines Timeline]
        UI1 --> UI5[Semantic Vector Search UI]
    end

    subgraph Orchestrator ["Agentic Engine (LangGraph StateGraph)"]
        AG1([Start]) --> AG2[Agent Node: NVIDIA Nemotron-3]
        AG2 --> AG3{Has Tool Calls?}
        AG3 -- Yes --> AG4[Pydantic Tool Validator Node]
        AG4 --> AG5[Tool Execution Engine with Backoff Retries]
        AG5 --> AG2
        AG3 -- No --> AG6[Response Formatter Node]
        AG6 --> AG7([End])
    end

    subgraph ToolSuite ["Structured Tool Registry (Pydantic v2)"]
        T1[create_task]
        T2[search_tasks]
        T3[reschedule_task]
        T4[calendar_lookup]
        T5[list_tasks / update_task / delete_task]
        T6[create_reminder / list_reminders]
    end

    subgraph DataLayer ["Dual-Storage Persistence"]
        DB1[(Supabase PostgreSQL: Relational Store)]
        DB2[(ChromaDB: Vector Index & Embeddings)]
    end

    UI2 -->|POST /api/v1/agent/chat| AG1
    AG5 --> ToolSuite
    ToolSuite --> DB1
    ToolSuite --> DB2
```

### LangGraph Agent State Definition
The core conversational agent runs inside a typed state container (`AgentState`):

```python
class AgentState(TypedDict):
    """LangGraph agent state structure tracking messages and tool telemetry."""
    messages: Annotated[Sequence[BaseMessage], operator.add]
    tools_used: List[str]
    current_tool: Optional[str]
    tool_results: List[Dict[str, Any]]
    model_provider: str
    prompt_version: str
    iteration_count: int
    error: Optional[str]
```

### Multi-Tier Dynamic NVIDIA NIM Failover
To guarantee **high system availability** purely on **NVIDIA NIM**, the agent implements an autonomous 3-tier Nemotron model failover chain:
1. **Primary Tier (`nvidia_super_vl`)**: `nvidia/nemotron-3.5-super-vl-120b-a12b` — Fast, multimodal-capable Nemotron 3.5 flagship (`enable_thinking=True`, `seed=42`).
2. **Tier-2 Fallback (`nvidia_lightning`)**: `nvidia/nemotron-3.5-lightning-30b-a3b` — High-speed reasoning (`reasoning_budget=16384`).
3. **Tier-3 Fallback (`nvidia_ultra`)**: `nvidia/nemotron-3-ultra-550b-a55b` — Deep 550B parameter reasoning fallback.

---

## 🔍 Information Retrieval & Vector Embeddings Math

### 1. Vector Space Representation
Every task (title, description, tags, priority context) is mapped into a continuous high-dimensional vector space using the **Sentence-Transformers `all-MiniLM-L6-v2`** model:

$$\vec{v} = \text{Embed}(T) \in \mathbb{R}^{384}$$

Where $T$ represents the normalized text payload:
$$T = \text{Title: } t \parallel \text{ Description: } d \parallel \text{ Tags: } \sum_{i} \text{tag}_i \parallel \text{ Priority: } p$$

### 2. Semantic Similarity via Cosine Metric
Unlike traditional keyword search (such as SQL `LIKE '%query%'` or lexical BM25), dense vector retrieval computes the angle between query and document vectors, allowing the agent to match semantic concepts (e.g., query *"database latency"* will match a task titled *"Optimize PostgreSQL slow query indexes"*):

$$\text{Similarity}(\vec{q}, \vec{d}) = \cos(\theta) = \frac{\vec{q} \cdot \vec{d}}{\|\vec{q}\|_2 \|\vec{d}\|_2} = \frac{\sum_{i=1}^{n} q_i d_i}{\sqrt{\sum_{i=1}^{n} q_i^2} \sqrt{\sum_{i=1}^{n} d_i^2}}$$

ChromaDB uses the **Cosine Distance** for nearest-neighbor indexing:

$$D_C(\vec{q}, \vec{d}) = 1 - \cos(\theta)$$

### 3. Real-Time Incremental Indexing
Upon every `create_task` or `update_task` invocation:
1. The relational database transaction commits to **Supabase PostgreSQL**.
2. An asynchronous vector hook calculates the new embedding and updates **ChromaDB collection `task_embeddings`**.
3. Any subsequent natural language query immediately includes the new task in the vector search space.

---

## 📊 LLM Evaluation, Benchmarking & Prompt Engineering

To treat prompt engineering and orchestration as rigorous data science, all three NVIDIA NIM agent tiers were frozen at git tag **`v2.1-frozen`** (after historical baseline **`v2.0-frozen`**) using `v2.0.0` prompt (`SYSTEM_PROMPT_V2`) and evaluated cleanly in isolation (`--tier` pinning via [`backend/evals/run_evals.py`](backend/evals/run_evals.py)) with per-prompt 10-column CSV telemetry (`id, prompt, expected, actual_tool, actual_args, pass, latency_ms, input_tokens, output_tokens, error`).

### Honest Multi-Agent Evaluation Results (`v2.1-frozen` — 279 Total Runs)

> **Important:** The original 40 prompts (`backend/evals/test_prompts.json`) are strictly labeled as the **Dev set (used for tuning)** and never presented as the headline generalization score. All scores report exact `k/n` pass rates and **95% Wilson Confidence Intervals** (`z=1.96`). Full failure taxonomy (`35` failures) is committed in [`docs/EVAL_REPORT.md`](docs/EVAL_REPORT.md).

| Split | `nemotron-3.5-super-vl-120b-a12b` (Tier 1) | `nemotron-3.5-lightning-30b-a3b` (Tier 2) | `nemotron-3-ultra-550b-a55b` (Tier 3) | Suite Notes |
| :--- | :---: | :---: | :---: | :--- |
| **Dev (`n=40`, used for tuning)** | `38/40` · **`95.00%`** `[83.50%, 98.62%]` (`6.4s`) | `36/40` · `90.00%` `[76.95%, 96.04%]` (`24.1s`) | `37/40` · `92.50%` `[80.14%, 97.42%]` (`12.2s`) | Legacy tuning split (`test_prompts.json`) |
| **Held-out (`n=35`)** | **`31/35` · `88.57%` `[74.05%, 95.46%]`** (`6.0s`) | **`32/35` · `91.43%` `[77.62%, 97.04%]`** (`15.0s`) | **`30/35` · `85.71%` `[70.62%, 93.74%]`** (`12.1s`) | Unseen phrasing (`heldout_prompts.json`) |
| **Tricky (`n=18`)** | **`13/18` · `72.22%` `[49.13%, 87.50%]`** (`7.8s`) | **`14/18` · `77.78%` `[54.78%, 91.00%]`** (`21.8s`) | **`13/18` · `72.22%` `[49.13%, 87.50%]`** (`9.1s`) | Ambiguity, invalid dates, Hinglish, injection, out-of-scope (`tricky_prompts.json`) |

- **Top Failure Modes Across All 3 Agents (`35` failures / `279` runs):** `date_parsing` (**22 / 62.9%** — e.g. `'today at 5pm'`/`'tomorrow at 5pm'`/`'tomorrow at 9am'` dropped or rejected before ISO fallback, plus `2026-02-31`), `wrong_tool` (**4 / 11.4%**), `runtime_or_api_error` (**3 / 8.6%** — `recursion_limit=25` loops & transient NIM quota error), `out_of_scope_leak` (**3 / 8.6%** — coding refusal missed), `ambiguous_target` (**1**), `no_clarification` (**1**), and `tool_execution_error` (**1**). See [`docs/EVAL_REPORT.md`](docs/EVAL_REPORT.md) for row-by-row root-cause analysis and `v2.0-frozen` comparison.

### Phase B: Tracing, Latency (`p50`/`p95`) & Cost Analysis

To instrument production runs without risking Langfuse Cloud's **50k units/month** free-tier quota on public demos, [`backend/observability/langfuse_client.py`](backend/observability/langfuse_client.py) attaches `langfuse.langchain.CallbackHandler` strictly **opt-in** (`LANGFUSE_TRACING_ENABLED=False` by default; activated via `--trace` in [`backend/evals/run_evals.py`](backend/evals/run_evals.py)). Every LangGraph trace records child LLM generations and tool spans tagged with `prompt_version` and `model_provider`.

All latency percentiles (`p50, p95 = np.percentile(latencies_ms, [50, 95])`), average tokens, and cost metrics are computed deterministically from the saved CSVs via [`backend/evals/compute_phase_b_metrics.py`](backend/evals/compute_phase_b_metrics.py):

| Run / Model | Runs (`n`) | `p50` Latency | `p95` Latency | Avg Tokens (`in / out / total`) | Cost per Request |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`v2.1-traced`** (`nemotron-3.5-super-vl-120b-a12b`, Langfuse ON) | `93` | **`6,105.28 ms`** | **`12,812.07 ms`** | `7,805.3 / 473.3 / 8,278.5` | **free tier** (`$0.00` — NVIDIA NIM credits) |
| **`v2.1-frozen`** (`nemotron-3.5-super-vl-120b-a12b`, un-traced) | `93` | `5,407.82 ms` | `14,290.02 ms` | `7,826.3 / 493.0 / 8,319.2` | **free tier** (`$0.00` — NVIDIA NIM credits) |
| **`v2.1-lightning`** (`nemotron-3.5-lightning-30b-a3b`) | `93` | `12,421.83 ms` | `66,342.91 ms` | `8,959.4 / 956.0 / 9,915.4` | **free tier** (`$0.00` — NVIDIA NIM credits) |
| **`v2.1-ultra`** (`nemotron-3-ultra-550b-a55b`) | `93` | `9,246.87 ms` | `25,499.26 ms` | `7,586.9 / 422.6 / 8,009.5` | **free tier** (`$0.00` — NVIDIA NIM credits) |

- **Traced Accuracy Breakdown (`v2.1-traced`, `super-vl-120b`):** Dev `38/40` (`95.00%`, `[83.50%, 98.62%]`), Held-out `31/35` (`88.57%`, `[74.05%, 95.46%]`), Tricky `14/18` (`77.78%`, `[54.78%, 91.00%]`).
- **Langfuse Trace Example (`task-manager-agent` → `agent` → `create_task` → response, tagged `prompt_version:v2.0.0`, `model_provider:nvidia`):**

<div align="center">
  <img src="results/langfuse_trace.png" alt="Langfuse Trace - LangGraph Agent, create_task Tool Call, Response & Tags" width="900"/>
</div>

---

## 🛠️ Structured Tools & Parameter Schemas

All agent tools are built as strictly typed, validated Python classes inheriting from `BaseModel`:

```python
class CreateTaskInput(BaseModel):
    """Schema for creating a task with automated priority coercion and validation."""
    title: str = Field(..., description="Concise task title", min_length=2, max_length=200)
    description: Optional[str] = Field(None, description="Detailed task requirements")
    priority: Literal["low", "medium", "high", "urgent"] = Field(
        default="medium", description="Priority weighting"
    )
    due_date: Optional[str] = Field(None, description="Target deadline (ISO or relative text)")
    estimated_hours: Optional[float] = Field(None, ge=0.5, le=100.0, description="Duration in hours")
    tags: Optional[List[str]] = Field(default_factory=list, description="Categorization tags")
```

---

## 🎨 Frontend Architecture & Design System

The application frontend is built using **Pure Python Streamlit** implementing the **Single-Router Architectural Pattern** :

### Design & Aesthetics
- **Color Space**: Modern Dark Slate (`#0A0F1D`), Frosted Glass surfaces `rgba(17, 24, 39, 0.75)`, Teal Glow (`#0D9488` / `#14B8A6`), Action Orange (`#EA580C`).
- **Typography Pairing**: **Plus Jakarta Sans** (headings) + **Inter** (body) + **JetBrains Mono** (task IDs, tool badges).
- **Glassmorphism**: `backdrop-filter: blur(16px)` with high-contrast `#FFFFFF` text rendering.
- **Accidental Data Loss Prevention**: SaaS Multi-Select and Danger Zone double-confirmation gates on mass deletion.

### Modular View Architecture
- **📊 Executive Dashboard ([frontend/views/dashboard.py](frontend/views/dashboard.py))**: Real-time KPI cards, completion velocity progress bar, priority radar.
- **📋 Task Management Board ([frontend/views/task_board.py](frontend/views/task_board.py))**: 3-column Kanban board (*Pending* | *In Progress* | *Completed*) + filterable dense list.
- **📅 Schedule & Calendar ([frontend/views/schedule.py](frontend/views/schedule.py))**: Overdue alert banners, today's focus, and upcoming chronological timeline.
- **💬 AI Agent Studio ([frontend/views/agent_studio.py](frontend/views/agent_studio.py))**: Conversational interface with 24-prompt interactive library and execution badges.
- **✏️ Create Task ([frontend/views/create_task.py](frontend/views/create_task.py))**: Structured task builder with live design token preview.
- **🔍 Semantic Search ([frontend/views/search.py](frontend/views/search.py))**: Vector space query explorer with relevance chips.
- **⚙️ Settings & Telemetry ([frontend/views/settings.py](frontend/views/settings.py))**: Live API latency ping, model failover hierarchy, and database status.

---

## 🚀 Quickstart & Installation

### 1. Prerequisites
- Python 3.10 to 3.12
- Active Supabase PostgreSQL database
- NVIDIA NIM API Key (`NVIDIA_API_KEY` from build.nvidia.com)

### 2. Clone & Setup Environment
```bash
git clone https://github.com/your-username/task-manager-agent.git
cd task-manager-agent

# Create virtual environment
python -m venv venv

# Windows
.\venv\Scripts\Activate.ps1

# Linux / macOS
source venv/bin/activate

# Install dependencies (same requirements.txt used by Dockerfile)
pip install -r requirements.txt
```

### 3. Configure Environment Variables (`.env`)
```env
# Server
API_URL=http://127.0.0.1:8000/api/v1
PORT=8000

# Primary Provider: NVIDIA NIM (3-Tier Nemotron Architecture)
LLM_PROVIDER=nvidia
NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_API_KEY=your_nvidia_api_key_here
NVIDIA_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b
NVIDIA_SUPER_VL_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b
NVIDIA_LIGHTNING_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b
NVIDIA_ULTRA_MODEL=nvidia/nemotron-3-ultra-550b-a55b
LLM_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b

# Databases
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_API_KEY=your_supabase_anon_or_service_key
CHROMADB_PERSIST_DIR=./chroma_data
```

### 4. Automated Startup Scripts
We provide cross-platform one-click launch scripts:

- **Git Bash / Linux / macOS**:
  ```bash
  chmod +x restart_servers.sh
  ./restart_servers.sh
  ```
- **Windows File Explorer**: Double-click `restart_servers.bat`
- **PowerShell**:
  ```powershell
  .\restart_servers.ps1
  ```

---

## 🧪 Testing & Verification

The codebase maintains a **100% test pass rate** across all core modules:

```powershell
.\venv\Scripts\pytest.exe -v
```

```
tests/test_agents.py::test_agent_initialization PASSED                   [  3%]
tests/test_agents.py::test_agent_tools_setup PASSED                      [  6%]
tests/test_agents.py::test_prompt_registry PASSED                        [ 10%]
tests/test_agents.py::test_calendar_lookup_tool_structure PASSED        [ 13%]
tests/test_agents.py::test_agent_process_user_input PASSED              [ 17%]
tests/test_agents.py::test_agent_create_task PASSED                      [ 20%]
tests/test_api.py::test_root_endpoint PASSED                             [ 24%]
tests/test_api.py::test_create_task_endpoint PASSED                      [ 27%]
tests/test_api.py::test_list_tasks_endpoint PASSED                       [ 31%]
tests/test_api.py::test_get_task_endpoint PASSED                         [ 34%]
tests/test_api.py::test_update_task_endpoint PASSED                      [ 37%]
tests/test_api.py::test_delete_task_endpoint PASSED                      [ 41%]
tests/test_api.py::test_agent_chat_endpoint PASSED                      [ 44%]
tests/test_search.py::test_search_endpoint PASSED                        [ 51%]
...
======================== 42 passed in 249.86s ========================
```

---

## 📜 Repository Structure

```
task_manager_agent/
├── backend/
│   ├── agents/
│   │   ├── graph.py               # Compiled LangGraph StateGraph & ToolExecutorNode
│   │   ├── task_agent.py          # NVIDIA NIM TaskManagerAgent & Multi-Provider Failover
│   │   ├── prompt_registry.py     # Prompt versioning registry (v1.0.0 vs v2.0.0)
│   │   └── tools/                 # Pydantic v2 structured tools (CRUD, calendar, reschedule)
│   ├── api/                       # FastAPI async REST endpoints & caching
│   ├── database/                  # Supabase PostgreSQL & ChromaDB clients
│   ├── evals/                     # Dev (40), Held-out (35), Tricky (18) evals, CSVs & runner
│   ├── models/                    # Pydantic data schemas & enums
│   └── services/                  # Business logic & task management services
├── frontend/
│   ├── app.py                     # Master Streamlit router shell
│   ├── api/client.py              # Connection-pooled HTTP client
│   ├── assets/theme.css           # ui-ux-pro-max modern dark glassmorphic stylesheet
│   ├── components/                # Reusable atomic UI components (cards, badges, nav)
│   └── views/                     # Modular pages (Dashboard, Kanban, Calendar, Studio, Settings)
├── tests/                         # 42 Pytest unit & integration tests
├── restart_servers.sh             # Cross-platform Bash restart watchdog script
├── restart_servers.bat            # Windows one-click launcher
└── restart_servers.ps1            # PowerShell automation script
```

---

---

<div align="center">

## Result

<img src="results/Capture.PNG" alt="Result - Dashboard & Executive KPIs" width="900"/>
<br/><br/>

<img src="results/Capture1.PNG" alt="Result - Sprint Velocity & Task Board" width="900"/>
<br/><br/>

<img src="results/Capture2.PNG" alt="Result - Kanban Column View" width="900"/>
<br/><br/>

<img src="results/Capture3.PNG" alt="Result - Multi-Select & Batch Deletion" width="900"/>
<br/><br/>

<img src="results/Capture4.PNG" alt="Result - Schedule & Overdue Alerts" width="900"/>
<br/><br/>

<img src="results/Capture5.PNG" alt="Result - AI Agent Studio & Telemetry" width="900"/>
<br/><br/>

<img src="results/Capture6.PNG" alt="Result - Interactive Prompt Playbook" width="900"/>
<br/><br/>

<img src="results/Capture7.PNG" alt="Result - Create Task & Live Preview" width="900"/>
<br/><br/>

<img src="results/Capture8.PNG" alt="Result - Semantic Vector Search" width="900"/>
<br/><br/>

<img src="results/Capture9.PNG" alt="Result - Workspace Settings & Telemetry" width="900"/>

</div>

---

<div align="center">

**Developed by an Artificial Intelligence & Data Science Engineer**  
*Built for production scale, agentic autonomy, and high-impact machine learning engineering.*

</div>
