"""
Base Capability Tool Interface
==============================
Defines the abstract interface that all deterministic capability tools must implement.
Tools return structured data, NEVER conversational canned prose.
Includes strict schema contracts, execution timeouts, and resource bounds.
"""

from __future__ import annotations

import concurrent.futures
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from backend.intelligence.orchestration_contract import ConversationContext, ToolResult

logger = logging.getLogger("uniguru.intelligence.base_tool")


class BaseCapabilityTool(ABC):
    """Abstract interface for all UniGuru capability tools."""

    name: str = "base_tool"
    description: str = "Base tool description."
    version: str = "1.0.0"
    timeout_seconds: float = 10.0

    @property
    @abstractmethod
    def supported_operations(self) -> List[str]:
        """List of operations or capabilities supported by this tool."""
        pass

    @property
    @abstractmethod
    def argument_schema(self) -> Dict[str, Any]:
        """JSON Schema specification for tool arguments."""
        pass

    def validate_arguments(self, arguments: Dict[str, Any]) -> Optional[str]:
        """
        Validate incoming arguments against schema.
        Returns None if valid, or an error string if invalid.
        """
        if not isinstance(arguments, dict):
            return f"Arguments must be a dict, got {type(arguments).__name__}"
        schema = self.argument_schema
        required = schema.get("required", [])
        for field in required:
            if field not in arguments:
                return f"Missing required argument: '{field}' for tool '{self.name}'"
        return None

    @abstractmethod
    def _run(self, arguments: Dict[str, Any], context: ConversationContext) -> ToolResult:
        """Internal execution method implemented by subclasses."""
        pass

    def execute(self, arguments: Dict[str, Any], context: ConversationContext) -> ToolResult:
        """
        Execute deterministic operation with argument validation and timeout enforcement.
        Must never throw uncaught exceptions; errors are captured in ToolResult.
        """
        # 1. Validate arguments
        val_err = self.validate_arguments(arguments)
        if val_err:
            logger.warning(f"Tool [{self.name}] argument validation failed: {val_err}")
            return ToolResult(
                tool_name=self.name,
                success=False,
                output={},
                error=val_err,
                metadata={"status": "INVALID_ARGUMENTS"},
            )

        # 2. Execute with bounded timeout
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(self._run, arguments, context)
                return future.result(timeout=self.timeout_seconds)
        except concurrent.futures.TimeoutError:
            err_msg = f"Tool [{self.name}] exceeded execution timeout of {self.timeout_seconds}s."
            logger.error(err_msg)
            return ToolResult(
                tool_name=self.name,
                success=False,
                output={},
                error=err_msg,
                metadata={"status": "TIMEOUT"},
            )
        except Exception as exc:
            err_msg = f"Tool [{self.name}] encountered unhandled exception: {exc}"
            logger.exception(err_msg)
            return ToolResult(
                tool_name=self.name,
                success=False,
                output={},
                error=err_msg,
                metadata={"status": "EXECUTION_ERROR"},
            )
