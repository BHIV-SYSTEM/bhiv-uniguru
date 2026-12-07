"""
UniGuru Conversational Follow-up Detection & Context Helper
==========================================================
Identifies conversational refinement / follow-up instructions (e.g., "Give me
answer only, no explanation", "Explain step by step", "Make it shorter",
"Convert this into a table") and extracts the relevant previous user question
and assistant answer from conversation history or session state.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class FollowupIntent:
    is_followup: bool
    kind: str  # answer_only, formula_only, shorter, step_by_step, more_detail, example, simpler, table, bullet_points, pronoun_ref, none
    instruction: str


_FOLLOWUP_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    (
        "answer_only",
        (
            r"\b(?:give|show|tell|send|return)\s+(?:me\s+)?(?:only\s+the\s+answer|the\s+answer\s+only|answer\s+only|just\s+the\s+answer)\b",
            r"^(?:only\s+the\s+answer|the\s+answer\s+only|answer\s+only|just\s+the\s+answer|final\s+answer\s+only)\b",
            r"\bno\s+explanation\b",
            r"\bwithout\s+(?:any\s+)?explanation\b",
            r"\bskip\s+(?:the\s+)?explanation\b",
            r"\bdon'?t\s+explain\b",
            r"\bdo\s+not\s+explain\b",
        ),
    ),
    (
        "formula_only",
        (
            r"\b(?:show|give)\s+(?:me\s+)?(?:only\s+the\s+formula|the\s+formula\s+only|just\s+the\s+formula|formula\s+only)\b",
            r"^(?:only\s+the\s+formula|formula\s+only|just\s+the\s+formula)\b",
        ),
    ),
    (
        "table",
        (
            r"\b(?:convert|turn|put|format|show)\s+(?:this|it|that|the\s+answer)?\s*(?:in|into)\s+a\s+table\b",
            r"\bmake\s+(?:it|this|that)\s+a\s+table\b",
            r"^(?:in|as)\s+a\s+table\b",
            r"\btable\s+format\b",
        ),
    ),
    (
        "bullet_points",
        (
            r"\b(?:in|as|using)\s+bullet\s+points?\b",
            r"\bbullet\s+points?\b",
            r"\buse\s+bullets\b",
        ),
    ),
    (
        "step_by_step",
        (
            r"\bexplain\s+step\s+by\s+step\b",
            r"\bstep[\s-]+by[\s-]+step\b",
            r"\bshow\s+(?:me\s+)?(?:the\s+)?steps\b",
        ),
    ),
    (
        "shorter",
        (
            r"\bmake\s+(?:it|this|that)\s+shorter\b",
            r"^(?:shorter|be\s+brief|briefly|more\s+concise|make\s+it\s+concise|tl;?dr)\b",
            r"\b(?:summarize|condense)\s+(?:it|this|that)\b",
            r"\bin\s+short\b",
        ),
    ),
    (
        "simpler",
        (
            r"\buse\s+simpler\s+language\b",
            r"\bin\s+simple(?:r)?\s+(?:terms|words|language)\b",
            r"\b(?:explain|make)\s+(?:it|this|that)\s+(?:simply|simpler|easier)\b",
            r"\beli5\b",
            r"\bexplain\s+like\s+i'?m\s+5\b",
        ),
    ),
    (
        "example",
        (
            r"\b(?:give|show|tell)\s+(?:me\s+)?an?\s+example\b",
            r"^(?:an?\s+)?example\s*(?:please)?$",
        ),
    ),
    (
        "more_detail",
        (
            r"\bexplain\s+(?:in\s+)?more\s+detail\b",
            r"\b(?:go\s+into|give)\s+more\s+detail(?:s)?\b",
            r"\btell\s+me\s+more\b",
            r"\bexplain\s+(?:the\s+)?previous\s+point\b",
            r"\b(?:elaborate|clarify|expand)\s+(?:on\s+)?(?:it|that|this|more)?\b",
        ),
    ),
    (
        "pronoun_ref",
        (
            r"^(?:explain|simplify|describe|summarize|elaborate\s+on|clarify)\s+(?:it|that|this|those|them)\b",
            r"^(?:what|how)\s+about\s+(?:it|that|this|those|them)\b",
        ),
    ),
]


def detect_followup_instruction(query: str) -> FollowupIntent:
    """Detect whether `query` is a conversational follow-up / refinement instruction."""
    clean = str(query or "").strip()
    lower = clean.casefold()
    if not lower:
        return FollowupIntent(is_followup=False, kind="none", instruction=clean)

    # Guard: long standalone multi-clause questions or explicit math/solve requests
    # should not be hijacked as follow-ups.
    if re.search(r"\bnot\s+(?:present\s+)?in\s+(?:the\s+)?(?:kb|knowledge\s+base)\b", lower):
        return FollowupIntent(is_followup=False, kind="none", instruction=clean)
    if re.search(r"=\s*[-+*/0-9a-zA-Z(]", lower) or re.match(r"^(?:solve|calculate|compute|evaluate)\b", lower):
        return FollowupIntent(is_followup=False, kind="none", instruction=clean)
    if (
        re.match(r"^(?:explain|describe|compare|define|summarize|what\s+is|what\s+are)\b", lower)
        and not re.match(
            r"^(?:explain|describe|summarize)\s+(?:that|this|it|more|again|further|better|simply|in\s+detail|step\s+by\s+step)\b",
            lower,
        )
        and len(lower.split()) >= 5
    ):
        return FollowupIntent(is_followup=False, kind="none", instruction=clean)

    for kind, patterns in _FOLLOWUP_RULES:
        if any(re.search(pat, lower) for pat in patterns):
            return FollowupIntent(is_followup=True, kind=kind, instruction=clean)

    return FollowupIntent(is_followup=False, kind="none", instruction=clean)


def extract_previous_qa(
    history: Any,
    session_state: Optional[Dict[str, str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Extract `(previous_query, previous_answer)` from conversation history and/or session state.
    Walks backwards to find the most recent assistant response and the underlying substantive
    user question (skipping intermediate follow-up refinement turns so consecutive follow-ups
    keep the original topic).
    """
    prev_query: Optional[str] = None
    prev_answer: Optional[str] = None

    if isinstance(history, list) and history:
        for turn in reversed(history):
            if isinstance(turn, dict):
                sender = str(turn.get("sender") or turn.get("role") or "").strip().lower()
                content = str(turn.get("content") or "").strip()
            elif hasattr(turn, "role") and hasattr(turn, "content"):
                sender = str(getattr(turn, "role", "") or "").strip().lower()
                content = str(getattr(turn, "content", "") or "").strip()
            else:
                continue
            if not content:
                continue
            if sender in {"bot", "assistant"}:
                if prev_answer is None:
                    prev_answer = content
            elif sender == "user":
                intent = detect_followup_instruction(content)
                if not intent.is_followup:
                    prev_query = content
                    break
                elif prev_query is None:
                    # Fallback if all prior user turns were follow-ups
                    prev_query = content

    if session_state:
        if not prev_query:
            prev_query = session_state.get("last_query") or None
        if not prev_answer:
            prev_answer = session_state.get("last_answer") or None

    return prev_query, prev_answer


