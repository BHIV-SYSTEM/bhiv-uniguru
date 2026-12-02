"""
Deterministic Code Analysis & Syntax Validation Tool
====================================================
Uses Python's native AST parser to validate code syntax, detect syntax errors,
and inspect code structures deterministically without executing arbitrary code.
Enforces execution timeouts and input validation.
"""

from __future__ import annotations

import ast
from typing import Any, Dict, List

from backend.intelligence.orchestration_contract import ConversationContext, ToolResult
from backend.intelligence.tools.base_tool import BaseCapabilityTool


class CodeAnalysisTool(BaseCapabilityTool):
    name = "code_analysis_tool"
    description = (
        "Validates Python syntax using Abstract Syntax Tree (AST) parsing, "
        "identifies SyntaxErrors, and inspects function/class definitions deterministically."
    )
    timeout_seconds = 5.0

    @property
    def supported_operations(self) -> List[str]:
        return ["syntax_validation", "ast_inspection", "symbol_extraction"]

    @property
    def argument_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python source code string to analyze."},
            },
            "required": ["code"],
        }

    def _run(self, arguments: Dict[str, Any], context: ConversationContext) -> ToolResult:
        code_str = str(arguments.get("code") or arguments.get("snippet") or "").strip()
        if not code_str:
            return ToolResult(tool_name=self.name, success=False, output={}, error="No code string provided.")

        try:
            tree = ast.parse(code_str)
            functions = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
            classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
            imports = [
                n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.Import)
            ] + [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) if n.module]

            return ToolResult(
                tool_name=self.name,
                success=True,
                output={
                    "is_valid_syntax": True,
                    "valid_syntax": True,
                    "syntax_error": None,
                    "defined_functions": functions,
                    "defined_classes": classes,
                    "imported_modules": list(set(imports)),
                    "total_ast_nodes": len(list(ast.walk(tree))),
                },
            )
        except SyntaxError as syn_err:
            return ToolResult(
                tool_name=self.name,
                success=True,
                output={
                    "is_valid_syntax": False,
                    "valid_syntax": False,
                    "syntax_error": {
                        "message": syn_err.msg,
                        "line": syn_err.lineno,
                        "offset": syn_err.offset,
                        "text": syn_err.text.strip() if syn_err.text else None,
                    },
                    "defined_functions": [],
                    "defined_classes": [],
                    "imported_modules": [],
                    "total_ast_nodes": 0,
                },
            )
        except Exception as exc:
            return ToolResult(tool_name=self.name, success=False, output={}, error=str(exc))
