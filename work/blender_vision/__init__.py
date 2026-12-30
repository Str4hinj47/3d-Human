"""blender_vision — Visual feedback loop for AI agents building 3D models in Blender."""

__version__ = "0.1.0"

from .runner import RenderConfig, RenderResult, doctor, inspect_model, render_model
from .compositor import compose_comparison
from .agent_tool import TOOL_SCHEMAS, execute_tool_call, get_tool_schemas

__all__ = [
    "__version__",
    "RenderConfig",
    "RenderResult",
    "render_model",
    "inspect_model",
    "doctor",
    "compose_comparison",
    "TOOL_SCHEMAS",
    "get_tool_schemas",
    "execute_tool_call",
]
