"""
UniGuru Multi-Domain Dataset Preparation Engine (v002)
Supports:
- Workstream A: Stage 1 Multi-Domain Dataset (STEM, Coding, History, Culture, Marathi Replay)
- Workstream B: Stage 2 Multilingual & Sanskrit Expansion Dataset
Strictly isolates evaluation benchmarks (IndicQA) and raw RAG chunks.
De-brands UniGuru personas into neutral, general-purpose assistant personas.
Outputs standard ChatML JSONL format ready for Unsloth / Hugging Face SFTTrainer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Set, Tuple

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("multidomain.prep")

DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, knowledgeable, and precise AI assistant. "
    "You explain concepts clearly, provide accurate and detailed explanations, "
    "and assist with academic, technical, and general questions."
)

CODING_SYSTEM_PROMPT = (
    "You are an expert programming and computer science AI assistant. "
    "You write correct, readable, efficient, and well-documented code, "
    "and provide clear technical explanations."
)

HISTORY_SYSTEM_PROMPT = (
    "You are a knowledgeable and objective AI assistant specializing in "
    "world history, Indian heritage, governance, and constitutional law."
)

TRANSLATION_SYSTEM_PROMPT = (
    "You are a professional multilingual translator and language expert. "
    "Provide accurate, fluent, and context-appropriate translations."
)


def debrand_text(text: str) -> str:
    """Remove any UniGuru product-specific branding from text."""
    if not text:
        return ""
    text = re.sub(r"You are UniGuru[^\.\n]*[\.\n]", DEFAULT_SYSTEM_PROMPT + "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"UniGuru", "AI Assistant", text, flags=re.IGNORECASE)
    return text.strip()


def make_chatml(user_content: str, assistant_content: str, system_content: Optional[str] = None) -> Dict[str, Any]:
    """Construct standard ChatML object."""
    messages = []
    if system_content:
        messages.append({"role": "system", "content": system_content.strip()})
    messages.append({"role": "user", "content": user_content.strip()})
    messages.append({"role": "assistant", "content": assistant_content.strip()})
    return {"messages": messages}


def process_train_chatml(
    file_path: Path,
    sample_limit: int = 70000,
    seed: int = 42,
) -> Generator[Dict[str, Any], None, None]:
    """
    Process existing train_chatml.jsonl, de-branding system prompts
    and stripping 15% system prompts for zero-system robustness.
    """
    logger.info(f"Processing NCERT STEM/Humanities from {file_path} (sampling up to {sample_limit})...")
    rng = random.Random(seed)
    count = 0

    with file_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            record = json.loads(line)
            msgs = record.get("messages", [])
            if not msgs or len(msgs) < 2:
                continue

            # Extract user & assistant
            user_msg = next((m["content"] for m in msgs if m["role"] == "user"), "")
            assistant_msg = next((m["content"] for m in msgs if m["role"] == "assistant"), "")

            if not user_msg.strip() or not assistant_msg.strip():
                continue

            # De-brand user & assistant content if needed
            user_msg = debrand_text(user_msg)
            assistant_msg = debrand_text(assistant_msg)

            # System prompt handling: 15% omitted, 85% neutral
            if rng.random() < 0.15:
                system_prompt = None
            else:
                system_prompt = DEFAULT_SYSTEM_PROMPT

            yield make_chatml(user_msg, assistant_msg, system_prompt)
            count += 1
            if count >= sample_limit:
                break

    logger.info(f"Loaded {count} de-branded NCERT examples.")


def process_val_chatml(file_path: Path) -> Generator[Dict[str, Any], None, None]:
    """Process validation chatml, de-branding system prompt."""
    with file_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            record = json.loads(line)
            msgs = record.get("messages", [])
            if not msgs or len(msgs) < 2:
                continue

            user_msg = debrand_text(next((m["content"] for m in msgs if m["role"] == "user"), ""))
            assistant_msg = debrand_text(next((m["content"] for m in msgs if m["role"] == "assistant"), ""))

            if user_msg and assistant_msg:
                yield make_chatml(user_msg, assistant_msg, DEFAULT_SYSTEM_PROMPT)


def process_cs_programming_rag(file_path: Path, max_records: int = 10000) -> Generator[Dict[str, Any], None, None]:
    """Process cs_programming_rag_full.jsonl."""
    logger.info(f"Processing CS Programming from {file_path}...")
    count = 0
    with file_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            instruction = rec.get("instruction", "").strip()
            inp = rec.get("input", "").strip()
            out = rec.get("output", "").strip()

            if not instruction or not out:
                continue

            user_text = f"{instruction}\n\nInput:\n{inp}" if inp else instruction
            yield make_chatml(user_text, out, CODING_SYSTEM_PROMPT)
            count += 1
            if count >= max_records:
                break
    logger.info(f"Loaded {count} CS programming examples.")


def process_code_alpaca_parquet(file_path: Path, max_records: int = 15000) -> Generator[Dict[str, Any], None, None]:
    """Process code_alpaca_20k.parquet."""
    logger.info(f"Processing Code Alpaca from {file_path} (limit={max_records})...")
    df = pd.read_parquet(file_path)
    count = 0
    for _, row in df.iterrows():
        instruction = str(row.get("instruction", "")).strip()
        inp = str(row.get("input", "")).strip()
        out = str(row.get("output", "")).strip()

        if not instruction or not out:
            continue

        user_text = f"{instruction}\n\n{inp}".strip() if inp else instruction
        yield make_chatml(user_text, out, CODING_SYSTEM_PROMPT)
        count += 1
        if count >= max_records:
            break
    logger.info(f"Loaded {count} Code Alpaca examples.")


def process_python_instructions_parquet(file_path: Path, max_records: int = 10000) -> Generator[Dict[str, Any], None, None]:
    """Process python_instructions_18k.parquet."""
    logger.info(f"Processing Python Instructions from {file_path} (limit={max_records})...")
    df = pd.read_parquet(file_path)
    count = 0
    for _, row in df.iterrows():
        instruction = str(row.get("instruction", "")).strip()
        inp = str(row.get("input", "")).strip()
        out = str(row.get("output", "")).strip()

        if not instruction or not out:
            continue

        user_text = f"{instruction}\n\n{inp}".strip() if inp else instruction
        yield make_chatml(user_text, out, CODING_SYSTEM_PROMPT)
        count += 1
        if count >= max_records:
            break
    logger.info(f"Loaded {count} Python instruction examples.")


def process_ancient_medieval_history(file_path: Path, max_records: int = 6500) -> Generator[Dict[str, Any], None, None]:
    """Process ancient_and_medieval_history.jsonl."""
    logger.info(f"Processing Ancient & Medieval History from {file_path}...")
    count = 0
    with file_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            q = rec.get("question", "").strip()
            a = rec.get("answer", "").strip()
            if not q or not a:
                continue
            yield make_chatml(q, a, HISTORY_SYSTEM_PROMPT)
            count += 1
            if count >= max_records:
                break
    logger.info(f"Loaded {count} Ancient & Medieval History examples.")


def process_constitution_train(file_path: Path, max_records: int = 2000) -> Generator[Dict[str, Any], None, None]:
    """Process constitution_train.jsonl."""
    logger.info(f"Processing Constitution of India from {file_path}...")
    count = 0
    with file_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            q = rec.get("question", "").strip()
            a = rec.get("answer", "").strip()
            if not q or not a:
                continue
            yield make_chatml(q, a, HISTORY_SYSTEM_PROMPT)
            count += 1
            if count >= max_records:
                break
    logger.info(f"Loaded {count} Constitution examples.")


def process_indian_history_qa_parquet(file_path: Path, max_records: int = 3500) -> Generator[Dict[str, Any], None, None]:
    """Process indian_history_qa.parquet (Hindi history Q&A)."""
    logger.info(f"Processing Indian History QA Parquet from {file_path}...")
    df = pd.read_parquet(file_path)
    count = 0
    for _, row in df.iterrows():
        q = str(row.get("Question", "")).strip()
        a = str(row.get("Answer", "")).strip()
        if not q or not a:
            continue
        yield make_chatml(q, a, HISTORY_SYSTEM_PROMPT)
        count += 1
        if count >= max_records:
            break
    logger.info(f"Loaded {count} Indian History QA examples.")


def process_culture_and_science(culture_path: Path, isro_path: Path) -> Generator[Dict[str, Any], None, None]:
    """Process Indian Culture & ISRO missions knowledge."""
    logger.info("Processing Culture & Science knowledge...")
    count = 0
    if culture_path.is_file():
        with culture_path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                rec = json.loads(line)
                topic = rec.get("topic", "").strip()
                cat = rec.get("category", "").strip()
                region = rec.get("region", "").strip()
                text = rec.get("text", "").strip()
                if not topic or not text:
                    continue
                user_msg = f"Explain the cultural significance, historical background, and features of '{topic}' ({cat}, {region})."
                yield make_chatml(user_msg, text, HISTORY_SYSTEM_PROMPT)
                count += 1

    if isro_path.is_file():
        with isro_path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                rec = json.loads(line)
                mission = rec.get("mission", "").strip()
                mtype = rec.get("type", "").strip()
                text = rec.get("text", "").strip()
                if not mission or not text:
                    continue
                user_msg = f"Provide a technical overview and mission profile of the ISRO mission '{mission}' ({mtype})."
                yield make_chatml(user_msg, text, DEFAULT_SYSTEM_PROMPT)
                count += 1

    logger.info(f"Loaded {count} Culture & Science examples.")


def process_marathi_anchor_replay(
    samanantar_path: Path,
    sample_size: int = 15000,
    seed: int = 42,
) -> Generator[Dict[str, Any], None, None]:
    """
    Generate Marathi retention anchor replay:
    - 5,000 EN->MR translations
    - 5,000 MR->EN translations
    - 5,000 Marathi factual QA & abstention pairs
    """
    logger.info(f"Generating Marathi anchor replay from {samanantar_path} (target={sample_size})...")
    rng = random.Random(seed)
    pairs = []

    with samanantar_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            en = rec.get("source_en", "").strip()
            mr = rec.get("target_mr", "").strip()
            if en and mr and len(en) > 10 and len(mr) > 10:
                pairs.append((en, mr))
            if len(pairs) >= 50000:
                break

    rng.shuffle(pairs)
    en_to_mr = pairs[:5000]
    mr_to_en = pairs[5000:10000]
    reading_comp = pairs[10000:15000]

    count = 0
    for en, mr in en_to_mr:
        user_msg = f"Translate the following English sentence into fluent, accurate Marathi:\n\n{en}"
        yield make_chatml(user_msg, mr, TRANSLATION_SYSTEM_PROMPT)
        count += 1

    for en, mr in mr_to_en:
        user_msg = f"खालील मराठी वाक्याचे इंग्रजीमध्ये अचूक भाषांतर करा:\n\n{mr}"
        yield make_chatml(user_msg, en, TRANSLATION_SYSTEM_PROMPT)
        count += 1

    # Marathi reading comprehension & abstention grounding
    abstention_phrase = "दिलेल्या संदर्भामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही."
    for idx, (en, mr) in enumerate(reading_comp):
        if idx % 3 == 0:
            # Abstention case (unanswerable question)
            user_msg = (
                f"खालील संदर्भ वाचा आणि विचारलेल्या प्रश्नाचे उत्तर द्या. "
                f"जर उत्तर संदर्भामध्ये उपलब्ध नसेल, तर अचूकपणे नमूद करा.\n\n"
                f"संदर्भ:\n{mr}\n\n"
                f"प्रश्न:\nया उताऱ्यामध्ये नमूद केलेल्या घटनेची अचूक तारीख कोणती आहे?"
            )
            yield make_chatml(user_msg, abstention_phrase, DEFAULT_SYSTEM_PROMPT)
        else:
            # Answerable reading comprehension
            user_msg = (
                f"खालील संदर्भ वाचा आणि विचारलेल्या प्रश्नाचे उत्तर द्या:\n\n"
                f"संदर्भ:\n{mr}\n\n"
                f"प्रश्न:\nया उताऱ्याचा मुख्य विषय थोडक्यात सांगा."
            )
            assistant_ans = f"उताऱ्याचा मुख्य विषय: {mr}"
            yield make_chatml(user_msg, assistant_ans, DEFAULT_SYSTEM_PROMPT)
        count += 1

    logger.info(f"Loaded {count} Marathi anchor replay examples.")


def build_stage1_dataset(data_root: Path, output_dir: Path, seed: int = 42) -> Dict[str, Any]:
    """Execute complete Workstream A (Stage 1) data preparation."""
    t0 = time.time()
    output_dir.mkdir(parents=True, exist_ok=True)
    train_file = output_dir / "train_chatml.jsonl"
    val_file = output_dir / "val_chatml.jsonl"
    manifest_file = output_dir / "dataset_manifest.json"

    logger.info("==================================================================")
    logger.info(" [WORKSTREAM A] Building Stage 1 Multi-Domain Training Dataset")
    logger.info(f" Destination: {output_dir.resolve()}")
    logger.info("==================================================================")

    # File paths
    fine_tuning_dir = data_root / "datasets" / "fine_tuning"
    tech_dir = data_root / "datasets" / "technical_education"
    raw_dir = data_root / "datasets" / "raw"
    hist_dir = data_root / "datasets" / "indian_history"
    cult_dir = data_root / "datasets" / "indian_culture"
    sci_dir = data_root / "datasets" / "indian_science"
    mr_dir = data_root / "datasets" / "indian_languages" / "marathi"

    domain_counts: Dict[str, int] = {}
    total_written = 0

    with train_file.open("w", encoding="utf-8") as f_out:
        # 1. NCERT STEM & Humanities
        c = 0
        for rec in process_train_chatml(fine_tuning_dir / "train_chatml.jsonl", sample_limit=70000, seed=seed):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["ncert_stem_humanities"] = c
        total_written += c

        # 2. CS Programming RAG
        c = 0
        for rec in process_cs_programming_rag(tech_dir / "cs_programming_rag_full.jsonl", max_records=10000):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["cs_programming_curated"] = c
        total_written += c

        # 3. Code Alpaca
        c = 0
        for rec in process_code_alpaca_parquet(raw_dir / "code_alpaca_20k.parquet", max_records=15000):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["code_alpaca"] = c
        total_written += c

        # 4. Python Instructions
        c = 0
        for rec in process_python_instructions_parquet(raw_dir / "python_instructions_18k.parquet", max_records=10000):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["python_instructions"] = c
        total_written += c

        # 5. Ancient & Medieval History
        c = 0
        for rec in process_ancient_medieval_history(hist_dir / "ancient_and_medieval_history.jsonl", max_records=6500):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["ancient_medieval_history"] = c
        total_written += c

        # 6. Constitution of India
        c = 0
        for rec in process_constitution_train(raw_dir / "constitution_train.jsonl", max_records=2000):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["constitution_of_india"] = c
        total_written += c

        # 7. Indian History QA Parquet
        c = 0
        for rec in process_indian_history_qa_parquet(raw_dir / "indian_history_qa.parquet", max_records=3500):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["indian_history_hindi"] = c
        total_written += c

        # 8. Culture & Science
        c = 0
        for rec in process_culture_and_science(
            cult_dir / "indian_culture_heritage_full.jsonl",
            sci_dir / "isro_missions_full.jsonl",
        ):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["culture_and_science"] = c
        total_written += c

        # 9. Marathi Anchor Replay
        c = 0
        for rec in process_marathi_anchor_replay(
            mr_dir / "samanantar_en_mr_full.jsonl",
            sample_size=15000,
            seed=seed,
        ):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["marathi_anchor_replay"] = c
        total_written += c

    logger.info(f"Total Stage 1 training records written: {total_written:,}")

    # Build Validation Set
    val_written = 0
    with val_file.open("w", encoding="utf-8") as f_val:
        for rec in process_val_chatml(fine_tuning_dir / "val_chatml.jsonl"):
            f_val.write(json.dumps(rec, ensure_ascii=False) + "\n")
            val_written += 1
    logger.info(f"Total Stage 1 validation records written: {val_written:,}")

    elapsed = round(time.time() - t0, 2)
    manifest = {
        "stage": "stage1_multidomain_foundational",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_train_samples": total_written,
        "total_val_samples": val_written,
        "domains": domain_counts,
        "format": "ChatML (messages: system, user, assistant)",
        "train_file": str(train_file.resolve()),
        "val_file": str(val_file.resolve()),
        "generation_time_seconds": elapsed,
        "sha256_train": hashlib.sha256(train_file.read_bytes()).hexdigest(),
        "sha256_val": hashlib.sha256(val_file.read_bytes()).hexdigest(),
    }

    with manifest_file.open("w", encoding="utf-8") as f_m:
        json.dump(manifest, f_m, indent=2)

    logger.info(f"[SUCCESS] Stage 1 dataset generated in {elapsed}s. Manifest saved to {manifest_file}")
    return manifest


def extract_sanskrit_english_pair(row: Any) -> Tuple[str, str]:
    """
    Extract `(en, sa)` pair from a parquet/dict row supporting:
      1. Nested dict under `translation` (keys `en`/`english` and `sa`/`sn`/`sanskrit`).
      2. JSON-serialized `translation` string.
      3. Top-level columns (`en`/`sa`, `en`/`sn`, `english`/`sanskrit`).
    Returns `("", "")` if either side is missing/empty.
    """
    trans = row.get("translation") if hasattr(row, "get") else None
    if isinstance(trans, str):
        stripped = trans.strip()
        if stripped.startswith("{"):
            try:
                trans = json.loads(stripped)
            except Exception:
                trans = None

    if isinstance(trans, dict):
        en = str(trans.get("en") or trans.get("english") or "").strip()
        sa = str(trans.get("sa") or trans.get("sn") or trans.get("sanskrit") or "").strip()
        if en and sa:
            return en, sa

    if hasattr(row, "get"):
        en = str(row.get("en") or row.get("english") or "").strip()
        sa = str(row.get("sa") or row.get("sn") or row.get("sanskrit") or "").strip()
        if en and sa:
            return en, sa

    return "", ""


def build_stage2_dataset(data_root: Path, output_dir: Path, seed: int = 42) -> Dict[str, Any]:
    """Execute complete Workstream B (Stage 2) Multilingual & Sanskrit data preparation."""
    t0 = time.time()
    output_dir.mkdir(parents=True, exist_ok=True)
    train_file = output_dir / "train_chatml.jsonl"
    val_file = output_dir / "val_chatml.jsonl"
    manifest_file = output_dir / "dataset_manifest.json"

    logger.info("==================================================================")
    logger.info(" [WORKSTREAM B] Building Stage 2 Multilingual & Sanskrit Dataset")
    logger.info(f" Destination: {output_dir.resolve()}")
    logger.info("==================================================================")

    lang_dir = data_root / "datasets" / "indian_languages"
    raw_dir = data_root / "datasets" / "raw"
    tech_dir = data_root / "datasets" / "technical_education"

    # Languages and sample allocations
    samanantar_specs = [
        ("hindi", "samanantar_en_hi_full.jsonl", "target_hi", "Hindi", 15000),
        ("marathi", "samanantar_en_mr_full.jsonl", "target_mr", "Marathi", 10000),
        ("bengali", "samanantar_en_bn_full.jsonl", "target_bn", "Bengali", 10000),
        ("tamil", "samanantar_en_ta_full.jsonl", "target_ta", "Tamil", 10000),
        ("telugu", "samanantar_en_te_full.jsonl", "target_te", "Telugu", 10000),
        ("gujarati", "samanantar_en_gu_full.jsonl", "target_gu", "Gujarati", 8000),
        ("kannada", "samanantar_en_kn_full.jsonl", "target_kn", "Kannada", 8000),
        ("malayalam", "samanantar_en_ml_full.jsonl", "target_ml", "Malayalam", 8000),
        ("punjabi", "samanantar_en_pa_full.jsonl", "target_pa", "Punjabi", 8000),
        ("odia", "samanantar_en_or_full.jsonl", "target_or", "Odia", 8000),
        ("assamese", "samanantar_en_as_full.jsonl", "target_as", "Assamese", 8000),
    ]

    domain_counts: Dict[str, int] = {}
    total_written = 0
    rng = random.Random(seed)

    with train_file.open("w", encoding="utf-8") as f_out:
        # 1. Samanantar Multilingual Translation Pairs
        for lang_folder, filename, target_key, lang_name, quota in samanantar_specs:
            fpath = lang_dir / lang_folder / filename
            if not fpath.is_file():
                logger.warning(f"File not found: {fpath}, skipping.")
                continue
            logger.info(f"Processing Samanantar {lang_name} (quota={quota})...")
            count = 0
            with fpath.open("r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    rec = json.loads(line)
                    en = rec.get("source_en", "").strip()
                    tgt = rec.get(target_key, "").strip()
                    if not en or not tgt or len(en) < 8 or len(tgt) < 8:
                        continue

                    # Alternating translation direction
                    if count % 2 == 0:
                        user_text = f"Translate the following English sentence into {lang_name}:\n\n{en}"
                        asst_text = tgt
                    else:
                        user_text = f"Translate the following {lang_name} sentence into English:\n\n{tgt}"
                        asst_text = en

                    f_out.write(json.dumps(make_chatml(user_text, asst_text, TRANSLATION_SYSTEM_PROMPT), ensure_ascii=False) + "\n")
                    count += 1
                    if count >= quota:
                        break
            domain_counts[f"samanantar_{lang_name.lower()}"] = count
            total_written += count

        # 2. Sanskrit Itihasa & Saamayik Prose
        itihasa_path = raw_dir / "itihasa_sanskrit_english.parquet"
        if itihasa_path.is_file():
            logger.info("Processing Sanskrit Itihasa Parquet (limit=15000)...")
            df = pd.read_parquet(itihasa_path)
            c = 0
            for _, row in df.iterrows():
                en, sa = extract_sanskrit_english_pair(row)
                if en and sa:
                    user_text = f"Translate the following classical Sanskrit passage into English:\n\n{sa}"
                    f_out.write(json.dumps(make_chatml(user_text, en, TRANSLATION_SYSTEM_PROMPT), ensure_ascii=False) + "\n")
                    c += 1
                    if c >= 15000:
                        break
            domain_counts["sanskrit_itihasa"] = c
            total_written += c

        saamayik_path = raw_dir / "saamayik_sanskrit_prose.parquet"
        if saamayik_path.is_file():
            logger.info("Processing Sanskrit Saamayik Prose Parquet (limit=15000)...")
            df = pd.read_parquet(saamayik_path)
            c = 0
            for _, row in df.iterrows():
                en, sa = extract_sanskrit_english_pair(row)
                if en and sa:
                    user_text = f"Translate the following Sanskrit prose to English:\n\n{sa}"
                    f_out.write(json.dumps(make_chatml(user_text, en, TRANSLATION_SYSTEM_PROMPT), ensure_ascii=False) + "\n")
                    c += 1
                    if c >= 15000:
                        break
            domain_counts["sanskrit_saamayik_prose"] = c
            total_written += c

        # 3. Code & STEM Replay (Anti-Forgetting Regularization, 10,000 samples)
        logger.info("Adding Coding & STEM replay samples for anti-forgetting...")
        c = 0
        for rec in process_cs_programming_rag(tech_dir / "cs_programming_rag_full.jsonl", max_records=5000):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        for rec in process_python_instructions_parquet(raw_dir / "python_instructions_18k.parquet", max_records=5000):
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            c += 1
        domain_counts["code_stem_replay"] = c
        total_written += c

    logger.info(f"Total Stage 2 training records written: {total_written:,}")

    # Build Stage 2 Validation Set (2,000 held-out samples from high index of Hindi full)
    val_written = 0
    with val_file.open("w", encoding="utf-8") as f_val:
        fpath = lang_dir / "hindi" / "samanantar_en_hi_full.jsonl"
        if fpath.is_file():
            with fpath.open("r", encoding="utf-8") as f:
                for idx, line in enumerate(f):
                    if idx < 95000:
                        continue
                    rec = json.loads(line)
                    en = rec.get("source_en", "")
                    hi = rec.get("target_hi", "")
                    if en and hi:
                        user_text = f"Translate the following English text to Hindi:\n\n{en}"
                        f_val.write(json.dumps(make_chatml(user_text, hi, TRANSLATION_SYSTEM_PROMPT), ensure_ascii=False) + "\n")
                        val_written += 1
                        if val_written >= 2000:
                            break
    logger.info(f"Total Stage 2 validation records written: {val_written:,}")

    elapsed = round(time.time() - t0, 2)
    manifest = {
        "stage": "stage2_multilingual_sanskrit",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_train_samples": total_written,
        "total_val_samples": val_written,
        "domains": domain_counts,
        "format": "ChatML (messages: system, user, assistant)",
        "train_file": str(train_file.resolve()),
        "val_file": str(val_file.resolve()),
        "generation_time_seconds": elapsed,
        "sha256_train": hashlib.sha256(train_file.read_bytes()).hexdigest(),
        "sha256_val": hashlib.sha256(val_file.read_bytes()).hexdigest(),
    }

    with manifest_file.open("w", encoding="utf-8") as f_m:
        json.dump(manifest, f_m, indent=2)

    logger.info(f"[SUCCESS] Stage 2 dataset generated in {elapsed}s. Manifest saved to {manifest_file}")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="UniGuru Multi-Domain Dataset Preparation Engine")
    parser.add_argument(
        "--data-root",
        type=str,
        default=r"C:\Users\PC\shivam-v\New folder\uniguru_data\UniGuru_Education_Data",
        help="Path to external UniGuru_Education_Data folder",
    )
    parser.add_argument(
        "--output-root",
        type=str,
        default="data/training/multidomain_v002",
        help="Root path to save output datasets",
    )
    parser.add_argument(
        "--workstream",
        type=str,
        choices=["a", "b", "all"],
        default="all",
        help="Which workstream to execute: 'a' (Stage 1), 'b' (Stage 2), or 'all'",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for sampling and shuffling",
    )
    args = parser.parse_args()

    data_root = Path(args.data_root)
    if not data_root.exists():
        logger.error(f"Data root does not exist: {data_root}")
        sys.exit(1)

    out_root = Path(args.output_root)

    if args.workstream in ("a", "all"):
        build_stage1_dataset(data_root, out_root / "stage1", seed=args.seed)

    if args.workstream in ("b", "all"):
        build_stage2_dataset(data_root, out_root / "stage2", seed=args.seed)

    logger.info("All requested dataset preparation workstreams completed successfully!")


if __name__ == "__main__":
    main()
