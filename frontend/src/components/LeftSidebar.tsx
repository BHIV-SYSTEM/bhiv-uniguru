import React, { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  BookOpen,
  Calendar,
  ChevronDown,
  ChevronRight,
  Code2,
  Compass,
  FileText,
  Globe,
  Home,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  MessageSquarePlus,
  Palette,
  Pencil,
  Pin,
  PinOff,
  Plus,
  Search,
  Settings,
  Sliders,
  Sparkles,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import toast from "react-hot-toast";
import { useTranslation } from "react-i18next";
import i18n from "../i18n";
import { useAuth } from "../context/AuthContext";
import { useGuru } from "../context/GuruContext";
import { useChat, ChatSession } from "../context/ChatContext";
import { createCustomGuru } from "../helpers/api-communicator";
import guruLogo from "../assets/guru.png";
import SafeImage from "./SafeImage";
import ConfirmationModal from "./ConfirmationModal";
import RenameModal from "./RenameModal";
import { Badge, Button, Input, Textarea, ThemeToggle } from "./ui";
import { UniGuruLogoLockup } from "./brand/UniGuruBrandMark";
import type { AuroraPalette } from "./StarBackground";

interface LeftSidebarProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenHub?: () => void;
  onCreateNewChat: () => void;
  isCreatingChat: boolean;
  onOpenSettings?: (tab?: "profile" | "preferences") => void;
  onPrefillPrompt?: (prompt: string) => void;
  palette?: AuroraPalette;
  onPaletteChange?: (palette: AuroraPalette) => void;
  onToggleSources?: () => void;
  sourcesCount?: number;
}

const CHAT_PALETTES: Array<{
  id: AuroraPalette;
  label: string;
  swatch: string;
  desc: string;
}> = [
  {
    id: "aurora",
    label: "Electric Aurora",
    swatch: "from-blue-600 via-cyan-400 to-violet-600",
    desc: "Blue · Cyan · Violet",
  },
  {
    id: "violet",
    label: "Cosmic Violet",
    swatch: "from-violet-600 via-fuchsia-500 to-blue-500",
    desc: "Violet · Magenta · Sky",
  },
  {
    id: "teal",
    label: "Teal Ocean",
    swatch: "from-teal-500 via-cyan-400 to-blue-500",
    desc: "Teal · Cyan · Azure",
  },
  {
    id: "coral",
    label: "Sunset Coral",
    swatch: "from-pink-500 via-orange-400 to-violet-600",
    desc: "Magenta · Coral · Glow",
  },
];

interface GuruFormData {
  name: string;
  subject: string;
  description: string;
}

interface GuruPreset extends GuruFormData {
  badge: string;
  tagline: string;
}

const PINNED_CHATS_KEY = "uniguru_pinned_chats";

const SIDEBAR_GURU_GRADIENTS = [
  "from-blue-600 to-cyan-500",
  "from-violet-600 to-blue-500",
  "from-teal-500 to-sky-500",
  "from-fuchsia-600 to-orange-500",
];

function getSidebarGuruGradient(seed: string): string {
  let hash = 0;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) % 997;
  }
  return SIDEBAR_GURU_GRADIENTS[Math.abs(hash) % SIDEBAR_GURU_GRADIENTS.length];
}

const EXPLORE_GURU_PRESETS: GuruPreset[] = [
  {
    badge: "General",
    name: "UniGuru Assistant",
    subject: "Interdisciplinary Learning & Research",
    tagline: "Clear explanations across science, humanities, and study skills",
    description:
      "Balanced AI mentor that explains complex concepts clearly, connects ideas across disciplines, and verifies understanding.",
  },
  {
    badge: "Code",
    name: "Coding Mentor",
    subject: "Programming (Python, TypeScript, Algorithms)",
    tagline: "Clean code, architecture, and step-by-step debugging",
    description:
      "Practical mentor who writes clear code, explains concepts simply, and highlights edge cases and best practices.",
  },
  {
    badge: "Science",
    name: "Science Guru",
    subject: "Physics, Chemistry & Scientific Method",
    tagline: "First-principles intuition and visual analogies",
    description:
      "Explains scientific laws with intuitive analogies, dimensional checks, and clear real-world applications.",
  },
  {
    badge: "Math",
    name: "Mathematics Guru",
    subject: "Mathematics (Algebra, Calculus, Linear Algebra)",
    tagline: "Step-by-step proofs and worked examples",
    description:
      "Patient tutor who walks through derivations step-by-step with worked examples and practice checks.",
  },
  {
    badge: "Language",
    name: "Language Guru",
    subject: "Sanskrit, English, Hindi & Marathi",
    tagline: "Grammar, etymology, translation, and fluent practice",
    description:
      "Guides grammar, Sanskrit dhātu roots, vocabulary nuance, and conversational fluency.",
  },
];

