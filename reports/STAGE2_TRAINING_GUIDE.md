# Qwen2.5-7B Multi-Domain Continued Fine-Tuning: Stage 2 Execution Guide

## Overview

This guide details **Stage 2: Multilingual and Classical Language Expansion** for the Qwen2.5-7B multi-domain model.

Stage 2 has been prepared concurrently in `data/training/multidomain_v002/stage2/` and is ready to be launched once Stage 1 fine-tuning concludes.

---

## 1. Stage 2 Dataset Composition

| Sub-Collection | Primary Language | Source Format | Target Examples | Key Capability |
| :--- | :--- | :--- | :--- | :--- |
| **Samanantar Hindi** | Hindi (hi) | Parallel JSONL | 15,000 | Bidirectional EN ↔ HI translation |
| **Samanantar Marathi** | Marathi (mr) | Parallel JSONL | 10,000 | Bidirectional EN ↔ MR translation |
| **Samanantar Bengali** | Bengali (bn) | Parallel JSONL | 10,000 | Bidirectional EN ↔ BN translation |
| **Samanantar Tamil** | Tamil (ta) | Parallel JSONL | 10,000 | Bidirectional EN ↔ TA translation |
| **Samanantar Telugu** | Telugu (te) | Parallel JSONL | 10,000 | Bidirectional EN ↔ TE translation |
| **Samanantar Gujarati** | Gujarati (gu) | Parallel JSONL | 8,000 | Bidirectional EN ↔ GU translation |
| **Samanantar Kannada** | Kannada (kn) | Parallel JSONL | 8,000 | Bidirectional EN ↔ KN translation |
| **Samanantar Malayalam** | Malayalam (ml) | Parallel JSONL | 8,000 | Bidirectional EN ↔ ML translation |
| **Samanantar Punjabi** | Punjabi (pa) | Parallel JSONL | 8,000 | Bidirectional EN ↔ PA translation |
| **Samanantar Odia** | Odia (or) | Parallel JSONL | 8,000 | Bidirectional EN ↔ OR translation |
| **Samanantar Assamese** | Assamese (as) | Parallel JSONL | 8,000 | Bidirectional EN ↔ AS translation |
| **Sanskrit Itihasa** | Sanskrit (sa) | Parquet | 15,000 | Classical Sanskrit ↔ English translation |
| **Sanskrit Saamayik** | Sanskrit (sa) | Parquet | 15,000 | Contemporary Sanskrit prose translation |
| **STEM/Coding Replay**| Python / CS | Parquet / JSONL | 10,000 | Anti-forgetting regularization |
| **Total Stage 2 Train**| **11 Languages** | **ChatML** | **128,000** | **Comprehensive Multilingual Expansion** |

Validation set: 2,000 held-out translation examples in `data/training/multidomain_v002/stage2/val_chatml.jsonl`.

---

## 2. Launching Stage 2 Training

Once Stage 1 finishes and produces the adapter at `models/adapters/qwen25_multidomain_v002/`:

```powershell
cd C:\Users\PC\shivam-v\bhiv-uniguru
.\venv\Scripts\activate

python training/llm_trainer.py `
    --config config/llm_training_multidomain.yaml `
    --dataset data/training/multidomain_v002/stage2/train_chatml.jsonl `
    --val-dataset data/training/multidomain_v002/stage2/val_chatml.jsonl `
    --warm-start-adapter models/adapters/qwen25_multidomain_v002 `
    --output-dir checkpoints/qwen25_multidomain_v002/stage2 `
    --adapter-dir models/adapters/qwen25_multidomain_v002_final `
    --batch-size 1 `
    --gradient-accumulation-steps 16 `
    --learning-rate 0.00005 `
    --max-seq-length 1536
```

> [!TIP]
> Notice the lower learning rate ($5 \times 10^{-5}$) for Stage 2. This prevents multilingual gradient updates from distorting the fine-grained reasoning and coding representations established in Stage 1.
