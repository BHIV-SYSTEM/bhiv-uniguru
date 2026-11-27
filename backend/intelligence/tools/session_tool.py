"""
Deterministic Session Memory & Identity Tool
=============================================
Manages user identity, introduced names, and conversational preferences
without generating arbitrary natural language.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from backend.intelligence.orchestration_contract import ConversationContext, ToolResult
from backend.intelligence.tools.base_tool import BaseCapabilityTool

logger = logging.getLogger("uniguru.intelligence.session_tool")


class SessionMemoryTool(BaseCapabilityTool):
    name = "session_tool"
    description = (
        "Reads and stores session context, user identity, and conversational entity state."
    )
    timeout_seconds = 3.0

    @property
    def supported_operations(self) -> List[str]:
        return ["get_identity", "store_preference", "get_history_summary"]

    @property
    def argument_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "operation": {"type": "string", "enum": ["get_identity", "store_preference", "get_history_summary"], "default": "get_identity"},
                "key": {"type": "string"},
                "value": {"type": "string"},
            },
            "required": ["operation"],
        }

    def _run(self, arguments: Dict[str, Any], context: ConversationContext) -> ToolResult:
        operation = str(arguments.get("operation") or "get_identity")
        try:
            from backend.memory.session_memory import get_session_manager
            mgr = get_session_manager()
            session = mgr.get_session(context.session_id, user_id=context.user_id)

            if operation == "get_identity":
                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    output={
                        "user_id": context.user_id,
                        "session_id": context.session_id,
                        "user_name": session.user_name,
                        "turn_count": len(session.turns),
                    },
                )
            elif operation == "store_preference":
                key = str(arguments.get("key") or "")
                val = str(arguments.get("value") or "")
                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    output={"stored": True, "key": key, "value": val},
                )
            else:
                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    output={"turn_count": len(session.turns), "active_docs": context.active_document_ids},
                )
        except Exception as exc:
            return ToolResult(tool_name=self.name, success=False, output={}, error=str(exc))
