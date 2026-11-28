"""
Capability Tool Registry
========================
Central registry for all deterministic capability tools.
Provides discovery, schema verification, security enforcement, and invocation
for the Central Intelligence Orchestrator.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Dict, List, Optional, Set

from backend.intelligence.orchestration_contract import ConversationContext, ToolResult
from backend.intelligence.tools.base_tool import BaseCapabilityTool
from backend.intelligence.tools.computation_tool import ComputationTool
from backend.intelligence.tools.code_analysis_tool import CodeAnalysisTool
from backend.intelligence.tools.retrieval_tool import RetrievalTool
from backend.intelligence.tools.physics_tool import PhysicsComputationTool
from backend.intelligence.tools.session_tool import SessionMemoryTool

logger = logging.getLogger("uniguru.intelligence.tool_registry")


class CapabilityToolRegistry:
    """Manages available capability tools with security allowlists and schema enforcement."""

    def __init__(self) -> None:
        self._tools: Dict[str, BaseCapabilityTool] = {}
        self._disabled_tools: Set[str] = set()
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        default_tools: List[BaseCapabilityTool] = [
            ComputationTool(),
            CodeAnalysisTool(),
            RetrievalTool(),
            PhysicsComputationTool(),
            SessionMemoryTool(),
        ]
        for t in default_tools:
            self.register_tool(t)

    def register_tool(self, tool: BaseCapabilityTool) -> None:
        if not isinstance(tool, BaseCapabilityTool):
            raise TypeError(f"Tool {tool} must inherit from BaseCapabilityTool")
        self._tools[tool.name] = tool
        logger.debug(f"Registered capability tool '{tool.name}': {tool.description}")

    def get_tool(self, name: str) -> Optional[BaseCapabilityTool]:
        if not isinstance(name, str):
            return None
        return self._tools.get(name)

    def is_authorized(
        self,
        name: str,
        params: Optional[Dict[str, Any]],
        context: Optional[ConversationContext] = None,
    ) -> Optional[str]:
        """Check tool allowlist and operation-level authorization. Returns error string if denied."""
        if name in self._disabled_tools:
            return f"Tool '{name}' is disabled by registry policy."

        if context and isinstance(context.metadata, dict):
            allowed_tools = context.metadata.get("allowed_tools")
            if isinstance(allowed_tools, (list, tuple, set)) and name not in allowed_tools:
                return f"Tool '{name}' is not authorized for this request."

            allowed_ops = context.metadata.get("allowed_operations")
            if isinstance(allowed_ops, dict) and name in allowed_ops and isinstance(params, dict):
                op = params.get("operation") or params.get("mode")
                if op is not None and op not in allowed_ops[name]:
                    return f"Operation '{op}' on tool '{name}' is not authorized."

        return None

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "version": t.version,
                "supported_operations": t.supported_operations,
                "argument_schema": t.argument_schema,
                "timeout_seconds": t.timeout_seconds,
            }
            for t in self._tools.values()
        ]

    def invoke(
        self,
        name: str,
        params: Dict[str, Any],
        context: Optional[ConversationContext] = None,
    ) -> ToolResult:
        """
        Safely invoke a tool by name.
        Guarantees that unknown/unauthorized tools cannot execute and invalid arguments are captured.
        """
        tool = self.get_tool(name)
        if not tool:
            err_msg = f"Security / Validation: Unknown tool '{name}' rejected. Not present in allowlist registry."
            logger.warning(err_msg)
            return ToolResult(
                tool_name=str(name),
                success=False,
                output={},
                error=err_msg,
                metadata={"status": "REJECTED_UNKNOWN_TOOL"},
            )

        ctx = context or ConversationContext(session_id="default")
        auth_err = self.is_authorized(name, params, ctx)
        if auth_err:
            logger.warning("Security / Authorization: %s", auth_err)
            return ToolResult(
                tool_name=name,
                success=False,
                output={},
                error=auth_err,
                metadata={"status": "UNAUTHORIZED_TOOL_CALL"},
            )

        return tool.execute(params, ctx)


_REGISTRY_INSTANCE: Optional[CapabilityToolRegistry] = None
_REGISTRY_LOCK = threading.Lock()


def get_tool_registry() -> CapabilityToolRegistry:
    global _REGISTRY_INSTANCE
    if _REGISTRY_INSTANCE is None:
        with _REGISTRY_LOCK:
            if _REGISTRY_INSTANCE is None:
                _REGISTRY_INSTANCE = CapabilityToolRegistry()
    return _REGISTRY_INSTANCE


# Aliases for backwards compatibility and clarity
ToolRegistry = CapabilityToolRegistry
get_default_registry = get_tool_registry
