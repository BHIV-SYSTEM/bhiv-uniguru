import React, { useState } from "react";
import {
  ArrowUpRight,
  CheckSquare,
  Code2,
  Compass,
  FileText,
  Languages,
  Lightbulb,
  Sparkles,
  Upload,
} from "lucide-react";
import guruLogo from "../../assets/guru.png";
import SafeImage from "../SafeImage";
import { Badge } from "../ui";
import { useAuth } from "../../context/AuthContext";

export interface WelcomePromptItem {
  id: string;
  category: string;
  title: string;
  description: string;
  prompt: string;
  icon: React.ComponentType<{ className?: string }>;
  gradientClass: string;
  topBarClass: string;
  iconColorClass: string;
  isUploadAction?: boolean;
}

const LEARNING_CATEGORIES = [
  { id: "All", dotClass: "bg-gradient-to-r from-blue-500 to-cyan-400" },
  { id: "Learn", dotClass: "bg-cyan-400" },
  { id: "Code", dotClass: "bg-violet-400" },
  { id: "Research", dotClass: "bg-teal-400" },
  { id: "Sanskrit", dotClass: "bg-rose-400" },
] as const;
type CategoryFilter = (typeof LEARNING_CATEGORIES)[number]["id"];

const WELCOME_PROMPTS: WelcomePromptItem[] = [
  {
    id: "concept",
    category: "Learn",
    title: "Explain a concept",
    description: "Break down a complex idea with clear intuition and examples.",
    prompt: "Explain this concept step by step starting from first principles: ",
    icon: Lightbulb,
    gradientClass: "from-blue-500/20 to-cyan-500/20 border-blue-500/30",
    topBarClass: "from-blue-600 via-cyan-400 to-sky-400",
    iconColorClass: "text-blue-600 dark:text-cyan-300",
  },
  {
    id: "summarize",
    category: "Research",
    title: "Summarize a topic",
    description: "Condense key principles, takeaways, and structured notes.",
    prompt: "Create a structured summary with key takeaways and examples for: ",
    icon: FileText,
    gradientClass: "from-violet-500/20 to-blue-500/20 border-violet-500/30",
    topBarClass: "from-violet-600 via-indigo-500 to-blue-500",
    iconColorClass: "text-violet-600 dark:text-violet-300",
  },
  {
    id: "problem",
    category: "Learn",
    title: "Solve a problem",
    description: "Work through equations, proofs, or reasoning step by step.",
    prompt: "Guide me step by step to solve this problem without skipping steps: ",
    icon: Compass,
    gradientClass: "from-teal-500/20 to-sky-500/20 border-teal-500/30",
    topBarClass: "from-teal-500 via-cyan-400 to-sky-400",
    iconColorClass: "text-teal-600 dark:text-teal-300",
  },
  {
    id: "quiz",
    category: "Learn",
    title: "Generate a quiz",
    description: "Test understanding with targeted questions and explanations.",
    prompt: "Generate a 5-question practice quiz (with answers hidden until the end) on: ",
    icon: CheckSquare,
    gradientClass: "from-cyan-500/20 to-teal-500/20 border-cyan-500/30",
    topBarClass: "from-cyan-500 via-teal-400 to-emerald-400",
    iconColorClass: "text-cyan-600 dark:text-cyan-300",
  },
  {
    id: "code",
    category: "Code",
    title: "Write and debug code",
    description: "Inspect logic, trace bugs, and review clean solutions.",
    prompt: "Help me write, review, or debug clean code for: ",
    icon: Code2,
    gradientClass: "from-blue-600/20 to-violet-500/20 border-blue-500/30",
    topBarClass: "from-blue-600 via-violet-500 to-fuchsia-500",
    iconColorClass: "text-blue-600 dark:text-blue-300",
  },
  {
    id: "explore-knowledge",
    category: "Research",
    title: "Explore Indian knowledge",
    description: "Study Nyāya, Vedānta, Sāṅkhya, Āyurveda, and classical texts.",
    prompt: "Explain the classical Indian philosophical perspective and primary sources on: ",
    icon: Sparkles,
    gradientClass: "from-fuchsia-500/20 to-orange-500/20 border-fuchsia-500/30",
    topBarClass: "from-fuchsia-500 via-pink-500 to-orange-400",
    iconColorClass: "text-fuchsia-600 dark:text-fuchsia-300",
  },
  {
    id: "sanskrit",
    category: "Sanskrit",
    title: "Analyze Sanskrit roots",
    description: "Explore dhātu roots, grammar, sandhi, and śloka meanings.",
    prompt: "Break down the Sanskrit root (dhātu), grammar, and meaning of: ",
    icon: Languages,
    gradientClass: "from-orange-500/20 to-rose-500/20 border-orange-500/30",
    topBarClass: "from-orange-500 via-rose-500 to-fuchsia-500",
    iconColorClass: "text-orange-600 dark:text-orange-300",
  },
  {
    id: "upload-material",
    category: "Research",
    title: "Upload study material",
    description: "Attach a PDF, note, or image to ask grounded questions.",
    prompt: "Summarize the key concepts and create study questions from my attached material: ",
    icon: Upload,
    gradientClass: "from-sky-500/20 to-cyan-500/20 border-sky-500/30",
    topBarClass: "from-sky-500 via-blue-500 to-cyan-400",
    iconColorClass: "text-sky-600 dark:text-sky-300",
    isUploadAction: true,
  },
];

