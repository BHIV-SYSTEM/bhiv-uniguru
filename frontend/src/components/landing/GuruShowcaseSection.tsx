import React, { useState } from "react";
import { ArrowUpRight, GraduationCap } from "lucide-react";
import { Badge, Button, Card } from "../ui";

interface GuruPresetPreview {
  id: string;
  role: string;
  subject: string;
  tagline: string;
  sampleQuestion: string;
  approach: string;
  gradient: string;
}

const GURU_ARCHETYPES: GuruPresetPreview[] = [
  {
    id: "math",
    role: "Mathematics Acharya",
    subject: "Calculus, Linear Algebra & Proofs",
    tagline: "Step-by-step derivations without skipping intuition",
    sampleQuestion:
      "Explain why eigenvalues reveal invariant directions in a linear transformation.",
    approach:
      "Breaks problems into geometric intuition first, formal symbolic proof second, then gives a short check-yourself exercise.",
    gradient: "from-blue-600 to-cyan-500",
  },
  {
    id: "code",
    role: "Systems & Code Mentor",
    subject: "TypeScript, Python, Algorithms & Architecture",
    tagline: "Production-grade debugging and clean design reviews",
    sampleQuestion:
      "Compare event-loop microtasks vs macrotasks when batching state updates.",
    approach:
      "Highlights edge cases, time/space trade-offs, idiomatic patterns, and concise annotated code examples.",
    gradient: "from-violet-600 to-blue-500",
  },
  {
    id: "philosophy",
    role: "Darśana & Ethics Guide",
    subject: "Indian Philosophy, Sanskrit Texts & Logic",
    tagline: "Cross-tradition synthesis grounded in canonical sources",
    sampleQuestion:
      "How do Nyāya and Advaita Vedānta differ on Pramāṇa (valid cognition)?",
    approach:
      "Cites primary terminology with transliteration, compares epistemological schools objectively, and separates text from interpretation.",
    gradient: "from-fuchsia-600 to-orange-500",
  },
  {
    id: "science",
    role: "Physics & Research Tutor",
    subject: "Mechanics, Quantum Foundations & Chemistry",
    tagline: "Visual analogies backed by KaTeX equations",
    sampleQuestion:
      "Derive the harmonic oscillator energy levels cleanly using ladder operators.",
    approach:
      "Pairs clean LaTeX/KaTeX mathematical steps with physical meaning and dimensional sanity checks.",
    gradient: "from-teal-500 to-sky-500",
  },
];

interface GuruShowcaseSectionProps {
  onStartLearning: () => void;
  L: (en: string, hi: string, mr: string) => string;
}

export const GuruShowcaseSection: React.FC<GuruShowcaseSectionProps> = ({
  onStartLearning,
  L,
}) => {
  const [selectedId, setSelectedId] = useState<string>(GURU_ARCHETYPES[0].id);
  const active =
    GURU_ARCHETYPES.find((g) => g.id === selectedId) || GURU_ARCHETYPES[0];

  return (
    <section
      id="gurus"
      className="py-16 sm:py-24 bg-surface-subtle/60 border-t border-line-subtle"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-10">
          <div className="max-w-2xl">
            <Badge variant="violet" size="sm" className="mb-3">
              {L("AI Guru Mentorship", "एआई गुरु मेंटरशिप", "एआय गुरु मार्गदर्शन")}
            </Badge>
            <h2 className="text-2xl sm:text-4xl font-bold tracking-tight text-ink">
              {L(
                "Choose a discipline. Shape how your Guru teaches.",
                "विषय चुनें। तय करें कि आपका गुरु कैसे पढ़ाए।",
                "विषय निवडा. तुमचा गुरु कसा शिकवतो ते ठरवा."
              )}
            </h2>
          </div>

          <Button
            variant="outline"
            size="md"
            onClick={onStartLearning}
            rightIcon={<ArrowUpRight className="w-4 h-4" />}
          >
            {L("Create Your Guru", "अपना गुरु बनाएं", "तुमचा गुरु तयार करा")}
          </Button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Interactive Selector Tabs */}
          <div className="lg:col-span-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-3">
            {GURU_ARCHETYPES.map((guru) => {
              const isSelected = guru.id === active.id;
              return (
                <button
                  key={guru.id}
                  type="button"
                  onClick={() => setSelectedId(guru.id)}
                  className={`text-left rounded-2xl p-4 border transition-all duration-150 ${
                    isSelected
                      ? "bg-surface border-accent/60 shadow-saas-md ring-1 ring-accent/25"
                      : "bg-surface/75 border-line-subtle hover:bg-surface hover:border-line-strong"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <span
                        className={`w-2.5 h-2.5 rounded-full bg-gradient-to-r ${guru.gradient}`}
                      />
                      <span className="font-semibold text-sm sm:text-base text-ink">
                        {guru.role}
                      </span>
                    </div>
                    {isSelected && (
                      <Badge variant="cyan" size="sm">
                        Active
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs text-ink-muted mt-1 pl-5">{guru.subject}</p>
                </button>
              );
            })}
          </div>

          {/* Selected Guru Persona Detail */}
          <Card padding="lg" variant="elevated" className="lg:col-span-7 space-y-5">
            <div className="flex items-start justify-between gap-4 border-b border-line-subtle pb-4">
              <div className="flex items-center gap-3.5">
                <div
                  className={`w-11 h-11 rounded-xl bg-gradient-to-br ${active.gradient} text-white flex items-center justify-center shadow-saas-sm`}
                >
                  <GraduationCap className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-ink">{active.role}</h3>
                  <p className="text-xs sm:text-sm text-ink-secondary">
                    {active.tagline}
                  </p>
                </div>
              </div>
              <Badge variant="default" size="sm">
                Preset Ready
              </Badge>
            </div>

            <div className="space-y-4">
              <div className="rounded-xl bg-surface-subtle border border-line-subtle p-4">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1.5">
                  Example Student Prompt
                </div>
                <p className="text-sm font-medium text-ink">
                  &ldquo;{active.sampleQuestion}&rdquo;
                </p>
              </div>

              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-accent-cyan mb-1.5">
                  Teaching Methodology
                </div>
                <p className="text-sm text-ink-secondary leading-relaxed">
                  {active.approach}
                </p>
              </div>
            </div>

            <div className="pt-3 flex flex-wrap items-center justify-between gap-3 border-t border-line-subtle">
              <span className="text-xs text-ink-muted">
                Customizable name, subject &amp; system persona in one click
              </span>
              <Button variant="primary" size="sm" onClick={onStartLearning}>
                Launch Mentor in Chat
              </Button>
            </div>
          </Card>
        </div>
      </div>
    </section>
  );
};