def build_followup_synthesis_instruction(followup: FollowupIntent, previous_query: Optional[str]) -> str:
    """Create a concise instruction addendum for the LLM prompt so it modifies the prior answer."""
    ref = f' to the previous question ("{previous_query}")' if previous_query else ""
    if followup.kind == "answer_only":
        return (
            f"FOLLOW-UP INSTRUCTION: The user wants ONLY the final answer{ref}, with NO explanation, "
            "no steps, and no preamble. Preserve the exact result from the previous assistant response."
        )
    if followup.kind == "formula_only":
        return (
            f"FOLLOW-UP INSTRUCTION: Return ONLY the mathematical/scientific formula{ref} "
            "using LaTeX ($...$ or $$...$$), with no extra prose."
        )
    if followup.kind == "shorter":
        return (
            f"FOLLOW-UP INSTRUCTION: Make the previous answer{ref} much shorter and concise "
            "(1-2 sentences or the key result) while preserving accuracy."
        )
    if followup.kind == "table":
        return (
            f"FOLLOW-UP INSTRUCTION: Convert the previous answer{ref} into a clean Markdown table."
        )
    if followup.kind == "bullet_points":
        return (
            f"FOLLOW-UP INSTRUCTION: Present the previous answer{ref} as concise Markdown bullet points."
        )
    if followup.kind == "step_by_step":
        return (
            f"FOLLOW-UP INSTRUCTION: Explain the solution{ref} clearly step by step."
        )
    if followup.kind == "simpler":
        return (
            f"FOLLOW-UP INSTRUCTION: Re-explain the previous answer{ref} in simpler, easy-to-understand language."
        )
    if followup.kind == "example":
        return (
            f"FOLLOW-UP INSTRUCTION: Provide a clear concrete example illustrating the previous topic{ref}."
        )
    return (
        f"FOLLOW-UP INSTRUCTION: Respond to '{followup.instruction}' in direct reference{ref} "
        "and the preceding assistant response. Do not switch topics or invent a new question."
    )


