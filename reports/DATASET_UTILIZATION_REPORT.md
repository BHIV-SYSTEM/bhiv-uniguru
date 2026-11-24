# Multi-Domain Dataset Utilization & Governance Audit Report

## 1. Executive Summary

This report documents the architectural audit, classification, utilization strategy, and data governance decisions for the multi-domain continued fine-tuning of the **Qwen2.5-7B-Instruct** foundation model.

### Key Governance Principles Enforced
1. **Model Generalization & Reusability**: The resulting fine-tuned model is explicitly decoupled from UniGuru branding, RAG architecture, or persona hardcoding. All system messages are generalized into neutral, capable AI assistant roles.
2. **Strict Evaluation Isolation (Quarantine)**: `datasets/evaluation/indicqa.*.json` and `indicqa_isolated_benchmark_eval.jsonl` are 100% quarantined. Zero evaluation records were included in training or validation splits.
3. **Retrieval Chunk Protection**: Raw retrieval chunks (`datasets/rag/uniguru_rag_chunks_master_complete.jsonl`) were excluded from supervised fine-tuning to prevent passage memorization and maintain genuine generative comprehension.
4. **Data Leakage Prevention**: `fine_tuning/uniguru_ncert_sft_alpaca.jsonl` was identified as a 100% duplicate of `train_chatml.jsonl` + `val_chatml.jsonl` and rejected to eliminate redundant training and cross-split contamination.

---

## 2. Dataset Utilization Matrix

| Dataset | Data Type | Approx. Size | Intended Purpose | Training Method | Decision |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `fine_tuning/train_chatml.jsonl` | ChatML JSONL | 101,274 recs (145.9 MB) | K-12 STEM, Humanities, General QA | SFT (Response-Only Loss Masking, De-branded) | **APPROVED (Stage 1, 70k sampled)** |
| `fine_tuning/val_chatml.jsonl` | ChatML JSONL | 11,253 recs (16.2 MB) | Validation & Perplexity tracking | Evaluation only | **APPROVED (Stage 1 Val, 11,253)** |
| `fine_tuning/uniguru_ncert_sft_alpaca.jsonl`| Alpaca JSONL | 112,527 recs (153.2 MB)| Redundant representation of ChatML | N/A | **REJECTED (Duplicate of train+val ChatML)** |
| `technical_education/cs_programming_rag_full.jsonl` | Instruction JSONL | 9,997 recs (13.5 MB) | Computer Science, Algorithms, Data Structures | SFT (ChatML converted) | **APPROVED (Stage 1, 9,997 full)** |
| `raw/code_alpaca_20k.parquet` | Parquet | 20,022 recs (3.2 MB) | General coding & software engineering | SFT (ChatML converted) | **APPROVED (Stage 1, 15,000 sampled)** |
| `raw/python_instructions_18k.parquet` | Parquet | 18,612 recs (10.8 MB) | Python idioms, libraries, debugging | SFT (ChatML converted) | **APPROVED (Stage 1, 10,000 sampled)** |
| `indian_history/ancient_and_medieval_history.jsonl` | QA JSONL | 6,094 recs (7.7 MB) | Ancient & Medieval Indian History | SFT (ChatML converted) | **APPROVED (Stage 1, 6,094 full)** |
| `raw/constitution_train.jsonl` | QA JSONL | 1,791 recs (2.3 MB) | Constitutional law, articles, governance | SFT (ChatML converted) | **APPROVED (Stage 1, 933 verified)** |
| `raw/indian_history_qa.parquet` | QA Parquet | 3,468 recs (1.8 MB) | Hindi History & Civilization QA | SFT (ChatML converted) | **APPROVED (Stage 1, 3,468 full)** |
| `indian_culture/indian_culture_heritage_full.jsonl` | Structured JSONL | 506 recs (0.5 MB) | Heritage monuments, architecture, traditions | SFT (Attribute-to-Instruction synthesis)| **APPROVED (Stage 1, 506 full)** |
| `indian_science/isro_missions_full.jsonl` | Structured JSONL | 197 recs (0.2 MB) | Space exploration, satellite engineering | SFT (Attribute-to-Instruction synthesis)| **APPROVED (Stage 1, 197 full)** |
| `indian_languages/marathi/samanantar_en_mr_full.jsonl` | Parallel JSONL | 100,000 recs (38.4 MB) | Marathi retention anchor & translation | SFT (Bidirectional ChatML + Abstention) | **APPROVED (Stage 1 Replay, 15k; Stage 2, 10k)** |
| `indian_languages/hindi/samanantar_en_hi_full.jsonl` | Parallel JSONL | 100,000 recs (36.2 MB) | Hindi translation & multilingual alignment | SFT (Bidirectional ChatML) | **APPROVED (Stage 2, 15,000)** |
| `indian_languages/{bn,ta,te,gu,kn,ml,pa,or,as}` | Parallel JSONL | 30k recs each (120 MB) | 9 Indic Languages Translation | SFT (Bidirectional ChatML) | **APPROVED (Stage 2, ~74,000)** |
| `raw/itihasa_sanskrit_english.parquet` | Parquet | 75,162 recs (18.6 MB) | Classical Sanskrit comprehension & translation | SFT (ChatML converted) | **APPROVED (Stage 2, 15,000)** |
| `raw/saamayik_sanskrit_prose.parquet` | Parquet | 43,493 recs (11.2 MB) | Modern Sanskrit prose & grammar | SFT (ChatML converted) | **APPROVED (Stage 2, 15,000)** |
| `evaluation/indicqa.*.json` | SQuAD JSON | 2,750 QA pairs | Benchmark evaluation across 11 languages | Benchmarking only | **QUARANTINED (Zero training exposure)** |
| `rag/uniguru_rag_chunks_master_complete.jsonl` | Chunks JSONL | 250,000 chunks (380 MB)| Vector search / retrieval | Retrieval only | **EXCLUDED (Not suitable for direct SFT)** |
| `blackhole_infiverse/*` | Company Profile | 10 recs | Company internal information | Retrieval only | **EXCLUDED (Domain-specific branding)** |

