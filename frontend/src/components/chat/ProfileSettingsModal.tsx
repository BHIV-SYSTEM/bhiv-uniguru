import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Globe,
  HelpCircle,
  LogOut,
  Palette,
  Sparkles,
  User as UserIcon,
  Wrench,
} from "lucide-react";
import toast from "react-hot-toast";
import i18n from "../../i18n";
import { useAuth } from "../../context/AuthContext";
import { useGuru } from "../../context/GuruContext";
import { useChat } from "../../context/ChatContext";
import { Badge, Button, Modal, Tabs, TabsContent, TabsList, TabsTrigger, ThemeToggle } from "../ui";

interface ProfileSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  initialTab?: "profile" | "preferences";
}

export const ProfileSettingsModal: React.FC<ProfileSettingsModalProps> = ({
  isOpen,
  onClose,
  initialTab = "profile",
}) => {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { gurus } = useGuru();
  const { chatSessions } = useChat();

  const [activeTab, setActiveTab] = useState<string>(initialTab);
  const [currentLang, setCurrentLang] = useState<string>(i18n.language || "en");
  const [helperEnabled, setHelperEnabled] = useState<boolean>(() => {
    try {
      return localStorage.getItem("guruOnboardingDismissed") !== "true";
    } catch {
      return true;
    }
  });

  useEffect(() => {
    if (isOpen) {
      setActiveTab(initialTab);
    }
  }, [isOpen, initialTab]);

  useEffect(() => {
    const onLangChanged = (lng: string) => setCurrentLang(lng);
    i18n.on("languageChanged", onLangChanged);
    return () => {
      i18n.off("languageChanged", onLangChanged);
    };
  }, []);

  const handleLanguageChange = (code: "en" | "hi" | "mr") => {
    i18n.changeLanguage(code);
    try {
      localStorage.setItem("i18nextLng", code);
    } catch {
      // ignore storage errors
    }
    toast.success(
      code === "hi"
        ? "भाषा हिंदी में बदली गई"
        : code === "mr"
          ? "भाषा मराठीत बदलली"
          : "Language switched to English",
      { id: "lang-change" }
    );
  };

  const handleHelperToggle = () => {
    const next = !helperEnabled;
    setHelperEnabled(next);
    try {
      localStorage.setItem("guruOnboardingDismissed", next ? "false" : "true");
    } catch {
      // ignore
    }
    window.dispatchEvent(
      new CustomEvent("helper-ui-changed", { detail: { enabled: next } })
    );
    toast.success(`Helper tips ${next ? "enabled" : "hidden"}`, {
      id: "helper-toggle",
    });
  };

  const handleSignOut = async () => {
    onClose();
    await logout(navigate);
  };

  const initials = (user?.name || user?.email || "U")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || "")
    .join("");

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Account & Workspace Settings"
      description="Manage your UniGuru profile, appearance, and language preferences."
      size="lg"
    >
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="w-full grid grid-cols-2">
          <TabsTrigger value="profile">
            <UserIcon className="w-4 h-4" />
            <span>Profile</span>
          </TabsTrigger>
          <TabsTrigger value="preferences">
            <Palette className="w-4 h-4" />
            <span>Preferences</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="profile" className="space-y-5 pt-2">
          {/* Identity Card */}
          <div className="flex flex-col sm:flex-row sm:items-center gap-4 p-4 rounded-2xl border border-line-subtle bg-surface-subtle">
            <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 text-white font-semibold text-lg flex items-center justify-center shadow-saas-sm shrink-0">
              {initials || "U"}
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-semibold text-ink truncate">
                  {user?.name || "UniGuru Learner"}
                </h3>
                <Badge variant="cyan" size="sm">
                  Active Learner
                </Badge>
              </div>
              <p className="text-sm text-ink-secondary truncate mt-0.5">
                {user?.email || "No email on record"}
              </p>
              {user?.id && (
                <p className="text-[11px] font-mono text-ink-muted mt-1 truncate">
                  ID: {user.id}
                </p>
              )}
            </div>
          </div>

          {/* Real workspace counts */}
          <div className="grid grid-cols-2 gap-3">
            <div className="p-3.5 rounded-xl border border-line-subtle bg-surface">
              <div className="text-xs text-ink-muted">Custom AI Gurus</div>
              <div className="text-2xl font-bold text-ink mt-1">{gurus.length}</div>
            </div>
            <div className="p-3.5 rounded-xl border border-line-subtle bg-surface">
              <div className="text-xs text-ink-muted">Saved Conversations</div>
              <div className="text-2xl font-bold text-ink mt-1">
                {chatSessions.length}
              </div>
            </div>
          </div>

          {/* Quick Workspace Links */}
          <div className="flex flex-wrap gap-2.5 pt-1">
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Wrench className="w-3.5 h-3.5" />}
              onClick={() => {
                onClose();
                navigate("/tools");
              }}
            >
              Learning Tools
            </Button>
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Sparkles className="w-3.5 h-3.5 text-accent-cyan" />}
              onClick={() => {
                onClose();
                navigate("/sanskrit-decoder");
              }}
            >
              Sanskrit Decoder
            </Button>
          </div>

          <div className="pt-3 border-t border-line-subtle flex items-center justify-between">
            <span className="text-xs text-ink-muted">
              Signed in via UniGuru session
            </span>
            <Button
              variant="danger"
              size="sm"
              leftIcon={<LogOut className="w-3.5 h-3.5" />}
              onClick={handleSignOut}
            >
              Sign Out
            </Button>
          </div>
        </TabsContent>

        <TabsContent value="preferences" className="space-y-4 pt-2">
          {/* Appearance */}
          <div className="p-4 rounded-2xl border border-line-subtle bg-surface flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h4 className="text-sm font-semibold text-ink">Color Theme</h4>
              <p className="text-xs text-ink-secondary">
                Choose Light, Dark, or match your system appearance.
              </p>
            </div>
            <ThemeToggle variant="segmented" showLabels={true} />
          </div>

          {/* Language */}
          <div className="p-4 rounded-2xl border border-line-subtle bg-surface flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <Globe className="w-4 h-4 text-accent-cyan mt-0.5 shrink-0" />
              <div>
                <h4 className="text-sm font-semibold text-ink">
                  Interface Language
                </h4>
                <p className="text-xs text-ink-secondary">
                  Applies across workspace labels and navigation.
                </p>
              </div>
            </div>
            <div className="inline-flex rounded-xl bg-surface-subtle p-1 border border-line-subtle">
              {(
                [
                  { code: "en", label: "English" },
                  { code: "hi", label: "हिंदी" },
                  { code: "mr", label: "मराठी" },
                ] as const
              ).map(({ code, label }) => {
                const active = currentLang.startsWith(code);
                return (
                  <button
                    key={code}
                    type="button"
                    onClick={() => handleLanguageChange(code)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                      active
                        ? "bg-surface text-ink shadow-saas-sm"
                        : "text-ink-secondary hover:text-ink"
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Helper UI */}
          <div className="p-4 rounded-2xl border border-line-subtle bg-surface flex items-center justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <HelpCircle className="w-4 h-4 text-accent mt-0.5 shrink-0" />
              <div>
                <h4 className="text-sm font-semibold text-ink">
                  Guided Onboarding Tips
                </h4>
                <p className="text-xs text-ink-secondary">
                  Show helpful step-by-step guidance when creating Gurus.
                </p>
              </div>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={helperEnabled}
              aria-label="Toggle guided onboarding tips"
              onClick={handleHelperToggle}
              className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition-colors ${
                helperEnabled
                  ? "bg-accent border-accent"
                  : "bg-surface-muted border-line-strong"
              }`}
            >
              <span
                className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
                  helperEnabled ? "translate-x-6" : "translate-x-1"
                }`}
              />
            </button>
          </div>
        </TabsContent>
      </Tabs>
    </Modal>
  );
};
