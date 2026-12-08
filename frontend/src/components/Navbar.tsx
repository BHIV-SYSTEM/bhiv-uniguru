import React, { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  ChevronDown,
  Globe,
  Info,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  MessageSquare,
  Settings,
  Sparkles,
  User as UserIcon,
  Wrench,
  X,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import i18n from "../i18n";
import { useAuth } from "../context/AuthContext";
import { Button, ThemeToggle } from "./ui";
import { UniGuruLogoLockup } from "./brand/UniGuruBrandMark";
import { ProfileSettingsModal } from "./chat/ProfileSettingsModal";

interface NavbarProps {
  onLogout: () => void;
  isChatStarted: boolean;
  onCreateNewChat?: () => void;
  isCreatingChat?: boolean;
}

const Navbar: React.FC<NavbarProps> = ({ onLogout, isChatStarted }) => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, isLoggedIn } = useAuth();
  const { t } = useTranslation();

  const [userDropdownOpen, setUserDropdownOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const [settingsModal, setSettingsModal] = useState<{
    isOpen: boolean;
    tab: "profile" | "preferences";
  }>({ isOpen: false, tab: "profile" });

  const userRef = useRef<HTMLDivElement>(null);
  const langRef = useRef<HTMLDivElement>(null);
  const mobileMenuRef = useRef<HTMLDivElement>(null);
  const mobileMenuButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setMobileMenuOpen(false);
    setUserDropdownOpen(false);
    setLangMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent | TouchEvent) => {
      const target = event.target as Node;
      if (userDropdownOpen && userRef.current && !userRef.current.contains(target)) {
        setUserDropdownOpen(false);
      }
      if (langMenuOpen && langRef.current && !langRef.current.contains(target)) {
        setLangMenuOpen(false);
      }
      if (
        mobileMenuOpen &&
        mobileMenuRef.current &&
        !mobileMenuRef.current.contains(target) &&
        mobileMenuButtonRef.current &&
        !mobileMenuButtonRef.current.contains(target)
      ) {
        setMobileMenuOpen(false);
      }
    };

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setUserDropdownOpen(false);
        setLangMenuOpen(false);
        setMobileMenuOpen(false);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("touchstart", handleClickOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("touchstart", handleClickOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [userDropdownOpen, langMenuOpen, mobileMenuOpen]);

  const isHomePage = location.pathname === "/";
  const isChatPage = location.pathname === "/chatpage";
  const isDashboardPage = location.pathname === "/dashboard";

  const changeLanguage = (code: "en" | "hi" | "mr") => {
    i18n.changeLanguage(code);
    try {
      localStorage.setItem("i18nextLng", code);
    } catch {
      // ignore storage errors
    }
    setLangMenuOpen(false);
  };

  const openProfileOrSettings = (tab: "profile" | "preferences") => {
    setUserDropdownOpen(false);
    setMobileMenuOpen(false);
    if (isChatPage) {
      window.dispatchEvent(
        new CustomEvent("open-profile-settings", { detail: { tab } })
      );
    } else {
      setSettingsModal({ isOpen: true, tab });
    }
  };

  const userInitials = (user?.name || user?.email || "U")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("");

  const currentLangLabel =
    i18n.language === "hi"
      ? "हिंदी"
      : i18n.language === "mr"
        ? "मराठी"
        : "English";

  return (
    <>
      <nav className="fixed top-0 left-0 right-0 z-50 glass-surface border-b border-line-subtle transition-colors duration-200">
        <div className="w-full max-w-[1600px] mx-auto px-4 sm:px-6">
          <div className="flex items-center justify-between h-16 gap-3">
            {/* Left: Brand */}
            <button
              type="button"
              onClick={() => navigate("/")}
              className="flex items-center cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-xl shrink-0"
            >
              <UniGuruLogoLockup size="sm" />
            </button>

            {/* Center: Landing anchors OR Workspace navigation */}
            {isHomePage ? (
              <div className="hidden lg:flex items-center gap-7 text-sm font-medium text-ink-secondary">
                <a href="#features" className="hover:text-ink transition-colors">
                  Capabilities
                </a>
                <a href="#gurus" className="hover:text-ink transition-colors">
                  AI Gurus
                </a>
                <a href="#sanskrit" className="hover:text-ink transition-colors">
                  Sanskrit Studio
                </a>
                <a href="#how-it-works" className="hover:text-ink transition-colors">
                  How It Works
                </a>
              </div>
            ) : (
              isLoggedIn && (
                <div className="hidden lg:flex items-center gap-1 rounded-xl bg-surface-subtle/80 p-1 border border-line-subtle text-xs font-medium">
                  <button
                    type="button"
                    onClick={() => navigate("/dashboard")}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
                      isDashboardPage
                        ? "bg-gradient-to-r from-blue-600/15 via-cyan-500/15 to-violet-500/15 text-accent border border-accent/30 shadow-saas-sm font-semibold"
                        : "text-ink-secondary hover:text-ink"
                    }`}
                  >
                    <LayoutDashboard className="w-3.5 h-3.5" />
                    <span>Dashboard</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/chatpage")}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
                      isChatPage
                        ? "bg-gradient-to-r from-blue-600/15 via-cyan-500/15 to-violet-500/15 text-accent border border-accent/30 shadow-saas-sm font-semibold"
                        : "text-ink-secondary hover:text-ink"
                    }`}
                  >
                    <MessageSquare className="w-3.5 h-3.5" />
                    <span>Workspace</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/tools")}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
                      location.pathname === "/tools"
                        ? "bg-gradient-to-r from-blue-600/15 via-cyan-500/15 to-violet-500/15 text-accent border border-accent/30 shadow-saas-sm font-semibold"
                        : "text-ink-secondary hover:text-ink"
                    }`}
                  >
                    <Wrench className="w-3.5 h-3.5" />
                    <span>Tools</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/sanskrit-decoder")}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
                      location.pathname === "/sanskrit-decoder"
                        ? "bg-gradient-to-r from-cyan-500/15 via-teal-500/15 to-violet-500/15 text-accent-cyan border border-cyan-500/35 shadow-saas-sm font-semibold"
                        : "text-ink-secondary hover:text-ink"
                    }`}
                  >
                    <Sparkles className="w-3.5 h-3.5 text-accent-cyan" />
                    <span>Sanskrit Decoder</span>
                  </button>
                </div>
              )
            )}

            {/* Right: Controls & Auth */}
            <div className="hidden lg:flex items-center gap-2 shrink-0">
              {/* Language Dropdown */}
              <div ref={langRef} className="relative">
                <button
                  type="button"
                  onClick={() => setLangMenuOpen((o) => !o)}
                  aria-expanded={langMenuOpen}
                  aria-label="Select interface language"
                  className="inline-flex items-center gap-1.5 h-9 px-2.5 text-xs font-medium text-ink-secondary hover:text-ink bg-surface/80 hover:bg-surface-subtle rounded-xl border border-line-subtle transition-colors"
                >
                  <Globe className="w-3.5 h-3.5 text-accent-cyan" />
                  <span>{currentLangLabel}</span>
                  <ChevronDown className="w-3 h-3 text-ink-muted" />
                </button>
                {langMenuOpen && (
                  <div className="absolute right-0 mt-1.5 w-36 bg-surface-elevated border border-line-subtle rounded-xl shadow-saas-lg py-1.5 z-50 animate-fade-in">
                    {(
                      [
                        { code: "en", label: "English" },
                        { code: "hi", label: "हिंदी" },
                        { code: "mr", label: "मराठी" },
                      ] as const
                    ).map(({ code, label }) => (
                      <button
                        key={code}
                        type="button"
                        onClick={() => changeLanguage(code)}
                        className={`w-full px-3.5 py-2 text-left text-xs transition-colors ${
                          i18n.language.startsWith(code)
                            ? "bg-accent-soft text-accent font-semibold"
                            : "text-ink-secondary hover:text-ink hover:bg-surface-subtle"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* Theme Toggle */}
              <ThemeToggle variant="segmented" showLabels={false} />

              {/* About */}
              <button
                type="button"
                onClick={() => navigate("/about")}
                className={`inline-flex items-center gap-1.5 h-9 px-2.5 text-xs font-medium rounded-xl transition-colors ${
                  location.pathname === "/about"
                    ? "bg-surface-subtle text-ink"
                    : "text-ink-secondary hover:text-ink hover:bg-surface-subtle"
                }`}
              >
                <Info className="w-3.5 h-3.5" />
                <span>{t("about")}</span>
              </button>

              {/* Auth CTA or User Menu */}
              {!isLoggedIn ? (
                !isChatStarted && (
                  <div className="flex items-center gap-2 pl-1">
                    <Button
                      onClick={() => navigate("/login")}
                      variant="ghost"
                      size="sm"
                    >
                      {t("login")}
                    </Button>
                    <Button
                      onClick={() => navigate("/signup")}
                      variant="primary"
                      size="sm"
                    >
                      {t("signup")}
                    </Button>
                  </div>
                )
              ) : (
                <div className="flex items-center gap-2 pl-1">
                  {isHomePage && (
                    <Button
                      onClick={() => navigate("/chatpage")}
                      variant="primary"
                      size="sm"
                    >
                      Workspace
                    </Button>
                  )}

                  <div ref={userRef} className="relative">
                    <button
                      type="button"
                      onClick={() => setUserDropdownOpen((v) => !v)}
                      aria-expanded={userDropdownOpen}
                      aria-label="Account menu"
                      className="inline-flex items-center gap-2 h-9 pl-1.5 pr-2.5 rounded-xl border border-line-subtle bg-surface/85 hover:bg-surface-subtle transition-colors"
                    >
                      <span className="w-6 h-6 rounded-lg bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 text-white text-[11px] font-semibold flex items-center justify-center">
                        {userInitials || "U"}
                      </span>
                      <span className="hidden xl:inline text-xs font-medium text-ink max-w-[110px] truncate">
                        {user?.name || "Account"}
                      </span>
                      <ChevronDown className="w-3 h-3 text-ink-muted" />
                    </button>

                    {userDropdownOpen && (
                      <div className="absolute right-0 mt-1.5 w-56 rounded-2xl border border-line-subtle bg-surface-elevated shadow-saas-lg py-1.5 z-50 animate-fade-in">
                        <div className="px-3.5 py-2 border-b border-line-subtle">
                          <div className="text-xs font-semibold text-ink truncate">
                            {user?.name || "UniGuru Learner"}
                          </div>
                          <div className="text-[11px] text-ink-muted truncate">
                            {user?.email || ""}
                          </div>
                        </div>

                        <div className="py-1">
                          <button
                            type="button"
                            onClick={() => {
                              setUserDropdownOpen(false);
                              navigate("/dashboard");
                            }}
                            className="w-full px-3.5 py-2 text-left text-xs text-ink-secondary hover:text-ink hover:bg-surface-subtle flex items-center gap-2"
                          >
                            <LayoutDashboard className="w-3.5 h-3.5" />
                            <span>Dashboard</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => openProfileOrSettings("profile")}
                            className="w-full px-3.5 py-2 text-left text-xs text-ink-secondary hover:text-ink hover:bg-surface-subtle flex items-center gap-2"
                          >
                            <UserIcon className="w-3.5 h-3.5" />
                            <span>Profile</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => openProfileOrSettings("preferences")}
                            className="w-full px-3.5 py-2 text-left text-xs text-ink-secondary hover:text-ink hover:bg-surface-subtle flex items-center gap-2"
                          >
                            <Settings className="w-3.5 h-3.5" />
                            <span>Settings</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setUserDropdownOpen(false);
                              navigate("/tools");
                            }}
                            className="w-full px-3.5 py-2 text-left text-xs text-ink-secondary hover:text-ink hover:bg-surface-subtle flex items-center gap-2"
                          >
                            <Wrench className="w-3.5 h-3.5" />
                            <span>Learning Tools</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setUserDropdownOpen(false);
                              navigate("/sanskrit-decoder");
                            }}
                            className="w-full px-3.5 py-2 text-left text-xs text-ink-secondary hover:text-ink hover:bg-surface-subtle flex items-center gap-2"
                          >
                            <Sparkles className="w-3.5 h-3.5 text-accent-cyan" />
                            <span>Sanskrit Decoder</span>
                          </button>
                        </div>

                        <div className="pt-1 border-t border-line-subtle">
                          <button
                            type="button"
                            onClick={() => {
                              setUserDropdownOpen(false);
                              onLogout();
                            }}
                            className="w-full px-3.5 py-2 text-left text-xs font-medium text-status-danger hover:bg-status-danger-soft flex items-center gap-2"
                          >
                            <LogOut className="w-3.5 h-3.5" />
                            <span>{t("logout")}</span>
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Mobile Right Controls */}
            <div className="lg:hidden flex items-center gap-2">
              <ThemeToggle variant="compact" />
              <button
                ref={mobileMenuButtonRef}
                type="button"
                onClick={() => setMobileMenuOpen((v) => !v)}
                aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
                aria-expanded={mobileMenuOpen}
                className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-line-subtle bg-surface text-ink hover:bg-surface-subtle transition-colors"
              >
                {mobileMenuOpen ? (
                  <X className="w-4 h-4" />
                ) : (
                  <Menu className="w-4 h-4" />
                )}
              </button>
            </div>
          </div>
        </div>

        {/* Mobile Menu Dropdown */}
        {mobileMenuOpen && (
          <div
            ref={mobileMenuRef}
            className="lg:hidden border-t border-line-subtle bg-surface shadow-saas-lg animate-fade-in"
          >
            <div className="px-4 py-4 space-y-3 max-h-[calc(100vh-4.5rem)] overflow-y-auto">
              <div className="flex items-center justify-between gap-3 rounded-xl border border-line-subtle bg-surface-subtle px-3.5 py-2">
                <span className="text-xs font-medium text-ink-secondary">
                  Theme
                </span>
                <ThemeToggle variant="segmented" showLabels={true} />
              </div>

              <div className="flex items-center justify-between gap-3 rounded-xl border border-line-subtle bg-surface-subtle px-3.5 py-2">
                <span className="text-xs font-medium text-ink-secondary">
                  {t("language")}
                </span>
                <div className="flex gap-1.5">
                  {(
                    [
                      { code: "en", label: "EN" },
                      { code: "hi", label: "हिंदी" },
                      { code: "mr", label: "मराठी" },
                    ] as const
                  ).map(({ code, label }) => (
                    <button
                      key={code}
                      type="button"
                      onClick={() => changeLanguage(code)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-medium border transition-colors ${
                        i18n.language.startsWith(code)
                          ? "bg-accent text-white border-accent"
                          : "bg-surface text-ink-secondary border-line-subtle"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-1">
                {isLoggedIn && (
                  <>
                    <button
                      type="button"
                      onClick={() => navigate("/dashboard")}
                      className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-ink hover:bg-surface-subtle"
                    >
                      <LayoutDashboard className="w-4 h-4 text-accent" />
                      <span>Dashboard</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate("/chatpage")}
                      className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-ink hover:bg-surface-subtle"
                    >
                      <MessageSquare className="w-4 h-4 text-accent-cyan" />
                      <span>AI Workspace</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate("/tools")}
                      className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-ink hover:bg-surface-subtle"
                    >
                      <Wrench className="w-4 h-4 text-accent-violet" />
                      <span>Learning Tools</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate("/sanskrit-decoder")}
                      className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-ink hover:bg-surface-subtle"
                    >
                      <Sparkles className="w-4 h-4 text-accent-teal" />
                      <span>Sanskrit Decoder</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => openProfileOrSettings("profile")}
                      className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-ink hover:bg-surface-subtle"
                    >
                      <Settings className="w-4 h-4 text-ink-secondary" />
                      <span>Profile &amp; Settings</span>
                    </button>
                  </>
                )}

                <button
                  type="button"
                  onClick={() => navigate("/about")}
                  className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-ink hover:bg-surface-subtle"
                >
                  <Info className="w-4 h-4 text-ink-secondary" />
                  <span>{t("about")}</span>
                </button>
              </div>

              {isLoggedIn ? (
                <Button
                  variant="danger"
                  size="md"
                  fullWidth
                  leftIcon={<LogOut className="w-4 h-4" />}
                  onClick={() => {
                    setMobileMenuOpen(false);
                    onLogout();
                  }}
                >
                  {t("logout")}
                </Button>
              ) : (
                <div className="grid grid-cols-2 gap-2.5 pt-1">
                  <Button
                    variant="outline"
                    size="md"
                    leftIcon={<LogIn className="w-4 h-4" />}
                    onClick={() => navigate("/login")}
                  >
                    {t("login")}
                  </Button>
                  <Button
                    variant="primary"
                    size="md"
                    onClick={() => navigate("/signup")}
                  >
                    {t("signup")}
                  </Button>
                </div>
              )}
            </div>
          </div>
        )}
      </nav>

      {!isChatPage && (
        <ProfileSettingsModal
          isOpen={settingsModal.isOpen}
          onClose={() => setSettingsModal((prev) => ({ ...prev, isOpen: false }))}
          initialTab={settingsModal.tab}
        />
      )}
    </>
  );
};

export default Navbar;
