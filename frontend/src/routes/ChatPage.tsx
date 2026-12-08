import React, { useCallback, useEffect, useState } from "react";
import toast from "react-hot-toast";
import ChatContainer, { ChatContextSnapshot } from "../components/ChatContainer";
import LoadingSpinner from "../components/LoadingSpinner";
import GuruOnboarding from "../components/GuruOnboarding";
import LeftSidebar from "../components/LeftSidebar";
import StarsCanvas, { AuroraPalette } from "../components/StarBackground";
import { RightContextPanel } from "../components/chat/RightContextPanel";
import { ProfileSettingsModal } from "../components/chat/ProfileSettingsModal";
import { useGuru } from "../context/GuruContext";
import { useChat } from "../context/ChatContext";

const CHAT_PALETTE_KEY = "uniguru_chat_palette";

function loadInitialPalette(): AuroraPalette {
  try {
    const saved = localStorage.getItem(CHAT_PALETTE_KEY);
    if (saved === "aurora" || saved === "violet" || saved === "teal" || saved === "coral") {
      return saved;
    }
  } catch {
    // ignore storage errors
  }
  return "aurora";
}

interface ChatPageProps {
  onCreateNewChat?: () => void;
  isCreatingChat?: boolean;
}

const ChatPage: React.FC<ChatPageProps> = ({
  onCreateNewChat,
  isCreatingChat,
}) => {
  const { selectedGuru, gurus } = useGuru();
  const { createNewChatManually, getCurrentChat, isLoading: isChatLoading } =
    useChat();

  const [isCreatingChatLocal, setIsCreatingChatLocal] = useState(false);
  const [isPageLoading, setIsPageLoading] = useState(true);
  const [isHubOpen, setIsHubOpen] = useState(false);
  const [palette, setPalette] = useState<AuroraPalette>(loadInitialPalette);
  const [isContextOpen, setIsContextOpen] = useState<boolean>(false);
  const [contextSnapshot, setContextSnapshot] = useState<ChatContextSnapshot>({
    messageCount: 0,
    chunks: [],
    citations: [],
  });
  const [settingsModal, setSettingsModal] = useState<{
    isOpen: boolean;
    tab: "profile" | "preferences";
  }>({ isOpen: false, tab: "profile" });
  const [externalPrompt, setExternalPrompt] = useState<string | null>(null);

  const [showOnboarding, setShowOnboarding] = useState<boolean>(() => {
    try {
      const dismissed =
        localStorage.getItem("guruOnboardingDismissed") === "true";
      return !dismissed;
    } catch {
      return true;
    }
  });

  const actualIsCreatingChat =
    isCreatingChat !== undefined ? isCreatingChat : isCreatingChatLocal;

  const handlePaletteChange = useCallback((next: AuroraPalette) => {
    setPalette(next);
    try {
      localStorage.setItem(CHAT_PALETTE_KEY, next);
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
        e.preventDefault();
        setIsHubOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setIsPageLoading(false);
    }, 500);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (gurus.length > 0 && showOnboarding) {
      try {
        localStorage.setItem("guruOnboardingDismissed", "true");
      } catch {
        // Ignore storage errors
      }
      setShowOnboarding(false);
    }
  }, [gurus.length, showOnboarding]);

  useEffect(() => {
    const handleRestartOnboarding = () => {
      try {
        localStorage.setItem("guruOnboardingDismissed", "false");
      } catch {
        // Ignore storage errors
      }
      setShowOnboarding(true);
    };
    const handleOpenSettings = (e: Event) => {
      const custom = e as CustomEvent<{ tab?: "profile" | "preferences" }>;
      setSettingsModal({
        isOpen: true,
        tab: custom.detail?.tab || "profile",
      });
    };

    window.addEventListener("restart-guru-onboarding", handleRestartOnboarding);
    window.addEventListener("open-profile-settings", handleOpenSettings);
    return () => {
      window.removeEventListener(
        "restart-guru-onboarding",
        handleRestartOnboarding
      );
      window.removeEventListener("open-profile-settings", handleOpenSettings);
    };
  }, []);

  const handleToggleContextPanel = useCallback((force?: boolean) => {
    setIsContextOpen((prev) => (typeof force === "boolean" ? force : !prev));
  }, []);

  const handleCreateNewChat = async () => {
    if (!selectedGuru) {
      toast.error("Please select a guru first");
      return;
    }

    if (onCreateNewChat) {
      onCreateNewChat();
      return;
    }

    setIsCreatingChatLocal(true);
    toast.loading("Creating new chat...", { id: "create-chat-main" });

    try {
      await createNewChatManually(selectedGuru.id);
      toast.success("New chat created!", { id: "create-chat-main" });
    } catch (error) {
      console.error("Error creating new chat:", error);
      toast.error("Failed to create new chat. Please try again.", {
        id: "create-chat-main",
      });
    } finally {
      setIsCreatingChatLocal(false);
    }
  };

  if (isPageLoading || isChatLoading) {
    return (
      <div
        data-chat-palette={palette}
        className="relative h-[100dvh] overflow-hidden flex items-center justify-center bg-canvas"
      >
        <StarsCanvas palette={palette} />
        <div className="relative z-10 glass-surface rounded-2xl p-8 border border-cyan-500/25 shadow-aurora-glow">
          <LoadingSpinner
            size="large"
            variant="gradient-ring"
            text="Preparing your UniGuru Studio…"
          />
        </div>
      </div>
    );
  }

  const activeChat = getCurrentChat();
  const sourcesCount = contextSnapshot.chunks.length + contextSnapshot.citations.length;

  return (
    <div
      data-chat-palette={palette}
      className="relative h-[100dvh] overflow-hidden bg-canvas"
    >
      <div className="fixed inset-0 z-0 pointer-events-none">
        <StarsCanvas palette={palette} />
      </div>

      {/* Unified Slide-Out Workspace Hub Drawer (All Functionality in One Toggle) */}
      <LeftSidebar
        isOpen={isHubOpen}
        onClose={() => setIsHubOpen(false)}
        onOpenHub={() => setIsHubOpen(true)}
        onCreateNewChat={handleCreateNewChat}
        isCreatingChat={actualIsCreatingChat}
        onOpenSettings={(tab = "profile") =>
          setSettingsModal({ isOpen: true, tab })
        }
        onPrefillPrompt={(prompt) => setExternalPrompt(prompt)}
        palette={palette}
        onPaletteChange={handlePaletteChange}
        onToggleSources={() => handleToggleContextPanel()}
        sourcesCount={sourcesCount}
      />

      {/* Full-Viewport AI Conversation Canvas + Optional Right Context Panel */}
      <div className="flex h-[100dvh] relative z-10 overflow-hidden">
        <main className="relative flex-1 min-w-0 flex flex-col overflow-hidden">
          {!selectedGuru && showOnboarding && gurus.length === 0 ? (
            <GuruOnboarding onComplete={() => setShowOnboarding(false)} />
          ) : (
            <ChatContainer
              isHubOpen={isHubOpen}
              onToggleHub={() => setIsHubOpen((prev) => !prev)}
              onCreateNewChat={handleCreateNewChat}
              isCreatingChat={actualIsCreatingChat}
              isContextPanelOpen={isContextOpen}
              onToggleContextPanel={handleToggleContextPanel}
              onContextSnapshotChange={setContextSnapshot}
              externalPrompt={externalPrompt}
              onExternalPromptConsumed={() => setExternalPrompt(null)}
            />
          )}
        </main>

        <RightContextPanel
          isOpen={isContextOpen}
          onClose={() => setIsContextOpen(false)}
          selectedGuru={selectedGuru}
          chatTitle={activeChat?.title || null}
          messageCount={contextSnapshot.messageCount}
          chunks={contextSnapshot.chunks}
          citations={contextSnapshot.citations}
          metadata={contextSnapshot.metadata}
          onSuggestedQuestion={(prompt) => setExternalPrompt(prompt)}
        />
      </div>

      {/* Profile & Settings Modal */}
      <ProfileSettingsModal
        isOpen={settingsModal.isOpen}
        onClose={() => setSettingsModal((prev) => ({ ...prev, isOpen: false }))}
        initialTab={settingsModal.tab}
      />
    </div>
  );
};

export default ChatPage;
