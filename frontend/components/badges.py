import html
from typing import Optional
from frontend.components.icons import shape_badge, svg_icon

_PRIORITY_SHAPES = {
    "urgent": ("diamond", "#FB7185"),
    "high": ("triangle", "#FBBF24"),
    "medium": ("hexagon", "#8DD017"),
    "low": ("circle", "#AAAAAA"),
}

_STATUS_ICONS = {
    "pending": ("circle", "#AAAAAA", True, True),
    "in_progress": ("sync", "#8DD017", False, False),
    "completed": ("check_circle", "#76B900", True, False),
    "archived": ("square", "#5E5C63", True, True),
}


def priority_badge(priority: Optional[str]) -> str:
    """Return HTML pill with geometric shape marker for task priority."""
    p = (priority or "medium").lower()
    shape, color = _PRIORITY_SHAPES.get(p, ("circle", "#AAAAAA"))
    glyph = shape_badge(shape, color=color, size=10, filled=True)
    return f'<span class="badge-pill badge-{p}">{glyph}<span>{p.upper()}</span></span>'


def status_pill(status: Optional[str]) -> str:
    """Return HTML pill with vector icon or geometric shape for task status."""
    s = (status or "pending").lower()
    label = s.replace("_", " ").title()
    icon_name, color, filled, is_shape = _STATUS_ICONS.get(
        s, ("circle", "#AAAAAA", True, True)
    )
    glyph = (
        shape_badge(icon_name, color=color, size=8, filled=filled)
        if is_shape
        else svg_icon(icon_name, size=13, color=color, filled=filled)
    )
    return f'<span class="status-pill status-{s}">{glyph}<span>{label}</span></span>'


def tag_chip(tag: str) -> str:
    """Return HTML chip with vector tag icon for category taxonomy."""
    clean = html.escape(tag.strip().lstrip("#"))
    icon = svg_icon("label", size=12, color="#AAAAAA")
    return f'<span class="tag-chip">{icon}<span>{clean}</span></span>'


def mono_id_pill(task_id: str) -> str:
    """Return monospace pill with vector code icon for task UUID."""
    short = html.escape(task_id[:8] if task_id else "unknown")
    icon = svg_icon("deployed_code", size=12, color="#AAAAAA")
    return f'<span class="mono-id">{icon}<span>{short}</span></span>'


def tool_badge(tool_name: str) -> str:
    """Return monospace pill with vector tool icon using Tinted Green Glass."""
    icon = svg_icon("build", size=12, color="#8DD017")
    safe_tool = html.escape(tool_name)
    return (
        f'<span class="mono-id" style="color: #8DD017; border-color: rgba(118, 185, 0, 0.4); '
        f'background: rgba(118, 185, 0, 0.12);">{icon}<span>{safe_tool}</span></span>'
    )