---

## 3. Detailed Utilization Decisions by Category

### Category 1: Direct Supervised Fine-Tuning (SFT)
- **`fine_tuning/train_chatml.jsonl`**: The dataset covers K-12 STEM (Math, Physics, Chemistry, Biology) and Humanities. De-branding stripped `"You are UniGuru..."` and applied neutral system prompt. 15% of records have system prompt omitted to train zero-shot instruction following.

### Category 2: Technical & Coding Instruction Training
- **`cs_programming_rag_full.jsonl`**, **`code_alpaca_20k.parquet`**, **`python_instructions_18k.parquet`**: Formatted with `CODING_SYSTEM_PROMPT`. Covers Python, C++, Java, data structures, algorithms, debugging, and system programming.

### Category 3: Knowledge, History & Constitutional Reasoning
- **`ancient_and_medieval_history.jsonl`**, **`constitution_train.jsonl`**, **`indian_history_qa.parquet`**: Formatted with `HISTORY_SYSTEM_PROMPT`. Provides depth in Indian governance, statutory mandates, historical timelines, and constitutional provisions.

### Category 4: Multilingual Translation & Sanskrit Alignment
- **Samanantar Parallel Corpora (11 Languages)**: Balanced representation across Hindi, Marathi, Bengali, Tamil, Telugu, Gujarati, Kannada, Malayalam, Punjabi, Odia, and Assamese.
- **Sanskrit Corpora**: Classical (*Itihasa*) and modern prose (*Saamayik*) paired with English translation.

### Category 5: Anti-Hallucination & Marathi Retention Replay
- 15,000 samples embedded into Stage 1 (10,000 bidirectional EN↔MR translation + 5,000 Marathi reading comprehension and Stanford SQuAD 2.0 abstention cases). When a query cannot be answered from the provided passage, the model outputs:
  > *"दिलेल्या संदर्भामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही."*

### Category 6: Quarantined & Excluded Data
- **`datasets/evaluation/indicqa.*.json`**: Quarantined to maintain zero data contamination for future independent benchmarking.
- **`datasets/rag/*`**: Excluded to ensure the model learns generative reasoning rather than verbatim chunk memorization.
