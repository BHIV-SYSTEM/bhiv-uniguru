"""
Base Capability Tool Interface
==============================
Defines the abstract interface that all deterministic capability tools must implement.
Tools return structured data, NEVER conversational canned prose.
Includes strict schema contracts, execution timeouts, and resource bounds.
"""

from __future__ import annotations

import concurrent.futures
import json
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
    max_string_arg_length: int = 32768
    max_payload_bytes: int = 65536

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

    @staticmethod
    def _matches_json_type(value: Any, expected_type: str) -> bool:
        if expected_type == "string":
            return isinstance(value, str)
        if expected_type == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if expected_type == "number":
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        if expected_type == "boolean":
            return isinstance(value, bool)
        if expected_type == "array":
            return isinstance(value, list)
        if expected_type == "object":
            return isinstance(value, dict)
        return True

    def validate_arguments(self, arguments: Dict[str, Any]) -> Optional[str]:
        """
        Validate incoming arguments against schema, types, bounds, and payload size.
        Returns None if valid, or an error string if invalid.
        """
        if not isinstance(arguments, dict):
            return f"Arguments must be a dict, got {type(arguments).__name__}"

        try:
            payload_size = len(json.dumps(arguments, ensure_ascii=False).encode("utf-8"))
        except (TypeError, ValueError) as exc:
            return f"Arguments for tool '{self.name}' are not JSON-serializable: {exc}"
        if payload_size > self.max_payload_bytes:
            return (
                f"Arguments payload for tool '{self.name}' exceeds max size "
                f"({payload_size} > {self.max_payload_bytes} bytes)"
            )

        schema = self.argument_schema or {}
        properties = schema.get("properties", {})
        required = schema.get("required", [])

        for field in required:
            if field not in arguments or arguments[field] is None:
                return f"Missing required argument: '{field}' for tool '{self.name}'"

        allow_additional = schema.get("additionalProperties", False)
        if not allow_additional and properties:
            unexpected = [k for k in arguments.keys() if k not in properties]
            if unexpected:
                return f"Unexpected argument(s) {unexpected} for tool '{self.name}'"

        for key, val in arguments.items():
            if val is None:
                continue
            prop_spec = properties.get(key)
            if not isinstance(prop_spec, dict):
                continue

            expected_type = prop_spec.get("type")
            if expected_type and not self._matches_json_type(val, expected_type):
                return (
                    f"Invalid type for argument '{key}' on tool '{self.name}': "
                    f"expected {expected_type}, got {type(val).__name__}"
                )

            if isinstance(val, str) and len(val) > self.max_string_arg_length:
                return (
                    f"Argument '{key}' for tool '{self.name}' exceeds max length "
                    f"({len(val)} > {self.max_string_arg_length} chars)"
                )

            allowed_enum = prop_spec.get("enum")
            if isinstance(allowed_enum, list) and val not in allowed_enum:
                return (
                    f"Invalid value '{val}' for argument '{key}' on tool '{self.name}'; "
                    f"allowed: {allowed_enum}"
                )

            if expected_type in ("integer", "number"):
                min_v = prop_spec.get("minimum")
                max_v = prop_spec.get("maximum")
                if min_v is not None and val < min_v:
                    return f"Argument '{key}' for tool '{self.name}' below minimum ({val} < {min_v})"
                if max_v is not None and val > max_v:
                    return f"Argument '{key}' for tool '{self.name}' above maximum ({val} > {max_v})"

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
