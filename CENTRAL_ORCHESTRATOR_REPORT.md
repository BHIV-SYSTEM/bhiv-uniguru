# Central Orchestrator — Consolidated Engineering Report

## 1. Improvements & Technical Before/After

### A. Planning & JSON Validation (`backend/intelligence/central_orchestrator.py`, `backend/router/followup_handler.py`)
- **Fixed Undefined `prev_query` & Follow-up Extraction**:
  - **Before**: `_parse_and_validate_plan()` referenced `prev_query` without defining it, raising `NameError` whenever a plan included `retrieval_tool` or document follow-ups. Additionally, `extract_previous_qa()` skipped `ConversationTurn` dataclass instances because it only checked `isinstance(turn, dict)`.
  - **After**: `_parse_and_validate_plan()` extracts `prev_query` up front, and `extract_previous_qa()` supports both `dict` and `ConversationTurn` objects.
- **Fixed Invalid Enum Reference (`IntentCategory.DOCUMENT_QA`)**:
  - **Before**: Referenced non-existent `IntentCategory.DOCUMENT_QA`.
  - **After**: Uses `IntentCategory.DOCUMENT_QUERY` and validates all intent strings against `_VALID_INTENTS`.
- **Structured JSON Extraction & Strict Boolean Parsing**:
  - **Before**: Greedy `re.search(r"\{.*\}", ...)` failed on extra braces/prose, and `bool("false")` evaluated to `True`.
  - **After**: `_extract_json_object()` strips markdown fences and decodes the exact top-level JSON object via `json.JSONDecoder().raw_decode()`; `_parse_strict_bool()` maps `"false"`/`"0"`/`"no"` to `False` and rejects invalid boolean values.
- **Narrow Exception Handling**: Catches only `(json.JSONDecodeError, ValueError, TypeError, KeyError)` from untrusted planner text so programming errors are never concealed.

### B. Tool Execution & Security (`base_tool.py`, `tool_registry.py`, `central_orchestrator.py`)
- **Strict Argument Schema & Payload Bounds**: `BaseCapabilityTool.validate_arguments()` validates JSON types (`bool` rejected for `integer`/`number`), rejects unexpected keys (`additionalProperties: False`), checks `enum` and `minimum`/`maximum` bounds, and enforces `max_string_arg_length` (32 KB) and `max_payload_bytes` (64 KB).
- **Allowlisting, Authorization & Loop Prevention**: `CapabilityToolRegistry.is_authorized()` enforces optional per-request `allowed_tools` and `allowed_operations` policies and disabled-tool checks; `execute_tools()` deduplicates identical `(tool_name, arguments)` calls and bounds total calls by `MAX_TOOL_CALLS_PER_REQUEST`.

### C. Retrieval & Document Evidence (`retrieval_tool.py`, `central_orchestrator.py`)
- **Failure vs. Insufficient Evidence vs. Success**: `RetrievalTool._run()` records `retrieval_errors` and emits explicit `retrieval_status` (`"FAILED"`, `"INSUFFICIENT_EVIDENCE"`, or `"SUCCESS"`).
- **Document-Only Mode Isolation**: When `document_only=True`, `RetrievalTool` restricts retrieval to `scope="uploaded"` (never falling back to `knowledge_base`), and `CentralOrchestrator.orchestrate()` returns calibrated abstention (`NO_VERIFIED_KNOWLEDGE`) if retrieval fails or returns empty evidence.
- **Prompt Injection Hardening & Validation**: Sanitizes `</?UNTRUSTED_DOCUMENT_EVIDENCE_JSON>` tags in `_sanitize_evidence_text()` and skips malformed/empty retrieval records while preserving `document_id`, `chunk_id`, `page`, `slide_number`, `sheet_name`, `section`, and scores.

