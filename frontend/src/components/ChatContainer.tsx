import React, { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  BookOpen,
  Copy,
  Download,
  LayoutGrid,
  MessageSquarePlus,
  Music,
  PanelRightClose,
  PanelRightOpen,
  Pause,
  Play,
  RefreshCw,
  Square,
  ThumbsDown,
  ThumbsUp,
  Volume2,
  X,
} from "lucide-react";
import toast from "react-hot-toast";
import uniguru from "../assets/uni-logo.png";
import userimage from "../assets/userimage.png";
import guruLogo from "../assets/guru.png";
import SafeImage from "./SafeImage";
import EnhancedChatInput, { FileAttachment } from "./EnhancedChatInput";
import LoadingSpinner from "./LoadingSpinner";
import { MarkdownRenderer } from "./MarkdownRenderer";
import { ChatWelcomeScreen } from "./chat/ChatWelcomeScreen";
import { GuruSelector } from "./chat/GuruSelector";
import { ContextChunk, StructuredCitation } from "./chat/RightContextPanel";
import { ThemeToggle } from "./ui";
import { UniGuruLogoLockup } from "./brand/UniGuruBrandMark";
import { useAuth } from "../context/AuthContext";
import { useChat } from "../context/ChatContext";
import { useGuru } from "../context/GuruContext";
import {
  getChatSessionById,
  readPdf,
  scanImageText,
  sendChatRequest,
  uploadDocumentFile,
} from "../helpers/api-communicator";

export interface ChatMessageMetadata {
  trace_id?: string;
  structured_citations?: StructuredCitation[];
  retrieved_chunks?: Array<{
    index?: number;
    file?: string;
    score?: number;
    content?: string;
  }>;
  confidence_breakdown?: {
    overall?: number;
  };
  consensus_analysis?: {
    contradictions?: unknown[];
  };
  matched_signals?: unknown[];
  rejected_signals?: unknown[];
  downstream_execution?: {
    status?: string;
  };
  [key: string]: unknown;
}

interface RawSessionMessage {
  content: string;
  sender: string;
  timestamp: string | number | Date;
  metadata?: ChatMessageMetadata;
}

export interface ChatMessageItem {
  text: string;
  sender: "user" | "bot";
  timestamp?: Date;
  isLoading?: boolean;
  isError?: boolean;
  retrieved_chunks?: ContextChunk[];
  metadata?: ChatMessageMetadata;
  vaani_audio?: {
    audio_url?: string;
    error?: string;
  };
}

export interface ChatContextSnapshot {
  messageCount: number;
  chunks: ContextChunk[];
  citations: StructuredCitation[];
  metadata?: ChatMessageMetadata;
}

interface ChatContainerProps {
  isHubOpen?: boolean;
  onToggleHub?: () => void;
  onCreateNewChat?: () => void;
  isCreatingChat?: boolean;
  isContextPanelOpen?: boolean;
  onToggleContextPanel?: (open?: boolean) => void;
  onContextSnapshotChange?: (snapshot: ChatContextSnapshot) => void;
  externalPrompt?: string | null;
  onExternalPromptConsumed?: () => void;
}

