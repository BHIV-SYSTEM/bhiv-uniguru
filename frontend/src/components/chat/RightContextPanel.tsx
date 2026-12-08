import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  BookOpen,
  ChevronRight,
  FileSearch,
  GraduationCap,
  Languages,
  MessageSquare,
  PanelRightClose,
  Sparkles,
  X,
} from "lucide-react";
import guruLogo from "../../assets/guru.png";
import SafeImage from "../SafeImage";
import { Badge, Button, Drawer } from "../ui";

export interface ContextChunk {
  index: number;
  file: string;
  score: number;
  content: string;
}

export interface StructuredCitation {
  source?: string;
  slide_number?: number;
  page?: number;
  sheet_name?: string;
  heading_context?: string;
  section?: string;
}

interface GuruInfo {
  id: string;
  name: string;
  subject: string;
  description: string;
}

interface TraversalHop {
  node?: string;
}

interface RightContextMetadata {
  multi_hop_traversal?: {
    paths?: TraversalHop[][];
  };
  semantic_memory?: {
    event?: {
      entities_touched?: string[];
    };
  };
  [key: string]: unknown;
}

interface RightContextPanelProps {
  isOpen: boolean;
  onClose: () => void;
  selectedGuru: GuruInfo | null;
  chatTitle: string | null;
  messageCount: number;
  chunks: ContextChunk[];
  citations: StructuredCitation[];
  metadata?: RightContextMetadata;
  onSuggestedQuestion: (prompt: string) => void;
}

const ContextPanelContent: React.FC<
  Omit<RightContextPanelProps, "isOpen">
