"""
Deterministic Physics Calculation Tool
======================================
Performs exact numerical problem-solving for verified classical formulas:
  - Newton's Second Law: F = m * a
  - Kinetic Energy: KE = 0.5 * m * v^2
  - Ohm's Law: V = I * R
Returns structured calculation results for the central LLM to integrate.
Enforces execution timeouts and input validation.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from backend.intelligence.orchestration_contract import ConversationContext, ToolResult
from backend.intelligence.tools.base_tool import BaseCapabilityTool


class PhysicsComputationTool(BaseCapabilityTool):
    name = "physics_tool"
    description = (
        "Calculates exact physical quantities (Force, Kinetic Energy, Voltage/Current) "
        "using verified classical formulas."
    )
    timeout_seconds = 5.0

    @property
    def supported_operations(self) -> List[str]:
        return ["force_newton", "kinetic_energy", "ohms_law"]

    @property
    def argument_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Physics problem description containing numbers and units."},
            },
            "required": ["query"],
        }

    def _run(self, arguments: Dict[str, Any], context: ConversationContext) -> ToolResult:
        query = str(arguments.get("query") or arguments.get("problem") or "").strip()
        if not query:
            return ToolResult(tool_name=self.name, success=False, output={}, error="No physics query provided.")

        try:
            # 1. Force: F = m * a
            force_res = self._calc_force(query)
            if force_res:
                return ToolResult(tool_name=self.name, success=True, output=force_res)

            # 2. Kinetic Energy: KE = 0.5 * m * v^2
            ke_res = self._calc_ke(query)
            if ke_res:
                return ToolResult(tool_name=self.name, success=True, output=ke_res)

            # 3. Ohm's Law: V = I * R
            ohm_res = self._calc_ohm(query)
            if ohm_res:
                return ToolResult(tool_name=self.name, success=True, output=ohm_res)

            return ToolResult(
                tool_name=self.name,
                success=False,
                output={},
                error="Query did not match a supported deterministic formula.",
            )
        except Exception as exc:
            return ToolResult(tool_name=self.name, success=False, output={}, error=str(exc))

    def _calc_force(self, q: str) -> Optional[Dict[str, Any]]:
        m_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|kilogram|किलोग्रॅम|किलोग्राम)", q, re.I)
        a_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:m/s\^?2|m/s²|मीटर/सेकंद²|मीटर/सेकंड²)", q, re.I)
        if m_match and a_match:
            m = float(m_match.group(1))
            a = float(a_match.group(1))
            f = m * a
            return {
                "formula": "F = m * a",
                "mass_kg": m,
                "acceleration_ms2": a,
                "result": str(int(f) if f.is_integer() else round(f, 4)),
                "unit": "N (Newtons)",
            }
        return None

    def _calc_ke(self, q: str) -> Optional[Dict[str, Any]]:
        m_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|kilogram)", q, re.I)
        v_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:m/s|meter/sec)", q, re.I)
        if m_match and v_match:
            m = float(m_match.group(1))
            v = float(v_match.group(1))
            ke = 0.5 * m * (v ** 2)
            return {
                "formula": "KE = 0.5 * m * v^2",
                "mass_kg": m,
                "velocity_ms": v,
                "result": str(int(ke) if ke.is_integer() else round(ke, 4)),
                "unit": "J (Joules)",
            }
        return None

    def _calc_ohm(self, q: str) -> Optional[Dict[str, Any]]:
        i_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:A|amp|ampere)", q, re.I)
        r_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:ohm|Ω)", q, re.I)
        if i_match and r_match:
            i = float(i_match.group(1))
            r = float(r_match.group(1))
            v = i * r
            return {
                "formula": "V = I * R",
                "current_A": i,
                "resistance_ohm": r,
                "result": str(int(v) if v.is_integer() else round(v, 4)),
                "unit": "V (Volts)",
            }
        return None
