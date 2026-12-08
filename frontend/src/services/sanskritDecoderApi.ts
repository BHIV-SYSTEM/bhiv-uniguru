/**
 * Sanskrit Decoder API Client
 *
 * Consumes:
 *   POST /v2/runtime/sanskrit/decode    → decode_sanskrit_concept()
 *   POST /v2/runtime/sanskrit/graph/traverse → traverse_concept_graph()
 *
 * Vijay's runtime API (backend/service/uniguru_runtime_api.py) serves these endpoints.
 * The runtime is mounted by backend/main.py on the primary UniGuru API under /v2.
 * In development Vite proxies /v2 to port 8000; production builds use the
 * configured API base URL or the deployment's same-origin reverse proxy.
 */

import axios from "axios";
import type {
  SanskritDecoderApiResponse,
  GraphTraversalApiResponse,
} from "../types/sanskrit";

// ── URL resolution ─────────────────────────────────────────────────────────────
// VITE_SANSKRIT_API_URL is the explicit decoder API override. Otherwise prefer the
// shared API base used by the rest of the frontend; relative URLs use the local Vite
// proxy or a same-origin production reverse proxy.
const RUNTIME_API_BASE = (() => {
  const explicit = (import.meta.env?.VITE_SANSKRIT_API_URL as string | undefined)?.trim();
  if (explicit) return explicit.replace(/\/$/, "");
  const mainApi =
    (import.meta.env?.VITE_API_BASE_URL as string | undefined)?.trim() ||
    (import.meta.env?.VITE_API_URL as string | undefined)?.trim();
  if (mainApi) return mainApi.replace(/\/$/, "");
  return "";
})();

const client = axios.create({
  baseURL: RUNTIME_API_BASE,
  timeout: 30_000,
  headers: { "Content-Type": "application/json" },
});

// ── decode ─────────────────────────────────────────────────────────────────────

export interface DecodeOptions {
  emitProof?: boolean;
  traceId?: string;
}

export async function decodeSanskritConcept(
  query: string,
  options: DecodeOptions = {}
): Promise<SanskritDecoderApiResponse> {
  const { emitProof = false, traceId } = options;
  const body: Record<string, unknown> = {
    query: query.trim(),
    emit_proof: emitProof,
  };
  if (traceId) body.trace_id = traceId;

  const response = await client.post<SanskritDecoderApiResponse>(
    "/v2/runtime/sanskrit/decode",
    body
  );
  return response.data;
}

// ── graph traverse ─────────────────────────────────────────────────────────────

export interface TraverseOptions {
  maxDepth?: number;
  edgeTypes?: string[];
  emitProof?: boolean;
}

export async function traverseConceptGraph(
  start: string,
  options: TraverseOptions = {}
): Promise<GraphTraversalApiResponse> {
  const { maxDepth = 3, edgeTypes, emitProof = false } = options;
  const body: Record<string, unknown> = {
    start: start.trim(),
    max_depth: maxDepth,
    emit_proof: emitProof,
  };
  if (edgeTypes && edgeTypes.length > 0) body.edge_types = edgeTypes;

  const response = await client.post<GraphTraversalApiResponse>(
    "/v2/runtime/sanskrit/graph/traverse",
    body
  );
  return response.data;
}

// ── health check ───────────────────────────────────────────────────────────────

export async function checkDecoderHealth(): Promise<{
  online: boolean;
  baseUrl: string;
  message?: string;
}> {
  try {
    const response = await client.get<{
      status?: string;
      service?: string;
      capabilities?: string[];
    }>("/v2/health", { timeout: 5_000 });
    const isDecoderRuntime = Boolean(
      response.data?.status === "ok" &&
        response.data?.capabilities?.includes("sanskrit_decoder")
    );
    return {
      online: isDecoderRuntime,
      baseUrl: RUNTIME_API_BASE || window.location.origin,
      message: isDecoderRuntime
        ? undefined
        : "The API responded, but the Sanskrit decoder runtime is not mounted.",
    };
  } catch (error) {
    const message = axios.isAxiosError(error)
      ? error.response
        ? `Runtime health check returned HTTP ${error.response.status}.`
        : "Unable to reach the UniGuru runtime. Check the API base URL, CORS allowlist, and runtime deployment."
      : "Unable to check the UniGuru runtime.";
    return {
      online: false,
      baseUrl: RUNTIME_API_BASE || window.location.origin,
      message,
    };
  }
}

export { RUNTIME_API_BASE };
