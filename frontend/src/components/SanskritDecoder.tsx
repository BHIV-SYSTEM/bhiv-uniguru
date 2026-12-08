import React, { useState, useCallback, useRef, useEffect } from "react";
import axios from "axios";

import {

  Search,

  ChevronDown,

  ChevronRight,

  GitBranch,

  BookOpen,

  Layers,

  Shield,

  RefreshCw,

  AlertCircle,

  CheckCircle2,

  Circle,

  Network,

  Sparkles,

  FlaskConical,

  BookMarked,
  Zap,
  Info,
  X,
} from "lucide-react";

import {

  decodeSanskritConcept,

  checkDecoderHealth,

  RUNTIME_API_BASE,

} from "../services/sanskritDecoderApi";

import type {

  SanskritDecoderApiResponse,

  KnowledgeLayer,

  PipelineStage,

} from "../types/sanskrit";

import SanskritDecoderGraph from "./SanskritDecoderGraph";
import { LotusGeometryPattern } from "./brand/UniGuruBrandMark";

// ── Constants ─────────────────────────────────────────────────────────────────

const PIPELINE_STAGES = [

  { key: "śabda",            label: "Śabda",           desc: "Sound-form / phonetic identity" },

  { key: "dhātu",           label: "Dhātu",            desc: "Root verb / primary semantic seed" },

  { key: "vyākaraṇa",      label: "Vyākaraṇa",        desc: "Grammar & derivation (Pāṇini)" },

  { key: "nirukta",         label: "Nirukta",          desc: "Etymological interpretation (Yāska)" },

  { key: "bīja",            label: "Bīja",             desc: "Seed-syllable / acoustic form" },

  { key: "tattva",          label: "Tattva",           desc: "Cosmic principle / elemental reality" },

  { key: "śakti",           label: "Śakti",            desc: "Dynamic power / transformative force" },

  { key: "functional_meaning", label: "Functional Meaning", desc: "Civilizational operational definition" },

];

const KNOWLEDGE_LAYER_GROUPS = [

  {

    group: "Core Linguistic",

    icon: BookOpen,

    layers: ["literal_meaning", "functional_meaning"],

  },

  {

    group: "Philosophical Domains",

    icon: Sparkles,

    layers: ["ontology", "cosmology", "psychology", "governance"],

  },

  {

    group: "Scientific Applications",

    icon: FlaskConical,

    layers: ["medicine", "engineering", "mathematics", "astronomy", "metallurgy"],

  },

  {

    group: "Ritual & Symbolism",

    icon: Zap,

    layers: ["ritual", "symbolism"],

  },

  {

    group: "Relational Network",

    icon: Network,

    layers: [

      "related_deities", "related_lokas", "related_koshas",

      "related_chakras", "related_yantras", "related_mantras",

      "related_vidyas", "related_shastras",

    ],

  },

  {

    group: "Hermeneutics & History",

    icon: BookMarked,

    layers: ["traditional_interpretations", "historical_evolution", "comparative_hermeneutics"],

  },

  {

    group: "Research Classification",

    icon: FlaskConical,

    layers: ["open_research_questions", "experimental_hypotheses"],

  },

];

const SUGGESTED_CONCEPTS = [

  "dharma", "karma", "prana", "atman", "brahman", "shakti",

  "yajna", "moksha", "yoga", "vidya", "guru", "maya",

  "akasha", "agni", "rta", "om", "purusha", "prakrti",

];

// ── Helper components ─────────────────────────────────────────────────────────

