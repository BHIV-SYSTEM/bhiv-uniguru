"""
RAG & ChatML Prompt Formatter for UniGuru LLM Fine-Tuning and Inference.
Formats records according to standard ChatML (<|im_start|>) and canonical RAG instruction templates.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

# Canonical UniGuru RAG instruction prompt template
RAG_PROMPT_TEMPLATE = """### System:
You are a helpful assistant. You must answer the user's question using ONLY the provided text context. If the answer is not in the context, say "दिलेल्या संदर्भामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही." (or "I do not know").

### Context:
{context}

### Question:
{question}

### Answer:
{answer}"""

# Inference prompt (with open answer section)
RAG_INFERENCE_TEMPLATE = """### System:
You are a helpful assistant. You must answer the user's question using ONLY the provided text context. If the answer is not in the context, say "दिलेल्या संदर्भामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही." (or "I do not know").

### Context:
{context}

### Question:
{question}

### Answer:
"""


def format_chatml_record(messages: List[Dict[str, str]], eos_token: str = "<|im_end|>") -> str:
    """Format a list of message turns into canonical ChatML string."""
    text_parts = []
    for msg in messages:
        role = msg.get("role", "user").strip()
        content = msg.get("content", "").strip()
        text_parts.append(f"<|im_start|>{role}\n{content}{eos_token}")
    return "\n".join(text_parts) + "\n"


def format_rag_record(record: Dict[str, str], eos_token: str = "") -> str:
    """Format a single (context, question, answer) record into training text."""
    context = record.get("context", "").strip()
    question = record.get("question", "").strip()
    answer = record.get("answer", "").strip()

    prompt = RAG_PROMPT_TEMPLATE.format(
        context=context,
        question=question,
        answer=answer,
    )
    if eos_token:
        prompt = f"{prompt}{eos_token}"
    return prompt


def format_rag_inference_prompt(context: str, question: str) -> str:
    """Format context and question into the prompt ready for model generation."""
    return RAG_INFERENCE_TEMPLATE.format(
        context=context.strip(),
        question=question.strip(),
    )


def format_dataset_for_sft(
    records: List[Dict[str, Any]], eos_token: str = "<|im_end|>"
) -> List[Dict[str, str]]:
    """
    Transforms a list of raw records (ChatML or RAG) into a list of dicts with a 'text' field
    compatible with HuggingFace TRL SFTTrainer.
    """
    formatted = []
    for r in records:
        if "messages" in r:
            text = format_chatml_record(r["messages"], eos_token=eos_token)
        else:
            text = format_rag_record(r, eos_token=eos_token)
        formatted.append({"text": text})
    return formatted
