# Qwen2.5-7B Multi-Domain Model Lineage & Architecture Specification

## 1. Foundation Base Model

- **Model Identifier**: `Qwen/Qwen2.5-7B-Instruct`
- **Base Architecture**: Qwen2 Transformer (Causal LM)
- **Parameters**: 7.61 Billion
- **Context Window**: 32,768 tokens (training configured for 1,536 - 2,048)
- **Local Cache Location**: `C:\Users\PC\.cache\huggingface\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\a09a35458c702b33eeacc393d103063234e8bc28`
- **Native Data Type**: Bfloat16
- **Quantization**: 4-bit NormalFloat (NF4) with double quantization via `bitsandbytes`

---

## 2. Milestone 1: Marathi Indic-SQuAD Remediation (Completed)

- **Adapter Directory**: `models/adapters/qwen2.5-7b-indic-squad-mr-remediated/`
- **Remote Hub Repository**: `csshivamverma54/qwen2.5-7b-marathi-indic-squad`
- **Trained Steps**: 3,000 steps
- **Training Samples**: 117,265 Marathi Indic-SQuAD QA pairs (including 39,606 Stanford SQuAD 2.0 unanswerable queries)
- **LoRA Configuration**:
  - Rank ($r$): 16
  - Alpha ($\alpha$): 16
  - Dropout: 0.0
  - Target Modules: `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj` (40,370,176 trainable parameters / 0.5273% of total)
- **Core Capability Acquired**: High-precision Marathi reading comprehension and anti-hallucination abstention (*"दिलेल्या संदर्भामध्ये या प्रश्नाचे उत्तर उपलब्ध नाही."*).

---

## 3. Milestone 2: Multi-Domain Continued Fine-Tuning (Stage 1 — Ready to Launch)

- **Continuation Strategy**: **LoRA Warm-Start**
  - The model initializes base 4-bit weights from `Qwen/Qwen2.5-7B-Instruct` and attaches existing LoRA weights from Milestone 1 without re-randomization (`is_trainable=True`).
  - Fresh 8-bit Paged AdamW optimizer initialized with reduced continuation learning rate ($\eta = 8 \times 10^{-5}$) and cosine decay.
- **Training Data**: `data/training/multidomain_v002/stage1/train_chatml.jsonl` (131,195 records)
- **Validation Data**: `data/training/multidomain_v002/stage1/val_chatml.jsonl` (11,253 records)
- **Output Adapter**: `models/adapters/qwen25_multidomain_v002/`
- **Checkpoints**: `checkpoints/qwen25_multidomain_v002/stage1/`
- **Core Capabilities Expanded**:
  - K-12 STEM (Math, Physics, Chemistry, Biology)
  - Algorithms, Data Structures & Python Programming (Code Alpaca + Python 18k)
  - Ancient & Medieval Indian History
  - Constitution of India & Governance
  - ISRO Space Science & Heritage Culture
  - Marathi Anchor Replay & Abstention Regularization

---

## 4. Milestone 3: Multilingual & Sanskrit Expansion (Stage 2 — Prepared)

- **Continuation Strategy**: LoRA Warm-Start from `models/adapters/qwen25_multidomain_v002/`
- **Continuation Learning Rate**: $\eta = 5 \times 10^{-5}$
- **Training Data**: `data/training/multidomain_v002/stage2/train_chatml.jsonl` (128,000 records)
- **Validation Data**: `data/training/multidomain_v002/stage2/val_chatml.jsonl` (2,000 records)
- **Output Adapter**: `models/adapters/qwen25_multidomain_v002_final/`
- **Core Capabilities Expanded**:
  - Bidirectional translation across 11 Indic languages (Hindi, Marathi, Bengali, Tamil, Telugu, Gujarati, Kannada, Malayalam, Punjabi, Odia, Assamese)
  - Classical (*Itihasa*) and modern (*Saamayik*) Sanskrit translation and prose comprehension
  - Anti-forgetting STEM and coding regularization replay
