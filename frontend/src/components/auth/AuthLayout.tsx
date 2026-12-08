import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, BookOpenCheck, Languages, Sparkles } from "lucide-react";
import i18n from "../../i18n";
import BHI from "../../assets/blackhole-logo.png";
import { Badge, ThemeToggle } from "../ui";
import StarsCanvas from "../StarBackground";
import {
  LotusGeometryPattern,
  UniGuruLogoLockup,
} from "../brand/UniGuruBrandMark";

interface AuthLayoutProps {
  children: React.ReactNode;
  badgeText?: string;
  headline?: string;
  description?: string;
  footer?: React.ReactNode;
}

export const AuthLayout: React.FC<AuthLayoutProps> = ({
  children,
  badgeText = "UniGuru AI Studio",
  headline = "Your intelligent companion for learning, discovery and creativity.",
  description = "Create dedicated AI Gurus across any subject, ground discussions in retrieved documents, and decode Sanskrit epistemology.",
  footer,
}) => {
  const navigate = useNavigate();
  const [lang, setLang] = useState(i18n.language || "en");

  useEffect(() => {
    const onLangChange = (lng: string) => setLang(lng);
    i18n.on("languageChanged", onLangChange);
    return () => {
      i18n.off("languageChanged", onLangChange);
    };
  }, []);

  const changeLang = (code: "en" | "hi" | "mr") => {
    i18n.changeLanguage(code);
    try {
      localStorage.setItem("i18nextLng", code);
    } catch {
      // ignore storage errors
    }
  };

  return (
    <div className="relative min-h-screen bg-canvas text-ink flex flex-col transition-colors duration-200">
      <div className="fixed inset-0 z-0 pointer-events-none">
        <StarsCanvas />
      </div>

      {/* Top Utility Bar */}
      <header className="relative z-20 w-full border-b border-line-subtle glass-surface">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => navigate("/")}
              className="inline-flex items-center gap-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-xl"
            >
              <UniGuruLogoLockup size="sm" />
            </button>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <div
              className="hidden sm:inline-flex items-center rounded-xl border border-line-subtle bg-surface-subtle/80 p-0.5 text-xs"
              role="group"
              aria-label="Language selector"
            >
              {(["en", "hi", "mr"] as const).map((code) => (
                <button
                  key={code}
                  type="button"
                  onClick={() => changeLang(code)}
                  className={`px-2.5 py-1 rounded-lg font-medium transition-colors ${
                    lang.startsWith(code)
                      ? "bg-surface text-accent shadow-saas-sm"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {code === "en" ? "EN" : code === "hi" ? "हि" : "म"}
                </button>
              ))}
            </div>

            <div className="hidden sm:block">
              <ThemeToggle variant="segmented" showLabels={false} />
            </div>
            <div className="sm:hidden">
              <ThemeToggle variant="compact" />
            </div>

            <Link
              to="/"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs sm:text-sm font-medium text-ink-secondary hover:text-ink hover:bg-surface-subtle transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Home</span>
            </Link>
          </div>
        </div>
      </header>

      {/* Main Split Stage */}
      <main className="relative z-10 flex-1 flex items-center py-8 sm:py-12">
        <div className="max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
          {/* Desktop Animated Gradient Visual Section */}
          <aside className="hidden lg:flex lg:col-span-5 flex-col justify-between rounded-3xl border border-blue-500/20 bg-gradient-to-br from-blue-600/12 via-cyan-500/10 to-violet-600/15 dark:from-[#0C1538] dark:via-[#101C47] dark:to-[#18123D] p-8 relative overflow-hidden shadow-saas-lg min-h-[540px]">
            <div
              aria-hidden="true"
              className="aurora-orb-1 absolute -top-16 -left-16 w-64 h-64 rounded-full bg-cyan-400/20 blur-[70px] pointer-events-none"
            />
            <div
              aria-hidden="true"
              className="aurora-orb-2 absolute -bottom-24 -right-24 w-[420px] h-[420px] text-blue-500/25 dark:text-cyan-400/20 pointer-events-none"
            >
              <LotusGeometryPattern className="w-full h-full" />
            </div>

            <div className="relative z-10 space-y-6">
              <Badge variant="cyan" size="sm">
                <Sparkles className="w-3 h-3" />
                <span>{badgeText}</span>
              </Badge>

              <div className="space-y-3">
                <h1 className="text-3xl font-bold tracking-tight text-ink leading-snug">
                  {headline}
                </h1>
                <p className="text-sm text-ink-secondary leading-relaxed">
                  {description}
                </p>
              </div>

              <div className="space-y-3 pt-2">
                <div className="flex items-start gap-3 rounded-2xl glass-surface border border-line-subtle p-3.5">
                  <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-600 to-cyan-500 text-white flex items-center justify-center shrink-0">
                    <Sparkles className="w-3.5 h-3.5" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-ink">
                      Dedicated Subject Gurus
                    </div>
                    <div className="text-xs text-ink-secondary mt-0.5">
                      Custom personas with persistent multi-session memory.
                    </div>
                  </div>
                </div>

                <div className="flex items-start gap-3 rounded-2xl glass-surface border border-line-subtle p-3.5">
                  <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-teal-500 to-sky-500 text-white flex items-center justify-center shrink-0">
                    <BookOpenCheck className="w-3.5 h-3.5" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-ink">
                      Verified RAG Citations &amp; OCR
                    </div>
                    <div className="text-xs text-ink-secondary mt-0.5">
                      Inspect source chunks directly alongside every response.
                    </div>
                  </div>
                </div>

                <div className="flex items-start gap-3 rounded-2xl glass-surface border border-line-subtle p-3.5">
                  <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-600 to-fuchsia-500 text-white flex items-center justify-center shrink-0">
                    <Languages className="w-3.5 h-3.5" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-ink">
                      Sanskrit Intelligence Studio
                    </div>
                    <div className="text-xs text-ink-secondary mt-0.5">
                      Eight analysis stages with source-backed knowledge layers.
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="relative z-10 pt-6 mt-6 border-t border-line-subtle flex items-center justify-between">
              <a
                href="https://blackholeinfiverse.com/"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2.5 text-xs text-ink-secondary hover:text-ink transition-colors"
              >
                <img src={BHI} alt="BlackHole Infiverse" className="h-6 w-auto" />
                <span>BlackHole Infiverse</span>
              </a>
              <Link
                to="/about"
                className="text-xs font-medium text-accent-cyan hover:underline"
              >
                About UniGuru
              </Link>
            </div>
          </aside>

          {/* Form Stage Column */}
          <div className="lg:col-span-7 flex flex-col items-center justify-center w-full">
            <div className="w-full max-w-[440px]">
              {children}
              {footer && <div className="mt-5 text-center">{footer}</div>}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};
