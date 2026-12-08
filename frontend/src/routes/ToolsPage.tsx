import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
  Clock,
  Cpu,
  Database,
  FileText,
  Plug,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { LotusGeometryPattern } from "../components/brand/UniGuruBrandMark";
import { Badge, Button } from "../components/ui";

type ToolCategory = "all" | "live" | "coming-soon";

interface ToolItem {
  id: string;
  title: string;
  description: string;
  category: "live" | "coming-soon";
  badge: string;
  actionLabel?: string;
  icon: React.ReactNode;
  gradient: string;
  onAction?: () => void;
}

const ToolsPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<ToolCategory>("all");

  const tools = useMemo<ToolItem[]>(
    () => [
      {
        id: "sanskrit-decoder",
        title: "Sanskrit Knowledge Decoder",
        description:
          "Explore Sanskrit concepts through supported analysis stages, interactive knowledge graphs, and verifiable source provenance.",
        category: "live",
        badge: "Live Feature",
        actionLabel: "Open Sanskrit Decoder",
        icon: <span className="text-lg font-semibold leading-none">ॐ</span>,
        gradient: "from-blue-600 via-cyan-500 to-teal-500 text-white",
        onAction: () => navigate("/sanskrit-decoder"),
      },
      {
        id: "select-model",
        title: "Model Preferences",
        description:
          "Configure custom reasoning presets and domain depth per AI Guru workspace.",
        category: "coming-soon",
        badge: "Upcoming",
        icon: <Cpu className="w-5 h-5" />,
        gradient: "from-violet-600/15 to-blue-500/15 text-accent-violet border border-violet-500/25",
      },
      {
        id: "scrape-data",
        title: "Web Resource Ingestion",
        description:
          "Bring structured study URLs and course documentation cleanly into conversation context.",
        category: "coming-soon",
        badge: "Upcoming",
        icon: <Database className="w-5 h-5" />,
        gradient: "from-cyan-500/15 to-sky-500/15 text-accent-cyan border border-cyan-500/25",
      },
      {
        id: "analytics-dashboard",
        title: "Learning Analytics",
        description:
          "Track topic milestones, active recall streaks, and cross-subject progress over time.",
        category: "coming-soon",
        badge: "Upcoming",
        icon: <BarChart3 className="w-5 h-5" />,
        gradient: "from-teal-500/15 to-emerald-500/15 text-accent-teal border border-teal-500/25",
      },
      {
        id: "custom-integrations",
        title: "External Integrations",
        description:
          "Sync study schedules, reference libraries, and notes across external learning workflows.",
        category: "coming-soon",
        badge: "Upcoming",
        icon: <Plug className="w-5 h-5" />,
        gradient: "from-fuchsia-500/15 to-orange-500/15 text-accent-magenta border border-fuchsia-500/25",
      },
      {
        id: "note-taking",
        title: "Dedicated Study Notes",
        description:
          "Pin summaries, formula sheets, and Sanskrit glosses alongside your Guru threads.",
        category: "coming-soon",
        badge: "Upcoming",
        icon: <FileText className="w-5 h-5" />,
        gradient: "from-blue-500/15 to-violet-500/15 text-accent border border-blue-500/25",
      },
    ],
    [navigate]
  );

  const filteredTools = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return tools.filter((tool) => {
      const matchesCategory =
        selectedCategory === "all" || tool.category === selectedCategory;
      const matchesSearch =
        !q ||
        tool.title.toLowerCase().includes(q) ||
        tool.description.toLowerCase().includes(q) ||
        tool.badge.toLowerCase().includes(q);
      return matchesCategory && matchesSearch;
    });
  }, [tools, searchQuery, selectedCategory]);

  const categories: { id: ToolCategory; label: string; count: number }[] = [
    { id: "all", label: "All Tools", count: tools.length },
    {
      id: "live",
      label: "Available Now",
      count: tools.filter((t) => t.category === "live").length,
    },
    {
      id: "coming-soon",
      label: "Upcoming",
      count: tools.filter((t) => t.category === "coming-soon").length,
    },
  ];

  return (
    <main className="relative z-10 max-w-6xl mx-auto px-4 sm:px-6 pt-24 pb-24 sm:pb-16">
      {/* Hero Header */}
      <section className="relative overflow-hidden rounded-2xl border border-line-subtle glass-surface p-6 sm:p-8 shadow-saas-md mb-8">
        <div className="pointer-events-none absolute -right-10 -top-10 opacity-30">
          <LotusGeometryPattern className="w-52 h-52 text-accent-cyan" />
        </div>

        <div className="relative flex flex-col md:flex-row md:items-end md:justify-between gap-5">
          <div className="max-w-2xl space-y-3">
            <Badge variant="cyan" size="sm" className="gap-1.5">
              <Sparkles className="w-3.5 h-3.5" />
              <span>UniGuru Learning Suite</span>
            </Badge>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">
              Knowledge &amp; Learning Tools
            </h1>
            <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
              Launch active intelligence engines directly or preview capabilities on the
              UniGuru roadmap.
            </p>
          </div>

          <Button
            variant="secondary"
            size="md"
            leftIcon={<ArrowLeft className="w-4 h-4" />}
            onClick={() => navigate("/chatpage")}
            className="self-start md:self-auto"
          >
            Back to Workspace
          </Button>
        </div>
      </section>

      {/* Search + Category Filter */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
        <div
          className="inline-flex flex-wrap items-center gap-1 rounded-xl border border-line-subtle glass-surface p-1"
          role="tablist"
          aria-label="Filter tools by availability"
        >
          {categories.map((cat) => {
            const active = selectedCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setSelectedCategory(cat.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs sm:text-sm font-medium transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                  active
                    ? "aurora-btn text-white shadow-saas-sm"
                    : "text-ink-secondary hover:text-ink"
                }`}
              >
                <span>{cat.label}</span>
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[11px] leading-none ${
                    active
                      ? "bg-white/20 text-white"
                      : "bg-surface-muted text-ink-muted"
                  }`}
                >
                  {cat.count}
                </span>
              </button>
            );
          })}
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search learning tools..."
            aria-label="Search learning tools"
            className="w-full rounded-xl border border-line-subtle bg-surface/90 pl-9 pr-9 py-2 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-cyan focus:ring-2 focus:ring-accent-cyan/20"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              aria-label="Clear search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-ink-muted hover:text-ink hover:bg-surface-subtle"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Tools Grid or Empty State */}
      {filteredTools.length === 0 ? (
        <div className="rounded-2xl border border-line-subtle glass-surface p-10 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-surface-muted text-ink-muted">
            <Search className="w-5 h-5" />
          </div>
          <h2 className="text-base font-semibold text-ink">No matching tools found</h2>
          <p className="mt-1 text-sm text-ink-secondary">
            Try clearing your search filter or switching to All Tools.
          </p>
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setSearchQuery("");
              setSelectedCategory("all");
            }}
            className="mt-4"
          >
            Reset filters
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredTools.map((tool) => {
            const isLive = tool.category === "live";
            return (
              <article
                key={tool.id}
                className={`group flex flex-col justify-between rounded-2xl border p-5 transition-all duration-200 hover:-translate-y-0.5 ${
                  isLive
                    ? "border-accent-cyan/45 glass-surface shadow-saas-md hover:border-accent-cyan"
                    : "border-line-subtle glass-surface"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-3 mb-4">
                    <div
                      className={`flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br ${tool.gradient}`}
                    >
                      {tool.icon}
                    </div>

                    <Badge variant={isLive ? "success" : "default"} size="sm" dot={isLive}>
                      {tool.badge}
                    </Badge>
                  </div>

                  <h2
                    className={`text-base font-semibold text-ink mb-1.5 ${
                      isLive ? "group-hover:text-accent transition-colors" : ""
                    }`}
                  >
                    {tool.title}
                  </h2>
                  <p className="text-sm text-ink-secondary leading-relaxed">
                    {tool.description}
                  </p>
                </div>

                <div className="mt-5 pt-4 border-t border-line-subtle">
                  {isLive && tool.onAction ? (
                    <Button
                      variant="primary"
                      size="md"
                      fullWidth
                      rightIcon={<ArrowRight className="w-4 h-4" />}
                      onClick={tool.onAction}
                    >
                      {tool.actionLabel}
                    </Button>
                  ) : (
                    <div className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-muted py-1">
                      <Clock className="w-3.5 h-3.5" />
                      <span>Planned for upcoming release</span>
                    </div>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </main>
  );
};

export default ToolsPage;