### D. Deterministic Computation & Zero-Value Handling (`verifier.py`, `central_orchestrator.py`)
- **Preserved `0`, `0.0`, and `False` Results**: Replaced falsy `or` checks (`tr.output.get("result") or tr.output.get("value")`) with explicit `is not None` checks in prompt construction and `IntelligenceVerifier`, plus exact numeric boundary matching.
- **Authoritative Deterministic Fallback**: If a deterministic `computation_tool` or `physics_tool` succeeds and Qwen still contradicts/omits the result after bounded correction, `CentralOrchestrator` emits the verified deterministic result and re-verifies it.

### E. Synthesis, Context Budgeting & Qwen 2.5 7B Integration (`central_orchestrator.py`)
- **Role Sanitization & Tokenizer-Backed Budgeting**: History construction allows only `"user"` and `"assistant"` roles (ignoring untrusted `"system"` turns) and counts tokens via `_count_tokens()` (optional local HuggingFace tokenizer with `len(text) // 4` fallback).
- **Qwen Integration Hardening**: Added validated env config (`_safe_int_env`, `_safe_float_env`), connect/read timeouts, `top_p`, bounded transient retries (`UNIGURU_LLM_MAX_RETRIES`) for `Timeout` / HTTP `429, 502, 503, 504`, JSON/empty-response validation, URL credential redaction (`_redact_url`), and planning/synthesis fallback separation while preserving the 3-arg `_call_qwen(messages, query="", max_tokens=None)` signature.

### F. Verification, Correction Loop & Reliability (`verifier.py`, `central_orchestrator.py`)
- **No Silent Verification Bypass**: Every correction attempt is re-verified; unresolved `VERIFICATION_FAILED` outcomes keep `verification_status=VerificationStatus.VERIFICATION_FAILED`, set `decision="verification_failed"`, record `unresolved_verification_failure: True` and phase timings (`planning_latency_ms`, `tool_execution_latency_ms`, `synthesis_latency_ms`, `verification_latency_ms`) in `debug_trace`, and return a safe calibrated message.
- **Thread Safety & Hygiene**: Added `threading.Lock()` in `CentralOrchestrator.get_instance()` and `get_tool_registry()`, and removed unused `BaseCapabilityTool` import.

---

## 2. Changelog (Files & Backward Compatibility)
- **Modified**:
  - `backend/intelligence/central_orchestrator.py`
  - `backend/intelligence/verifier.py`
  - `backend/intelligence/tools/base_tool.py`
  - `backend/intelligence/tools/tool_registry.py`
  - `backend/intelligence/tools/retrieval_tool.py`
  - `backend/router/followup_handler.py`
- **Added**:
  - `tests/test_central_orchestrator_hardening.py` (20-scenario hardening regression suite)
- **Backward Compatibility**: Kept `_call_qwen(messages, query="", max_tokens=None)` signature unchanged so existing callers and test monkeypatches remain compatible; preserved `OrchestratedResponse` fields while adding observable diagnostics inside `debug_trace`.

---

## 3. Test Results
- **Command**:
  ```powershell
  $env:DISABLE_FAISS_TEST="1"
  python -m pytest tests\test_central_orchestrator_hardening.py tests\test_centralized_intelligence.py tests\test_phase2_phase3_evolution_features.py tests\test_followup_and_metadata_regression.py tests\test_sanskrit_and_chunker_fixes.py tests\test_phase1_unified_eval_harness.py -q
  ```
- **Result**: **64 passed, 0 failed, 0 skipped** (`14.47s`)
- **Limitations**: Live Qwen 2.5 7B HTTP inference and live FAISS C++ index loading were not executed in this run due to active GPU training and `DISABLE_FAISS_TEST=1` CPU isolation.

---

## 4. Remaining Issues & Deployment Notes
- **Live Qwen Smoke Check**: Run end-to-end live generation against `http://127.0.0.1:8001/generate` once Stage 1 GPU training finishes and `inference/serve_local_llm.py` is started.
- **Tokenizer Configuration**: Set `UNIGURU_TOKENIZER_PATH` in production if exact Qwen BPE token counting is desired; otherwise `_count_tokens()` uses `len(text) // 4`.
- **Unresolved Verification Caller Handling**: Callers of `CentralOrchestrator.orchestrate()` should handle `decision="verification_failed"` cleanly.
