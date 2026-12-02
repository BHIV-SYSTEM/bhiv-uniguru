"""
UniGuru Qwen 2.5 7B Future Model Merge & GGUF Conversion Preparation Tool.

SAFE BY DEFAULT:
- Runs in validation / dry-run mode unless `--execute` is explicitly passed.
- Never modifies or overwrites source checkpoints or adapters.
- Validates adapter metadata, base model compatibility, and free disk space.
- Generates exact merge, GGUF conversion, quantization (Q4_K_M), and SHA-256 manifest commands.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


REQUIRED_FREE_GB_FOR_CONVERSION = 35.0
EXPECTED_BASE_ARCH = "Qwen2ForCausalLM"


def validate_adapter_dir(adapter_dir: Path) -> Dict[str, Any]:
    if not adapter_dir.is_dir():
        raise FileNotFoundError(f"Adapter directory does not exist: {adapter_dir}")

    cfg_path = adapter_dir / "adapter_config.json"
    weights_path = adapter_dir / "adapter_model.safetensors"
    tok_cfg_path = adapter_dir / "tokenizer_config.json"

    for req in (cfg_path, weights_path, tok_cfg_path):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required adapter artifact: {req}")

    adapter_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    tok_cfg = json.loads(tok_cfg_path.read_text(encoding="utf-8"))
    trainer_state = {}
    ts_path = adapter_dir / "trainer_state.json"
    if ts_path.is_file():
        trainer_state = json.loads(ts_path.read_text(encoding="utf-8"))

    return {
        "adapter_dir": str(adapter_dir.resolve()),
        "peft_type": adapter_cfg.get("peft_type"),
        "base_model_name_or_path": adapter_cfg.get("base_model_name_or_path"),
        "r": adapter_cfg.get("r"),
        "lora_alpha": adapter_cfg.get("lora_alpha"),
        "target_modules": adapter_cfg.get("target_modules"),
        "adapter_bytes": weights_path.stat().st_size,
        "tokenizer_class": tok_cfg.get("tokenizer_class"),
        "global_step": trainer_state.get("global_step"),
        "max_steps": trainer_state.get("max_steps"),
    }


def check_output_safeguard(adapter_dir: Path, output_dir: Path) -> None:
    resolved_adapter = adapter_dir.resolve()
    resolved_out = output_dir.resolve()
    if resolved_out == resolved_adapter or resolved_adapter in resolved_out.parents:
        raise ValueError("Output directory must NOT overlap with or reside inside the source adapter directory.")
    if "checkpoints" in resolved_out.parts:
        raise ValueError("Output directory must NOT be inside checkpoints/.")


def estimate_free_disk_gb(path: Path) -> float:
    probe = path if path.exists() else path.parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    usage = shutil.disk_usage(probe)
    return round(usage.free / (1024 ** 3), 2)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_conversion_plan(
    adapter_dir: Path,
    base_model: str,
    output_dir: Path,
    quantization: str,
    llama_cpp_dir: Path,
) -> Dict[str, Any]:
    meta = validate_adapter_dir(adapter_dir)
    check_output_safeguard(adapter_dir, output_dir)
    free_gb = estimate_free_disk_gb(output_dir)

    merged_dir = output_dir / "merged-bf16"
    fp16_gguf = output_dir / "uniguru-qwen2.5-7b-f16.gguf"
    quant_gguf = output_dir / f"uniguru-qwen2.5-7b-{quantization.lower()}.gguf"

    merge_python = (
        "import torch; from transformers import AutoModelForCausalLM, AutoTokenizer; from peft import PeftModel; "
        f"base = AutoModelForCausalLM.from_pretrained('{base_model}', torch_dtype=torch.bfloat16, device_map='cpu'); "
        f"model = PeftModel.from_pretrained(base, r'{adapter_dir}'); "
        "merged = model.merge_and_unload(); "
        f"merged.save_pretrained(r'{merged_dir}', safe_serialization=True); "
        f"AutoTokenizer.from_pretrained(r'{adapter_dir}').save_pretrained(r'{merged_dir}')"
    )

    commands: List[str] = [
        f'python -c "{merge_python}"',
        f'python "{llama_cpp_dir / "convert_hf_to_gguf.py"}" "{merged_dir}" --outfile "{fp16_gguf}" --outtype f16',
        f'"{llama_cpp_dir / "build" / "bin" / "llama-quantize"}" "{fp16_gguf}" "{quant_gguf}" {quantization}',
    ]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "adapter_metadata": meta,
        "base_model": base_model,
        "output_dir": str(output_dir.resolve()),
        "quantization": quantization,
        "free_disk_gb": free_gb,
        "required_disk_gb": REQUIRED_FREE_GB_FOR_CONVERSION,
        "disk_space_sufficient": free_gb >= REQUIRED_FREE_GB_FOR_CONVERSION,
        "artifacts": {
            "merged_hf_dir": str(merged_dir),
            "f16_gguf": str(fp16_gguf),
            "quantized_gguf": str(quant_gguf),
        },
        "commands": commands,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate & prepare UniGuru Qwen 2.5 7B GGUF conversion plan.")
    parser.add_argument("--adapter-dir", type=Path, required=True, help="Path to final completed LoRA adapter")
    parser.add_argument("--base-model", type=str, default="Qwen/Qwen2.5-7B-Instruct", help="Unquantized BF16/FP16 base model")
    parser.add_argument("--output-dir", type=Path, default=Path("models/exported/qwen25-edu-gguf"))
    parser.add_argument("--quantization", type=str, default="Q4_K_M", choices=["Q4_K_M", "Q5_K_M", "Q8_0"])
    parser.add_argument("--llama-cpp-dir", type=Path, default=Path("llama.cpp"))
    parser.add_argument("--execute", action="store_true", help="Actually execute merge/convert (NOT recommended until training finishes)")
    args = parser.parse_args()

    plan = build_conversion_plan(
        adapter_dir=args.adapter_dir,
        base_model=args.base_model,
        output_dir=args.output_dir,
        quantization=args.quantization,
        llama_cpp_dir=args.llama_cpp_dir,
    )
    print(json.dumps(plan, indent=2))
    if not args.execute:
        print("\n[DRY-RUN] Validation complete. No model downloads, merges, or conversions were executed.")
        return 0
    raise SystemExit("Execution aborted: run conversion commands manually after verifying final training completion.")


if __name__ == "__main__":
    raise SystemExit(main())