def _extract_final_answer_only(previous_answer: str) -> str:
    """Deterministically extract just the final answer from a full explanation."""
    text = str(previous_answer or "").strip()
    if not text:
        return "No previous answer is available."

    # 1. Explicit conclusion phrases ("Therefore, x = 3.", "Final Answer: 42")
    conclusion_patterns = [
        r"(?:final\s+answer|answer)\s*[:\-]\s*(.+?)(?:\n|$)",
        r"(?:therefore|thus|hence|so)\s*,?\s*(.+?)(?:[.!?\n]|$)",
    ]
    for pat in conclusion_patterns:
        matches = re.findall(pat, text, flags=re.IGNORECASE)
        if matches:
            candidate = matches[-1].strip().strip(".")
            if candidate:
                return candidate

    # 2. Bold result at end of equation like "2 + 2 = **4**" or "**x = 3**"
    bold_eq = re.findall(r"([A-Za-z0-9_+\-*/^()\s]+=\s*\*\*[^*]+\*\*)", text)
    if bold_eq:
        return bold_eq[-1].replace("**", "").strip()

    bold_vals = re.findall(r"\*\*([^*\n]{1,60})\*\*", text)
    if bold_vals:
        last_bold = bold_vals[-1].strip()
        if "=" in last_bold or re.search(r"\d", last_bold):
            return last_bold

    # 3. Display LaTeX equation at the end
    latex_blocks = re.findall(r"\$\$([^$]+)\$\$", text)
    if latex_blocks:
        last_tex = latex_blocks[-1].strip()
        if "=" in last_tex:
            return f"$${last_tex}$$"

    # 4. Equation assignment like "x = 3"
    eq_matches = re.findall(r"\b([a-zA-Z]\s*=\s*-?\d+(?:\.\d+)?(?:/\d+)?)\b", text)
    if eq_matches:
        return eq_matches[-1].strip()

    # 5. Fallback: last non-empty line or first concise sentence
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines:
        last_line = lines[-1]
        if len(last_line) <= 120:
            return last_line
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    return sentences[-1] if sentences else text


def apply_followup_fallback(
    followup: FollowupIntent,
    previous_query: Optional[str],
    previous_answer: Optional[str],
) -> str:
    """
    Deterministic offline/fallback transformation for follow-up instructions when
    the live Qwen/LLM endpoint is unavailable.
    """
    prev_ans = str(previous_answer or "").strip()
    prev_q = str(previous_query or "").strip()
    if not prev_ans and not prev_q:
        return "What previous question or topic would you like me to refine?"

    if followup.kind == "answer_only":
        return _extract_final_answer_only(prev_ans) if prev_ans else f"Question: {prev_q}"

    if followup.kind == "formula_only":
        formulas = re.findall(r"\$\$[^$]+\$\$|\$[^$]+\$", prev_ans)
        if formulas:
            return "\n".join(dict.fromkeys(formulas))
        eq_lines = [ln.strip() for ln in prev_ans.splitlines() if "=" in ln]
        if eq_lines:
            return "\n".join(eq_lines[:3])
        return _extract_final_answer_only(prev_ans)

    if followup.kind == "shorter":
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", prev_ans) if s.strip()]
        if len(sentences) <= 2:
            return prev_ans
        return f"{sentences[0]} {sentences[-1]}"

    if followup.kind == "bullet_points":
        parts = [
            p.strip(" -*\t")
            for p in re.split(r"\n+|(?<=[.!?])\s+", prev_ans)
            if p.strip(" -*\t")
        ]
        return "\n".join(f"- {p}" for p in parts[:8])

    if followup.kind == "table":
        parts = [
            p.strip(" -*\t")
            for p in re.split(r"\n+|(?<=[.!?])\s+", prev_ans)
            if p.strip(" -*\t")
        ]
        rows = ["| # | Key Point |", "| --- | --- |"]
        for idx, p in enumerate(parts[:6], start=1):
            safe_p = p.replace("|", "\\|")
            rows.append(f"| {idx} | {safe_p} |")
        return "\n".join(rows)

    if followup.kind == "step_by_step":
        parts = [
            p.strip(" -*\t")
            for p in re.split(r"\n+|(?<=[.!?])\s+", prev_ans)
            if p.strip(" -*\t")
        ]
        header = f"Step-by-step explanation for **{prev_q}**:\n\n" if prev_q else "Step-by-step explanation:\n\n"
        steps = "\n".join(f"{idx}. {p}" for idx, p in enumerate(parts[:8], start=1))
        return header + steps

    if followup.kind == "simpler":
        final_ans = _extract_final_answer_only(prev_ans)
        if prev_q:
            return f"In simple terms for **{prev_q}**: {final_ans}"
        return f"In simple terms: {final_ans}"

    if followup.kind == "example":
        topic = prev_q or "this concept"
        return f"Example related to **{topic}**:\n\n{prev_ans}"

    # more_detail / pronoun_ref
    if prev_q and prev_ans:
        return f"Regarding **{prev_q}**:\n\n{prev_ans}"
    return prev_ans or prev_q


def summarize_overflow_turns(overflow_turns: List[Dict[str, str]], max_chars: int = 600) -> str:
    """
    Compact older conversation turns that exceeded the history token budget into a
    concise context summary so long multi-turn sessions retain topic continuity.
    """
    if not overflow_turns:
        return ""
    topics: List[str] = []
    for turn in overflow_turns:
        role = str(turn.get("role") or turn.get("sender") or "user").lower()
        content = re.sub(r"\s+", " ", str(turn.get("content") or "")).strip()
        if not content:
            continue
        if role == "user":
            topics.append(f"User asked: {content[:110]}")
        else:
            topics.append(f"Assistant answered: {content[:120]}")
    if not topics:
        return ""
    joined = " | ".join(topics)
    if len(joined) > max_chars:
        joined = joined[: max_chars - 3].rstrip() + "..."
    return f"[Earlier Conversation Summary: {joined}]"
