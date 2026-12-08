import React, { useState } from "react";
import {
  BookOpenCheck,
  Network,
  Mic,
  FileText,
} from "lucide-react";
import { Badge } from "../ui";

type PreviewTab = "mentor" | "sanskrit";

const PIPELINE_STEPS = [
  { label: "Śabda", value: "Word and meaning" },
  { label: "Dhātu", value: "Root analysis" },
  { label: "Vyākaraṇa", value: "Grammatical evidence" },
  { label: "Tattva", value: "Interpretation when supported" },
];

export const HeroInteractivePreview: React.FC = () => {
  const [activeTab, setActiveTab] = useState<PreviewTab>("mentor");

  return (
    <div className="relative w-full">
      {/* Subtle layered aurora backdrop glow */}
      <div
        aria-hidden="true"
        className="absolute -inset-4 rounded-3xl bg-gradient-to-tr from-blue-500/20 via-cyan-400/20 to-violet-500/20 blur-2xl"
      />

      <div className="relative rounded-2xl border border-line-subtle glass-surface shadow-saas-lg overflow-hidden">
        {/* Top Window Chrome + Interactive Mode Switch */}
        <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b border-line-subtle bg-surface-subtle/70">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-rose-400/80" />
            <span className="w-2.5 h-2.5 rounded-full bg-amber-400/80" />
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400/80" />
            <span className="ml-2 text-xs font-medium text-ink-muted">
              Illustrative product preview
            </span>
          </div>

          <div
            role="tablist"
            aria-label="Preview workspace mode"
            className="inline-flex items-center rounded-xl bg-surface/90 p-0.5 border border-line-subtle"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "mentor"}
              onClick={() => setActiveTab("mentor")}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium transition-all ${
                activeTab === "mentor"
                  ? "aurora-btn text-white shadow-saas-sm"
                  : "text-ink-secondary hover:text-ink"
              }`}
            >
              AI Guru Chat
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "sanskrit"}
              onClick={() => setActiveTab("sanskrit")}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium transition-all ${
                activeTab === "sanskrit"
                  ? "aurora-btn text-white shadow-saas-sm"
                  : "text-ink-secondary hover:text-ink"
              }`}
            >
              Sanskrit Studio
            </button>
          </div>
        </div>

        {/* Body */}
        {activeTab === "mentor" ? (
          <div className="p-5 space-y-4">
            {/* Active Guru Header */}
            <div className="flex items-center justify-between gap-3 pb-3 border-b border-line-subtle">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 text-white flex items-center justify-center font-semibold text-sm shadow-saas-sm">
                  ॐ
                </div>
                <div>
                  <div className="text-sm font-semibold text-ink">
                    Philosophy &amp; Ethics Mentor
                  </div>
                  <div className="text-xs text-ink-muted">
                    Example workspace layout
                  </div>
                </div>
              </div>
              <Badge variant="cyan" size="sm">
                Preview
              </Badge>
            </div>

            {/* Sample User Prompt */}
            <div className="flex justify-end">
              <div className="max-w-[85%] rounded-2xl rounded-tr-sm border border-blue-500/25 bg-gradient-to-br from-blue-600/12 via-cyan-500/12 to-violet-500/12 text-ink px-4 py-2.5 text-sm shadow-saas-sm">
                Compare Vedānta&apos;s view on{" "}
                <span className="font-semibold underline decoration-cyan-400">
                  Prajñā
                </span>{" "}
                with Socratic epistemology.
              </div>
            </div>

            {/* Sample AI Guru Response */}
            <div className="rounded-2xl rounded-tl-sm border border-line-subtle bg-surface/90 p-4 space-y-3">
              <p className="text-xs sm:text-sm text-ink leading-relaxed">
                This preview shows how an explanation and its source references
                appear together. Actual content comes from the selected Guru
                and the sources available for the conversation.
              </p>

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium px-2.5 py-1 rounded-lg bg-accent-soft border border-accent/25 text-accent">
                  <BookOpenCheck className="w-3.5 h-3.5 text-accent-cyan" />
                  Source references appear when available
                </span>
              </div>
            </div>

            {/* Composer Preview Strip */}
            <div className="composer-gradient-shell">
              <div className="flex items-center justify-between gap-2 rounded-[20px] bg-surface px-4 py-2.5 text-xs text-ink-muted">
                <span>Ask UniGuru anything...</span>
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-ink-secondary" />
                  <Mic className="w-4 h-4 text-accent-cyan" />
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="p-5 space-y-4">
            <div className="flex items-center justify-between gap-3 pb-3 border-b border-line-subtle">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xl font-bold text-ink">प्रज्ञा</span>
                  <span className="text-xs font-mono text-accent-cyan">
                    prajñā
                  </span>
                </div>
                <p className="text-xs text-ink-secondary mt-0.5">
                  Structured analysis preview
                </p>
              </div>
              <Badge variant="violet" size="sm">
                8-Stage Pipeline
              </Badge>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              {PIPELINE_STEPS.map((step) => (
                <div
                  key={step.label}
                  className="rounded-xl border border-line-subtle bg-surface/90 p-3"
                >
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-accent-cyan">
                    {step.label}
                  </div>
                  <div className="text-xs font-medium text-ink mt-1">
                    {step.value}
                  </div>
                </div>
              ))}
            </div>

            <div className="flex items-center justify-between rounded-xl border border-line-subtle bg-surface-subtle px-3.5 py-2.5">
              <div className="flex items-center gap-2 text-xs text-ink-secondary">
                <Network className="w-4 h-4 text-accent-violet" />
                <span>Illustrative view of source-backed concept links</span>
              </div>
              <span className="text-[11px] font-medium text-ink-muted">
                Source coverage varies
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
