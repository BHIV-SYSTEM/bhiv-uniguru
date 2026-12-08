import React, { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  FileText,
  Maximize2,
  Mic,
  MicOff,
  Paperclip,
  Square,
  X,
} from "lucide-react";
import toast from "react-hot-toast";

interface SpeechRecognitionEvent extends Event {
  resultIndex: number;
  results: SpeechRecognitionResultList;
}

interface SpeechRecognitionErrorEvent extends Event {
  error: string;
  message?: string;
}

interface SpeechRecognition extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onstart: ((this: SpeechRecognition, ev: Event) => void) | null;
  onresult: ((this: SpeechRecognition, ev: SpeechRecognitionEvent) => void) | null;
  onend: ((this: SpeechRecognition, ev: Event) => void) | null;
  onerror: ((this: SpeechRecognition, ev: SpeechRecognitionErrorEvent) => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognition;

declare global {
  interface Window {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  }
}

export interface FileAttachment {
  id: string;
  file: File;
  type: "image" | "pdf" | "document";
  preview?: string;
}

interface EnhancedChatInputProps {
  message: string;
  setMessage: React.Dispatch<React.SetStateAction<string>>;
  onSendMessage: () => void;
  onStopGeneration?: () => void;
  isGenerating?: boolean;
  selectedGuruName?: string;
  onKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  textareaRef: React.RefObject<HTMLTextAreaElement>;
  onFileUpload?: (file: File) => void;
  attachments?: FileAttachment[];
  onRemoveAttachment?: (id: string) => void;
}

const EnhancedChatInput: React.FC<EnhancedChatInputProps> = ({
  message,
  setMessage,
  onSendMessage,
  onStopGeneration,
  isGenerating = false,
  selectedGuruName,
  onKeyDown,
  textareaRef,
  onFileUpload,
  attachments = [],
  onRemoveAttachment,
}) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isDragOver, setIsDragOver] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [recognition, setRecognition] = useState<SpeechRecognition | null>(null);
  const [isListening, setIsListening] = useState(false);
  const [speechLang, setSpeechLang] = useState("en-US");

  const fileInputRef = useRef<HTMLInputElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const charCount = message.length;
  const maxChars = 4000;
  const canSend = (message.trim().length > 0 || attachments.length > 0) && !isGenerating;

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const maxHeight = isExpanded ? 260 : 140;
    el.style.height = `${Math.min(Math.max(el.scrollHeight, 48), maxHeight)}px`;
  }, [message, isExpanded, textareaRef]);

  useEffect(() => {
    if (!("webkitSpeechRecognition" in window) && !("SpeechRecognition" in window)) {
      return;
    }

    try {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) return;
      const instance = new SR();
      instance.continuous = false;
      instance.interimResults = false;
      instance.lang = speechLang;

      instance.onstart = () => {
        setIsListening(true);
        toast.success("Listening... Speak clearly", { id: "voice-status", duration: 2000 });
      };

      instance.onresult = (event) => {
        const result = event.results[0];
        if (result && result.isFinal) {
          const transcript = result[0].transcript.trim();
          if (transcript) {
            setMessage((prev) => (prev ? `${prev} ${transcript}` : transcript));
            toast.success(`Captured: "${transcript}"`, { id: "voice-status", duration: 2500 });
          }
        }
      };

      instance.onend = () => {
        setIsListening(false);
      };

      instance.onerror = (event) => {
        setIsListening(false);
        const map: Record<string, string> = {
          "no-speech": "No speech detected. Try speaking closer to the microphone.",
          "audio-capture": "No microphone found.",
          "not-allowed": "Microphone permission denied.",
          network: "Network error during speech recognition.",
        };
        toast.error(map[event.error] || `Speech error: ${event.error}`, {
          id: "voice-status",
        });
      };

      setRecognition(instance);
    } catch {
      setRecognition(null);
    }
  }, [speechLang, setMessage]);

  const handleMicrophoneClick = async () => {
    if (isListening && recognition) {
      try {
        recognition.stop();
      } catch {
        setIsListening(false);
      }
      return;
    }

    if (isRecording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      return;
    }

    if (recognition) {
      try {
        recognition.start();
      } catch {
        toast.error("Could not start voice input. Please try again.");
      }
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      audioChunksRef.current = [];
      recorder.ondataavailable = (e) => audioChunksRef.current.push(e.data);
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        toast("Voice capture finished (speech-to-text requires Chrome/Edge).", {
          icon: "🎤",
        });
      };
      recorder.start();
      setIsRecording(true);
    } catch {
      toast.error("Could not access microphone. Check permissions.");
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const val = e.target.value;
    if (val.length > maxChars) return;
    setMessage(val);
  };

  const handleKeyDownLocal = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "e") {
      e.preventDefault();
      setIsExpanded((prev) => !prev);
      return;
    }
    onKeyDown(e);
  };

  useEffect(() => {
    const onOpenUpload = () => {
      fileInputRef.current?.click();
    };
    window.addEventListener("open-chat-file-upload", onOpenUpload);
    return () => window.removeEventListener("open-chat-file-upload", onOpenUpload);
  }, []);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file && onFileUpload) onFileUpload(file);
  };

  return (
    <div className="w-full flex flex-col gap-2">
      {/* File Attachments Preview */}
      {attachments.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {attachments.map((att) => (
            <div
              key={att.id}
              className="flex items-center gap-2 rounded-xl border border-line-subtle glass-surface px-2.5 py-1.5 shadow-saas-sm max-w-xs"
            >
              {att.type === "image" && att.preview ? (
                <img
                  src={att.preview}
                  alt={att.file.name}
                  className="w-7 h-7 rounded object-cover shrink-0"
                />
              ) : (
                <FileText className="w-4 h-4 text-accent-cyan shrink-0" />
              )}
              <div className="min-w-0 flex-1">
                <div className="text-xs font-medium text-ink truncate">
                  {att.file.name}
                </div>
                <div className="text-[10px] text-ink-muted">
                  {(att.file.size / 1024 / 1024).toFixed(2)} MB
                </div>
              </div>
              {onRemoveAttachment && (
                <button
                  type="button"
                  onClick={() => onRemoveAttachment(att.id)}
                  aria-label={`Remove ${att.file.name}`}
                  className="p-1 rounded-md text-ink-muted hover:text-status-danger transition-colors"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Soft Gradient-Bordered Composer Shell with Ambient Aurora Glow */}
      <div className="relative group">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -inset-1 rounded-[26px] bg-gradient-to-r from-blue-600/20 via-cyan-500/20 to-violet-600/20 blur-xl opacity-50 group-focus-within:opacity-95 transition-opacity duration-300"
        />
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragOver(true);
          }}
          onDragLeave={(e) => {
            e.preventDefault();
            setIsDragOver(false);
          }}
          onDrop={handleDrop}
          className={`composer-gradient-shell relative ${
            isDragOver ? "ring-2 ring-accent-cyan/50 scale-[1.005]" : ""
          }`}
        >
          <div className="relative rounded-[21px] bg-surface/95 dark:bg-[#0B1126]/95 backdrop-blur-xl overflow-hidden">
          <textarea
            ref={textareaRef}
            value={message}
            onChange={handleInputChange}
            onKeyDown={handleKeyDownLocal}
            disabled={isGenerating}
            rows={1}
            placeholder="Ask UniGuru anything..."
            aria-label="Message input"
            className="w-full px-5 pt-4 pb-2 bg-transparent text-sm sm:text-[15px] text-ink placeholder:text-ink-muted resize-none focus:outline-none disabled:opacity-60 leading-relaxed"
            style={{
              maxHeight: isExpanded ? 260 : 140,
              overflowY: "auto",
            }}
          />

          {/* Bottom Action Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 pb-3 pt-1.5">
            {/* Left Utility Controls */}
            <div className="flex items-center gap-1 min-w-0">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={isGenerating}
                aria-label="Attach PDF, image, or document"
                title="Attach PDF, image, or document"
                className="inline-flex h-10 w-10 items-center justify-center rounded-xl text-ink-secondary hover:text-accent hover:bg-accent-soft transition-colors disabled:opacity-40 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent sm:h-8 sm:w-8"
              >
                <Paperclip className="w-4 h-4" />
              </button>

              <button
                type="button"
                onClick={handleMicrophoneClick}
                disabled={isGenerating}
                aria-label={isListening ? "Stop voice input" : "Start voice input"}
                title={isListening ? "Stop listening" : "Voice input"}
                className={`inline-flex h-10 w-10 items-center justify-center rounded-xl transition-colors disabled:opacity-40 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent sm:h-8 sm:w-8 ${
                  isListening || isRecording
                    ? "bg-status-danger-soft text-status-danger animate-pulse"
                    : "text-ink-secondary hover:text-accent-cyan hover:bg-accent-soft"
                }`}
              >
                {isListening || isRecording ? (
                  <MicOff className="w-4 h-4" />
                ) : (
                  <Mic className="w-4 h-4" />
                )}
              </button>

              {recognition && (
                <select
                  value={speechLang}
                  onChange={(e) => setSpeechLang(e.target.value)}
                  aria-label="Voice input language"
                  className="h-7 px-2 rounded-lg border border-line-subtle bg-surface-subtle text-[11px] font-medium text-ink-secondary focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <option value="en-US">EN</option>
                  <option value="hi-IN">HI</option>
                  <option value="mr-IN">MR</option>
                </select>
              )}

              {selectedGuruName && (
                <span className="hidden sm:inline-flex items-center gap-1.5 ml-1.5 px-2.5 py-0.5 rounded-full bg-gradient-to-r from-blue-500/10 via-cyan-500/10 to-violet-500/10 border border-cyan-500/25 text-ink-secondary text-[11px] font-medium truncate max-w-[170px]">
                  <span className="w-1.5 h-1.5 rounded-full bg-gradient-to-r from-blue-500 to-cyan-400 shrink-0" />
                  <span className="truncate">{selectedGuruName}</span>
                </span>
              )}
            </div>

            {/* Right Controls */}
            <div className="flex items-center gap-1.5">
              <span className="hidden lg:inline text-[11px] text-ink-muted mr-1">
                Enter to send · Shift+Enter newline
              </span>

              {charCount > 400 && (
                <span
                  className={`text-[11px] font-mono ${
                    charCount > maxChars * 0.9 ? "text-status-warning" : "text-ink-muted"
                  }`}
                >
                  {charCount}/{maxChars}
                </span>
              )}

              <button
                type="button"
                onClick={() => setIsExpanded((v) => !v)}
                aria-label={isExpanded ? "Collapse input" : "Expand input"}
                title={isExpanded ? "Collapse (Ctrl+E)" : "Expand (Ctrl+E)"}
                className="hidden sm:inline-flex h-8 w-8 items-center justify-center rounded-xl text-ink-secondary hover:text-ink hover:bg-surface-subtle transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>

              {isGenerating && onStopGeneration ? (
                <button
                  type="button"
                  onClick={onStopGeneration}
                  aria-label="Stop generation"
                  title="Stop generation"
                  className="inline-flex h-9 px-3 items-center justify-center gap-1.5 rounded-xl bg-status-danger text-white text-xs font-semibold hover:opacity-90 transition-opacity focus:outline-none focus-visible:ring-2 focus-visible:ring-status-danger"
                >
                  <Square className="w-3 h-3 fill-current" />
                  <span>Stop</span>
                </button>
              ) : (
                <button
                  type="button"
                  onClick={onSendMessage}
                  disabled={!canSend}
                  aria-label="Send message"
                  title="Send message"
                  className={`inline-flex h-10 w-10 items-center justify-center rounded-xl transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-accent sm:h-9 sm:w-9 ${
                    canSend
                      ? "aurora-btn text-white"
                      : "bg-surface-subtle text-ink-muted cursor-not-allowed border border-line-subtle"
                  }`}
                >
                  <ArrowUp className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>
        </div>
        </div>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file && onFileUpload) onFileUpload(file);
          e.target.value = "";
        }}
        className="hidden"
        accept=".pdf,.doc,.docx,.txt,.md,.jpg,.jpeg,.png,.gif"
      />
    </div>
  );
};

export default EnhancedChatInput;
