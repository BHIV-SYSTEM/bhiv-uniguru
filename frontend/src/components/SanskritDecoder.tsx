import React, { useState, useCallback, useRef, useEffect, useId } from "react";
import { Link } from "react-router-dom";
import "./LearningTools.css";

import {
  ArrowLeft,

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

const RESULT_TABS = [
  { id: "pipeline", label: "Pipeline", icon: GitBranch },
  { id: "layers", label: "Knowledge Layers", icon: Layers },
  { id: "graph", label: "Knowledge Graph", icon: Network },
  { id: "provenance", label: "Provenance", icon: Shield },
] as const;

type ResultTab = (typeof RESULT_TABS)[number]["id"];



// ── Constants ─────────────────────────────────────────────────────────────────

const PIPELINE_STAGES = [

  { key: "śabda",            label: "Śabda",           desc: "Sound-form / phonetic identity" },

  { key: "dhātu",           label: "Dhātu",            desc: "Root verb / primary semantic seed" },

  { key: "vyākaraṇa",      label: "Vyākaraṇa",        desc: "Grammar & derivation (Pāṇini)" },

  { key: "nirukta",         label: "Nirukta",          desc: "Etymological interpretation (Yāska)" },

  { key: "bīja",            label: "Bīja",             desc: "Seed-syllable / acoustic form" },

  { key: "tattva",          label: "Tattva",           desc: "Cosmic principle / elemental reality" },

  { key: "śakti",           label: "Śakti",            desc: "Dynamic power / transformative force" },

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

    EVIDENCE_BACKED:                  { label: "Evidence Backed",   className: "bg-emerald-900/50 text-emerald-300 border-emerald-700/60" },

    NO_RETRIEVED_EVIDENCE:            { label: "No Retrieved Evidence",       className: "bg-gray-800/50 text-gray-400 border-gray-700/40" },

    NOT_ASSERTED:                     { label: "Not Asserted",      className: "bg-gray-800/30 text-gray-500 border-gray-800/40" },

    EXPLICITLY_MARKED_EXPERIMENTAL:   { label: "Experimental",      className: "bg-amber-900/40 text-amber-300 border-amber-700/40" },

    SOURCE_SCOPED:                    { label: "Source Scoped",     className: "bg-blue-900/50 text-blue-300 border-blue-700/40" },

    UNVERIFIED:                       { label: "Unverified",        className: "bg-red-900/30 text-red-400 border-red-800/40" },

    DERIVED:                          { label: "Derived",           className: "bg-purple-900/30 text-purple-400 border-purple-800/40" },

  };

  const config = map[status] ?? { label: status, className: "bg-gray-800/30 text-gray-500 border-gray-700/30" };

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
      <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-gray-900/20 border border-gray-800/30">
        <span className="decoder-muted text-xs capitalize">{layerKey.replace(/_/g, " ")}</span>
        <EvidenceBadge status={layer.status} />
      </div>
    );
  }
  const firstClaim = layer.claims[0];
  return (
    <div className="rounded-lg border border-gray-700/40 overflow-hidden">
      <button
        onClick={() => setOpen((p) => !p)}
        aria-expanded={open}
        className="flex min-h-11 w-full flex-wrap items-center justify-between gap-2 px-3 py-2.5 text-left focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-purple-300 bg-gray-900/40 hover:bg-gray-800/60 transition-colors"
        id={`layer-${layerKey}`}
      >
        <div className="flex items-center gap-2">
          {open ? (
            <ChevronDown size={12} className="text-gray-400 flex-shrink-0" />
          ) : (
            <ChevronRight size={12} className="text-gray-400 flex-shrink-0" />
          )}
          <span className="text-gray-200 text-xs font-medium capitalize">
            {layerKey.replace(/_/g, " ")}
          </span>
        </div>
        <EvidenceBadge status={layer.status} />
      </button>

      {open && (

        <div className="px-4 py-3 bg-gray-950/60 space-y-2 border-t border-gray-800/40">

          {/* Panini grammar enrichment */}

          {layer.panini_grammar?.panini_sutras?.length ? (

            <div className="mb-2 p-2 rounded bg-purple-950/40 border border-purple-800/30">

              <div className="text-purple-300 text-[10px] font-semibold mb-1">

                Pāṇini Sūtras ({layer.panini_grammar.panini_sutras.length})

              </div>

              {layer.panini_grammar.panini_sutras.map((s, i) => (

                <div key={i} className="text-gray-300 text-xs mb-1">

                  <span className="text-purple-400 font-mono">{s.sutra_number}</span>{" "}

                  <span>{s.sutra_text}</span>{" "}

                  {s.gloss && <span className="decoder-muted">— {s.gloss}</span>}

                </div>

              ))}

            </div>

          ) : null}



          {/* Acoustic phonetics enrichment */}

          {layer.acoustic_phonetics?.claims?.length ? (

            <div className="mb-2 p-2 rounded bg-teal-950/40 border border-teal-800/30">

              <div className="text-teal-300 text-[10px] font-semibold mb-1">Śikṣā Acoustic Phonetics</div>

              {layer.acoustic_phonetics.claims.map((c, i) => {

                const v = c.value as Record<string, string | undefined>;

                return (

                  <div key={i} className="text-gray-300 text-xs grid grid-cols-2 gap-1">

                    {v.iast && <span>IAST: <span className="font-mono text-teal-300">{v.iast}</span></span>}

                    {v.ipa && <span>IPA: <span className="font-mono text-teal-300">{v.ipa}</span></span>}

                    {v.varna_class && <span>Class: <span className="text-gray-400">{v.varna_class}</span></span>}

                    {v.sthana && <span>Sthāna: <span className="text-gray-400">{v.sthana}</span></span>}

                  </div>

                );

              })}

            </div>

          ) : null}



          {/* Darshana matrix */}

          {layer.darshana_matrix && Object.keys(layer.darshana_matrix).length > 0 && (

            <div className="mb-2 space-y-1">

              {Object.entries(layer.darshana_matrix).map(([trad, entry]) => (

                <div key={trad} className="p-2 rounded bg-indigo-950/30 border border-indigo-800/20">

                  <div className="text-indigo-300 text-[10px] font-semibold capitalize mb-0.5">{trad}</div>

                  <div className="text-gray-300 text-xs">{entry.position}</div>

                </div>

              ))}

            </div>

          )}



          {/* Regular claims */}

          {layer.claims.map((claim, i) => (

            <div key={i} className="text-gray-300 text-xs leading-relaxed">

              {typeof claim.value === "string"

                ? claim.value

                : Array.isArray(claim.value)

                ? (claim.value as string[]).join(", ")

                : JSON.stringify(claim.value)}

            </div>

          ))}



          {/* Provenance */}

          {firstClaim?.provenance?.[0] && (

            <div className="mt-2 flex items-start gap-1.5 text-[10px] decoder-muted">

              <Shield size={10} className="mt-0.5 flex-shrink-0 decoder-muted" />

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

  const [activeTab, setActiveTab] = useState<ResultTab>("pipeline");
  const tabsId = useId();

  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    const last = RESULT_TABS.length - 1;
    let next: number;
    switch (event.key) {
      case "ArrowLeft": next = index === 0 ? last : index - 1; break;
      case "ArrowRight": next = index === last ? 0 : index + 1; break;
      case "Home": next = 0; break;
      case "End": next = last; break;
      default: return;
    }
    event.preventDefault();
    setActiveTab(RESULT_TABS[next].id);
    event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus();
  };

  const panelProps = (tab: ResultTab) => ({
    role: "tabpanel",
    id: `${tabsId}-panel-${tab}`,
    "aria-labelledby": `${tabsId}-tab-${tab}`,
    hidden: activeTab !== tab,
    tabIndex: 0,
    className: "decoder-panel",
  });

  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set(["Core Linguistic"]));

  const [healthStatus, setHealthStatus] = useState<"unknown" | "online" | "offline">("unknown");

  const inputRef = useRef<HTMLInputElement>(null);



  // Health check on mount

  useEffect(() => {

    checkDecoderHealth().then(({ online }) => {

      setHealthStatus(online ? "online" : "offline");

    });

  }, []);



  const handleDecode = useCallback(async (q?: string) => {

    const finalQuery = (q ?? query).trim();

    if (!finalQuery) return;

    setQuery(finalQuery);

    setLoading(true);

    setError(null);

    setResult(null);

    setActiveTab("pipeline");

    try {

      const res = await decodeSanskritConcept(finalQuery);

      setResult(res);

    } catch (err: unknown) {

      const message =

        err instanceof Error

          ? err.message

          : "Unable to reach the Sanskrit decoder runtime. Ensure the backend is running on port 8001.";

      setError(message);

    } finally {

      setLoading(false);

    }

  }, [query]);



  const handleKeyDown = (e: React.KeyboardEvent) => {

    if (e.key === "Enter") handleDecode();

  };



  const toggleGroup = (group: string) => {

    setExpandedGroups((prev) => {

      const next = new Set(prev);

      next.has(group) ? next.delete(group) : next.add(group);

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

    <main className="learning-tools decoder-workspace" lang="en">
      <div className="learning-tools__frame">
        <Link to="/tools" className="ui-button ui-button--ghost learning-tools__back">
          <ArrowLeft size={17} aria-hidden="true" /> Back to Tools
        </Link>
        <header className="decoder-heading">
          <div>
            <h1>Sanskrit Knowledge Decoder</h1>
            <p>Trace a Sanskrit concept from Śabda and Dhātu through Vyākaraṇa, Nirukta,
              Bīja, Tattva, and Śakti to functional meaning.</p>
            <p className="decoder-heading__credit">
              UniGuru Native Civilizational Intelligence Engine · Isha Singh · Sprint 2026
            </p>
          </div>
          <div className="decoder-runtime" data-status={healthStatus}>
            <span>Decoder runtime</span>
            <p role="status">
              <span className="decoder-runtime__dot" aria-hidden="true" />
              {healthStatus === "online" ? "Runtime health check passed" :
                healthStatus === "offline" ? "Runtime unreachable" : "Checking runtime…"}
            </p>
          </div>
        </header>
      </div>
      <div className="learning-tools__frame decoder-workspace__body">
        <section className="ui-card decoder-query" aria-labelledby="decoder-query-title">
          <h2 id="decoder-query-title">Decode a concept</h2>
          <label htmlFor="sanskrit-decoder-query">Sanskrit concept</label>
          <p id="sanskrit-decoder-help" className="decoder-query__hint">
            Enter Devanagari or a transliteration, or choose an example to decode it.
          </p>
          <div className="decoder-query__controls">
            <div className="relative min-w-0 flex-1">
              <Search
                size={16}
                className="absolute left-3.5 top-1/2 -translate-y-1/2 decoder-muted"
              />
              <input
                ref={inputRef}
                id="sanskrit-decoder-query"
                aria-label="Sanskrit concept"
                aria-describedby="sanskrit-decoder-help"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="e.g. dharma or धर्म"
                className="ui-input decoder-query__input"
                autoComplete="off"
                spellCheck={false}
              />
            </div>
            <button
              id="sanskrit-decode-btn"
              onClick={() => handleDecode()}
              disabled={loading || !query.trim()}
              className="ui-button ui-button--primary decoder-query__submit"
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
          <div className="decoder-query__options">
            {SUGGESTED_CONCEPTS.map((c) => (
              <button
                key={c}
                id={`suggest-${c}`}
                onClick={() => handleDecode(c)}
                className="decoder-chip"
                lang="sa-Latn"
              >
                {c}
              </button>
            ))}
          </div>
        </section>
        <div role="status" className="sr-only">{loading ? "Decoding Sanskrit concept…" : ""}</div>
        {loading && (
          <p className="decoder-state decoder-state--pending" aria-hidden="true">
            <RefreshCw size={17} className="animate-spin" />
            Decoding Sanskrit concept…
          </p>
        )}

        {/* Error */}

        {error && (

          <div role="alert" className="decoder-state decoder-state--error">

            <AlertCircle size={16} className="text-red-400 flex-shrink-0 mt-0.5" />

            <div className="min-w-0 text-sm text-red-300">

              <div className="font-semibold mb-0.5">Decoder Error</div>

              <div className="text-red-200 text-sm">{error}</div>

              <div className="text-gray-300 text-xs mt-1">Runtime URL: {RUNTIME_API_BASE}</div>

            </div>

          </div>

        )}



        {/* Not Found */}

        {isNotFound && (

          <div role="status" className="decoder-state">

            <Info size={16} className="text-gray-400 flex-shrink-0 mt-0.5" />

            <div>

              <div className="text-gray-300 font-semibold text-sm mb-0.5">No Canonical Record Found</div>

              <div className="text-gray-300 text-sm">

                "{query}" did not match any canonical Sanskrit lexical record in the

                UniGuru registry. Try the Devanagari script form or a transliteration

                variant.

              </div>

            </div>

          </div>

        )}



        {/* ── Results ──────────────────────────────────────────────────────── */}

        {concept && (


            <div className="ui-card decoder-summary">

              <div className="flex items-start justify-between gap-4 flex-wrap">

                <div>

                  <div className="decoder-summary__concept" lang="sa">

                    {concept.sanskrit}

                  </div>

                  <div className="text-gray-300 text-lg font-semibold">

                    {concept.transliteration}

                  </div>

                  <div className="decoder-muted text-sm mt-0.5 font-mono">

                    {concept.concept_id}

                  </div>

                </div>

                <div className="flex min-w-0 flex-col items-start gap-2">

                  {govResponse?.evidence_classification?.classification ? (
                    <EvidenceBadge status={govResponse.evidence_classification.classification} />
                  ) : (
                    <span className="text-xs text-gray-300">Evidence classification not supplied</span>
                  )}

                  {result?.replay?.replay_safe && (

                    <div className="flex items-center gap-1 text-xs text-emerald-400">

                      <CheckCircle2 size={11} />

                      Replay Safe

                    </div>

                  )}

                  {civilizational?.coverage && (

                    <div className="text-xs decoder-muted">

                      Coverage:{" "}

                      <span className="text-purple-400 font-semibold">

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

                <div className="mt-4 p-3 rounded-xl bg-black/40 border border-gray-800/60">

                  <div className="decoder-muted text-xs mb-1 uppercase tracking-wider">

                    Functional Meaning

                  </div>

                  <div className="text-gray-200 text-sm leading-relaxed">

                    {concept.functional_meaning}

                  </div>

                </div>

              )}



              {/* Related concepts */}

              {concept.related_concepts?.length > 0 && (

                <div className="mt-3 flex flex-wrap gap-2">

                  {concept.related_concepts.map((rc) => (

                    <button

                      key={rc}

                      onClick={() => handleDecode(rc)}

                      className="decoder-chip"

                    >

                      {rc}

                    </button>

                  ))}

                </div>

              )}

            </div>
        )}

        {result && (
          <>
            <div
              role="tablist"
              aria-label="Decoder results"
              className="decoder-tabs"
            >
              {RESULT_TABS.map(({ id, label, icon: Icon }, index) => (
                <button
                  key={id}
                  id={`${tabsId}-tab-${id}`}
                  type="button"
                  role="tab"
                  aria-selected={activeTab === id}
                  aria-controls={`${tabsId}-panel-${id}`}
                  tabIndex={activeTab === id ? 0 : -1}
                  onClick={() => setActiveTab(id)}
                  onKeyDown={(event) => handleTabKeyDown(event, index)}
                  className="decoder-tabs__tab"
                >
                  <Icon size={14} aria-hidden="true" className="shrink-0" />
                  {label}
                </button>
              ))}
            </div>

            <div {...panelProps("pipeline")}>
              {activeTab === "pipeline" && (pipeline.length > 0 || concept ? (
              <div className="space-y-2">

                <div className="decoder-muted text-xs mb-3">

                  Canonical decoder pipeline

                </div>

                {PIPELINE_STAGES.map((def, idx) => {

                  const stage = pipeline.find((p: PipelineStage) => p.stage === def.key);

                  const value = stage?.value ?? concept?.[def.key.replace(/[āīū]/g, (c) =>

                    c === "ā" ? "a" : c === "ī" ? "i" : "u"

                  ) as keyof NonNullable<typeof concept>] as string | null;

                  return (

                    <div

                      key={def.key}

                      className="flex items-start gap-3 p-4 rounded-xl bg-gray-900/40 border border-gray-800/40 hover:border-purple-800/40 transition-all"

                    >

                      {/* Step indicator */}

                      <div className="flex flex-col items-center">

                        <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold border-2 ${

                          value

                            ? "bg-purple-900 border-purple-600 text-purple-200"

                            : "bg-gray-900 border-gray-700 text-gray-600"

                        }`}>

                          {idx + 1}

                        </div>

                        {idx < PIPELINE_STAGES.length - 1 && (

                          <div className="w-px h-4 bg-gray-800 mt-1" />

                        )}

                      </div>

                      <div className="flex-1 min-w-0">

                        <div className="flex items-center gap-2 mb-0.5">

                          <span className="text-purple-300 font-semibold text-sm">{def.label}</span>

                          {value ? (

                            <CheckCircle2 size={11} className="text-emerald-400" />

                          ) : (

                            <Circle size={11} className="decoder-muted" />

                          )}

                        </div>

                        <div className="decoder-muted text-xs mb-1.5">{def.desc}</div>

                        {value ? (

                          <div className="text-gray-200 text-sm leading-relaxed">{value}</div>

                        ) : (

                          <div className="decoder-muted text-xs italic">Not asserted in source record</div>

                        )}

                        {stage?.lineage && (

                          <div className="mt-1.5 text-[10px] decoder-muted font-mono">

                            ↳ {stage.lineage.source_path}

                          </div>

                        )}

                      </div>

                    </div>

                  );

                })}

              </div>
              ) : (
                <p className="text-sm text-gray-300">This response did not include pipeline stages.</p>
              ))}
            </div>

            <div {...panelProps("layers")}>
              {activeTab === "layers" && (civilizational ? (
              <div className="space-y-3">

                {civilizational.coverage?.evidence_backed_layers === 0 && (
                    <p className="text-sm text-gray-300">The runtime reported zero evidence-backed layers.</p>
                  )}
                  {KNOWLEDGE_LAYER_GROUPS.map(({ group, icon: Icon, layers }) => {

                  const hasEvidence = layers.some(

                    (k) => civilizational.layers[k]?.status === "EVIDENCE_BACKED"

                  );

                  return (

                    <div key={group} className="rounded-xl border border-gray-800/50 overflow-hidden">

                      <button

                        id={`group-${group.toLowerCase().replace(/\s+/g, "-")}`}

                        onClick={() => toggleGroup(group)}
                        aria-expanded={expandedGroups.has(group)}

                        className="flex min-h-11 w-full items-center justify-between gap-2 px-4 py-3 text-left focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-purple-300 bg-gray-900/60 hover:bg-gray-800/60 transition-colors"

                      >

                        <div className="flex items-center gap-2">

                          <Icon size={14} className="text-purple-400" />

                          <span className="text-sm font-semibold text-gray-200">{group}</span>

                          {hasEvidence && (

                            <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-emerald-950/50 text-emerald-400 border border-emerald-800/40">

                              Evidence Available

                            </span>

                          )}

                        </div>

                        {expandedGroups.has(group) ? (

                          <ChevronDown size={14} className="decoder-muted" />

                        ) : (

                          <ChevronRight size={14} className="decoder-muted" />

                        )}

                      </button>

                      {expandedGroups.has(group) && (

                        <div className="p-3 space-y-1.5 bg-black/20">

                          {layers.map((layerKey) => {

                            const layer = civilizational.layers[layerKey];

                            if (!layer) return (

                              <div key={layerKey} className="flex items-center justify-between px-3 py-1.5 rounded-lg bg-gray-900/20 border border-gray-800/20">

                                <span className="decoder-muted text-xs capitalize">{layerKey.replace(/_/g, " ")}</span>

                                <span className="decoder-muted text-[10px]">—</span>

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

                  <div className="rounded-xl border border-gray-800/50 overflow-hidden">

                    <div className="px-4 py-3 bg-gray-900/60">

                      <div className="flex items-center gap-2">

                        <GitBranch size={14} className="text-purple-400" />

                        <span className="text-sm font-semibold text-gray-200">Cross-Text Synthesis</span>

                      </div>

                    </div>

                    <div className="p-3 space-y-1.5 bg-black/20">

                      {result.decoder_result.cross_references.map((xr, i) => (

                        <div key={i} className="flex items-start gap-2 px-3 py-2 rounded-lg bg-gray-900/30 border border-gray-800/30">

                          <ChevronRight size={12} className="text-purple-500 mt-0.5 flex-shrink-0" />

                          <div>

                            <button

                              onClick={() => handleDecode(xr.target)}

                              className="text-purple-300 text-xs font-medium hover:text-purple-200 transition-colors"

                            >

                              {xr.target}

                            </button>

                            <div className="decoder-muted text-xs mt-0.5">{xr.claim}</div>

                          </div>

                          <EvidenceBadge status={xr.classification} />

                        </div>

                      ))}

                    </div>

                  </div>

                )}

              </div>
              ) : (
                <p className="text-sm text-gray-300">This response did not include knowledge layers.</p>
              ))}
            </div>

            <div {...panelProps("graph")}>
              {activeTab === "graph" && (graph ? (
              <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">

                  <div className="decoder-muted text-xs">

                    {graph.metadata.node_count} nodes · {graph.metadata.edge_count} edges ·{" "}

                    <span className="text-purple-400">Civilizational Knowledge Graph V3</span>

                  </div>

                  <div className={`flex items-center gap-1 text-xs ${

                    graph.metadata.consistency_valid ? "text-emerald-400" : "text-red-400"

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

                <div className="decoder-identifier">

                  graph_id: {graph.graph_id} · snapshot_hash:{" "}

                  {graph.metadata.source_snapshot_hash}

                </div>

              </div>
              ) : (
                <p className="text-sm text-gray-300">This response did not include a knowledge graph.</p>
              ))}
            </div>

            <div {...panelProps("provenance")}>
              {activeTab === "provenance" && (
              <div className="space-y-4">
                {provenance ? (
                <div className={`flex items-center gap-2 px-4 py-2.5 rounded-xl border text-sm ${

                  provenance.replay_safe

                    ? "bg-emerald-950/30 border-emerald-800/40 text-emerald-300"

                    : "bg-red-950/30 border-red-800/40 text-red-300"

                }`}>

                  {provenance.replay_safe ? (

                    <CheckCircle2 size={14} />

                  ) : (

                    <AlertCircle size={14} />

                  )}

                  <span>

                    {provenance.replay_safe

                      ? "Runtime reports this execution as replay-safe"

                      : "Replay safety flag NOT set"}

                  </span>

                </div>
                ) : (
                  <p className="text-sm text-gray-300">This response did not include decoder provenance.</p>
                )}



                {/* Metadata */}

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">

                  {[

                    { label: "Registry Version", value: provenance?.registry_version },

                    { label: "Schema Version", value: provenance?.schema_version ?? result.schema_version },

                    { label: "Concept ID", value: provenance?.lineage?.concept_id },

                    { label: "Trace ID", value: result?.trace_id },

                    { label: "Response Hash", value: result.response_hash },

                    { label: "Replay Key", value: result.replay?.replay_key },
                    { label: "Replay Safe", value: typeof result.replay?.replay_safe === "boolean" ? String(result.replay.replay_safe) : undefined },

                  ].map(({ label, value }) => (

                    <div key={label} className="p-3 rounded-lg bg-gray-900/40 border border-gray-800/40">

                      <div className="decoder-muted text-[10px] uppercase tracking-wider mb-0.5">{label}</div>

                      <div className="decoder-identifier">{value ?? "—"}</div>

                    </div>

                  ))}

                </div>



                {/* Source documents */}

                {provenance && (
                <div>

                  <div className="decoder-muted text-xs mb-2 uppercase tracking-wider">Source Documents</div>

                  <div className="space-y-2">

                    {!provenance.source_documents?.length && (
                      <p className="text-sm text-gray-300">No source documents were supplied.</p>
                    )}
                    {provenance.source_documents?.map((doc, i) => (

                      <div key={i} className="p-3 rounded-lg bg-gray-900/40 border border-gray-800/40">

                        <div className="flex items-center gap-2 mb-1">

                          <Shield size={11} className="text-purple-400" />

                          <span className="text-purple-300 text-xs font-mono">{doc.source_path}</span>

                        </div>

                        <div className="grid grid-cols-2 gap-x-4 text-[10px] decoder-muted">

                          <span>Source: <span className="text-gray-400">{doc.source}</span></span>

                          <span>Evidence: <span className="text-gray-400">{doc.evidence_type}</span></span>

                          <span className="col-span-2 decoder-identifier">

                            hash: {doc.content_hash}

                          </span>

                        </div>

                      </div>

                    ))}

                  </div>

                </div>
                )}



                {/* Lineage path */}

                {provenance?.lineage?.source_path && (

                  <div className="p-3 rounded-lg bg-purple-950/20 border border-purple-800/30">

                    <div className="decoder-muted text-[10px] uppercase tracking-wider mb-1">

                      Knowledge Lineage

                    </div>

                    <div className="font-mono text-purple-300 text-xs">

                      {provenance.lineage.source_path}

                    </div>

                    <div className="decoder-identifier mt-1">

                      hash: {provenance.lineage.content_hash}

                    </div>

                  </div>

                )}



                {/* Governance */}

                {govResponse && (

                  <div className="p-4 rounded-xl bg-gray-900/40 border border-gray-800/40">

                    <div className="decoder-muted text-xs uppercase tracking-wider mb-2">

                      Governance State

                    </div>

                    <div className="space-y-1.5 text-xs">

                      <div className="flex flex-wrap justify-between gap-2">

                        <span className="decoder-muted">Governance</span>

                        <span className="text-gray-300 font-mono">{govResponse.governance_state}</span>

                      </div>

                      <div className="flex flex-wrap justify-between gap-2">

                        <span className="decoder-muted">Research Class</span>

                        <span className="text-gray-300 font-mono">{govResponse.research_classification}</span>

                      </div>

                      <div className="flex flex-wrap justify-between gap-2">

                        <span className="decoder-muted">Evidence Types</span>

                        <div className="flex gap-1 flex-wrap justify-end">

                          {govResponse.evidence_classification?.evidence_types?.map((et) => (

                            <span key={et} className="text-[10px] px-1.5 py-0.5 rounded bg-purple-950/50 text-purple-400 border border-purple-800/30">

                              {et}

                            </span>

                          ))}

                        </div>

                      </div>

                      <div className="decoder-muted text-[10px] mt-2 leading-relaxed">

                        {govResponse.evidence_classification?.notes}

                      </div>

                    </div>

                  </div>

                )}

              </div>

              )}
            </div>

          </>

        )}



        {/* Empty state */}

        {!loading && !result && !error && (

          <div className="decoder-state decoder-state--idle">

            <div className="decoder-state__emblem" lang="sa" aria-hidden="true">ॐ</div>

            <h2>Start with a Sanskrit concept</h2>

            <div className="decoder-state__description">

              The decoder exposes Śabda, Dhātu, Vyākaraṇa, Nirukta, Bīja, Tattva, Śakti,

              35 knowledge layers, and the civilizational knowledge graph,

              with source and provenance details when supplied.

            </div>

          </div>

        )}

      </div>

    </main>

  );

};



export default SanskritDecoder;
