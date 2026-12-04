import React, { useState, useEffect } from "react";
import toast from "react-hot-toast";
import ChatContainer from "../components/ChatContainer";
import LoadingSpinner from "../components/LoadingSpinner";
import GuruOnboarding from "../components/GuruOnboarding";
import { useGuru } from "../context/GuruContext";
import { useChat } from "../context/ChatContext";
import LeftSidebar from "../components/LeftSidebar";
import { useTranslation } from "react-i18next";
import guruLogo from "../assets/guru.png";
import "./ChatWorkspace.css";

interface ChatPageProps {
  onCreateNewChat?: () => void;
  isCreatingChat?: boolean;
}

const ChatPage: React.FC<ChatPageProps> = ({ onCreateNewChat, isCreatingChat }) => {
  const { selectedGuru, gurus } = useGuru();
  const { createNewChatManually, isLoading: isChatLoading, getCurrentChat } = useChat();
  const { t } = useTranslation();
  const [isCreatingChatLocal, setIsCreatingChatLocal] = useState(false);
  const [isPageLoading, setIsPageLoading] = useState(true);
  const [showOnboarding, setShowOnboarding] = useState<boolean>(() => {
    try {
      const dismissed = localStorage.getItem('guruOnboardingDismissed') === 'true';
      return !dismissed;
    } catch {
      return true;
    }
  });

  // Use props if provided, otherwise use local state
  const actualIsCreatingChat = isCreatingChat !== undefined ? isCreatingChat : isCreatingChatLocal;

  // Simulate page loading for better UX
  useEffect(() => {
    const timer = setTimeout(() => {
      setIsPageLoading(false);
    }, 800); // Short delay to show loading state

    return () => clearTimeout(timer);
  }, []);

  // Auto-dismiss onboarding once the user has at least one guru
  useEffect(() => {
    if (gurus.length > 0 && showOnboarding) {
      try {
        localStorage.setItem('guruOnboardingDismissed', 'true');
      } catch {
        // Ignore localStorage errors
      }
      setShowOnboarding(false);
    }
  }, [gurus.length, showOnboarding]);

  // Listen for onboarding restart event
  useEffect(() => {
    const handleRestartOnboarding = () => {
      try {
        localStorage.setItem('guruOnboardingDismissed', 'false');
      } catch {
        // Ignore localStorage errors
      }
      setShowOnboarding(true);
    };

    window.addEventListener('restart-guru-onboarding', handleRestartOnboarding);
    return () => {
      window.removeEventListener('restart-guru-onboarding', handleRestartOnboarding);
    };
  }, []);

  const handleOnboardingComplete = () => {
    setShowOnboarding(false);
  };

  // Show loading screen while page is initializing
  if (isPageLoading || isChatLoading) {
    return (
      <div className="workspace-loading">
        <div className="flex items-center justify-center h-full">
          <div className="ui-card p-8" role="status">
            <LoadingSpinner
              size="large"
              variant="orbit"
              text={t("workspace.loading")}
            />
          </div>
        </div>
      </div>
    );
  }

  const handleCreateNewChat = async () => {
    if (!selectedGuru) {
      toast.error("Please select a guru first", {
        icon: '🧙‍♂️'
      });
      return;
    }

    // Use provided handler if available, otherwise use local handler
    if (onCreateNewChat) {
      onCreateNewChat();
      return;
    }

    setIsCreatingChatLocal(true);
    toast.loading("Creating new chat...", { id: "create-chat-main" });

    try {
      await createNewChatManually(selectedGuru.id);
      toast.success("New chat created! 🎉", {
        id: "create-chat-main",
        icon: '💬'
      });
    } catch (error) {
      console.error("Error creating new chat:", error);
      toast.error("Failed to create new chat. Please try again.", { id: "create-chat-main" });
    } finally {
      setIsCreatingChatLocal(false);
    }
  };

  const currentChat = getCurrentChat();
  const conversationTitle = selectedGuru
    ? (currentChat?.guru?._id === selectedGuru.id && currentChat.title) || t("workspace.newConversation")
    : t("workspace.noConversation");

  return (
    <div className="workspace-layout relative z-10 pt-16">
      <div className="workspace-sidebar-slot hidden lg:block shrink-0">
        <LeftSidebar onCreateNewChat={handleCreateNewChat} isCreatingChat={actualIsCreatingChat} />
      </div>

      <main className="workspace-main" aria-labelledby="workspace-title">
        <header className="workspace-header">
          <div className="workspace-heading">
            <p>{t("workspace.title")}</p>
            <h1 id="workspace-title" title={conversationTitle}>{conversationTitle}</h1>
          </div>
          {selectedGuru && (
            <div className="workspace-identity">
              <span className="workspace-icon"><img src={guruLogo} alt="" /></span>
              <div className="min-w-0">
                <strong title={selectedGuru.name}>{selectedGuru.name}</strong>
                <span title={selectedGuru.subject}>{selectedGuru.subject}</span>
              </div>
            </div>
          )}
        </header>

        <div className="workspace-body">
          {!selectedGuru && showOnboarding && gurus.length === 0 && (
            <div className="workspace-onboarding">
              <GuruOnboarding onComplete={handleOnboardingComplete} />
            </div>
          )}

          {(selectedGuru || !showOnboarding || gurus.length > 0) && (
            <ChatContainer />
          )}
        </div>
      </main>
    </div>
  );
};

export default ChatPage;
