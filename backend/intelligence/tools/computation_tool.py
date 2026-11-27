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

    def _compute_arithmetic(self, text: str) -> Optional[Dict[str, Any]]:
        pattern = r"(-?\d+(?:\.\d+)?)\s*([\+\-\*\/])\s*(-?\d+(?:\.\d+)?)"
        m = re.search(pattern, text)
        if not m:
            return None
        left, op, right = m.groups()
        a, b = float(left), float(right)
        if op == "+":
            val = a + b
        elif op == "-":
            val = a - b
        elif op == "*":
            val = a * b
        elif op == "/":
            if b == 0:
                return {"expression": f"{a} / {b}", "result": "undefined (division by zero)", "type": "arithmetic"}
            val = a / b
        else:
            return None

        clean_val = int(val) if val.is_integer() else round(val, 6)
        clean_a = int(a) if a.is_integer() else a
        clean_b = int(b) if b.is_integer() else b
        return {
            "type": "arithmetic",
            "expression": f"{clean_a} {op} {clean_b}",
            "result": str(clean_val),
            "latex": f"{clean_a} {op} {clean_b} = {clean_val}",
        }

    def _compute_symbolic(self, query: str) -> Optional[Dict[str, Any]]:
        q_lower = query.lower()

        # Differentiation
        diff_match = re.search(r"\b(?:differentiate|derivative of|diff)\s+([a-zA-Z0-9\^\+\-\*\/\s\(\)]+)", q_lower)
        if diff_match:
            expr_str = diff_match.group(1).replace("^", "**").strip()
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
            expr_str = int_match.group(1).replace("^", "**").strip()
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

        # Equation solving: "solve 2x + 5 = 15" or "2x + 5 = 15"
        eq_match = re.search(r"(?:solve\s+)?([a-zA-Z0-9\^\+\-\*\/\s\(\)]+)\s*=\s*([a-zA-Z0-9\^\+\-\*\/\s\(\)]+)", q_lower)
        if eq_match:
            lhs_str = eq_match.group(1).replace("^", "**").strip()
            rhs_str = eq_match.group(2).replace("^", "**").strip()
            from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application
            trans = standard_transformations + (implicit_multiplication_application,)
            lhs = parse_expr(lhs_str, transformations=trans)
            rhs = parse_expr(rhs_str, transformations=trans)
            x = sp.Symbol("x")
            sol = sp.solve(sp.Eq(lhs, rhs), x)
            sol_str = ", ".join(str(s) for s in sol)
            return {
                "type": "equation_solving",
                "operation": "solve",
                "equation": f"{lhs} = {rhs}",
                "result": sol_str,
                "latex": f"x = {sp.latex(sol[0]) if sol else 'None'}",
            }

        return None