const ChatContainer: React.FC<ChatContainerProps> = ({
  isHubOpen = false,
  onToggleHub,
  onCreateNewChat,
  isCreatingChat = false,
  isContextPanelOpen = false,
  onToggleContextPanel,
  onContextSnapshotChange,
  externalPrompt,
  onExternalPromptConsumed,
}) => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { currentChatId, registerChat, getCurrentChat } = useChat();
  const { selectedGuru } = useGuru();

  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [message, setMessage] = useState<string>("");
  const [attachments, setAttachments] = useState<FileAttachment[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playingMessageIndex, setPlayingMessageIndex] = useState<number | null>(null);
  const [playingAudioIndex, setPlayingAudioIndex] = useState<number | null>(null);
  const [audioElement, setAudioElement] = useState<HTMLAudioElement | null>(null);
  const [feedbackByIndex, setFeedbackByIndex] = useState<Record<number, "up" | "down">>({});

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const skipNextHistoryLoadRef = useRef<string | null>(null);
  const activeRequestTokenRef = useRef<number>(0);

  const activeChat = getCurrentChat();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Sync latest chunks / citations / metadata up to ChatPage's RightContextPanel
  useEffect(() => {
    if (!onContextSnapshotChange) return;
    const botMessages = messages.filter((m) => m.sender === "bot" && !m.isLoading);
    const latestBot = botMessages[botMessages.length - 1];
    onContextSnapshotChange({
      messageCount: messages.filter((m) => !m.isLoading).length,
      chunks: latestBot?.retrieved_chunks || [],
      citations: Array.isArray(latestBot?.metadata?.structured_citations)
        ? latestBot.metadata!.structured_citations
        : [],
      metadata: latestBot?.metadata,
    });
  }, [messages, onContextSnapshotChange]);

  // Accept external prompt prefills (e.g. from LeftSidebar tools or RightContextPanel)
  useEffect(() => {
    if (externalPrompt) {
      setMessage(externalPrompt);
      onExternalPromptConsumed?.();
      setTimeout(() => textareaRef.current?.focus(), 40);
    }
  }, [externalPrompt, onExternalPromptConsumed]);

  // Also listen for prefill-chat-prompt window events
  useEffect(() => {
    const onPrefill = (e: Event) => {
      const custom = e as CustomEvent<{ prompt?: string }>;
      if (custom.detail?.prompt) {
        setMessage(custom.detail.prompt);
        setTimeout(() => textareaRef.current?.focus(), 40);
      }
    };
    window.addEventListener("prefill-chat-prompt", onPrefill);
    return () => window.removeEventListener("prefill-chat-prompt", onPrefill);
  }, []);

  // Cleanup audio on unmount
  useEffect(() => {
    return () => {
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
      if (audioElement) {
        audioElement.pause();
        audioElement.currentTime = 0;
      }
    };
  }, [audioElement]);

  // Keyboard Escape stops TTS
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && isPlaying) {
        if ("speechSynthesis" in window) {
          window.speechSynthesis.cancel();
          setIsPlaying(false);
          setPlayingMessageIndex(null);
        }
        if (audioElement) {
          audioElement.pause();
          audioElement.currentTime = 0;
          setPlayingAudioIndex(null);
          setAudioElement(null);
        }
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [isPlaying, audioElement]);

  // Clear messages when guru changes
  useEffect(() => {
    setMessages([]);
    setFeedbackByIndex({});
  }, [selectedGuru]);

  // Load chat history when currentChatId changes
  useEffect(() => {
    const loadChatHistory = async () => {
      if (!currentChatId) {
        setMessages([]);
        setFeedbackByIndex({});
        return;
      }
      if (skipNextHistoryLoadRef.current === currentChatId) {
        skipNextHistoryLoadRef.current = null;
        return;
      }
      try {
        const response = await getChatSessionById(currentChatId);
        const chatMessages = (response.chat?.messages || []) as RawSessionMessage[];
        const formatted: ChatMessageItem[] = chatMessages.map((msg) => ({
          text: msg.content,
          sender: msg.sender === "user" ? "user" : "bot",
          timestamp: new Date(msg.timestamp),
          retrieved_chunks:
            msg.metadata && Array.isArray(msg.metadata.retrieved_chunks)
              ? msg.metadata.retrieved_chunks.map((chunk) => ({
                  index: chunk.index || 0,
                  file: chunk.file || "",
                  score: chunk.score || 0,
                  content: chunk.content || "",
                }))
              : [],
          metadata: msg.metadata || undefined,
        }));
        setMessages(formatted);
        setFeedbackByIndex({});
      } catch (error) {
        console.error("Error loading chat history:", error);
        toast.error("Failed to load conversation history", { duration: 2500 });
        setMessages([]);
      }
    };

    loadChatHistory();
  }, [currentChatId]);

  const processAttachments = useCallback(
    async (
      filesToProcess: FileAttachment[]
    ): Promise<{ extractedContent: string; resolvedChatId?: string }> => {
      if (filesToProcess.length === 0) return { extractedContent: "" };

      let extractedContent = "";
      let resolvedChatId: string | undefined = currentChatId || undefined;

      for (const attachment of filesToProcess) {
        try {
          toast.loading(`Processing ${attachment.file.name}...`, {
            id: `process-${attachment.id}`,
          });
          const fname = attachment.file.name.toLowerCase();

          if (attachment.type === "image") {
            const result = await scanImageText(attachment.file);
            if (result?.extractedText) {
              extractedContent += `\n\n[Image: ${attachment.file.name}]\n${result.extractedText}`;
              toast.success("Image text extracted", { id: `process-${attachment.id}` });
            } else {
              toast.success(`Image attached (${attachment.file.name})`, {
                id: `process-${attachment.id}`,
              });
            }
          } else if (attachment.type === "pdf" || fname.endsWith(".pdf")) {
            const result = await readPdf(attachment.file);
            if (result?.extractedText) {
              extractedContent += `\n\n[PDF: ${attachment.file.name}]\n${result.extractedText}`;
              toast.success("PDF processed", { id: `process-${attachment.id}` });
            } else {
              toast.success(`PDF attached (${attachment.file.name})`, {
                id: `process-${attachment.id}`,
              });
            }
          } else if (fname.endsWith(".txt") || fname.endsWith(".md")) {
            const text = await attachment.file.text();
            extractedContent += `\n\n[Document: ${attachment.file.name}]\n${text}`;
            toast.success("Document attached", { id: `process-${attachment.id}` });
          } else {
            const result = await uploadDocumentFile(attachment.file, resolvedChatId);
            if (result?.chatId && !resolvedChatId) {
              resolvedChatId = result.chatId;
            }
            if (result?.extractedText) {
              extractedContent += `\n\n[Document: ${attachment.file.name}]\n${result.extractedText}`;
              toast.success("Document processed", { id: `process-${attachment.id}` });
            } else {
              toast.success(`Document attached (${attachment.file.name})`, {
                id: `process-${attachment.id}`,
              });
            }
          }
        } catch (error) {
          console.error(`Error processing ${attachment.file.name}:`, error);
          toast.error(`Failed to process ${attachment.file.name}`, {
            id: `process-${attachment.id}`,
          });
        }
      }

      return { extractedContent, resolvedChatId };
    },
    [currentChatId]
  );

  const executePromptRequest = useCallback(
    async (
      promptText: string,
      attachedFiles: FileAttachment[],
      priorMessages: ChatMessageItem[]
    ) => {
      if (!selectedGuru || !user) return;
      const requestToken = ++activeRequestTokenRef.current;

      setIsLoading(true);
      const loadingMessage: ChatMessageItem = {
        text: "Thinking...",
        sender: "bot",
        timestamp: new Date(),
        isLoading: true,
      };
      setMessages([...priorMessages, loadingMessage]);

      try {
        const { extractedContent, resolvedChatId } =
          await processAttachments(attachedFiles);
        if (activeRequestTokenRef.current !== requestToken) return;

        const targetChatId = resolvedChatId || currentChatId || undefined;
        let fullMessage = (promptText + extractedContent).trim();
        if (!fullMessage && attachedFiles.length > 0) {
          const names = attachedFiles.map((a) => a.file.name).join(", ");
          fullMessage = `Attached file(s): ${names}. Please review and help with this attachment.`;
        }

        const context = priorMessages
          .slice(-10)
          .filter((m) => !m.isLoading)
          .map((m) => ({
            sender: m.sender,
            content: m.text,
            timestamp: m.timestamp
              ? new Date(m.timestamp).toISOString()
              : new Date().toISOString(),
          }));

        const response = await sendChatRequest(
          fullMessage,
          selectedGuru.id,
          user.id,
          targetChatId,
          context,
          true
        );

        if (activeRequestTokenRef.current !== requestToken) return;

        if (response.aiResponse) {
          const botMessage: ChatMessageItem = {
            text: response.aiResponse.content || "No response content",
            sender: "bot",
            timestamp: new Date(),
            retrieved_chunks: Array.isArray(
              response.aiResponse.metadata?.retrieved_chunks
            )
              ? response.aiResponse.metadata.retrieved_chunks.map(
                  (chunk: {
                    index?: number;
                    file?: string;
                    score?: number;
                    content?: string;
                  }) => ({
                    index: chunk.index || 0,
                    file: chunk.file || "",
                    score: chunk.score || 0,
                    content: chunk.content || "",
                  })
                )
              : [],
            metadata: response.aiResponse.metadata || undefined,
            vaani_audio: response.aiResponse.vaani_audio || null,
          };

          setMessages((prev) => {
            const copy = [...prev];
            if (copy[copy.length - 1]?.isLoading) copy.pop();
            copy.push(botMessage);
            return copy;
          });

          if (response.chat && response.chat.id && !currentChatId) {
            skipNextHistoryLoadRef.current = response.chat.id;
            registerChat(response.chat);
          }
        } else {
          throw new Error("No aiResponse in response");
        }
      } catch (err: unknown) {
        if (activeRequestTokenRef.current !== requestToken) return;

        const apiError = err as {
          code?: string;
          message?: string;
          response?: { data?: { detail?: string } };
        };
        console.error("Error sending message:", err);
        const isTimeout =
          apiError?.code === "ECONNABORTED" ||
          String(apiError?.message || "").toLowerCase().includes("timeout");
        const serverDetail = apiError?.response?.data?.detail;
        const toastText = isTimeout
          ? "Request timed out. Please try again."
          : serverDetail
            ? `Failed to send: ${serverDetail}`
            : "Failed to send message. Please try again.";

        toast.error(toastText, { duration: 3500 });

        const errorMessage: ChatMessageItem = {
          text: isTimeout
            ? "The request timed out while waiting for the response. Please try again."
            : "Sorry, I couldn't complete that response right now. Please try again.",
          sender: "bot",
          timestamp: new Date(),
          isError: true,
          retrieved_chunks: [],
        };

        setMessages((prev) => {
          const copy = [...prev];
          if (copy[copy.length - 1]?.isLoading) copy.pop();
          copy.push(errorMessage);
          return copy;
        });
      } finally {
        if (activeRequestTokenRef.current === requestToken) {
          setIsLoading(false);
        }
      }
    },
    [selectedGuru, user, currentChatId, registerChat, processAttachments]
  );

  const handleSendMessage = async () => {
    if (
      (!message.trim() && attachments.length === 0) ||
      !selectedGuru ||
      !user ||
      isLoading
    ) {
      return;
    }

    const userMessageText = message.trim();
    const attachedFiles = [...attachments];
    setMessage("");
    setAttachments([]);

    const newUserMessage: ChatMessageItem = {
      text:
        userMessageText +
        (attachedFiles.length > 0
          ? ` [${attachedFiles.length} file(s) attached]`
          : ""),
      sender: "user",
      timestamp: new Date(),
    };

    const nextPrior = [...messages, newUserMessage];
    await executePromptRequest(userMessageText, attachedFiles, nextPrior);
  };

  const handleStopGeneration = () => {
    activeRequestTokenRef.current += 1;
    setIsLoading(false);
    setMessages((prev) => {
      const copy = [...prev];
      if (copy[copy.length - 1]?.isLoading) {
        copy.pop();
        copy.push({
          text: "Generation stopped.",
          sender: "bot",
          timestamp: new Date(),
        });
      }
      return copy;
    });
    toast("Stopped waiting for response", { icon: "⏹️" });
  };

  const handleRegenerate = async (botMsgIndex: number) => {
    if (isLoading || !selectedGuru || !user) return;
    // Find nearest preceding user message
    let prevUserIdx = -1;
    for (let i = botMsgIndex - 1; i >= 0; i--) {
      if (messages[i].sender === "user") {
        prevUserIdx = i;
        break;
      }
    }
    if (prevUserIdx === -1) {
      toast.error("No preceding prompt found to regenerate.");
      return;
    }
    const promptToRetry = messages[prevUserIdx].text;
    const priorSlice = messages.slice(0, botMsgIndex);
    await executePromptRequest(promptToRetry, [], priorSlice);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleCopyMessage = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Response copied to clipboard", { duration: 2000 });
    } catch {
      const el = document.createElement("textarea");
      el.value = text;
      document.body.appendChild(el);
      el.select();
      document.execCommand("copy");
      document.body.removeChild(el);
      toast.success("Response copied to clipboard", { duration: 2000 });
    }
  };

  const handleTextToSpeech = (text: string, messageIndex: number) => {
    if (!("speechSynthesis" in window)) {
      toast.error("Text-to-speech is not supported in this browser.");
      return;
    }

    if (isPlaying && playingMessageIndex === messageIndex) {
      if (window.speechSynthesis.paused) {
        window.speechSynthesis.resume();
        toast.success("Audio resumed", { duration: 1000 });
      } else {
        window.speechSynthesis.pause();
        toast.success("Audio paused", { duration: 1000 });
      }
      return;
    }

    window.speechSynthesis.cancel();
    setIsPlaying(false);
    setPlayingMessageIndex(null);

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 0.95;
    utterance.pitch = 1;
    utterance.volume = 0.85;

    const voices = window.speechSynthesis.getVoices();
    const preferredVoice = voices.find(
      (v) =>
        v.name.includes("Google") ||
        v.name.includes("Microsoft") ||
        v.lang.startsWith("en")
    );
    if (preferredVoice) utterance.voice = preferredVoice;

    utterance.onstart = () => {
      setIsPlaying(true);
      setPlayingMessageIndex(messageIndex);
    };
    utterance.onend = () => {
      setIsPlaying(false);
      setPlayingMessageIndex(null);
    };
    utterance.onerror = () => {
      setIsPlaying(false);
      setPlayingMessageIndex(null);
      toast.error("Failed to play audio", { duration: 2000 });
    };

    window.speechSynthesis.speak(utterance);
  };

  const handleStopAudio = () => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      setIsPlaying(false);
      setPlayingMessageIndex(null);
    }
    if (audioElement) {
      audioElement.pause();
      audioElement.currentTime = 0;
      setPlayingAudioIndex(null);
      setAudioElement(null);
    }
  };

  const handlePlayVaaniAudio = async (audioUrl: string, messageIndex: number) => {
    if (playingAudioIndex === messageIndex && audioElement) {
      audioElement.pause();
      setPlayingAudioIndex(null);
      setAudioElement(null);
      return;
    }

    if (audioElement) {
      audioElement.pause();
      audioElement.currentTime = 0;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      setIsPlaying(false);
      setPlayingMessageIndex(null);
    }

    try {
      let finalAudioUrl = audioUrl;
      if (audioUrl.startsWith("/api/v1/agents/download-audio/")) {
        finalAudioUrl = `https://vaani-sentinel-gs6x.onrender.com${audioUrl}`;
      }
      if (!finalAudioUrl.startsWith("data:")) {
        throw new Error("Protected Vaani audio requires a server-side credential provider.");
      }
      const audio = new Audio(finalAudioUrl);
      audio.volume = 0.8;
      audio.onplay = () => {
        setPlayingAudioIndex(messageIndex);
        setAudioElement(audio);
      };
      audio.onended = () => {
        setPlayingAudioIndex(null);
        setAudioElement(null);
      };
      audio.onerror = () => {
        setPlayingAudioIndex(null);
        setAudioElement(null);
        toast.error("Failed to play Vaani audio");
      };
      await audio.play();
    } catch (error) {
      console.error("Error playing Vaani audio:", error);
      toast.error("Failed to load Vaani audio");
    }
  };

  const handleDownloadVaaniAudio = (audioUrl: string, messageIndex: number) => {
    try {
      const link = document.createElement("a");
      link.href = audioUrl;
      link.download = `vaani_audio_${messageIndex}_${Date.now()}.wav`;
      link.target = "_blank";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      toast.success("Audio download started");
    } catch {
      toast.error("Failed to download audio");
    }
  };

  const handleFileUpload = async (file: File) => {
    const fileType = file.type;
    const fileName = file.name.toLowerCase();
    let type: "image" | "pdf" | "document" = "document";
    if (fileType.startsWith("image/")) type = "image";
    else if (fileType === "application/pdf" || fileName.endsWith(".pdf")) type = "pdf";

    const attachment: FileAttachment = {
      id: Date.now().toString(),
      file,
      type,
    };

    if (type === "image") {
      const reader = new FileReader();
      reader.onload = (e) => {
        attachment.preview = e.target?.result as string;
        setAttachments((prev) => [...prev, attachment]);
      };
      reader.readAsDataURL(file);
    } else {
      setAttachments((prev) => [...prev, attachment]);
    }
    toast.success(`${file.name} attached`);
  };

  const handleRemoveAttachment = (id: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== id));
  };

  const isDiagnosticsDebugEnabled = (): boolean => {
    if (import.meta.env.VITE_UNIGURU_DEBUG_DIAGNOSTICS === "true") return true;
    if (typeof window !== "undefined") {
      try {
        const params = new URLSearchParams(window.location.search);
        if (params.get("debug") === "1") return true;
        if (window.localStorage.getItem("uniguru_debug_diagnostics") === "true") {
          return true;
        }
      } catch {
        return false;
      }
    }
    return false;
  };

  const renderGovernancePanel = (metadata?: ChatMessageMetadata) => {
    if (!isDiagnosticsDebugEnabled() || !metadata?.trace_id) return null;
    const confidence = Number(metadata.confidence_breakdown?.overall || 0);
    const contradictions = metadata.consensus_analysis?.contradictions || [];
    const acceptedCount = Array.isArray(metadata.matched_signals)
      ? metadata.matched_signals.length
      : 0;
    const rejectedCount = Array.isArray(metadata.rejected_signals)
      ? metadata.rejected_signals.length
      : 0;
    const downstreamStatus = metadata.downstream_execution?.status || "UNKNOWN";

    return (
      <div className="mt-3 rounded-xl border border-line-subtle bg-surface-muted/70 p-3 text-xs text-ink-secondary">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          <div>
            <div className="text-ink-muted">Confidence</div>
            <div className="font-semibold text-ink">
              {(confidence * 100).toFixed(1)}%
            </div>
          </div>
          <div>
            <div className="text-ink-muted">Contradiction</div>
            <div className="font-semibold text-ink">
              {contradictions.length ? `${contradictions.length} visible` : "none"}
            </div>
          </div>
          <div>
            <div className="text-ink-muted">Signals</div>
            <div className="font-semibold text-ink">
              {acceptedCount} / {rejectedCount}
            </div>
          </div>
          <div>
            <div className="text-ink-muted">Downstream</div>
            <div className="font-semibold text-ink">{downstreamStatus}</div>
          </div>
        </div>
        <div className="mt-2 pt-2 border-t border-line-subtle font-mono text-[11px] break-all">
          Trace: {metadata.trace_id}
        </div>
      </div>
    );
  };

  const totalSourcesCount = messages.reduce(
    (acc, m) =>
      acc +
      (m.retrieved_chunks?.length || 0) +
      (Array.isArray(m.metadata?.structured_citations)
        ? m.metadata!.structured_citations.length
        : 0),
    0
  );

  return (
    <div className="flex flex-col h-full w-full overflow-hidden text-ink bg-transparent">
      {/* Single Floating Studio Header with Unified Hub Toggle */}
      <header className="relative mx-2.5 sm:mx-5 mt-2.5 sm:mt-3 rounded-2xl border border-cyan-500/25 glass-surface shadow-saas-md shrink-0 z-20 px-3 sm:px-4 py-2 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 sm:gap-2.5 min-w-0">
          {/* Primary Single Toggle Button for All ChatPage Controls & Functionality */}
          {onToggleHub && (
            <button
              type="button"
              onClick={onToggleHub}
              aria-expanded={isHubOpen}
              aria-label="Toggle UniGuru Workspace Hub"
              title="Open All-in-One Hub (Ctrl+B)"
              className={`inline-flex items-center gap-2 h-9 px-3 rounded-xl text-xs font-semibold transition-all shrink-0 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                isHubOpen
                  ? "aurora-btn text-white"
                  : "border border-cyan-500/35 bg-gradient-to-r from-blue-600/15 via-cyan-500/15 to-violet-500/15 text-ink hover:border-cyan-400/60 hover:shadow-aurora-glow"
              }`}
            >
              {isHubOpen ? (
                <X className="w-4 h-4 shrink-0" />
              ) : (
                <LayoutGrid className="w-4 h-4 text-accent-cyan shrink-0" />
              )}
              <span className="hidden xs:inline sm:inline">Menu</span>
            </button>
          )}

          <button
            type="button"
            onClick={() => navigate("/")}
            aria-label="Go to UniGuru Home"
            className="hidden md:flex items-center rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-accent shrink-0"
          >
            <UniGuruLogoLockup size="sm" />
          </button>

          <GuruSelector />

          {activeChat?.title && (
            <div className="hidden lg:inline-flex items-center gap-2 pl-2.5 border-l border-line-subtle min-w-0">
              <span className="w-1.5 h-1.5 rounded-full bg-gradient-to-r from-blue-500 to-cyan-400 shrink-0" />
              <span className="text-xs font-medium text-ink-secondary truncate max-w-[180px] xl:max-w-[260px]">
                {activeChat.title}
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
          {isPlaying && (
            <div className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-gradient-to-r from-teal-500/15 to-cyan-500/15 border border-teal-500/30 text-status-success text-xs font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" />
              <span>Speaking</span>
              <button
                type="button"
                onClick={handleStopAudio}
                aria-label="Stop audio"
                className="ml-1 hover:opacity-75"
              >
                <Square className="w-3 h-3 fill-current" />
              </button>
            </div>
          )}

          {onCreateNewChat && (
            <button
              type="button"
              onClick={onCreateNewChat}
              disabled={isCreatingChat || !selectedGuru}
              aria-label="Start new chat"
              title="New Chat"
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded-xl aurora-btn text-white text-xs font-semibold disabled:opacity-45 shrink-0"
            >
              <MessageSquarePlus className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">
                {isCreatingChat ? "Creating…" : "New Chat"}
              </span>
            </button>
          )}

          <ThemeToggle variant="compact" className="hidden sm:inline-flex" />

          {onToggleContextPanel && (
            <button
              type="button"
              onClick={() => onToggleContextPanel()}
              aria-expanded={isContextPanelOpen}
              aria-label="Toggle source and context panel"
              className={`inline-flex items-center gap-1.5 h-9 px-3 rounded-xl border text-xs font-medium transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                isContextPanelOpen
                  ? "bg-gradient-to-r from-blue-600/15 via-cyan-500/15 to-violet-500/15 border-cyan-500/40 text-accent shadow-saas-sm"
                  : "bg-surface/85 border-line-subtle text-ink-secondary hover:text-ink hover:border-cyan-500/40"
              }`}
            >
              {isContextPanelOpen ? (
                <PanelRightClose className="w-4 h-4" />
              ) : (
                <PanelRightOpen className="w-4 h-4" />
              )}
              <span className="hidden md:inline">Sources</span>
              {totalSourcesCount > 0 && (
                <span className="px-1.5 py-0.5 rounded-full bg-gradient-to-r from-blue-600 via-cyan-500 to-violet-500 text-white text-[10px] font-semibold leading-none shadow-saas-sm">
                  {totalSourcesCount}
                </span>
              )}
            </button>
          )}
        </div>
      </header>

      {/* Main Message Scroll Region */}
      <div
        className={`flex-1 min-h-0 overflow-y-auto px-3 sm:px-6 py-5 chat-messages-container ${
          messages.length === 0 ? "flex items-center justify-center" : ""
        }`}
      >
        <div className="w-full max-w-3xl mx-auto">
          {messages.length > 0 ? (
            <div className="flex flex-col gap-6 pb-6">
              {messages.map((msg, index) => {
                const feedback = feedbackByIndex[index];
                const isUser = msg.sender === "user";

                return (
                  <div
                    key={index}
                    className={`uniguru-msg-enter ${
                      isUser ? "flex items-start justify-end gap-3" : "flex flex-col gap-2"
                    }`}
                  >
                    {isUser ? (
                      <>
                        <div className="max-w-[86%] sm:max-w-[74%] rounded-2xl rounded-tr-sm user-bubble-aurora px-4 py-3 text-sm sm:text-[15px] leading-relaxed">
                          <div className="whitespace-pre-wrap break-words">{msg.text}</div>
                        </div>
                        <div className="p-0.5 rounded-xl bg-gradient-to-br from-blue-500 via-cyan-400 to-violet-500 shrink-0 mt-0.5 shadow-saas-sm">
                          <SafeImage
                            src={userimage}
                            alt="User"
                            fallbackType="user"
                            className="w-7 h-7 sm:w-8 sm:h-8 rounded-[10px] object-cover bg-surface"
                          />
                        </div>
                      </>
                    ) : (
                      <article className="w-full">
                        {/* AI Guru Header Row */}
                        <div className="flex items-center gap-2.5 mb-2">
                          <div className="w-7 h-7 rounded-xl bg-gradient-to-br from-blue-600 via-cyan-500 to-violet-600 p-1 flex items-center justify-center shrink-0 shadow-aurora-glow">
                            <SafeImage
                              src={uniguru}
                              alt="UniGuru"
                              fallbackType="guru"
                              className="w-4 h-4 object-contain"
                            />
                          </div>
                          <span className="text-xs font-semibold text-ink">
                            {selectedGuru?.name || "UniGuru"}
                          </span>
                          {selectedGuru?.subject && (
                            <span className="text-[11px] font-medium text-accent-cyan truncate">
                              · {selectedGuru.subject}
                            </span>
                          )}
                        </div>

                        {msg.isLoading ? (
                          <div className="ml-0 sm:ml-9 relative overflow-hidden rounded-2xl border border-cyan-500/30 glass-surface p-4 space-y-3 shadow-aurora-glow">
                            <span
                              aria-hidden="true"
                              className="absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r from-blue-600 via-cyan-400 to-violet-500"
                            />
                            <div className="flex items-center gap-3">
                              <LoadingSpinner size="small" variant="dots" />
                              <span className="text-xs sm:text-sm font-medium aurora-text">
                                {selectedGuru ? `${selectedGuru.name} is thinking…` : "Thinking…"}
                              </span>
                            </div>
                            <div className="space-y-2">
                              <div className="h-2.5 w-3/4 rounded-full ai-thinking-bar" />
                              <div className="h-2.5 w-1/2 rounded-full ai-thinking-bar" />
                            </div>
                          </div>
                        ) : msg.isError ? (
                          <div className="ml-0 sm:ml-9 rounded-2xl border border-status-danger/35 bg-status-danger-soft px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                            <p className="text-sm text-status-danger leading-relaxed">
                              {msg.text}
                            </p>
                            <button
                              type="button"
                              onClick={() => handleRegenerate(index)}
                              disabled={isLoading}
                              className="inline-flex items-center gap-1.5 self-start sm:self-auto px-3 py-1.5 rounded-xl bg-surface border border-line-subtle text-xs font-medium text-ink hover:bg-surface-subtle shrink-0"
                            >
                              <RefreshCw className="w-3.5 h-3.5" />
                              <span>Retry</span>
                            </button>
                          </div>
                        ) : (
                          <div className="ml-0 sm:ml-9 relative overflow-hidden rounded-2xl border border-line-subtle hover:border-cyan-500/35 transition-colors glass-surface px-4 py-4 sm:px-6 sm:py-5 shadow-saas-sm space-y-3">
                            {index === messages.length - 1 && (
                              <span
                                aria-hidden="true"
                                className="absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r from-blue-600/70 via-cyan-400/80 to-violet-500/70"
                              />
                            )}
                            <MarkdownRenderer content={msg.text} />
                            {renderGovernancePanel(msg.metadata)}

                            {/* Structured citations pills */}
                            {Array.isArray(msg.metadata?.structured_citations) &&
                              msg.metadata!.structured_citations.length > 0 && (
                                <div className="flex flex-wrap gap-1.5 pt-1">
                                  {msg.metadata!.structured_citations.map(
                                    (cit: StructuredCitation, cIdx: number) => (
                                      <span
                                        key={cIdx}
                                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/25"
                                        title={cit.heading_context || cit.section || cit.source}
                                      >
                                        <BookOpen className="w-3 h-3 shrink-0" />
                                        <span>
                                          {cit.source}
                                          {cit.slide_number
                                            ? ` · Slide ${cit.slide_number}`
                                            : cit.page
                                              ? ` · p.${cit.page}`
                                              : ""}
                                          {cit.sheet_name ? ` · ${cit.sheet_name}` : ""}
                                        </span>
                                      </span>
                                    )
                                  )}
                                </div>
                              )}

                            {/* Response Action Toolbar */}
                            <div className="pt-2.5 border-t border-line-subtle flex flex-wrap items-center justify-between gap-2">
                              <div className="flex flex-wrap items-center gap-1">
                                <button
                                  type="button"
                                  onClick={() => handleCopyMessage(msg.text)}
                                  aria-label="Copy response"
                                  title="Copy response"
                                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs text-ink-muted hover:text-ink hover:bg-surface-subtle transition-colors"
                                >
                                  <Copy className="w-3.5 h-3.5" />
                                  <span className="hidden sm:inline">Copy</span>
                                </button>

                                {isPlaying && playingMessageIndex === index ? (
                                  <>
                                    <button
                                      type="button"
                                      onClick={() => handleTextToSpeech(msg.text, index)}
                                      aria-label={
                                        window.speechSynthesis?.paused ? "Resume audio" : "Pause audio"
                                      }
                                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs text-accent bg-accent-soft"
                                    >
                                      {window.speechSynthesis?.paused ? (
                                        <Play className="w-3.5 h-3.5" />
                                      ) : (
                                        <Pause className="w-3.5 h-3.5" />
                                      )}
                                      <span className="hidden sm:inline">
                                        {window.speechSynthesis?.paused ? "Resume" : "Pause"}
                                      </span>
                                    </button>
                                    <button
                                      type="button"
                                      onClick={handleStopAudio}
                                      aria-label="Stop audio"
                                      className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs text-status-danger hover:bg-status-danger-soft"
                                    >
                                      <Square className="w-3.5 h-3.5" />
                                    </button>
                                  </>
                                ) : (
                                  <button
                                    type="button"
                                    onClick={() => handleTextToSpeech(msg.text, index)}
                                    aria-label="Read aloud"
                                    title="Read aloud"
                                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs text-ink-muted hover:text-ink hover:bg-surface-subtle transition-colors"
                                  >
                                    <Volume2 className="w-3.5 h-3.5" />
                                    <span className="hidden sm:inline">Listen</span>
                                  </button>
                                )}

                                <button
                                  type="button"
                                  onClick={() => handleRegenerate(index)}
                                  disabled={isLoading}
                                  aria-label="Regenerate response"
                                  title="Regenerate response"
                                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs text-ink-muted hover:text-ink hover:bg-surface-subtle disabled:opacity-40 transition-colors"
                                >
                                  <RefreshCw className="w-3.5 h-3.5" />
                                  <span className="hidden sm:inline">Regenerate</span>
                                </button>

                                {msg.vaani_audio?.audio_url && (
                                  <>
                                    <button
                                      type="button"
                                      onClick={() =>
                                        handlePlayVaaniAudio(msg.vaani_audio!.audio_url!, index)
                                      }
                                      aria-label="Play Vaani audio"
                                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs text-ink-muted hover:text-ink hover:bg-surface-subtle transition-colors"
                                    >
                                      <Music className="w-3.5 h-3.5" />
                                      <span>Vaani</span>
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() =>
                                        handleDownloadVaaniAudio(msg.vaani_audio!.audio_url!, index)
                                      }
                                      aria-label="Download Vaani audio"
                                      className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-xs text-ink-muted hover:text-ink hover:bg-surface-subtle transition-colors"
                                    >
                                      <Download className="w-3.5 h-3.5" />
                                    </button>
                                  </>
                                )}
                              </div>

                              <div className="flex items-center gap-1">
                                {Array.isArray(msg.retrieved_chunks) &&
                                  msg.retrieved_chunks.length > 0 && (
                                    <button
                                      type="button"
                                      onClick={() => {
                                        onContextSnapshotChange?.({
                                          messageCount: messages.filter((m) => !m.isLoading).length,
                                          chunks: msg.retrieved_chunks || [],
                                          citations: Array.isArray(
                                            msg.metadata?.structured_citations
                                          )
                                            ? msg.metadata!.structured_citations
                                            : [],
                                          metadata: msg.metadata,
                                        });
                                        onToggleContextPanel?.(true);
                                      }}
                                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium bg-accent-soft text-accent hover:bg-blue-500/20 transition-colors mr-1"
                                    >
                                      <BookOpen className="w-3.5 h-3.5" />
                                      <span>{msg.retrieved_chunks.length} sources</span>
                                    </button>
                                  )}

                                <button
                                  type="button"
                                  onClick={() => {
                                    setFeedbackByIndex((prev) => {
                                      const next = { ...prev };
                                      if (next[index] === "up") delete next[index];
                                      else next[index] = "up";
                                      return next;
                                    });
                                    if (feedback !== "up") {
                                      toast.success("Thanks for your feedback!", {
                                        id: "msg-feedback",
                                        duration: 1500,
                                      });
                                    }
                                  }}
                                  aria-pressed={feedback === "up"}
                                  aria-label="Helpful response"
                                  className={`p-1.5 rounded-lg transition-colors ${
                                    feedback === "up"
                                      ? "text-status-success bg-status-success-soft"
                                      : "text-ink-muted hover:text-ink hover:bg-surface-subtle"
                                  }`}
                                >
                                  <ThumbsUp className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setFeedbackByIndex((prev) => {
                                      const next = { ...prev };
                                      if (next[index] === "down") delete next[index];
                                      else next[index] = "down";
                                      return next;
                                    });
                                    if (feedback !== "down") {
                                      toast("Feedback noted — try Regenerate or refine your prompt.", {
                                        id: "msg-feedback",
                                        duration: 2000,
                                      });
                                    }
                                  }}
                                  aria-pressed={feedback === "down"}
                                  aria-label="Needs improvement"
                                  className={`p-1.5 rounded-lg transition-colors ${
                                    feedback === "down"
                                      ? "text-status-warning bg-status-warning-soft"
                                      : "text-ink-muted hover:text-ink hover:bg-surface-subtle"
                                  }`}
                                >
                                  <ThumbsDown className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>
                          </div>
                        )}
                      </article>
                    )}
                  </div>
                );
              })}
              <div ref={messagesEndRef} />
            </div>
          ) : selectedGuru ? (
            <ChatWelcomeScreen
              selectedGuru={selectedGuru}
              onSelectPrompt={(prompt) => {
                setMessage(prompt);
                setTimeout(() => textareaRef.current?.focus(), 30);
              }}
              onUploadMaterial={() =>
                window.dispatchEvent(new CustomEvent("open-chat-file-upload"))
              }
              onOpenGuruSwitch={() =>
                window.dispatchEvent(new CustomEvent("open-guru-create"))
              }
            />
          ) : (
            <div className="max-w-lg mx-auto text-center rounded-2xl border border-line-subtle glass-surface p-8 shadow-saas-md space-y-4">
              <div className="w-12 h-12 mx-auto rounded-2xl bg-gradient-to-br from-blue-600/15 via-cyan-500/15 to-violet-600/15 border border-line-subtle flex items-center justify-center">
                <SafeImage src={guruLogo} alt="Guru" fallbackType="guru" className="w-7 h-7" />
              </div>
              <h2 className="text-lg font-semibold text-ink">No Guru Selected</h2>
              <p className="text-sm text-ink-secondary">
                Create or choose a Guru from the sidebar to begin your learning session.
              </p>
              <div className="flex flex-col sm:flex-row justify-center gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => window.dispatchEvent(new CustomEvent("open-guru-create"))}
                  className="px-5 py-2.5 rounded-xl aurora-btn text-white text-sm font-medium"
                >
                  Create Guru
                </button>
                <button
                  type="button"
                  onClick={() => window.dispatchEvent(new CustomEvent("restart-guru-onboarding"))}
                  className="px-5 py-2.5 rounded-xl border border-line-strong bg-surface text-ink text-sm font-medium hover:bg-surface-subtle transition-colors"
                >
                  Guided Setup
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Composer */}
      {selectedGuru && (
        <div className="shrink-0 w-full px-3 sm:px-6 pt-2 pb-4 bg-gradient-to-t from-canvas/90 via-canvas/70 to-transparent">
          <div className="w-full max-w-3xl mx-auto">
            <EnhancedChatInput
              message={message}
              setMessage={setMessage}
              onSendMessage={handleSendMessage}
              onStopGeneration={handleStopGeneration}
              isGenerating={isLoading}
              selectedGuruName={selectedGuru.name}
              onKeyDown={handleKeyDown}
              textareaRef={textareaRef}
              onFileUpload={handleFileUpload}
              attachments={attachments}
              onRemoveAttachment={handleRemoveAttachment}
            />
            <p className="text-center text-[11px] text-ink-muted mt-2">
              UniGuru can make mistakes. Verify important facts with cited sources.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default ChatContainer;
