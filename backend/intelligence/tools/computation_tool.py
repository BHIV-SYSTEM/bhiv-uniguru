"""
Deterministic Mathematical & Symbolic Computation Tool
=======================================================
Performs verified symbolic and numerical evaluations:
  - Exact arithmetic (+, -, *, /, %, powers)
  - Symbolic differentiation & integration (SymPy)
  - Linear and quadratic equation solving (SymPy)
Returns structured mathematical results for the central LLM to integrate.
Enforces execution timeouts and input safety.
"""

from __future__ import annotations

import ast
import operator
import re
from typing import Any, Dict, List, Optional

from backend.intelligence.orchestration_contract import ConversationContext, ToolResult
from backend.intelligence.tools.base_tool import BaseCapabilityTool

try:
    import sympy as sp
    _HAVE_SYMPY = True
except ImportError:
    sp = None
    _HAVE_SYMPY = False


class ComputationTool(BaseCapabilityTool):
    name = "computation_tool"
    description = (
        "Calculates exact arithmetic, evaluates mathematical expressions, "
        "and computes symbolic calculus (derivatives, integrals) and algebra via SymPy."
    )
    timeout_seconds = 5.0

    @property
    def supported_operations(self) -> List[str]:
        return ["arithmetic", "differentiation", "integration", "equation_solving", "symbolic_evaluation"]

    @property
    def argument_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Mathematical expression or equation to evaluate/solve."},
                "mode": {"type": "string", "enum": ["solve", "eval", "diff", "integrate"], "default": "eval"},
            },
            "required": ["expression"],
        }

    def _run(self, arguments: Dict[str, Any], context: ConversationContext) -> ToolResult:
        query = str(arguments.get("expression") or arguments.get("query") or "").strip()
        if not query:
            return ToolResult(tool_name=self.name, success=False, output={}, error="Empty expression provided.")

        try:
            # 1. Symbolic Calculus & Algebra first if calculus keywords or symbols are present
            calculus_keywords = ["derivative", "differentiate", "diff", "integrate", "integral", "solve", "x^", "*x"]
            if any(k in query.lower() for k in calculus_keywords):
                if _HAVE_SYMPY and sp is not None:
                    symbolic_res = self._compute_symbolic(query)
                    if symbolic_res:
                        return ToolResult(tool_name=self.name, success=True, output=symbolic_res)

            # 2. Arithmetic evaluation
            arithmetic_res = self._compute_arithmetic(query)
            if arithmetic_res:
                return ToolResult(tool_name=self.name, success=True, output=arithmetic_res)

            # 3. Fallback symbolic evaluation
            if _HAVE_SYMPY and sp is not None:
                symbolic_res = self._compute_symbolic(query)
                if symbolic_res:
                    return ToolResult(tool_name=self.name, success=True, output=symbolic_res)

            return ToolResult(
                tool_name=self.name,
                success=False,
                output={},
                error="Expression could not be parsed deterministically by SymPy/calculator.",
            )
        except Exception as exc:
            return ToolResult(tool_name=self.name, success=False, output={}, error=str(exc))

    _SAFE_BIN_OPS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    _SAFE_UNARY_OPS = {
        ast.UAdd: operator.pos,
        ast.USub: operator.neg,
    }
    _MATH_FUNCTIONS = {"sin", "cos", "tan", "log", "ln", "exp", "sqrt", "abs"}

    @classmethod
    def _eval_ast_node(cls, node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return cls._eval_ast_node(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and type(node.op) in cls._SAFE_UNARY_OPS:
            return cls._SAFE_UNARY_OPS[type(node.op)](cls._eval_ast_node(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in cls._SAFE_BIN_OPS:
            left_val = cls._eval_ast_node(node.left)
            right_val = cls._eval_ast_node(node.right)
            return cls._SAFE_BIN_OPS[type(node.op)](left_val, right_val)
        raise ValueError("Unsupported AST node in arithmetic expression")

    def _compute_arithmetic(self, text: str) -> Optional[Dict[str, Any]]:
        # Match full multi-operator arithmetic spans such as "15 * 12 + 8" or "(10 + 5) / 3"
        candidates = re.findall(r"[0-9.\s+\-*/%()^]+", text)
        best_expr = ""
        for cand in candidates:
            cleaned = re.sub(r"\s+", " ", cand).strip()
            if re.search(r"\d", cleaned) and re.search(r"[+\-*/%^]", cleaned):
                if len(cleaned) > len(best_expr):
                    best_expr = cleaned
        if not best_expr:
            return None

        py_expr = best_expr.replace("^", "**")
        try:
            tree = ast.parse(py_expr, mode="eval")
            val = self._eval_ast_node(tree)
        except ZeroDivisionError:
            return {"expression": best_expr, "result": "undefined (division by zero)", "type": "arithmetic"}
        except Exception:
            return None

        clean_val = int(val) if isinstance(val, float) and val.is_integer() else round(val, 6)
        return {
            "type": "arithmetic",
            "expression": best_expr,
            "result": str(clean_val),
            "latex": f"{best_expr} = {clean_val}",
        }

    @classmethod
    def _extract_math_side(cls, raw_side: str, from_left: bool) -> str:
        """Strip surrounding English prose words while keeping variables and known math functions."""
        tokens = list(re.finditer(r"[a-zA-Z]+", raw_side))
        if from_left:
            cut_pos = 0
            for m in tokens:
                word = m.group(0).lower()
                if len(word) >= 2 and word not in cls._MATH_FUNCTIONS:
                    cut_pos = m.end()
            return raw_side[cut_pos:].strip(" .,:;?!()")
        else:
            cut_pos = len(raw_side)
            for m in tokens:
                word = m.group(0).lower()
                if len(word) >= 2 and word not in cls._MATH_FUNCTIONS:
                    cut_pos = m.start()
                    break
            return raw_side[:cut_pos].strip(" .,:;?!()")

    def _compute_symbolic(self, query: str) -> Optional[Dict[str, Any]]:
        q_lower = query.lower()

        # Differentiation
        diff_match = re.search(r"\b(?:differentiate|derivative of|diff)\s+([a-zA-Z0-9\^\+\-\*\/\s\(\)]+)", q_lower)
        if diff_match:
            expr_str = self._extract_math_side(diff_match.group(1), from_left=False).replace("^", "**").strip()
            if not expr_str:
                return None
            x = sp.Symbol("x")
            from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application
            trans = standard_transformations + (implicit_multiplication_application,)
            expr = parse_expr(expr_str, transformations=trans)
            deriv = sp.diff(expr, x)
            return {
                "type": "symbolic_calculus",
                "operation": "differentiation",
                "input_expression": str(expr),
                "result": str(deriv),
                "latex": f"\\frac{{d}}{{dx}}[{sp.latex(expr)}] = {sp.latex(deriv)}",
            }

        # Integration
        int_match = re.search(r"\b(?:integrate|integral of)\s+([a-zA-Z0-9\^\+\-\*\/\s\(\)]+)", q_lower)
        if int_match:
            expr_str = self._extract_math_side(int_match.group(1), from_left=False).replace("^", "**").strip()
            if not expr_str:
                return None
            x = sp.Symbol("x")
            from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application
            trans = standard_transformations + (implicit_multiplication_application,)
            expr = parse_expr(expr_str, transformations=trans)
            integral = sp.integrate(expr, x)
            return {
                "type": "symbolic_calculus",
                "operation": "integration",
                "input_expression": str(expr),
                "result": str(integral),
                "latex": f"\\int ({sp.latex(expr)}) \\, dx = {sp.latex(integral)} + C",
            }

        # Equation solving: "solve 2x + 5 = 15" or "Solve the quadratic equation x^2 - 5x + 6 = 0"
        if "=" in q_lower:
            raw_lhs, raw_rhs = q_lower.split("=", 1)
            lhs_str = self._extract_math_side(raw_lhs, from_left=True).replace("^", "**").strip()
            rhs_str = self._extract_math_side(raw_rhs, from_left=False).replace("^", "**").strip()
            if lhs_str and rhs_str:
                from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application
                trans = standard_transformations + (implicit_multiplication_application,)
                lhs = parse_expr(lhs_str, transformations=trans)
                rhs = parse_expr(rhs_str, transformations=trans)
                eq = sp.Eq(lhs, rhs)
                free_syms = sorted(eq.free_symbols, key=lambda s: s.name)
                target_sym = sp.Symbol("x") if sp.Symbol("x") in free_syms else (free_syms[0] if free_syms else sp.Symbol("x"))
                sol = sp.solve(eq, target_sym)
                sol_str = ", ".join(str(s) for s in sol)
                return {
                    "type": "equation_solving",
                    "operation": "solve",
                    "equation": f"{lhs} = {rhs}",
                    "result": sol_str,
                    "latex": f"{target_sym} = {', '.join(sp.latex(s) for s in sol) if sol else 'None'}",
                }

        return None