function loadPinnedChatIds(): string[] {
  try {
    const raw = localStorage.getItem(PINNED_CHATS_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function getDateBucket(dateString: string): "Today" | "Yesterday" | "Previous" {
  const date = new Date(dateString);
  if (Number.isNaN(date.getTime())) return "Previous";
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const startOfDate = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const diffDays = Math.round((startOfToday - startOfDate) / (1000 * 60 * 60 * 24));
  if (diffDays <= 0) return "Today";
  if (diffDays === 1) return "Yesterday";
  return "Previous";
}

const LeftSidebar: React.FC<LeftSidebarProps> = ({
  isOpen,
  onClose,
  onOpenHub,
  onCreateNewChat,
  isCreatingChat,
  onOpenSettings,
  onPrefillPrompt,
  palette = "aurora",
  onPaletteChange,
  onToggleSources,
  sourcesCount = 0,
}) => {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { gurus, addGuru, removeGuru, selectedGuru, refreshGurus, selectGuru } = useGuru();
  const { selectChat, currentChatId, deleteChat, renameChat, chatSessions, getChatsByGuru } =
    useChat();
  const { t } = useTranslation();

  const [activeTab, setActiveTab] = useState<"chats" | "gurus" | "tools" | "studio">("chats");
  const [searchQuery, setSearchQuery] = useState("");
  const [guruSearchQuery, setGuruSearchQuery] = useState("");
  const [pinnedIds, setPinnedIds] = useState<string[]>(loadPinnedChatIds);
  const [showExplorePresets, setShowExplorePresets] = useState(false);
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [isCreatingPreset, setIsCreatingPreset] = useState<string | null>(null);
  const [formData, setFormData] = useState<GuruFormData>({
    name: "",
    subject: "",
    description: "",
  });

  const [renameModal, setRenameModal] = useState<{
    isOpen: boolean;
    chatId: string;
    currentName: string;
  }>({ isOpen: false, chatId: "", currentName: "" });

  const [confirmModal, setConfirmModal] = useState<{
    isOpen: boolean;
    type: "guru" | "chat";
    id: string;
    name: string;
  }>({ isOpen: false, type: "guru", id: "", name: "" });

  const sidebarRef = useRef<HTMLDivElement>(null);

  // Listen to global workspace events
  useEffect(() => {
    const onOpenGuruCreate = () => {
      onOpenHub?.();
      setActiveTab("gurus");
      setShowCreateForm(true);
    };
    window.addEventListener("open-guru-create", onOpenGuruCreate);
    return () => {
      window.removeEventListener("open-guru-create", onOpenGuruCreate);
    };
  }, [onOpenHub]);

  // Close drawer on Escape
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  const changeLanguage = (code: "en" | "hi" | "mr") => {
    i18n.changeLanguage(code);
    try {
      localStorage.setItem("i18nextLng", code);
    } catch {
      // ignore storage errors
    }
    toast.success(
      code === "hi"
        ? "भाषा हिंदी में सेट की गई"
        : code === "mr"
          ? "भाषा मराठीत सेट केली"
          : "Language set to English"
    );
  };

  const handleLogout = async () => {
    onClose();
    await logout(navigate);
  };

  const togglePinChat = (chatId: string) => {
    setPinnedIds((prev) => {
      const exists = prev.includes(chatId);
      const next = exists ? prev.filter((id) => id !== chatId) : [chatId, ...prev];
      try {
        localStorage.setItem(PINNED_CHATS_KEY, JSON.stringify(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  // Conversations filtered by search & optionally active guru
  const visibleChats = useMemo(() => {
    const base = selectedGuru ? getChatsByGuru(selectedGuru.id) : chatSessions;
    const q = searchQuery.trim().toLowerCase();
    if (!q) return base;
    return base.filter(
      (chat) =>
        (chat.title || "").toLowerCase().includes(q) ||
        (chat.guru?.name || "").toLowerCase().includes(q)
    );
  }, [selectedGuru, chatSessions, getChatsByGuru, searchQuery]);

  const pinnedChats = useMemo(
    () => visibleChats.filter((c) => pinnedIds.includes(c.id)),
    [visibleChats, pinnedIds]
  );

  const groupedRecentChats = useMemo(() => {
    const unpinned = visibleChats.filter((c) => !pinnedIds.includes(c.id));
    const groups: Record<"Today" | "Yesterday" | "Previous", ChatSession[]> = {
      Today: [],
      Yesterday: [],
      Previous: [],
    };
    unpinned.forEach((chat) => {
      const bucket = getDateBucket(chat.lastActivity || chat.createdAt);
      groups[bucket].push(chat);
    });
    return groups;
  }, [visibleChats, pinnedIds]);

  const handleCreateGuruSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.name.trim() || !formData.subject.trim() || !formData.description.trim()) {
      toast.error("Please fill in all Guru fields");
      return;
    }

    toast.loading("Creating guru...", { id: "create-guru" });
    try {
      const res = await createCustomGuru(
        user?.id || "",
        formData.name.trim(),
        formData.subject.trim(),
        formData.description.trim()
      );
      const newGuru = {
        id: res.chatbot?._id || res.guru?.id || res.id,
        name: res.chatbot?.name || formData.name.trim(),
        subject: res.chatbot?.subject || formData.subject.trim(),
        description: res.chatbot?.description || formData.description.trim(),
        userid: user?.id || "",
      };
      addGuru(newGuru);
      selectGuru(newGuru);
      try {
        await refreshGurus();
      } catch {
        // non-fatal
      }
      setFormData({ name: "", subject: "", description: "" });
      setShowCreateForm(false);
      toast.success("Guru created!", { id: "create-guru" });
    } catch (error) {
      console.error("Error creating guru:", error);
      toast.error("Failed to create guru. Please try again.", { id: "create-guru" });
    }
  };

  const handleQuickCreatePreset = async (preset: GuruPreset) => {
    const existing = gurus.find(
      (g) => g.name.toLowerCase() === preset.name.toLowerCase()
    );
    if (existing) {
      selectGuru(existing);
      setActiveTab("chats");
      toast.success(`Switched to ${existing.name}`);
      return;
    }

    setIsCreatingPreset(preset.name);
    toast.loading(`Adding ${preset.name}...`, { id: "create-guru-preset" });
    try {
      const res = await createCustomGuru(
        user?.id || "",
        preset.name,
        preset.subject,
        preset.description
      );
      const newGuru = {
        id: res.chatbot?._id || res.guru?.id || res.id,
        name: res.chatbot?.name || preset.name,
        subject: res.chatbot?.subject || preset.subject,
        description: res.chatbot?.description || preset.description,
        userid: user?.id || "",
      };
      addGuru(newGuru);
      selectGuru(newGuru);
      try {
        await refreshGurus();
      } catch {
        // non-fatal
      }
      setActiveTab("chats");
      toast.success(`${newGuru.name} is ready!`, { id: "create-guru-preset" });
    } catch (error) {
      console.error("Error creating preset guru:", error);
      toast.error("Could not create Guru. Try again.", { id: "create-guru-preset" });
    } finally {
      setIsCreatingPreset(null);
    }
  };

  const handleConfirmDelete = async () => {
    const { type, id } = confirmModal;
    if (type === "guru") {
      toast.loading("Deleting guru...", { id: "delete-guru" });
      try {
        await removeGuru(id);
        toast.success("Guru deleted", { id: "delete-guru" });
      } catch {
        toast.error("Failed to delete guru", { id: "delete-guru" });
      }
    } else {
      toast.loading("Deleting chat...", { id: "delete-chat" });
      try {
        await deleteChat(id);
        toast.success("Conversation deleted", { id: "delete-chat" });
      } catch {
        toast.error("Failed to delete conversation", { id: "delete-chat" });
      }
    }
  };

  const handleRenameChat = async (newName: string) => {
    if (!newName.trim()) {
      toast.error("Chat name cannot be empty");
      return;
    }
    toast.loading("Renaming chat...", { id: "rename-chat" });
    try {
      await renameChat(renameModal.chatId, newName.trim());
      toast.success("Conversation renamed", { id: "rename-chat" });
    } catch {
      toast.error("Failed to rename conversation", { id: "rename-chat" });
    }
  };

  const handleWorkspaceToolPrompt = (toolLabel: string, promptPrefix: string) => {
    if (!selectedGuru) {
      toast("Select or create a Guru first to use this in chat.", { icon: "💡" });
      setActiveTab("gurus");
      return;
    }
    if (onPrefillPrompt) {
      onPrefillPrompt(promptPrefix);
    } else {
      window.dispatchEvent(
        new CustomEvent("prefill-chat-prompt", { detail: { prompt: promptPrefix } })
      );
    }
    toast.success(`${toolLabel} template loaded into composer`);
    onClose();
  };

  const userInitials = (user?.name || user?.email || "U")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("");

  const filteredGurus = useMemo(() => {
    const q = guruSearchQuery.trim().toLowerCase();
    if (!q) return gurus;
    return gurus.filter(
      (g) =>
        g.name.toLowerCase().includes(q) ||
        g.subject.toLowerCase().includes(q) ||
        (g.description || "").toLowerCase().includes(q)
    );
  }, [gurus, guruSearchQuery]);

  const filteredPresets = useMemo(() => {
    const q = guruSearchQuery.trim().toLowerCase();
    if (!q) return EXPLORE_GURU_PRESETS;
    return EXPLORE_GURU_PRESETS.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.subject.toLowerCase().includes(q) ||
        p.tagline.toLowerCase().includes(q)
    );
  }, [guruSearchQuery]);

  const renderChatRow = (chat: ChatSession) => {
    const isActive = currentChatId === chat.id;
    const isPinned = pinnedIds.includes(chat.id);
    const title = chat.title || `Chat ${chat.id.slice(0, 8)}`;

    return (
      <div
        key={chat.id}
        className={`group relative flex items-center gap-2.5 rounded-xl px-2.5 py-2 transition-all duration-150 cursor-pointer border ${
          isActive
            ? "bg-gradient-to-r from-blue-600/15 via-cyan-500/12 to-violet-500/10 border-cyan-500/35 text-ink shadow-saas-sm"
            : "border-transparent hover:bg-surface/75 hover:border-line-subtle text-ink-secondary hover:text-ink"
        }`}
        onClick={() => {
          selectChat(chat.id);
          onClose();
        }}
        title={`${title} · ${chat.guru?.name || "Guru"} (${chat.messageCount} messages)`}
      >
        {isActive && (
          <span
            aria-hidden="true"
            className="absolute left-0 top-2 bottom-2 w-0.5 rounded-full bg-gradient-to-b from-blue-500 via-cyan-400 to-violet-500"
          />
        )}
        <div
          className={`w-6 h-6 rounded-lg flex items-center justify-center shrink-0 transition-colors ${
            isActive
              ? "bg-gradient-to-br from-blue-600/20 to-cyan-500/20 text-accent-cyan"
              : "bg-surface-subtle/80 text-ink-muted group-hover:text-accent"
          }`}
        >
          <MessageSquare className="w-3.5 h-3.5" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-xs font-medium truncate text-ink">{title}</div>
          <div className="text-[11px] text-ink-muted truncate">
            {chat.guru?.name} · {chat.messageCount} msg{chat.messageCount === 1 ? "" : "s"}
          </div>
        </div>

        {/* Row Actions */}
        <div
          className="flex items-center gap-0.5 opacity-100 lg:opacity-0 lg:group-hover:opacity-100 focus-within:opacity-100 transition-opacity shrink-0"
          onClick={(e) => e.stopPropagation()}
        >
          <button
            type="button"
            onClick={() => togglePinChat(chat.id)}
            aria-label={isPinned ? "Unpin conversation" : "Pin conversation"}
            title={isPinned ? "Unpin" : "Pin"}
            className="inline-flex h-7 w-7 items-center justify-center rounded-md text-ink-muted hover:text-accent hover:bg-surface transition-colors"
          >
            {isPinned ? (
              <PinOff className="w-3.5 h-3.5" />
            ) : (
              <Pin className="w-3.5 h-3.5" />
            )}
          </button>
          <button
            type="button"
            onClick={() => setRenameModal({ isOpen: true, chatId: chat.id, currentName: title })}
            aria-label="Rename conversation"
            title="Rename"
            className="inline-flex h-7 w-7 items-center justify-center rounded-md text-ink-muted hover:text-accent hover:bg-surface transition-colors"
          >
            <Pencil className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setConfirmModal({ isOpen: true, type: "chat", id: chat.id, name: title })}
            aria-label="Delete conversation"
            title="Delete"
            className="inline-flex h-7 w-7 items-center justify-center rounded-md text-ink-muted hover:text-status-danger hover:bg-surface transition-colors"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    );
  };

  return (
    <>
      {/* Backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/45 backdrop-blur-sm z-40 transition-opacity"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Unified All-in-One Workspace Hub Drawer */}
      <aside
        ref={sidebarRef}
        aria-label="UniGuru Unified Control Hub"
        className={`fixed top-0 left-0 h-[100dvh] w-[320px] sm:w-[360px] max-w-[92vw] z-50 flex flex-col border-r border-cyan-500/25 glass-sidebar shadow-saas-lg transition-transform duration-200 ease-out ${
          isOpen ? "translate-x-0 pointer-events-auto" : "-translate-x-full pointer-events-none"
        }`}
      >
        {/* Top Brand & Close Header */}
        <div className="relative flex items-center justify-between px-4 py-3.5 shrink-0">
          <span
            aria-hidden="true"
            className="aurora-hairline absolute inset-x-0 bottom-0 pointer-events-none"
          />
          <UniGuruLogoLockup size="sm" subtitle="All-in-One Studio Hub" />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close workspace hub"
            title="Close Hub (Esc)"
            className="inline-flex h-8 w-8 items-center justify-center rounded-xl border border-line-subtle bg-surface/80 text-ink-muted hover:text-ink hover:border-cyan-500/40 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Quick App Navigation Strip */}
        <div className="px-3.5 pt-3 pb-1 grid grid-cols-4 gap-1.5 shrink-0">
          {(
            [
              { label: "Home", path: "/", icon: Home },
              { label: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
              { label: "Tools", path: "/tools", icon: Wrench },
              { label: "Sanskrit", path: "/sanskrit-decoder", icon: Sparkles },
            ] as const
          ).map(({ label, path, icon: NavIcon }) => (
            <button
              key={path}
              type="button"
              onClick={() => {
                onClose();
                navigate(path);
              }}
              className="flex flex-col items-center justify-center gap-1 py-2 px-1 rounded-xl border border-line-subtle bg-surface/75 hover:bg-surface hover:border-cyan-500/40 text-ink-secondary hover:text-accent transition-all text-[11px] font-medium"
            >
              <NavIcon className="w-3.5 h-3.5 text-accent-cyan" />
              <span className="truncate max-w-full">{label}</span>
            </button>
          ))}
        </div>

        {/* New Chat Primary Action */}
        <div className="p-3.5 pb-2 shrink-0">
          <Button
            variant="primary"
            size="md"
            fullWidth
            loading={isCreatingChat}
            disabled={isCreatingChat}
            onClick={() => {
              if (!selectedGuru) {
                setActiveTab("gurus");
                toast("Select or add a Guru to start a conversation", {
                  id: "select-guru-prompt",
                });
                return;
              }
              onCreateNewChat();
              onClose();
            }}
            leftIcon={<MessageSquarePlus className="w-4 h-4" />}
          >
            {isCreatingChat ? t("creating") : t("newChat")}
          </Button>
        </div>

        {/* 4-Tab Unified Controls Switcher */}
        <div className="px-3.5 pb-2.5 shrink-0">
          <div
            role="tablist"
            aria-label="Workspace Hub sections"
            className="grid grid-cols-4 gap-1 rounded-xl bg-surface-subtle/85 p-1 border border-line-subtle"
          >
            {(
              [
                { id: "chats", label: t("chats"), icon: MessageSquare },
                { id: "gurus", label: t("gurus"), icon: Sparkles },
                { id: "tools", label: "Tools", icon: Wrench },
                { id: "studio", label: "Studio", icon: Sliders },
              ] as const
            ).map(({ id, label, icon: Icon }) => {
              const active = activeTab === id;
              return (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setActiveTab(id)}
                  className={`inline-flex items-center justify-center gap-1 py-1.5 px-1.5 rounded-lg text-[11px] font-medium transition-all ${
                    active
                      ? "bg-gradient-to-r from-blue-600/20 via-cyan-500/20 to-violet-500/20 text-accent border border-cyan-500/35 shadow-saas-sm font-semibold"
                      : "text-ink-secondary hover:text-ink border border-transparent"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">{label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto px-3.5 pb-4 space-y-4 sidebar-scroll min-h-0">
              {/* TAB 1: CONVERSATIONS */}
              {activeTab === "chats" && (
                <div className="space-y-3">
                  {/* Search Conversations */}
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 text-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search conversations..."
                      aria-label="Search conversations"
                      className="w-full h-9 pl-8 pr-8 rounded-lg bg-surface-subtle border border-line-subtle text-xs text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-accent/25 focus:border-accent transition-colors"
                    />
                    {searchQuery && (
                      <button
                        type="button"
                        onClick={() => setSearchQuery("")}
                        aria-label="Clear search"
                        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-ink-muted hover:text-ink"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>

                  {/* Empty State */}
                  {visibleChats.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-line-subtle p-5 text-center space-y-2">
                      <MessageSquare className="w-6 h-6 text-ink-muted mx-auto opacity-60" />
                      <p className="text-xs font-medium text-ink">
                        {searchQuery
                          ? "No matching conversations"
                          : selectedGuru
                            ? `No chats with ${selectedGuru.name} yet`
                            : "No conversations yet"}
                      </p>
                      <p className="text-[11px] text-ink-muted">
                        {searchQuery
                          ? "Try a different keyword or clear the filter."
                          : "Start a new chat or pick a prompt on the welcome screen."}
                      </p>
                    </div>
                  ) : (
                    <>
                      {/* Pinned Conversations */}
                      {pinnedChats.length > 0 && (
                        <div className="space-y-1">
                          <div className="flex items-center gap-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-accent">
                            <Pin className="w-3 h-3" />
                            <span>Pinned</span>
                          </div>
                          <div className="space-y-0.5">
                            {pinnedChats.map(renderChatRow)}
                          </div>
                        </div>
                      )}

                      {/* Recent Conversations Grouped by Date */}
                      {(
                        ["Today", "Yesterday", "Previous"] as const
                      ).map((bucket) => {
                        const items = groupedRecentChats[bucket];
                        if (!items || items.length === 0) return null;
                        return (
                          <div key={bucket} className="space-y-1">
                            <div className="px-2 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                              {bucket}
                            </div>
                            <div className="space-y-0.5">
                              {items.map(renderChatRow)}
                            </div>
                          </div>
                        );
                      })}
                    </>
                  )}
                </div>
              )}

              {/* TAB 2: MY GURUS & EXPLORE GURUS */}
              {activeTab === "gurus" && (
                <div className="space-y-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                      My Gurus ({gurus.length})
                    </span>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setShowCreateForm((v) => !v)}
                      leftIcon={<Plus className="w-3.5 h-3.5" />}
                    >
                      {showCreateForm ? "Close" : "Custom"}
                    </Button>
                  </div>

                  {/* Search Gurus */}
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 text-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                    <input
                      type="text"
                      value={guruSearchQuery}
                      onChange={(e) => setGuruSearchQuery(e.target.value)}
                      placeholder="Filter Gurus by subject or name..."
                      aria-label="Filter Gurus"
                      className="w-full h-9 pl-8 pr-8 rounded-lg bg-surface-subtle border border-line-subtle text-xs text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-accent/25 focus:border-accent transition-colors"
                    />
                    {guruSearchQuery && (
                      <button
                        type="button"
                        onClick={() => setGuruSearchQuery("")}
                        aria-label="Clear Guru filter"
                        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-ink-muted hover:text-ink"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>

                  {/* Create Custom Guru Form */}
                  {showCreateForm && (
                    <form
                      onSubmit={handleCreateGuruSubmit}
                      className="rounded-xl border border-line-subtle bg-surface-subtle p-3.5 space-y-3"
                    >
                      <div className="text-xs font-semibold text-ink">
                        Create Custom Guru
                      </div>
                      <Input
                        label="Name"
                        placeholder="e.g., Physics Mentor"
                        value={formData.name}
                        onChange={(e) =>
                          setFormData({ ...formData, name: e.target.value })
                        }
                        required
                      />
                      <Input
                        label="Subject"
                        placeholder="e.g., Quantum Mechanics"
                        value={formData.subject}
                        onChange={(e) =>
                          setFormData({ ...formData, subject: e.target.value })
                        }
                        required
                      />
                      <Textarea
                        label="Teaching Style"
                        placeholder="How should this Guru explain concepts?"
                        value={formData.description}
                        onChange={(e) =>
                          setFormData({ ...formData, description: e.target.value })
                        }
                        rows={3}
                        required
                      />
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          fullWidth
                          onClick={() => setShowCreateForm(false)}
                        >
                          Cancel
                        </Button>
                        <Button type="submit" variant="primary" size="sm" fullWidth>
                          Create
                        </Button>
                      </div>
                    </form>
                  )}

                  {/* User Gurus List */}
                  {filteredGurus.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-line-subtle p-4 text-center space-y-1.5">
                      <p className="text-xs font-medium text-ink">
                        {guruSearchQuery ? "No matching Gurus" : "No Gurus yet"}
                      </p>
                      <p className="text-[11px] text-ink-muted">
                        {guruSearchQuery
                          ? "Try another subject keyword or add a preset below."
                          : "Create a custom Guru or launch one from Explore Gurus below."}
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-1.5">
                      {filteredGurus.map((guru) => {
                        const isSelected = selectedGuru?.id === guru.id;
                        const grad = getSidebarGuruGradient(guru.name + guru.subject);
                        return (
                          <div
                            key={guru.id}
                            onClick={() => {
                              selectGuru(guru);
                              setActiveTab("chats");
                              onClose();
                            }}
                            className={`group flex items-start gap-2.5 p-2.5 rounded-xl border cursor-pointer transition-all duration-150 ${
                              isSelected
                                ? "bg-accent-soft border-accent/40 ring-1 ring-accent/20 shadow-saas-sm"
                                : "bg-surface/85 border-line-subtle hover:bg-surface hover:border-accent/35 hover:-translate-y-0.5"
                            }`}
                          >
                            <div
                              className={`w-8 h-8 rounded-lg bg-gradient-to-br ${grad} flex items-center justify-center shrink-0 mt-0.5 shadow-saas-sm`}
                            >
                              <SafeImage
                                src={guruLogo}
                                alt=""
                                fallbackType="guru"
                                className="w-4 h-4 object-contain brightness-0 invert"
                              />
                            </div>
                            <div className="min-w-0 flex-1">
                              <div className="flex items-center justify-between gap-1.5">
                                <span className="text-xs font-semibold text-ink truncate">
                                  {guru.name}
                                </span>
                                {isSelected && (
                                  <Badge variant="success" size="sm">
                                    Active
                                  </Badge>
                                )}
                              </div>
                              <div className="text-[11px] text-accent truncate">
                                {guru.subject}
                              </div>
                              <div className="text-[11px] text-ink-muted line-clamp-1 mt-0.5">
                                {guru.description}
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setConfirmModal({
                                  isOpen: true,
                                  type: "guru",
                                  id: guru.id,
                                  name: guru.name,
                                });
                              }}
                              aria-label={`Delete ${guru.name}`}
                              title="Delete Guru"
                              className="p-1 rounded-md text-ink-muted hover:text-status-danger opacity-100 lg:opacity-0 lg:group-hover:opacity-100 transition-opacity shrink-0"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* Explore Gurus (Quick Presets) */}
                  <div className="pt-2 border-t border-line-subtle space-y-2">
                    <button
                      type="button"
                      onClick={() => setShowExplorePresets((v) => !v)}
                      className="w-full flex items-center justify-between px-1 py-1 text-xs font-semibold uppercase tracking-wider text-ink-muted hover:text-ink transition-colors"
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <Compass className="w-3.5 h-3.5 text-accent" />
                        Explore Gurus
                      </span>
                      <ChevronDown
                        className={`w-3.5 h-3.5 transition-transform ${
                          showExplorePresets ? "rotate-180" : ""
                        }`}
                      />
                    </button>

                    {(showExplorePresets || gurus.length === 0 || Boolean(guruSearchQuery)) && (
                      <div className="space-y-1.5">
                        {filteredPresets.map((preset) => {
                          const alreadyAdded = gurus.some(
                            (g) => g.name.toLowerCase() === preset.name.toLowerCase()
                          );
                          return (
                            <button
                              key={preset.name}
                              type="button"
                              disabled={isCreatingPreset === preset.name}
                              onClick={() => handleQuickCreatePreset(preset)}
                              className="w-full text-left rounded-lg border border-line-subtle bg-surface hover:bg-surface-subtle hover:border-line-strong p-2.5 transition-colors disabled:opacity-50"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="text-xs font-semibold text-ink truncate">
                                  {preset.name}
                                </span>
                                <Badge
                                  variant={alreadyAdded ? "success" : "default"}
                                  size="sm"
                                >
                                  {alreadyAdded ? "Added" : "+ Add"}
                                </Badge>
                              </div>
                              <p className="text-[11px] text-ink-secondary line-clamp-1 mt-0.5">
                                {preset.tagline}
                              </p>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* TAB 3: LEARNING TOOLS */}
              {activeTab === "tools" && (
                <div className="space-y-3">
                  <div className="px-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                    Learning Tools
                  </div>

                  <button
                    type="button"
                    onClick={() => navigate("/sanskrit-decoder")}
                    className="w-full text-left rounded-xl border border-cyan-500/30 bg-gradient-to-r from-blue-500/10 via-cyan-500/10 to-teal-500/10 hover:border-cyan-400/50 p-3 transition-all"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-2 text-xs font-semibold text-ink">
                        <span className="text-base text-accent-cyan">ॐ</span>
                        Sanskrit Decoder
                      </span>
                      <Badge variant="success" size="sm">
                        Live
                      </Badge>
                    </div>
                    <p className="text-[11px] text-ink-secondary mt-1">
                      Eight analysis stages, supported knowledge layers, and a concept graph.
                    </p>
                  </button>

                  <button
                    type="button"
                    onClick={() => navigate("/tools")}
                    className="w-full text-left rounded-lg border border-line-subtle bg-surface hover:bg-surface-subtle p-3 transition-colors"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-2 text-xs font-semibold text-ink">
                        <Wrench className="w-3.5 h-3.5 text-accent" />
                        All Learning Tools
                      </span>
                      <ChevronRight className="w-3.5 h-3.5 text-ink-muted" />
                    </div>
                    <p className="text-[11px] text-ink-secondary mt-1">
                      Browse available UniGuru capabilities and tool cards.
                    </p>
                  </button>

                  <div className="pt-2 border-t border-line-subtle space-y-1.5">
                    <div className="px-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                      Quick Studio Modes
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        handleWorkspaceToolPrompt(
                          "Study Planner",
                          "Create a structured weekly study plan with milestones, daily focus blocks, and revision checkpoints for: "
                        )
                      }
                      className="w-full text-left rounded-xl border border-line-subtle bg-surface/80 hover:bg-surface hover:border-blue-500/35 p-2.5 transition-all flex items-start gap-2.5"
                    >
                      <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-500/15 to-cyan-500/15 border border-blue-500/25 flex items-center justify-center shrink-0 mt-0.5">
                        <Calendar className="w-3.5 h-3.5 text-accent" />
                      </div>
                      <div>
                        <div className="text-xs font-semibold text-ink">
                          Study Planner
                        </div>
                        <div className="text-[11px] text-ink-muted">
                          Build a guided revision schedule in chat
                        </div>
                      </div>
                    </button>

                    <button
                      type="button"
                      onClick={() =>
                        handleWorkspaceToolPrompt(
                          "Code Generator",
                          "Write clean, well-documented code with edge cases and explanation for: "
                        )
                      }
                      className="w-full text-left rounded-xl border border-line-subtle bg-surface/80 hover:bg-surface hover:border-violet-500/35 p-2.5 transition-all flex items-start gap-2.5"
                    >
                      <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500/15 to-blue-500/15 border border-violet-500/25 flex items-center justify-center shrink-0 mt-0.5">
                        <Code2 className="w-3.5 h-3.5 text-accent-violet" />
                      </div>
                      <div>
                        <div className="text-xs font-semibold text-ink">
                          Code Generator
                        </div>
                        <div className="text-[11px] text-ink-muted">
                          Generate &amp; explain code with syntax highlighting
                        </div>
                      </div>
                    </button>

                    <button
                      type="button"
                      onClick={() =>
                        handleWorkspaceToolPrompt(
                          "Notes",
                          "Turn the following topic into concise, structured study notes with key definitions and formulas: "
                        )
                      }
                      className="w-full text-left rounded-xl border border-line-subtle bg-surface/80 hover:bg-surface hover:border-teal-500/35 p-2.5 transition-all flex items-start gap-2.5"
                    >
                      <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-teal-500/15 to-sky-500/15 border border-teal-500/25 flex items-center justify-center shrink-0 mt-0.5">
                        <FileText className="w-3.5 h-3.5 text-accent-teal" />
                      </div>
                      <div>
                        <div className="text-xs font-semibold text-ink">
                          Notes
                        </div>
                        <div className="text-[11px] text-ink-muted">
                          Organize concepts into concise study notes
                        </div>
                      </div>
                    </button>

                    {onToggleSources && (
                      <button
                        type="button"
                        onClick={() => {
                          onClose();
                          onToggleSources();
                        }}
                        className="w-full text-left rounded-xl border border-cyan-500/25 bg-gradient-to-r from-blue-500/10 to-cyan-500/10 hover:border-cyan-500/50 p-2.5 transition-all flex items-center justify-between gap-2.5"
                      >
                        <div className="flex items-center gap-2.5">
                          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-600/20 to-cyan-500/20 border border-cyan-500/30 flex items-center justify-center shrink-0">
                            <BookOpen className="w-3.5 h-3.5 text-accent-cyan" />
                          </div>
                          <div>
                            <div className="text-xs font-semibold text-ink">
                              Source &amp; Context Panel
                            </div>
                            <div className="text-[11px] text-ink-muted">
                              Inspect cited chunks &amp; knowledge paths
                            </div>
                          </div>
                        </div>
                        <Badge variant="cyan" size="sm">
                          {sourcesCount}
                        </Badge>
                      </button>
                    )}
                  </div>
                </div>
              )}

              {/* TAB 4: STUDIO THEME, PALETTE & CONTROLS */}
              {activeTab === "studio" && (
                <div className="space-y-4">
                  {/* Interactive Chat Color Palette Switcher */}
                  <div className="space-y-2">
                    <div className="flex items-center gap-1.5 px-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                      <Palette className="w-3.5 h-3.5 text-accent-cyan" />
                      <span>Chat Color Theme</span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      {CHAT_PALETTES.map((item) => {
                        const active = palette === item.id;
                        return (
                          <button
                            key={item.id}
                            type="button"
                            onClick={() => onPaletteChange?.(item.id)}
                            className={`text-left rounded-xl p-2.5 border transition-all ${
                              active
                                ? "border-cyan-500/50 bg-accent-soft shadow-saas-sm ring-1 ring-cyan-500/30"
                                : "border-line-subtle bg-surface/75 hover:bg-surface hover:border-line-strong"
                            }`}
                          >
                            <div
                              className={`h-3.5 w-full rounded-full bg-gradient-to-r ${item.swatch} mb-2`}
                            />
                            <div className="text-xs font-semibold text-ink truncate">
                              {item.label}
                            </div>
                            <div className="text-[10px] text-ink-muted truncate">
                              {item.desc}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Light / Dark / System Mode */}
                  <div className="space-y-2 pt-2 border-t border-line-subtle">
                    <div className="px-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                      Appearance Mode
                    </div>
                    <ThemeToggle variant="segmented" className="w-full justify-between" />
                  </div>

                  {/* Language Selector */}
                  <div className="space-y-2 pt-2 border-t border-line-subtle">
                    <div className="flex items-center gap-1.5 px-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                      <Globe className="w-3.5 h-3.5 text-accent-cyan" />
                      <span>Language</span>
                    </div>
                    <div className="grid grid-cols-3 gap-1.5">
                      {(
                        [
                          { code: "en", label: "English" },
                          { code: "hi", label: "हिंदी" },
                          { code: "mr", label: "मराठी" },
                        ] as const
                      ).map(({ code, label }) => {
                        const active = i18n.language.startsWith(code);
                        return (
                          <button
                            key={code}
                            type="button"
                            onClick={() => changeLanguage(code)}
                            className={`py-2 px-2 rounded-xl border text-xs font-medium transition-all ${
                              active
                                ? "bg-gradient-to-r from-blue-600/15 to-cyan-500/15 border-cyan-500/40 text-accent font-semibold"
                                : "border-line-subtle bg-surface/75 text-ink-secondary hover:text-ink"
                            }`}
                          >
                            {label}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Workspace Actions */}
                  <div className="space-y-1.5 pt-2 border-t border-line-subtle">
                    <div className="px-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                      Account &amp; Workspace
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        window.dispatchEvent(new CustomEvent("restart-guru-onboarding"));
                      }}
                      className="w-full flex items-center justify-between rounded-xl border border-line-subtle bg-surface/75 hover:bg-surface px-3 py-2 text-xs font-medium text-ink transition-colors"
                    >
                      <span>Run Guided Guru Setup</span>
                      <ChevronRight className="w-3.5 h-3.5 text-ink-muted" />
                    </button>
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="w-full flex items-center justify-center gap-2 rounded-xl border border-status-danger/30 bg-status-danger-soft hover:opacity-90 px-3 py-2 text-xs font-semibold text-status-danger transition-opacity"
                    >
                      <LogOut className="w-3.5 h-3.5" />
                      <span>Sign Out</span>
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Bottom Profile & Settings Footer */}
            <div className="p-3 border-t border-line-subtle bg-gradient-to-r from-blue-500/[0.08] via-cyan-500/[0.06] to-violet-500/[0.08] shrink-0 space-y-1.5">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onOpenSettings?.("profile");
                  }}
                  className="flex-1 min-w-0 flex items-center gap-2.5 p-2 rounded-xl hover:bg-surface/80 transition-colors text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 text-white text-xs font-semibold flex items-center justify-center shrink-0">
                    {userInitials || "U"}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-semibold text-ink truncate">
                      {user?.name || "UniGuru Learner"}
                    </div>
                    <div className="text-[11px] text-ink-muted truncate">
                      {user?.email || "Profile & Preferences"}
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onOpenSettings?.("preferences");
                  }}
                  aria-label="Open Settings"
                  title="Settings"
                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-ink-secondary hover:text-ink hover:bg-surface transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent shrink-0"
                >
                  <Settings className="w-4 h-4" />
                </button>
              </div>
            </div>
      </aside>

      {/* Modals */}
      <ConfirmationModal
        isOpen={confirmModal.isOpen}
        onClose={() => setConfirmModal({ ...confirmModal, isOpen: false })}
        onConfirm={handleConfirmDelete}
        title={`Delete ${confirmModal.type === "guru" ? "Guru" : "Conversation"}`}
        message={`Are you sure you want to delete "${confirmModal.name}"? This action cannot be undone.`}
        confirmText="Delete"
        cancelText="Cancel"
        type="danger"
      />

      <RenameModal
        isOpen={renameModal.isOpen}
        onClose={() => setRenameModal({ isOpen: false, chatId: "", currentName: "" })}
        onConfirm={handleRenameChat}
        title="Rename Conversation"
        currentName={renameModal.currentName}
        placeholder="Enter new conversation title..."
        confirmText="Rename"
        cancelText="Cancel"
      />
    </>
  );
};

export default LeftSidebar;