> = ({
  onClose,
  selectedGuru,
  chatTitle,
  messageCount,
  chunks,
  citations,
  metadata,
  onSuggestedQuestion,
}) => {
  const navigate = useNavigate();
  const [activeChunk, setActiveChunk] = useState<ContextChunk | null>(null);

  const traversalNodes: string[] = Array.isArray(
    metadata?.multi_hop_traversal?.paths?.[0]
  )
    ? metadata.multi_hop_traversal.paths[0]
        .map((hop) => hop?.node)
        .filter((node): node is string => Boolean(node))
    : [];

  const touchedEntities: string[] = Array.isArray(
    metadata?.semantic_memory?.event?.entities_touched
  )
    ? metadata!.semantic_memory.event.entities_touched.filter(Boolean)
    : [];

  const quickFollowUps = selectedGuru
    ? [
        `Summarize the key takeaways from our discussion in ${selectedGuru.subject}.`,
        `Give me a concrete real-world example of this concept.`,
        `Create 3 practice questions to test my understanding.`,
      ]
    : [];

  return (
    <div className="flex flex-col h-full glass-sidebar text-ink">
      {/* Header */}
      <div className="relative flex items-center justify-between px-4 py-3 shrink-0">
        <span
          aria-hidden="true"
          className="aurora-hairline absolute inset-x-0 bottom-0 pointer-events-none"
        />
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-600/20 to-cyan-500/20 border border-cyan-500/30 flex items-center justify-center shrink-0">
            <BookOpen className="w-3.5 h-3.5 text-accent-cyan" />
          </div>
          <h2 className="text-sm font-semibold text-ink truncate">
            Source &amp; Context
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close learning context panel"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-ink-muted hover:text-ink hover:bg-surface-muted transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <PanelRightClose className="w-4 h-4 hidden xl:block" />
          <X className="w-4 h-4 xl:hidden" />
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-5 sidebar-scroll">
        {/* Current Guru Information */}
        <section className="space-y-2">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            Current Guru
          </h3>
          {selectedGuru ? (
            <div className="rounded-xl border border-cyan-500/25 bg-gradient-to-br from-blue-500/10 via-cyan-500/8 to-violet-500/10 p-3.5 space-y-2 shadow-saas-sm">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 flex items-center justify-center shrink-0 shadow-saas-sm">
                  <SafeImage
                    src={guruLogo}
                    alt={selectedGuru.name}
                    fallbackType="guru"
                    className="w-5 h-5 object-contain brightness-0 invert"
                  />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-ink truncate">
                      {selectedGuru.name}
                    </span>
                    <Badge variant="success" size="sm" dot>
                      Active
                    </Badge>
                  </div>
                  <p className="text-xs font-medium text-accent-cyan truncate">
                    {selectedGuru.subject}
                  </p>
                </div>
              </div>
              {selectedGuru.description && (
                <p className="text-xs text-ink-secondary leading-relaxed">
                  {selectedGuru.description}
                </p>
              )}
            </div>
          ) : (
            <p className="text-xs text-ink-muted rounded-xl border border-dashed border-line-subtle p-3">
              No Guru selected yet. Choose or create a Guru in the sidebar.
            </p>
          )}
        </section>

        {/* Session Activity (real counts only) */}
        <section className="space-y-2">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            Session Overview
          </h3>
          <div className="grid grid-cols-2 gap-2.5">
            <div className="rounded-xl border border-cyan-500/20 bg-gradient-to-br from-blue-500/[0.07] to-cyan-500/[0.08] p-3">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-accent-cyan">
                <MessageSquare className="w-3.5 h-3.5" />
                <span>Messages</span>
              </div>
              <div className="text-lg font-bold text-ink mt-1">
                {messageCount}
              </div>
            </div>
            <div className="rounded-xl border border-violet-500/20 bg-gradient-to-br from-violet-500/[0.07] to-fuchsia-500/[0.06] p-3">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-accent-violet">
                <FileSearch className="w-3.5 h-3.5" />
                <span>Sources</span>
              </div>
              <div className="text-lg font-bold text-ink mt-1">
                {chunks.length + citations.length}
              </div>
            </div>
          </div>
          {chatTitle && (
            <div className="text-xs text-ink-secondary px-1 truncate">
              Active thread: <span className="font-medium text-ink">{chatTitle}</span>
            </div>
          )}
        </section>

        {/* Sources & Citations */}
        <section className="space-y-2.5">
          <div className="flex items-center justify-between">
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Sources &amp; Citations
            </h3>
            {(chunks.length > 0 || citations.length > 0) && (
              <Badge variant="accent" size="sm">
                {chunks.length || citations.length} retrieved
              </Badge>
            )}
          </div>

          {activeChunk ? (
            <div className="rounded-xl border border-accent/40 bg-surface-muted/60 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-ink truncate">
                  Chunk {activeChunk.index} · {activeChunk.file || "Document"}
                </span>
                <button
                  type="button"
                  onClick={() => setActiveChunk(null)}
                  className="text-xs font-medium text-accent hover:underline shrink-0"
                >
                  Back
                </button>
              </div>
              <div className="text-[11px] font-mono text-ink-muted">
                Relevance score:{" "}
                {activeChunk.score ? activeChunk.score.toFixed(4) : "N/A"}
              </div>
              <div className="text-xs text-ink-secondary leading-relaxed whitespace-pre-wrap max-h-64 overflow-y-auto pr-1">
                {activeChunk.content}
              </div>
            </div>
          ) : chunks.length === 0 && citations.length === 0 ? (
            <div className="rounded-xl border border-dashed border-line-subtle p-3.5 text-xs text-ink-muted leading-relaxed">
              No retrieved document chunks for this message yet. Attach a PDF,
              document, or ask a knowledge-base question to inspect cited
              sources here.
            </div>
          ) : (
            <div className="space-y-2">
              {citations.map((cit, idx) => (
                <div
                  key={`cit-${idx}`}
                  className="rounded-xl border border-line-subtle bg-surface-muted/40 px-3 py-2 text-xs"
                >
                  <div className="font-medium text-ink truncate">
                    {cit.source || "Cited Source"}
                  </div>
                  <div className="text-[11px] text-ink-muted mt-0.5">
                    {cit.slide_number
                      ? `Slide ${cit.slide_number}`
                      : cit.page
                        ? `Page ${cit.page}`
                        : ""}
                    {cit.sheet_name ? ` · ${cit.sheet_name}` : ""}
                    {cit.heading_context || cit.section
                      ? ` · ${cit.heading_context || cit.section}`
                      : ""}
                  </div>
                </div>
              ))}

              {chunks.map((chunk, idx) => (
                <button
                  key={`chunk-${idx}`}
                  type="button"
                  onClick={() => setActiveChunk(chunk)}
                  className="w-full text-left rounded-xl border border-line-subtle bg-surface hover:bg-surface-muted/70 hover:border-accent/40 p-3 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-accent truncate">
                      Chunk {chunk.index} · {chunk.file || "Source"}
                    </span>
                    <ChevronRight className="w-3.5 h-3.5 text-ink-muted shrink-0" />
                  </div>
                  <div className="text-[11px] text-ink-muted mt-0.5">
                    Score: {chunk.score ? chunk.score.toFixed(4) : "N/A"}
                  </div>
                  {typeof chunk.score === "number" && chunk.score > 0 && (
                    <div className="w-full h-1 rounded-full bg-surface-muted overflow-hidden mt-1.5">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-blue-600 via-cyan-400 to-teal-400"
                        style={{ width: `${Math.min(100, Math.max(8, chunk.score * 100))}%` }}
                      />
                    </div>
                  )}
                  <p className="text-xs text-ink-secondary line-clamp-2 mt-1.5">
                    {chunk.content}
                  </p>
                </button>
              ))}
            </div>
          )}
        </section>

        {/* Related Concepts (only when metadata provides real entities/paths) */}
        {(traversalNodes.length > 0 || touchedEntities.length > 0) && (
          <section className="space-y-2">
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Related Concepts
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {Array.from(new Set([...traversalNodes, ...touchedEntities]))
                .slice(0, 10)
                .map((concept) => (
                  <button
                    key={concept}
                    type="button"
                    onClick={() =>
                      onSuggestedQuestion(`Explain the concept of "${concept}" in detail.`)
                    }
                    className="px-2.5 py-1 rounded-full border border-violet-500/25 bg-violet-500/10 hover:border-cyan-500/45 text-xs text-violet-700 dark:text-violet-300 hover:text-ink transition-colors"
                  >
                    {concept}
                  </button>
                ))}
            </div>
          </section>
        )}

        {/* Quick Follow-Up Prompts */}
        {quickFollowUps.length > 0 && (
          <section className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                Next Steps
              </h3>
              <GraduationCap className="w-3.5 h-3.5 text-accent-cyan" />
            </div>
            <div className="space-y-1.5">
              {quickFollowUps.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => onSuggestedQuestion(q)}
                  className="group w-full text-left rounded-xl border border-line-subtle bg-surface/80 hover:bg-surface hover:border-cyan-500/40 px-3 py-2.5 text-xs text-ink-secondary hover:text-ink transition-all flex items-start gap-2"
                >
                  <Sparkles className="w-3.5 h-3.5 text-accent-cyan shrink-0 mt-0.5 group-hover:scale-110 transition-transform" />
                  <span className="leading-snug flex-1">{q}</span>
                  <ChevronRight className="w-3.5 h-3.5 text-ink-muted opacity-60 group-hover:translate-x-0.5 group-hover:text-accent transition-all shrink-0 mt-0.5" />
                </button>
              ))}
            </div>
          </section>
        )}

        {/* Sanskrit Studio Shortcut */}
        <section className="pt-2 border-t border-line-subtle">
          <Button
            variant="outline"
            size="sm"
            fullWidth
            leftIcon={<Languages className="w-3.5 h-3.5 text-accent" />}
            onClick={() => navigate("/sanskrit-decoder")}
          >
            Open Sanskrit Knowledge Decoder
          </Button>
        </section>
      </div>
    </div>
  );
};

export const RightContextPanel: React.FC<RightContextPanelProps> = (props) => {
  if (!props.isOpen) return null;

  return (
    <>
      {/* Desktop persistent right panel */}
      <aside
        aria-label="Contextual learning panel"
        className="hidden xl:flex xl:w-[320px] 2xl:w-[340px] shrink-0 border-l border-line-subtle h-full overflow-hidden"
      >
        <div className="w-full h-full">
          <ContextPanelContent {...props} />
        </div>
      </aside>

      {/* Mobile / Tablet / Laptop Drawer */}
      <div className="xl:hidden">
        <Drawer
          isOpen={props.isOpen}
          onClose={props.onClose}
          side="right"
          size="md"
          title="Learning Context"
          showCloseButton={true}
        >
          <div className="-m-5 h-[calc(100%+2.5rem)]">
            <ContextPanelContent {...props} />
          </div>
        </Drawer>
      </div>
    </>
  );
};
