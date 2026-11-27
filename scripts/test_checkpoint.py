"""
UniGuru Checkpoint Model Quick Tester.
Allows rapid interactive or single-prompt testing of any training checkpoint or LoRA adapter.
Supports general reasoning, coding, STEM word problems, Marathi & English, and RAG grounding.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Optional

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


def find_latest_checkpoint(base_dir: Path) -> Optional[Path]:
    """Find the highest numbered checkpoint directory."""
    if not base_dir.exists():
        return None
    cps = [d for d in base_dir.glob("checkpoint-*") if (d / "adapter_config.json").exists()]
    if not cps:
        return None

    def _step(d: Path) -> int:
        try:
            return int(d.name.split("-")[-1])
        except Exception:
            return 0

    return sorted(cps, key=_step)[-1]


def load_checkpoint(checkpoint_path: Path):
    """Load base model with checkpoint LoRA adapter in 4-bit precision."""
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"\n[INFO] Loading checkpoint from: {checkpoint_path.resolve()}")
    print(f"[INFO] Compute Device: {device.upper()}")

    # Try Unsloth FastLanguageModel first for fast inference
    try:
        from unsloth import FastLanguageModel
        print("[INFO] Loading via Unsloth FastLanguageModel (4-bit NF4)...")
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=str(checkpoint_path),
            max_seq_length=2048,
            dtype=None,
            load_in_4bit=(device == "cuda"),
        )
        FastLanguageModel.for_inference(model)
        print("[INFO] Model successfully loaded via Unsloth!\n")
        return model, tokenizer
    except Exception as unsloth_err:
        print(f"[INFO] Unsloth fallback ({unsloth_err}). Loading via Transformers + PEFT...")

    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel

    base_model_name = "unsloth/Qwen2.5-7B-Instruct-bnb-4bit"
    import json
    cfg_file = checkpoint_path / "adapter_config.json"
    if cfg_file.exists():
        try:
            with open(cfg_file, "r", encoding="utf-8") as f:
                cfg_data = json.load(f)
                base_model_name = cfg_data.get("base_model_name_or_path", base_model_name)
        except Exception:
            pass

    # Use local cache if available
    hub_path = Path.home() / ".cache" / "huggingface" / "hub" / "models--Qwen--Qwen2.5-7B-Instruct" / "snapshots"
    if hub_path.is_dir():
        snaps = [p for p in hub_path.iterdir() if p.is_dir()]
        if snaps:
            base_model_name = str(snaps[0])

    tokenizer = AutoTokenizer.from_pretrained(str(checkpoint_path), trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    compute_dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
        bnb_4bit_quant_type="nf4",
    )
    base_model = AutoModelForCausalLM.from_pretrained(
        base_model_name,
        quantization_config=bnb_config,
        device_map="auto",
        torch_dtype=compute_dtype,
        trust_remote_code=True,
    )
    model = PeftModel.from_pretrained(base_model, str(checkpoint_path))
    model.eval()
    print("[INFO] Model successfully loaded via Transformers + PEFT!\n")
    return model, tokenizer


def generate_response(
    model,
    tokenizer,
    prompt: str,
    system_prompt: Optional[str] = None,
    context: Optional[str] = None,
    max_new_tokens: int = 512,
    temperature: float = 0.3,
) -> str:
    """Generate assistant response given a prompt using ChatML template."""
    import torch

    if not system_prompt:
        system_prompt = (
            "You are UniGuru, an advanced educational AI assistant. "
            "You provide clear, accurate, and structured answers in the language requested by the user."
        )

    if context:
        user_content = f"Context:\n{context}\n\nQuestion:\n{prompt}"
    else:
        user_content = prompt

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]

    chat_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer([chat_text], return_tensors="pt").to("cuda" if torch.cuda.is_available() else "cpu")
    input_len = inputs["input_ids"].shape[1]

    t0 = time.time()
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            do_sample=(temperature > 0.0),
            top_p=0.9,
            repetition_penalty=1.1,
            pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
        )
    elapsed = time.time() - t0
    generated_tokens = outputs[0][input_len:]
    answer = tokenizer.decode(generated_tokens, skip_special_tokens=True).strip()
    speed = len(generated_tokens) / max(elapsed, 0.001)
    return answer, len(generated_tokens), speed, elapsed


def parse_args():
    parser = argparse.ArgumentParser(description="Test UniGuru Model Checkpoint")
    parser.add_argument(
        "--checkpoint",
        type=str,
        default=None,
        help="Path to checkpoint folder (e.g. checkpoints/qwen25_multidomain_v002/stage1/checkpoint-504)",
    )
    parser.add_argument("--prompt", type=str, default=None, help="Prompt question to test")
    parser.add_argument("--context", type=str, default=None, help="Optional RAG context")
    parser.add_argument("--system-prompt", type=str, default=None, help="Custom system prompt")
    parser.add_argument("--max-new-tokens", type=int, default=512, help="Max generated tokens")
    parser.add_argument("--temperature", type=float, default=0.2, help="Sampling temperature")
    parser.add_argument("--compare-base", action="store_true", help="Compare response with base model (adapter disabled)")
    parser.add_argument("--interactive", action="store_true", help="Launch interactive CLI chat loop")
    return parser.parse_args()


def main():
    args = parse_args()

    default_stage1 = _PROJECT_ROOT / "checkpoints" / "qwen25_multidomain_v002" / "stage1"
    if args.checkpoint:
        ckpt_path = Path(args.checkpoint)
        if not ckpt_path.is_absolute():
            ckpt_path = _PROJECT_ROOT / ckpt_path
    else:
        ckpt_path = find_latest_checkpoint(default_stage1)
        if not ckpt_path:
            ckpt_path = _PROJECT_ROOT / "models" / "adapters" / "qwen2.5-7b-indic-squad-mr-remediated"

    if not ckpt_path.exists():
        print(f"[ERROR] Checkpoint path does not exist: {ckpt_path.resolve()}")
        sys.exit(1)

    model, tokenizer = load_checkpoint(ckpt_path)

    # 1. Single prompt mode
    if args.prompt:
        print("=" * 70)
        print(f"PROMPT: {args.prompt}")
        if args.context:
            print(f"CONTEXT: {args.context[:120]}...")
        print("=" * 70)

        ans, n_tok, speed, elapsed = generate_response(
            model,
            tokenizer,
            prompt=args.prompt,
            system_prompt=args.system_prompt,
            context=args.context,
            max_new_tokens=args.max_new_tokens,
            temperature=args.temperature,
        )
        print(f"\n[FINE-TUNED CHECKPOINT ({ckpt_path.name}) RESPONSE]:\n{ans}")
        print(f"\n({n_tok} tokens generated in {elapsed:.2f}s | {speed:.1f} tokens/sec)")

        if args.compare_base and hasattr(model, "disable_adapter"):
            print("\n" + "-" * 70)
            print("[ORIGINAL BASE MODEL (Adapter Disabled)]:")
            with model.disable_adapter():
                b_ans, b_tok, b_speed, b_el = generate_response(
                    model,
                    tokenizer,
                    prompt=args.prompt,
                    system_prompt=args.system_prompt,
                    context=args.context,
                    max_new_tokens=args.max_new_tokens,
                    temperature=args.temperature,
                )
                print(b_ans)
                print(f"({b_tok} tokens in {b_el:.2f}s | {b_speed:.1f} tokens/sec)")
            print("-" * 70)
        print("=" * 70)
        return

    # 2. Interactive chat loop
    print("=" * 70)
    print(f"  UniGuru Checkpoint Interactive Console ({ckpt_path.name})")
    print("  Commands: type 'exit' or 'quit' to stop, ':context' to toggle RAG context.")
    print("=" * 70)

    cached_context = None
    while True:
        try:
            user_in = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not user_in:
            continue
        if user_in.lower() in ("exit", "quit"):
            break
        if user_in.startswith(":context"):
            cached_context = input("Enter Context > ").strip()
            print("[INFO] Context set.")
            continue
        if user_in.startswith(":clear"):
            cached_context = None
            print("[INFO] Context cleared.")
            continue

        ans, n_tok, speed, elapsed = generate_response(
            model,
            tokenizer,
            prompt=user_in,
            context=cached_context,
            max_new_tokens=args.max_new_tokens,
            temperature=args.temperature,
        )
        print(f"\nUniGuru ({ckpt_path.name}) > {ans}")
        print(f"[{n_tok} tokens | {speed:.1f} tok/s]")


if __name__ == "__main__":
    main()