const EvidenceBadge: React.FC<{ status: string }> = ({ status }) => {
  const map: Record<string, { label: string; className: string }> = {
    EVIDENCE_BACKED:                  { label: "Evidence Backed",   className: "bg-status-success-soft text-status-success border-status-success/30" },
    NO_RETRIEVED_EVIDENCE:            { label: "No Evidence",       className: "bg-surface-subtle text-ink-secondary border-line-subtle" },
    NOT_ASSERTED:                     { label: "Not Asserted",      className: "bg-surface-subtle text-ink-muted border-line-subtle" },
    EXPLICITLY_MARKED_EXPERIMENTAL:   { label: "Experimental",      className: "bg-status-warning-soft text-status-warning border-status-warning/30" },
    SOURCE_SCOPED:                    { label: "Source Scoped",     className: "bg-status-info-soft text-status-info border-status-info/30" },
    UNVERIFIED:                       { label: "Unverified",        className: "bg-status-danger-soft text-status-danger border-status-danger/30" },
    DERIVED:                          { label: "Derived",           className: "bg-accent-soft text-accent border-accent/25" },
  };

  const config = map[status] ?? { label: status, className: "bg-surface-muted/60 text-ink-muted border-line-subtle" };

  return (

    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium border ${config.className}`}>

      {config.label}

    </span>

  );

};

const LayerRow: React.FC<{ layerKey: string; layer: KnowledgeLayer }> = ({ layerKey, layer }) => {
  const [open, setOpen] = useState(false);
  if (layer.status === "NOT_ASSERTED" || layer.status === "NO_RETRIEVED_EVIDENCE") {
    return (
      <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-surface-muted/30 border border-line-subtle">
        <span className="text-ink-muted text-xs capitalize">{layerKey.replace(/_/g, " ")}</span>
        <EvidenceBadge status={layer.status} />
      </div>
    );
  }
  const firstClaim = layer.claims[0];
  return (
    <div className="rounded-lg border border-line-subtle overflow-hidden">
      <button
        onClick={() => setOpen((p) => !p)}
        className="w-full flex items-center justify-between px-3 py-2.5 bg-surface hover:bg-surface-hover transition-colors"
        id={`layer-${layerKey}`}
      >
        <div className="flex items-center gap-2">
          {open ? (
            <ChevronDown size={12} className="text-ink-secondary flex-shrink-0" />
          ) : (
            <ChevronRight size={12} className="text-ink-secondary flex-shrink-0" />
          )}
          <span className="text-ink text-xs font-medium capitalize">
            {layerKey.replace(/_/g, " ")}
          </span>
        </div>
        <EvidenceBadge status={layer.status} />
      </button>

      {open && (

        <div className="px-4 py-3 bg-surface-muted/60 space-y-2 border-t border-line-subtle">

          {/* Panini grammar enrichment */}

          {layer.panini_grammar?.panini_sutras?.length ? (

            <div className="mb-2 p-2 rounded bg-accent/10 border border-accent/25">

              <div className="text-accent text-[10px] font-semibold mb-1">

                Pāṇini Sūtras ({layer.panini_grammar.panini_sutras.length})

              </div>

              {layer.panini_grammar.panini_sutras.map((s, i) => (

                <div key={i} className="text-ink text-xs mb-1">

                  <span className="text-accent font-mono">{s.sutra_number}</span>{" "}

                  <span>{s.sutra_text}</span>{" "}

                  {s.gloss && <span className="text-ink-secondary">— {s.gloss}</span>}

                </div>

              ))}

            </div>

          ) : null}

          {/* Acoustic phonetics enrichment */}

          {layer.acoustic_phonetics?.claims?.length ? (

            <div className="mb-2 p-2 rounded bg-teal-500/10 border border-teal-500/25">

              <div className="text-teal-700 dark:text-teal-300 text-[10px] font-semibold mb-1">Śikṣā Acoustic Phonetics</div>

              {layer.acoustic_phonetics.claims.map((c, i) => {

                const v = c.value as Record<string, string | undefined>;

                return (

                  <div key={i} className="text-ink text-xs grid grid-cols-2 gap-1">

                    {v.iast && <span>IAST: <span className="font-mono text-teal-700 dark:text-teal-300">{v.iast}</span></span>}

                    {v.ipa && <span>IPA: <span className="font-mono text-teal-700 dark:text-teal-300">{v.ipa}</span></span>}

                    {v.varna_class && <span>Class: <span className="text-ink-secondary">{v.varna_class}</span></span>}

                    {v.sthana && <span>Sthāna: <span className="text-ink-secondary">{v.sthana}</span></span>}

                  </div>

                );

              })}

            </div>

          ) : null}

          {/* Darshana matrix */}

          {layer.darshana_matrix && Object.keys(layer.darshana_matrix).length > 0 && (
            <div className="mb-2 space-y-1">
              {Object.entries(layer.darshana_matrix).map(([trad, entry]) => (
                <div key={trad} className="p-2.5 rounded-lg bg-surface border border-line-subtle">
                  <div className="text-accent text-[10px] font-semibold uppercase tracking-wider mb-0.5">{trad}</div>
                  <div className="text-ink text-xs">{entry.position}</div>
                </div>
              ))}
            </div>
          )}

          {/* Regular claims */}

          {layer.claims.map((claim, i) => (

            <div key={i} className="text-ink text-xs leading-relaxed">

              {typeof claim.value === "string"

                ? claim.value

                : Array.isArray(claim.value)

                ? (claim.value as string[]).join(", ")

                : JSON.stringify(claim.value)}

            </div>

          ))}

          {/* Provenance */}

          {firstClaim?.provenance?.[0] && (

            <div className="mt-2 flex items-start gap-1.5 text-[10px] text-ink-secondary">

              <Shield size={10} className="mt-0.5 flex-shrink-0 text-ink-muted" />

              <span className="font-mono break-all">

                {firstClaim.provenance[0].source_path}

              </span>

            </div>

          )}

        </div>

      )}

    </div>

  );

};

// ── Main component ─────────────────────────────────────────────────────────────

const SanskritDecoder: React.FC = () => {

  const [query, setQuery] = useState("");

  const [loading, setLoading] = useState(false);

  const [result, setResult] = useState<SanskritDecoderApiResponse | null>(null);

  const [error, setError] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<"pipeline" | "layers" | "graph" | "provenance">("pipeline");

  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set(["Core Linguistic"]));

  const [healthStatus, setHealthStatus] = useState<"connecting" | "online" | "offline">("connecting");
  const [healthMessage, setHealthMessage] = useState<string | null>(null);

  const inputRef = useRef<HTMLInputElement>(null);

  const refreshHealth = useCallback(async () => {
    setHealthStatus("connecting");
    const { online, baseUrl } = await checkDecoderHealth();
    setHealthStatus(online ? "online" : "offline");
    setHealthMessage(online ? null : `Unable to connect to decoder API at ${baseUrl}`);
    return online;
  }, []);

  // Verify the mounted decoder runtime, rather than the generic API, on mount.
  useEffect(() => {
    void refreshHealth();
  }, [refreshHealth]);

  const handleDecode = useCallback(async (q?: string) => {

    const finalQuery = (q ?? query).trim();

    if (loading || !finalQuery) return;

    setQuery(finalQuery);

    setLoading(true);

    setError(null);

    setResult(null);

    setActiveTab("pipeline");

    try {

      const res = await decodeSanskritConcept(finalQuery);

      setResult(res);

      setHealthStatus("online");

      setHealthMessage(null);

    } catch (err: unknown) {

      const message = axios.isAxiosError(err)
        ? err.response
          ? `The decoder request failed with HTTP ${err.response.status}. Please try again or contact support if it persists.`
          : "Unable to reach the Sanskrit decoder runtime. Check the API base URL, CORS allowlist, and retry."
        : err instanceof Error
          ? err.message
          : "Unable to decode this concept right now. Please retry.";

      setError(message);

      void refreshHealth();

    } finally {

      setLoading(false);

    }

  }, [loading, query, refreshHealth]);

  const handleKeyDown = (e: React.KeyboardEvent) => {

    if (e.key === "Enter" && !loading) handleDecode();

  };

  const toggleGroup = (group: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(group)) {
        next.delete(group);
      } else {
        next.add(group);
      }
      return next;
    });
  };

  const concept = result?.decoder_result?.canonical_concept;

  const civilizational = result?.decoder_result?.civilizational_knowledge;

  const pipeline = result?.decoder_result?.pipeline ?? [];

  const graph = result?.decoder_result?.knowledge_graph;

  const govResponse = result?.decoder_result?.governed_response;

  const provenance = result?.decoder_result?.provenance;

  const isNotFound = result && !concept;

  return (

    <div className="min-h-screen bg-transparent text-ink font-sans transition-colors duration-200">

      {/* Header */}
      <div className="relative overflow-hidden border-b border-line-subtle glass-surface">
        <div className="pointer-events-none absolute -right-12 -top-12 opacity-25">
          <LotusGeometryPattern className="w-64 h-64 text-accent-cyan" />
        </div>

        <div className="relative max-w-5xl mx-auto px-4 pt-8 pb-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3.5">
              <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 text-white flex items-center justify-center text-xl font-bold shadow-aurora-glow shrink-0">
                ॐ
              </div>
              <div>
                <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">
                  Sanskrit Knowledge Decoder
                </h1>
                <p className="text-ink-secondary text-xs sm:text-sm mt-0.5">
                  UniGuru Epistemological Engine · Provenance-Tracked Decoding
                </p>
              </div>
            </div>

            {/* Health badge */}
            <div
              className={`flex items-center gap-1.5 px-3 py-1 rounded-md border text-xs font-medium ${
                healthStatus === "online"
                  ? "bg-status-success-soft border-status-success/30 text-status-success"
                  : healthStatus === "offline"
                    ? "bg-status-danger-soft border-status-danger/30 text-status-danger"
                    : "bg-surface border-line-subtle text-ink-muted"
              }`}
            >
              <div
                className={`w-1.5 h-1.5 rounded-full ${
                  healthStatus === "online"
                    ? "bg-status-success"
                    : healthStatus === "offline"
                      ? "bg-status-danger"
                      : "bg-ink-muted"
                }`}
              />
              {healthStatus === "online"
                ? "Runtime Online"
                : healthStatus === "offline"
                  ? "Runtime Offline"
                  : "Connecting…"}
            </div>
          </div>

          {/* 8-Stage Visual Knowledge Journey */}
          <div className="rounded-xl border border-line-subtle bg-surface p-3 sm:p-3.5 shadow-saas-sm">
            <div className="flex items-center justify-between gap-2 mb-2 px-1">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                8-Stage Epistemological Knowledge Journey
              </span>
              {concept && (
                <span className="text-[11px] font-medium text-accent">
                  Active Concept: {concept.sanskrit}
                </span>
              )}
            </div>
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
              {PIPELINE_STAGES.map((stageItem, idx) => {
                const matchedStage = pipeline.find(
                  (p: PipelineStage) => p.stage === stageItem.key
                );
                const normalizedKey = stageItem.key.replace(/[āīū]/g, (c) =>
                  c === "ā" ? "a" : c === "ī" ? "i" : "u"
                ) as keyof typeof concept;
                const isPopulated = Boolean(
                  concept && (matchedStage?.value || concept[normalizedKey])
                );

                return (
                  <React.Fragment key={stageItem.key}>
                    <button
                      type="button"
                      onClick={() => {
                        if (concept) setActiveTab("pipeline");
                      }}
                      title={stageItem.desc}
                      className={`shrink-0 inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium border transition-colors ${
                        isPopulated
                          ? "border-accent/40 bg-accent-soft text-accent"
                          : "border-line-subtle bg-surface-subtle text-ink-secondary"
                      }`}
                    >
                      <span
                        className={`inline-flex h-4 w-4 items-center justify-center rounded-full text-[10px] font-bold ${
                          isPopulated
                            ? "bg-accent text-accent-foreground"
                            : "bg-surface text-ink-muted"
                        }`}
                      >
                        {idx + 1}
                      </span>
                      <span>{stageItem.label}</span>
                    </button>
                    {idx < PIPELINE_STAGES.length - 1 && (
                      <ChevronRight
                        size={12}
                        className="text-ink-muted shrink-0"
                        aria-hidden="true"
                      />
                    )}
                  </React.Fragment>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-4 pt-6 pb-24 sm:pb-16 space-y-6">
        {/* Search box */}
        <div className="relative">
          <div className="flex flex-col sm:flex-row gap-2">
            <div className="relative flex-1">
              <Search
                size={16}
                className="absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-secondary"
              />
              <input
                ref={inputRef}
                id="sanskrit-decoder-query"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Enter a Sanskrit concept — dharma, karma, prana, ॐ, धर्म …"
                className="w-full pl-10 pr-9 py-3 rounded-lg bg-surface border border-line-strong text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-accent/25 focus:border-accent transition-all text-sm"
                autoComplete="off"
                spellCheck={false}
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  aria-label="Clear query"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded-md text-ink-muted hover:text-ink hover:bg-surface-subtle"
                >
                  <X size={14} />
                </button>
              )}
            </div>

            <button
              id="sanskrit-decode-btn"
              onClick={() => handleDecode()}
              disabled={loading || !query.trim()}
              className="px-6 py-3 rounded-xl aurora-btn disabled:opacity-40 disabled:cursor-not-allowed text-white font-semibold text-sm flex items-center justify-center gap-2"
            >
              {loading ? (
                <RefreshCw size={15} className="animate-spin" />
              ) : (
                <Layers size={15} />
              )}
              {loading ? "Decoding…" : "Decode"}
            </button>
          </div>

          {/* Suggestions */}

          <div className="flex flex-wrap gap-2 mt-3">

            {SUGGESTED_CONCEPTS.map((c) => (

              <button

                key={c}

                id={`suggest-${c}`}

                onClick={() => handleDecode(c)}
              disabled={loading}

                className="px-2.5 py-1 rounded-lg bg-surface border border-line-subtle text-ink-secondary text-xs hover:border-accent/40 hover:text-accent hover:bg-accent/10 disabled:opacity-50 disabled:cursor-not-allowed transition-all"

              >

                {c}

              </button>

            ))}

          </div>

        </div>

        {/* Error */}

        {error && (

          <div className="flex items-start gap-3 p-4 rounded-xl bg-red-500/10 border border-red-500/30">

            <AlertCircle size={16} className="text-red-600 dark:text-red-400 flex-shrink-0 mt-0.5" />

            <div className="text-sm text-red-700 dark:text-red-300">

              <div className="font-semibold mb-0.5">Decoder Error</div>

              <div className="text-red-600 dark:text-red-400 text-xs">{error}</div>

              <div className="text-ink-secondary text-xs mt-1">Runtime URL: {RUNTIME_API_BASE || window.location.origin}</div>

            </div>

          </div>

        )}

        {healthStatus === "offline" && !error && healthMessage && (
          <div className="flex items-center justify-between gap-3 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-800 dark:text-amber-200">
            <span>{healthMessage}</span>
            <button onClick={() => void refreshHealth()} className="shrink-0 font-semibold underline underline-offset-2">
              Retry connection
            </button>
          </div>
        )}

        {/* Not Found */}

        {isNotFound && (

          <div className="flex items-start gap-3 p-4 rounded-xl bg-surface border border-line-subtle">

            <Info size={16} className="text-ink-secondary flex-shrink-0 mt-0.5" />

            <div>

              <div className="text-ink font-semibold text-sm mb-0.5">No Canonical Record Found</div>

              <div className="text-ink-secondary text-xs">

                "{query}" did not match any canonical Sanskrit lexical record in the

                UniGuru registry. Try the Devanagari script form or a transliteration

                variant. Evidence classification: UNVERIFIED.

              </div>

            </div>

          </div>

        )}

        {/* ── Results ──────────────────────────────────────────────────────── */}

        {concept && (

          <>

            {/* Concept header card */}
            <div className="rounded-xl bg-surface border border-line-subtle p-5 shadow-saas-sm">

              <div className="flex items-start justify-between gap-4 flex-wrap">

                <div>

                  <div className="text-4xl font-bold text-ink mb-1">

                    {concept.sanskrit}

                  </div>

                  <div className="text-ink text-lg font-semibold">

                    {concept.transliteration}

                  </div>

                  <div className="text-ink-secondary text-sm mt-0.5 font-mono">

                    {concept.concept_id}

                  </div>

                </div>

                <div className="flex flex-col gap-2 items-end">

                  <EvidenceBadge

                    status={govResponse?.evidence_classification?.classification ?? "SOURCE_SCOPED"}

                  />

                  {result?.replay?.replay_safe && (

                    <div className="flex items-center gap-1 text-xs text-emerald-600 dark:text-emerald-400">

                      <CheckCircle2 size={11} />

                      Replay Safe

                    </div>

                  )}

                  {civilizational?.coverage && (

                    <div className="text-xs text-ink-secondary">

                      Coverage:{" "}

                      <span className="text-accent font-semibold">

                        {civilizational.coverage.coverage_pct}%

                      </span>{" "}

                      ({civilizational.coverage.evidence_backed_layers}/

                      {civilizational.coverage.total_layers} layers)

                    </div>

                  )}

                </div>

              </div>

              {/* Functional meaning */}

              {concept.functional_meaning && (

                <div className="mt-4 p-3 rounded-xl bg-surface-muted/70 border border-line-subtle">

                  <div className="text-ink-secondary text-xs mb-1 uppercase tracking-wider">

                    Functional Meaning

                  </div>

                  <div className="text-ink text-sm leading-relaxed">

                    {concept.functional_meaning}

                  </div>

                </div>

              )}

              {/* Evidence vs Interpretation Governance Strip */}
              <div className="mt-4 pt-3.5 border-t border-line-subtle flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <div className="flex flex-wrap items-center gap-3 text-ink-secondary">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-emerald-500" />
                    <strong className="font-medium text-ink">Verified Evidence:</strong> Source-backed canonical claim
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-amber-500" />
                    <strong className="font-medium text-ink">Interpretive / Experimental:</strong> Research hypothesis
                  </span>
                </div>
                {govResponse?.governance_state && (
                  <span className="font-mono text-ink-muted">
                    Governance: {govResponse.governance_state}
                  </span>
                )}
              </div>

              {/* Related concepts */}

              {concept.related_concepts?.length > 0 && (

                <div className="mt-3 flex flex-wrap gap-2">

                  {concept.related_concepts.map((rc) => (

                    <button

                      key={rc}

                      onClick={() => handleDecode(rc)}

                      className="px-2.5 py-0.5 rounded-full bg-accent/10 border border-accent/25 text-accent text-xs hover:bg-accent/20 transition-all"

                    >

                      {rc}

                    </button>

                  ))}

                </div>

              )}

            </div>

            {/* Tab navigation */}

            <div className="flex gap-1 bg-surface rounded-xl p-1 border border-line-subtle">

              {[

                { id: "pipeline", label: "Pipeline", icon: GitBranch },

                { id: "layers",   label: "Knowledge Layers", icon: Layers },

                { id: "graph",    label: "Knowledge Graph", icon: Network },

                { id: "provenance", label: "Provenance", icon: Shield },

              ].map(({ id, label, icon: Icon }) => (

                <button

                  key={id}

                  id={`tab-${id}`}

                  onClick={() => setActiveTab(id as typeof activeTab)}

                  className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-medium transition-all ${

                    activeTab === id

                      ? "aurora-btn text-white shadow-saas-sm"
                      : "text-ink-secondary hover:text-ink hover:bg-surface-subtle"

                  }`}

                >

                  <Icon size={13} />

                  <span className="hidden sm:inline">{label}</span>

                </button>

              ))}

            </div>

            {/* ── Pipeline Tab ─────────────────────────────────────────── */}

            {activeTab === "pipeline" && (

              <div className="space-y-2">

                <div className="text-ink-secondary text-xs mb-3">

                  Canonical decoder pipeline — every stage traceable to source

                </div>

                {PIPELINE_STAGES.map((def, idx) => {

                  const stage = pipeline.find((p: PipelineStage) => p.stage === def.key);

                  const value = stage?.value ?? concept[def.key.replace(/[āīū]/g, (c) =>

                    c === "ā" ? "a" : c === "ī" ? "i" : "u"

                  ) as keyof typeof concept] as string | null;

                  return (

                    <div

                      key={def.key}

                      className="flex items-start gap-3 p-4 rounded-xl bg-surface border border-line-subtle hover:border-accent/25 transition-all"

                    >

                      {/* Step indicator */}

                      <div className="flex flex-col items-center">

                        <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold border-2 ${
                          value
                            ? "bg-accent border-accent text-accent-foreground"
                            : "bg-surface-subtle border-line-subtle text-ink-muted"
                        }`}>

                          {idx + 1}

                        </div>

                        {idx < PIPELINE_STAGES.length - 1 && (

                          <div className="w-px h-4 bg-line-subtle mt-1" />

                        )}

                      </div>

                      <div className="flex-1 min-w-0">

                        <div className="flex items-center gap-2 mb-0.5">

                          <span className="text-accent font-semibold text-sm">{def.label}</span>

                          {value ? (

                            <CheckCircle2 size={11} className="text-emerald-600 dark:text-emerald-400" />

                          ) : (

                            <Circle size={11} className="text-ink-muted" />

                          )}

                        </div>

                        <div className="text-ink-muted text-xs mb-1.5">{def.desc}</div>

                        {value ? (

                          <div className="text-ink text-sm leading-relaxed">{value}</div>

                        ) : (

                          <div className="text-ink-muted text-xs italic">Not asserted in source record</div>

                        )}

                        {stage?.lineage && (

                          <div className="mt-1.5 text-[10px] text-ink-muted font-mono">

                            ↳ {stage.lineage.source_path}

                          </div>

                        )}

                      </div>

                    </div>

                  );

                })}

              </div>

            )}

            {/* ── Knowledge Layers Tab ─────────────────────────────────── */}

            {activeTab === "layers" && civilizational && (

              <div className="space-y-3">

                {KNOWLEDGE_LAYER_GROUPS.map(({ group, icon: Icon, layers }) => {

                  const hasEvidence = layers.some(

                    (k) => civilizational.layers[k]?.status === "EVIDENCE_BACKED"

                  );

                  return (

                    <div key={group} className="rounded-xl border border-line-subtle overflow-hidden">

                      <button

                        id={`group-${group.toLowerCase().replace(/\s+/g, "-")}`}

                        onClick={() => toggleGroup(group)}

                        className="w-full flex items-center justify-between px-4 py-3 bg-surface hover:bg-surface-hover transition-colors"

                      >

                        <div className="flex items-center gap-2">

                          <Icon size={14} className="text-accent" />

                          <span className="text-sm font-semibold text-ink">{group}</span>

                          {hasEvidence && (

                            <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30">

                              Evidence Available

                            </span>

                          )}

                        </div>

                        {expandedGroups.has(group) ? (

                          <ChevronDown size={14} className="text-ink-secondary" />

                        ) : (

                          <ChevronRight size={14} className="text-ink-secondary" />

                        )}

                      </button>

                      {expandedGroups.has(group) && (

                        <div className="p-3 space-y-1.5 bg-surface-muted/40">

                          {layers.map((layerKey) => {

                            const layer = civilizational.layers[layerKey];

                            if (!layer) return (

                              <div key={layerKey} className="flex items-center justify-between px-3 py-1.5 rounded-lg bg-surface-muted/30 border border-line-subtle">

                                <span className="text-ink-muted text-xs capitalize">{layerKey.replace(/_/g, " ")}</span>

                                <span className="text-ink-muted text-[10px]">—</span>

                              </div>

                            );

                            return <LayerRow key={layerKey} layerKey={layerKey} layer={layer} />;

                          })}

                        </div>

                      )}

                    </div>

                  );

                })}

                {/* Cross-references */}

                {result?.decoder_result?.cross_references?.length > 0 && (

                  <div className="rounded-xl border border-line-subtle overflow-hidden">

                    <div className="px-4 py-3 bg-surface">

                      <div className="flex items-center gap-2">

                        <GitBranch size={14} className="text-accent" />

                        <span className="text-sm font-semibold text-ink">Cross-Text Synthesis</span>

                      </div>

                    </div>

                    <div className="p-3 space-y-1.5 bg-surface-muted/40">

                      {result.decoder_result.cross_references.map((xr, i) => (

                        <div key={i} className="flex items-start gap-2 px-3 py-2 rounded-lg bg-surface-muted/50 border border-line-subtle">

                          <ChevronRight size={12} className="text-accent mt-0.5 flex-shrink-0" />

                          <div>

                            <button

                              onClick={() => handleDecode(xr.target)}

                              className="text-accent text-xs font-medium hover:text-accent transition-colors"

                            >

                              {xr.target}

                            </button>

                            <div className="text-ink-secondary text-xs mt-0.5">{xr.claim}</div>

                          </div>

                          <EvidenceBadge status={xr.classification} />

                        </div>

                      ))}

                    </div>

                  </div>

                )}

              </div>

            )}

            {/* ── Graph Tab ────────────────────────────────────────────── */}

            {activeTab === "graph" && graph && (

              <div className="space-y-4">

                <div className="flex items-center justify-between">

                  <div className="text-ink-secondary text-xs">

                    {graph.metadata.node_count} nodes · {graph.metadata.edge_count} edges ·{" "}

                    <span className="text-accent">Civilizational Knowledge Graph V3</span>

                  </div>

                  <div className={`flex items-center gap-1 text-xs ${

                    graph.metadata.consistency_valid ? "text-emerald-600 dark:text-emerald-400" : "text-red-600 dark:text-red-400"

                  }`}>

                    {graph.metadata.consistency_valid ? (

                      <CheckCircle2 size={11} />

                    ) : (

                      <AlertCircle size={11} />

                    )}

                    Graph {graph.metadata.consistency_valid ? "Consistent" : "Invalid"}

                  </div>

                </div>

                <SanskritDecoderGraph

                  nodes={graph.nodes}

                  edges={graph.edges}

                  width={700}

                  height={440}

                />

                <div className="text-[10px] text-ink-muted font-mono">

                  graph_id: {graph.graph_id} · snapshot_hash:{" "}

                  {graph.metadata.source_snapshot_hash?.slice(0, 16)}

                </div>

              </div>

            )}

            {/* ── Provenance Tab ───────────────────────────────────────── */}

            {activeTab === "provenance" && provenance && (

              <div className="space-y-4">

                {/* Replay banner */}

                <div className={`flex items-center gap-2 px-4 py-2.5 rounded-xl border text-sm ${

                  provenance.replay_safe

                    ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300"

                    : "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300"

                }`}>

                  {provenance.replay_safe ? (

                    <CheckCircle2 size={14} />

                  ) : (

                    <AlertCircle size={14} />

                  )}

                  <span>

                    {provenance.replay_safe

                      ? "Execution is replay-safe — deterministic output guaranteed"

                      : "Replay safety flag NOT set"}

                  </span>

                </div>

                {/* Metadata */}

                <div className="grid grid-cols-2 gap-3">

                  {[

                    { label: "Registry Version", value: provenance.registry_version },

                    { label: "Schema Version", value: provenance.schema_version },

                    { label: "Concept ID", value: provenance.lineage?.concept_id },

                    { label: "Trace ID", value: result?.trace_id },

                    { label: "Response Hash", value: result?.response_hash?.slice(0, 20) + "…" },

                    { label: "Replay Key", value: result?.replay?.replay_key?.slice(0, 20) + "…" },

                  ].map(({ label, value }) => (

                    <div key={label} className="p-3 rounded-lg bg-surface border border-line-subtle">

                      <div className="text-ink-muted text-[10px] uppercase tracking-wider mb-0.5">{label}</div>

                      <div className="text-ink text-xs font-mono break-all">{value ?? "—"}</div>

                    </div>

                  ))}

                </div>

                {/* Source documents */}

                <div>

                  <div className="text-ink-secondary text-xs mb-2 uppercase tracking-wider">Source Documents</div>

                  <div className="space-y-2">

                    {provenance.source_documents?.map((doc, i) => (

                      <div key={i} className="p-3 rounded-lg bg-surface border border-line-subtle">

                        <div className="flex items-center gap-2 mb-1">

                          <Shield size={11} className="text-accent" />

                          <span className="text-accent text-xs font-mono">{doc.source_path}</span>

                        </div>

                        <div className="grid grid-cols-2 gap-x-4 text-[10px] text-ink-secondary">

                          <span>Source: <span className="text-ink-secondary">{doc.source}</span></span>

                          <span>Evidence: <span className="text-ink-secondary">{doc.evidence_type}</span></span>

                          <span className="col-span-2 font-mono">

                            hash: {doc.content_hash?.slice(0, 24)}

                          </span>

                        </div>

                      </div>

                    ))}

                  </div>

                </div>

                {/* Lineage path */}

                {provenance.lineage?.source_path && (

                  <div className="p-3 rounded-lg bg-accent/5 border border-accent/25">

                    <div className="text-ink-secondary text-[10px] uppercase tracking-wider mb-1">

                      Knowledge Lineage

                    </div>

                    <div className="font-mono text-accent text-xs">

                      {provenance.lineage.source_path}

                    </div>

                    <div className="font-mono text-ink-muted text-[10px] mt-0.5">

                      hash: {provenance.lineage.content_hash?.slice(0, 24)}

                    </div>

                  </div>

                )}

                {/* Governance */}

                {govResponse && (

                  <div className="p-4 rounded-xl bg-surface border border-line-subtle">

                    <div className="text-ink-secondary text-xs uppercase tracking-wider mb-2">

                      Governance State

                    </div>

                    <div className="space-y-1.5 text-xs">

                      <div className="flex justify-between">

                        <span className="text-ink-secondary">Governance</span>

                        <span className="text-ink font-mono">{govResponse.governance_state}</span>

                      </div>

                      <div className="flex justify-between">

                        <span className="text-ink-secondary">Research Class</span>

                        <span className="text-ink font-mono">{govResponse.research_classification}</span>

                      </div>

                      <div className="flex justify-between">

                        <span className="text-ink-secondary">Evidence Types</span>

                        <div className="flex gap-1 flex-wrap justify-end">

                          {govResponse.evidence_classification?.evidence_types?.map((et) => (

                            <span key={et} className="text-[10px] px-1.5 py-0.5 rounded bg-accent/10 text-accent border border-accent/25">

                              {et}

                            </span>

                          ))}

                        </div>

                      </div>

                      <div className="text-ink-muted text-[10px] mt-2 leading-relaxed">

                        {govResponse.evidence_classification?.notes}

                      </div>

                    </div>

                  </div>

                )}

              </div>

            )}

          </>

        )}

        {/* Loading Skeleton */}
        {loading && (
          <div
            aria-label="Decoding Sanskrit concept"
            className="rounded-2xl border border-line-subtle bg-surface p-6 space-y-4 animate-pulse"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-2.5">
                <div className="h-9 w-36 rounded-xl bg-surface-muted" />
                <div className="h-5 w-28 rounded-lg bg-surface-muted" />
                <div className="h-3.5 w-44 rounded bg-surface-muted" />
              </div>
              <div className="h-6 w-28 rounded-full bg-surface-muted" />
            </div>
            <div className="h-20 w-full rounded-xl bg-surface-muted" />
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="h-24 rounded-xl bg-surface-muted" />
              <div className="h-24 rounded-xl bg-surface-muted" />
            </div>
          </div>
        )}

        {/* Empty state */}
        {!loading && !result && !error && (
          <div className="rounded-2xl border border-line-subtle glass-surface p-8 sm:p-12 text-center space-y-4 shadow-saas-sm">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600/15 via-cyan-500/15 to-violet-600/15 border border-blue-500/25 text-3xl text-accent-cyan font-semibold select-none">
              ॐ
            </div>
            <div className="space-y-1.5 max-w-lg mx-auto">
              <h2 className="text-base sm:text-lg font-semibold text-ink">
                Decode a canonical Sanskrit concept
              </h2>
              <p className="text-ink-secondary text-xs sm:text-sm leading-relaxed">
                Enter Devanagari script or IAST/ASCII transliteration above—or pick a starter term
                below—to inspect the 8-stage pipeline, semantic layers, knowledge graph, and source
                provenance.
              </p>
            </div>
          </div>
        )}

      </div>

    </div>

  );

};

export default SanskritDecoder;

