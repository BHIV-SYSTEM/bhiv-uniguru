import React, { useEffect, useMemo, useRef, useState } from "react";
import { Check, ChevronDown, Plus, Search, Sparkles } from "lucide-react";
import guruLogo from "../../assets/guru.png";
import SafeImage from "../SafeImage";
import { useGuru } from "../../context/GuruContext";
import { Badge } from "../ui";

interface GuruSelectorProps {
  onCreateGuru?: () => void;
}

const GURU_GRADIENTS = [
  "from-blue-600 to-cyan-500",
  "from-violet-600 to-blue-500",
  "from-teal-500 to-sky-500",
  "from-fuchsia-600 to-orange-500",
];

function getGuruGradient(seed: string): string {
  let hash = 0;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) % 997;
  }
  return GURU_GRADIENTS[Math.abs(hash) % GURU_GRADIENTS.length];
}

export const GuruSelector: React.FC<GuruSelectorProps> = ({ onCreateGuru }) => {
  const { gurus, selectedGuru, selectGuru } = useGuru();
  const [isOpen, setIsOpen] = useState(false);
  const [filterText, setFilterText] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent | TouchEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    };
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setIsOpen(false);
    };

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("touchstart", handleClickOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("touchstart", handleClickOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  const filteredGurus = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    if (!q) return gurus;
    return gurus.filter(
      (g) =>
        g.name.toLowerCase().includes(q) ||
        g.subject.toLowerCase().includes(q) ||
        (g.description || "").toLowerCase().includes(q)
    );
  }, [gurus, filterText]);

  if (!selectedGuru && gurus.length === 0) {
    return (
      <button
        type="button"
        onClick={() => {
          if (onCreateGuru) onCreateGuru();
          else window.dispatchEvent(new CustomEvent("open-guru-create"));
        }}
        className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border border-line-subtle bg-surface/90 hover:border-accent/50 text-xs sm:text-sm font-medium text-ink transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        <Plus className="w-3.5 h-3.5 text-accent" />
        <span>Create your first Guru</span>
      </button>
    );
  }

  const activeGradient = getGuruGradient(selectedGuru?.name || "UniGuru");

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          setIsOpen((prev) => !prev);
          setFilterText("");
        }}
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        aria-label="Select AI Guru"
        className="inline-flex items-center gap-2.5 px-2.5 py-1.5 rounded-xl border border-cyan-500/25 bg-surface/85 hover:border-cyan-500/50 hover:bg-gradient-to-r hover:from-blue-500/10 hover:via-cyan-500/10 hover:to-violet-500/10 text-ink transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-accent max-w-[230px] sm:max-w-[300px] shadow-saas-sm"
      >
        <div
          className={`relative w-7 h-7 rounded-lg bg-gradient-to-br ${activeGradient} flex items-center justify-center shrink-0 shadow-saas-sm`}
        >
          <SafeImage
            src={guruLogo}
            alt=""
            fallbackType="guru"
            className="w-4 h-4 object-contain brightness-0 invert"
          />
          <span
            className="absolute -bottom-0.5 -right-0.5 w-2 h-2 rounded-full bg-status-success ring-2 ring-surface"
            aria-hidden="true"
          />
        </div>
        <div className="min-w-0 text-left">
          <div className="text-xs sm:text-sm font-semibold text-ink truncate leading-tight">
            {selectedGuru ? selectedGuru.name : "Select a Guru"}
          </div>
          {selectedGuru?.subject && (
            <div className="text-[11px] text-ink-muted truncate leading-tight hidden sm:block">
              {selectedGuru.subject}
            </div>
          )}
        </div>
        <ChevronDown
          className={`w-3.5 h-3.5 text-ink-muted shrink-0 transition-transform duration-150 ${
            isOpen ? "rotate-180" : ""
          }`}
          aria-hidden="true"
        />
      </button>

      {isOpen && (
        <div
          role="listbox"
          aria-label="Available Gurus"
          className="absolute left-0 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-2xl border border-line-subtle bg-surface-elevated shadow-saas-lg z-50 overflow-hidden animate-fade-in"
        >
          {selectedGuru && (
            <div className="p-3.5 border-b border-line-subtle bg-gradient-to-r from-blue-500/10 via-cyan-500/10 to-violet-500/10">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="text-sm font-semibold text-ink truncate">
                      {selectedGuru.name}
                    </span>
                    <Badge variant="success" size="sm" dot>
                      Active
                    </Badge>
                  </div>
                  <p className="text-xs font-medium text-accent mt-0.5 truncate">
                    {selectedGuru.subject}
                  </p>
                </div>
              </div>
              {selectedGuru.description && (
                <p className="text-xs text-ink-secondary mt-2 leading-relaxed line-clamp-2">
                  {selectedGuru.description}
                </p>
              )}
            </div>
          )}

          {gurus.length > 3 && (
            <div className="p-2 pb-0">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-ink-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={filterText}
                  onChange={(e) => setFilterText(e.target.value)}
                  placeholder="Filter gurus by name or subject..."
                  aria-label="Filter gurus"
                  className="w-full h-8 pl-8 pr-2.5 rounded-xl border border-line-subtle bg-surface-subtle text-xs text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent"
                />
              </div>
            </div>
          )}

          <div className="p-2 max-h-60 overflow-y-auto space-y-1 sidebar-scroll">
            <div className="px-2 py-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Your Gurus ({filteredGurus.length})
            </div>
            {filteredGurus.length === 0 ? (
              <p className="px-2 py-3 text-xs text-ink-muted text-center">
                No matching Gurus found.
              </p>
            ) : (
              filteredGurus.map((guru) => {
                const isSelected = selectedGuru?.id === guru.id;
                const grad = getGuruGradient(guru.name + guru.subject);
                return (
                  <button
                    key={guru.id}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    onClick={() => {
                      selectGuru(guru);
                      setIsOpen(false);
                    }}
                    className={`w-full flex items-start gap-2.5 p-2.5 rounded-xl text-left transition-all ${
                      isSelected
                        ? "bg-accent-soft text-ink ring-1 ring-accent/30"
                        : "hover:bg-surface-subtle text-ink"
                    }`}
                  >
                    <div
                      className={`w-7 h-7 rounded-lg bg-gradient-to-br ${grad} flex items-center justify-center shrink-0 mt-0.5`}
                    >
                      <SafeImage
                        src={guruLogo}
                        alt=""
                        fallbackType="guru"
                        className="w-4 h-4 object-contain brightness-0 invert"
                      />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold truncate">
                          {guru.name}
                        </span>
                        {isSelected && (
                          <Check className="w-3.5 h-3.5 text-accent shrink-0" />
                        )}
                      </div>
                      <div className="text-[11px] text-ink-secondary truncate">
                        {guru.subject}
                      </div>
                      {guru.description && (
                        <div className="text-[11px] text-ink-muted line-clamp-1 mt-0.5">
                          {guru.description}
                        </div>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>

          <div className="p-2 border-t border-line-subtle bg-surface-subtle">
            <button
              type="button"
              onClick={() => {
                setIsOpen(false);
                if (onCreateGuru) onCreateGuru();
                else window.dispatchEvent(new CustomEvent("open-guru-create"));
              }}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold text-accent hover:bg-accent-soft transition-colors"
            >
              <Sparkles className="w-3.5 h-3.5 text-accent-cyan" />
              <span>Create or Explore Guru Presets</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
