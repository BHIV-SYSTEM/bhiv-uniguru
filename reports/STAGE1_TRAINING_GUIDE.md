# Qwen2.5-7B Multi-Domain Continued Fine-Tuning: Stage 1 Execution Guide

## Overview

This guide provides instructions to manually launch and monitor **Stage 1 continued fine-tuning** of the existing **Qwen2.5-7B-Instruct** model using the prepared multi-domain dataset.

The training starts from the existing trained adapter (**`models/adapters/qwen2.5-7b-indic-squad-mr-remediated`**), preserving all previous Marathi comprehension, anti-hallucination, and abstention capabilities while expanding into K-12 STEM, computer science, Python programming, Indian history, Indian constitution, culture, and science.

---

## 1. Hardware & Runtime Configuration

The training pipeline has been validated on NVIDIA Ampere architecture with Bfloat16 mixed precision and 4-bit NF4 quantization.

### Recommended Launch Hyperparameters

| Hardware | VRAM | Batch Size | Grad Accum Steps | Effective Batch Size | Max Seq Length | Optimizer | Est. VRAM Peak |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RTX 3080** | 10 GB | `1` | `16` | 16 | 1536 | `paged_adamw_8bit` | ~7.2 GB |
| **RTX 3060** | 12 GB | `2` | `8` | 16 | 1536 | `paged_adamw_8bit` | ~8.8 GB |
| **RTX 4090 / A100** | 24GB+ | `4` | `4` | 16 | 2048 | `paged_adamw_8bit` | ~11.5 GB |

---

## 2. Launch Commands (Windows PowerShell)

Open **Windows PowerShell**, navigate to the repository directory, and activate the virtual environment:

```powershell
cd C:\Users\PC\shivam-v\bhiv-uniguru
.\venv\Scripts\activate
```

### Option A: One-Click Launcher with Automatic Save Points (Recommended)

Run the dedicated save point launcher:
```powershell
.\run_training_savepoint.bat
```
- **Automatic Save Points**: Creates a full checkpoint every 50 steps (`checkpoint-50`, `checkpoint-100`, etc.).
- **Quit in the Middle (Ctrl + C)**: Press `Ctrl + C` in your terminal at ANY time. The script will intercept your interrupt and immediately write a complete save point before exiting.
- **Auto-Resume**: Simply run `.\run_training_savepoint.bat` again. It will detect your latest save point and resume from the exact step and learning rate!

### Option B: Manual Command Line Launch (RTX 3080 10GB)

```powershell
python training/llm_trainer.py `
    --config config/llm_training_multidomain.yaml `
    --batch-size 1 `
    --gradient-accumulation-steps 16 `
    --learning-rate 0.00008 `
    --max-seq-length 1536 `
    --save-steps 50
```

### Option C: Resume Training from Previous Save Point

If you quit training previously and want to resume from where you stopped:

```powershell
python training/llm_trainer.py `
    --config config/llm_training_multidomain.yaml `
    --batch-size 1 `
    --gradient-accumulation-steps 16 `
    --resume
```

---

## 3. How Save Points & Pausing Work

1. **Scheduled Save Points (Every 50 Steps)**:
   Every 50 steps (~15-20 minutes of training on RTX 3080), a full checkpoint directory is written to `checkpoints/qwen25_multidomain_v002/stage1/checkpoint-{step}`.
   This contains:
   - `adapter_model.safetensors` (trained weights)
   - `optimizer.pt` (momentum & gradient history)
   - `scheduler.pt` (exact learning rate schedule state)
   - `trainer_state.json` (step counter and loss records)

2. **On-Demand Save Point (Quit Anytime via Ctrl+C)**:
   If you need to turn off your PC or free up your GPU, press `Ctrl + C` in the PowerShell terminal.
   The script catches the interrupt, generates a save point, flushes the tensors to disk, and exits safely.

3. **Continuing After Quitting**:
   When you're ready to continue, simply run `python training/llm_trainer.py --resume` (or run `.\run_training_savepoint.bat`).
   It detects the newest save point and resumes without repeating any completed steps!

---

## 3. Monitoring & Health Checks

While training runs in your primary terminal, open a second PowerShell window to monitor hardware and loss:

### Check GPU Utilization & Memory
```powershell
nvidia-smi -l 2
```

### Stream Live Training Logs
```powershell
Get-Content logs/training_multidomain_v002/*.log -Wait -Tail 20
```

---

## 4. Expected Training Dynamics & Milestones

- **Total Dataset Size**: 131,195 training examples (ChatML).
- **Steps per Epoch (at effective batch size 16)**: ~8,199 steps.
- **Warmup**: First 50 steps (learning rate scales from 0 to $8 \times 10^{-5}$).
- **Scheduler**: Cosine decay over remaining steps.
- **Starting Loss**: ~1.7 – 2.1 (warm-start baseline).
- **Target Loss at Step 1,000**: ~0.8 – 1.1.
- **Checkpoints**: Saved automatically every 250 steps to `checkpoints/qwen25_multidomain_v002/stage1/`.
- **Top 3 Most Recent Checkpoints**: Automatically preserved (`save_total_limit: 3`).

---

## 5. Resuming from Interrupted Checkpoint

If training is stopped or interrupted, resume from the latest checkpoint by passing `--resume-from-checkpoint`:

```powershell
python training/llm_trainer.py `
    --config config/llm_training_multidomain.yaml `
    --resume-from-checkpoint checkpoints/qwen25_multidomain_v002/stage1/checkpoint-500
```

---

## 6. Post-Training Artifact Verification

When Stage 1 completes, the final merged adapter is stored at:
- `models/adapters/qwen25_multidomain_v002/`

To run inference on the fine-tuned multi-domain model:

```python
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel
import torch

base_model_id = "Qwen/Qwen2.5-7B-Instruct"
adapter_dir = "models/adapters/qwen25_multidomain_v002"

bnb_config = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
tokenizer = AutoTokenizer.from_pretrained(adapter_dir)
model = AutoModelForCausalLM.from_pretrained(base_model_id, quantization_config=bnb_config, device_map="auto")
model = PeftModel.from_pretrained(model, adapter_dir)

messages = [
    {"role": "user", "content": "Explain the Pythagorean theorem and write a Python function to compute the hypotenuse."}
]
prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
inputs = tokenizer(prompt, return_tensors="pt").to("cuda")
outputs = model.generate(**inputs, max_new_tokens=256, temperature=0.3)
print(tokenizer.decode(outputs[0][inputs.input_ids.shape[1]:], skip_special_tokens=True))
```