interface GuruSummary {
  id: string;
  name: string;
  subject: string;
  description: string;
}

interface ChatWelcomeScreenProps {
  selectedGuru: GuruSummary;
  onSelectPrompt: (prompt: string) => void;
  onUploadMaterial?: () => void;
  onOpenGuruSwitch?: () => void;
}

export const ChatWelcomeScreen: React.FC<ChatWelcomeScreenProps> = ({
  selectedGuru,
  onSelectPrompt,
  onUploadMaterial,
  onOpenGuruSwitch,
}) => {
  const { user } = useAuth();
  const [selectedCategory, setSelectedCategory] = useState<CategoryFilter>("All");

  const firstName = user?.name?.trim().split(/\s+/)[0];
  const visiblePrompts =
    selectedCategory === "All"
      ? WELCOME_PROMPTS
      : WELCOME_PROMPTS.filter((p) => p.category === selectedCategory);

  return (
    <div className="relative w-full max-w-4xl mx-auto py-5 sm:py-8 px-1 sm:px-2 flex flex-col items-center">
      {/* Multi-stop Animated Aurora Glow behind Headline */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-6 left-1/2 -translate-x-1/2 w-[380px] sm:w-[620px] h-[220px] rounded-full blur-[82px] opacity-75 dark:opacity-65 animate-aurora-pulse"
        style={{
          background:
            "linear-gradient(90deg, rgba(37,99,235,0.34) 0%, rgba(6,182,212,0.30) 35%, rgba(124,58,237,0.30) 70%, rgba(236,72,153,0.22) 100%)",
        }}
      />

      {/* Active Guru Identity Pill */}
      <div className="relative z-10 mb-5 inline-flex items-center gap-3 rounded-2xl border border-cyan-500/25 glass-surface px-3.5 py-2 shadow-saas-sm max-w-full">
        <div className="relative w-8 h-8 rounded-xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 flex items-center justify-center shrink-0 shadow-saas-sm">
          <SafeImage
            src={guruLogo}
            alt={selectedGuru.name}
            fallbackType="guru"
            className="w-4 h-4 object-contain brightness-0 invert"
          />
          <span
            className="absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-status-success ring-2 ring-surface"
            aria-label="Guru active"
          />
        </div>
        <div className="min-w-0 text-left">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs sm:text-sm font-semibold text-ink truncate">
              {selectedGuru.name}
            </span>
            <Badge variant="cyan" size="sm">
              {selectedGuru.subject}
            </Badge>
          </div>
          {selectedGuru.description && (
            <p className="text-[11px] text-ink-secondary truncate max-w-[210px] sm:max-w-[360px]">
              {selectedGuru.description}
            </p>
          )}
        </div>
        {onOpenGuruSwitch && (
          <button
            type="button"
            onClick={onOpenGuruSwitch}
            className="ml-1 text-xs font-semibold text-accent hover:text-accent-cyan shrink-0 px-2.5 py-1 rounded-lg bg-accent-soft hover:bg-blue-500/20 transition-colors"
          >
            Switch
          </button>
        )}
      </div>

      {/* Hero Greeting */}
      <div className="relative z-10 text-center max-w-2xl space-y-2.5 mb-6">
        {firstName && (
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-cyan-500/30 bg-gradient-to-r from-blue-500/10 via-cyan-500/10 to-violet-500/10 text-[11px] font-semibold uppercase tracking-[0.12em] text-accent-cyan">
            <Sparkles className="w-3 h-3" />
            <span>Ready to explore, {firstName}</span>
          </div>
        )}
        <h1 className="text-3xl sm:text-[44px] font-bold tracking-tight leading-[1.1] text-ink">
          <span className="aurora-text">Hello, Welcome to UniGuru</span>
        </h1>
        <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
          Your intelligent companion for learning, discovery and creativity.
        </p>
      </div>

      {/* Category Filter Shortcuts */}
      <div
        role="tablist"
        aria-label="Learning categories"
        className="relative z-10 flex flex-wrap items-center justify-center gap-1.5 mb-6 p-1 rounded-full border border-line-subtle glass-surface shadow-saas-sm"
      >
        {LEARNING_CATEGORIES.map(({ id, dotClass }) => {
          const active = selectedCategory === id;
          return (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setSelectedCategory(id)}
              className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium transition-all duration-150 ${
                active
                  ? "aurora-btn text-white shadow-saas-sm"
                  : "text-ink-secondary hover:text-ink hover:bg-surface-subtle/80"
              }`}
            >
              {!active && <span className={`w-1.5 h-1.5 rounded-full ${dotClass}`} />}
              <span>{id}</span>
            </button>
          );
        })}
      </div>

      {/* Suggested Question Cards */}
      <div className="relative z-10 w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {visiblePrompts.map((item) => {
          const Icon = item.icon;
          const handleClick = () => {
            if (item.isUploadAction && onUploadMaterial) {
              onUploadMaterial();
              onSelectPrompt(item.prompt);
            } else {
              onSelectPrompt(item.prompt);
            }
          };

          return (
            <button
              key={item.id}
              type="button"
              onClick={handleClick}
              className="group relative overflow-hidden text-left rounded-2xl border border-line-subtle glass-surface p-4 transition-all duration-200 hover:-translate-y-1 hover:border-cyan-500/45 hover:shadow-aurora-glow focus:outline-none focus-visible:ring-2 focus-visible:ring-accent flex flex-col justify-between gap-3"
            >
              <span
                aria-hidden="true"
                className={`absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r ${item.topBarClass} opacity-65 group-hover:opacity-100 transition-opacity`}
              />
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div
                    className={`w-9 h-9 rounded-xl bg-gradient-to-br border flex items-center justify-center shrink-0 transition-transform duration-200 group-hover:scale-105 ${item.gradientClass}`}
                  >
                    <Icon className={`w-4 h-4 ${item.iconColorClass}`} />
                  </div>
                  <span className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-ink-muted group-hover:text-accent-cyan transition-colors">
                    <span>{item.category}</span>
                    <ArrowUpRight className="w-3 h-3 opacity-0 -translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all" />
                  </span>
                </div>
                <h2 className="text-sm font-semibold text-ink leading-snug group-hover:text-accent transition-colors">
                  {item.title}
                </h2>
              </div>
              <p className="text-xs text-ink-secondary leading-relaxed line-clamp-2">
                {item.description}
              </p>
            </button>
          );
        })}
      </div>
    </div>
  );
};
