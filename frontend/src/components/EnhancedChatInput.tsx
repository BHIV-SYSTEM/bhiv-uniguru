import React, { useState, useRef, useEffect, useLayoutEffect, useId } from "react";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import {
  faPaperclip,
  faMicrophone,
  faStop,
  faArrowUp,
  faExpand,
  faCompress,
  faCopy,
  faFile,
  faFilePdf,
  faTimes
} from "@fortawesome/free-solid-svg-icons";
import toast from "react-hot-toast";

// Web Speech API type declarations
declare global {
  interface Window {
    SpeechRecognition: typeof SpeechRecognition;
    webkitSpeechRecognition: typeof SpeechRecognition;
  }
}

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
  onstart: ((this: SpeechRecognition, ev: Event) => any) | null;
  onresult: ((this: SpeechRecognition, ev: SpeechRecognitionEvent) => any) | null;
  onend: ((this: SpeechRecognition, ev: Event) => any) | null;
  onerror: ((this: SpeechRecognition, ev: SpeechRecognitionErrorEvent) => any) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

declare var SpeechRecognition: {
  prototype: SpeechRecognition;
  new(): SpeechRecognition;
};

interface FileAttachment {
  id: string;
  file: File;
  type: 'image' | 'pdf' | 'document';
  preview?: string;
}

interface EnhancedChatInputProps {
  message: string;
  setMessage: (message: string) => void;
  onSendMessage: () => void;
  onKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  isSending: boolean;
  sendDisabled: boolean;
  textareaRef: React.RefObject<HTMLTextAreaElement>;
  onFileUpload?: (file: File) => void;
  attachments?: FileAttachment[];
  onRemoveAttachment?: (id: string) => void;
}

const EnhancedChatInput: React.FC<EnhancedChatInputProps> = ({
  message,
  setMessage,
  onSendMessage,
  onKeyDown,
  isSending,
  sendDisabled,
  textareaRef,
  onFileUpload,
  attachments = [],
  onRemoveAttachment,
}) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const inputId = useId();
  const [isRecording, setIsRecording] = useState(false);
  const [isDragOver, setIsDragOver] = useState(false);
  const isComposing = useRef(false);
  const canSend = !isSending && !sendDisabled && (message.trim().length > 0 || attachments.length > 0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  useLayoutEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = textarea.scrollHeight + "px";
  }, [message, isExpanded, textareaRef]);

  // Calculate stats
  const charCount = message.length;
  const maxChars = 2000;

  // Copy text function
  const handleCopyText = async () => {
    if (message.trim()) {
      try {
        await navigator.clipboard.writeText(message);
        toast.success("Text copied to clipboard!", {
          duration: 2000,
          icon: '📋'
        });
      } catch (err) {
        console.error('Failed to copy text: ', err);
        // Fallback for older browsers
        const textArea = document.createElement('textarea');
        textArea.value = message;
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
        toast.success("Text copied to clipboard!", {
          duration: 2000,
          icon: '📋'
        });
      }
    }
  };

  // File upload handlers
  const handleFileClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file && onFileUpload) {
      onFileUpload(file);
    }
    // Reset the input so the same file can be selected again
    event.target.value = '';
  };

  // Speech recognition functionality
  const [recognition, setRecognition] = useState<SpeechRecognition | null>(null);
  const [isListening, setIsListening] = useState(false);
  const [showSpeechBadge, setShowSpeechBadge] = useState(false);
  const [currentLanguage, setCurrentLanguage] = useState('en-US');

  // Initialize speech recognition
  useEffect(() => {
    const initSpeechRecognition = () => {
      if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
        console.warn('Speech recognition not supported in this browser');
        return;
      }

      try {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const recognitionInstance = new SpeechRecognition();

        // Configure recognition settings
        recognitionInstance.continuous = false;
        recognitionInstance.interimResults = false;
        recognitionInstance.lang = currentLanguage;

        recognitionInstance.onstart = () => {
          console.log('Speech recognition started');
          setIsListening(true);
          toast.success("🎤 Listening... Speak clearly", {
            duration: 2000,
            icon: '🔴'
          });
        };

        recognitionInstance.onresult = (event) => {
          console.log('Speech recognition result:', event);
          const result = event.results[0];
          if (result && result.isFinal) {
            const speechText = result[0].transcript.trim();
            console.log('Final transcript:', speechText);

            if (speechText) {
              // Immediately update the message
              const newMessage = message + (message ? ' ' : '') + speechText;
              setMessage(newMessage);

              // Show speech badge
              setShowSpeechBadge(true);
              setTimeout(() => setShowSpeechBadge(false), 3000);

              toast.success(`✅ "${speechText}"`, {
                duration: 3000,
                icon: '🎤'
              });
            }
          }
        };

        recognitionInstance.onend = () => {
          console.log('Speech recognition ended');
          setIsListening(false);
        };

        recognitionInstance.onerror = (event) => {
          console.error('Speech recognition error:', event);
          setIsListening(false);

          let errorMessage = 'Speech recognition failed';
          switch (event.error) {
            case 'no-speech':
              errorMessage = 'No speech detected. Please speak louder or closer to the microphone.';
              break;
            case 'audio-capture':
              errorMessage = 'No microphone found. Please check your microphone connection.';
              break;
            case 'not-allowed':
              errorMessage = 'Microphone access denied. Please allow microphone access and try again.';
              break;
            case 'network':
              errorMessage = 'Network error. Please check your internet connection.';
              break;
            case 'language-not-supported':
              errorMessage = 'Selected language is not supported. Try English or Hindi.';
              break;
            case 'service-not-allowed':
              errorMessage = 'Speech recognition service is not available.';
              break;
            default:
              errorMessage = `Speech recognition error: ${event.error}`;
          }

          toast.error(errorMessage, {
            duration: 5000,
            icon: '❌'
          });
        };

        setRecognition(recognitionInstance);
      } catch (error) {
        console.error('Failed to initialize speech recognition:', error);
        toast.error('Speech recognition is not available in this browser', {
          duration: 4000,
          icon: '⚠️'
        });
      }
    };

    initSpeechRecognition();
  }, [currentLanguage]); // Re-initialize when language changes

  // Voice recording functionality (fallback for older browsers)
  const startRecording = async () => {
    // Check if speech recognition is available
    if (recognition) {
      try {
        // Check if microphone permission is granted
        const permissionStatus = await navigator.permissions.query({ name: 'microphone' as PermissionName });
        if (permissionStatus.state === 'denied') {
          toast.error("Microphone access denied. Please allow microphone access in your browser settings.", {
            duration: 5000,
            icon: '❌'
          });
          return;
        }

        recognition.start();
        console.log('Started speech recognition with language:', currentLanguage);
      } catch (error) {
        console.error('Error starting speech recognition:', error);
        toast.error("Could not start speech recognition. Please try again.", {
          duration: 4000,
          icon: '❌'
        });
      }
      return;
    }

    // Fallback to basic recording (for browsers without speech recognition)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true
        }
      });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        audioChunksRef.current.push(event.data);
      };

      mediaRecorder.onstop = () => {
        toast.success("Voice recording completed! (Speech-to-text requires a compatible browser)", {
          duration: 3000,
          icon: '🎤'
        });

        // Stop all tracks to release the microphone
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
      toast.success("Recording started... (Basic recording - speech-to-text not available)", {
        duration: 2000,
        icon: '🎤'
      });
    } catch (error) {
      console.error('Error accessing microphone:', error);
      toast.error("Could not access microphone. Please check your microphone permissions.", {
        duration: 4000,
        icon: '❌'
      });
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const handleMicrophoneClick = () => {
    if (isListening) {
      // Stop speech recognition
      if (recognition) {
        try {
          recognition.stop();
        } catch (error) {
          console.error('Error stopping recognition:', error);
          setIsListening(false);
        }
      }
    } else if (isRecording) {
      // Stop basic recording
      stopRecording();
    } else {
      // Start speech recognition or fallback recording
      startRecording();
    }
  };

  // Drag and drop handlers
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);

    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0 && onFileUpload) {
      const file = files[0]; // Take the first file
      onFileUpload(file);
    }
  };

  // Enhanced keyboard handler
  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && (isComposing.current || e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229)) {
      return;
    }

    // Ctrl/Cmd + E to toggle expand
    if ((e.ctrlKey || e.metaKey) && e.key === 'e') {
      e.preventDefault();
      toggleExpanded();
      return;
    }

    // Ctrl/Cmd + Shift + Enter for new line (when expanded)
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'Enter') {
      e.preventDefault();
      const textarea = e.currentTarget;
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;
      const newValue = message.substring(0, start) + '\n' + message.substring(end);
      setMessage(newValue);

      // Set cursor position after the new line
      setTimeout(() => {
        textarea.selectionStart = textarea.selectionEnd = start + 1;
      }, 0);
      return;
    }

    // Call original handler
    onKeyDown(e);
  };

  const handleInput = (event: React.ChangeEvent<HTMLTextAreaElement>) => {
    const value = event.target.value;
    if (value.length > maxChars) return;
    setMessage(value);
  };

  const toggleExpanded = () => {
    setIsExpanded((expanded) => !expanded);
  };

  const microphoneLabel = isListening ? "Stop listening" : isRecording ? "Stop recording"
    : recognition ? "Start voice-to-text" : "Start voice recording";

  return (
    <div className="conversation-composer">
      {attachments.length > 0 && (
        <section className="conversation-attachments" aria-label="Attachments">
          <p>Attached for the next message</p>
          <ul>
            {attachments.map((attachment) => (
              <li key={attachment.id} className="conversation-attachment">
                {attachment.type === "image" && attachment.preview ? (
                  <img src={attachment.preview} alt="" />
                ) : (
                  <span className="conversation-file-icon">
                    <FontAwesomeIcon icon={attachment.type === "pdf" ? faFilePdf : faFile} aria-hidden="true" />
                  </span>
                )}
                <div className="conversation-attachment-text">
                  <strong title={attachment.file.name}>{attachment.file.name}</strong>
                  <span>{(attachment.file.size / 1024 / 1024).toFixed(1)} MB</span>
                </div>
                {onRemoveAttachment && (
                  <button type="button" className="conversation-icon-action conversation-icon-action--remove"
                    onClick={() => onRemoveAttachment(attachment.id)}
                    aria-label={`Remove ${attachment.file.name}`}>
                    <FontAwesomeIcon icon={faTimes} aria-hidden="true" />
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="conversation-composer-panel" data-expanded={isExpanded} data-dragging={isDragOver}
        data-near-limit={charCount > maxChars * 0.9}
        onDragOver={handleDragOver} onDragLeave={handleDragLeave} onDrop={handleDrop}>
        {isDragOver && <div className="conversation-drop-note" aria-hidden="true">Drop a file to attach it</div>}
        <textarea
          id={inputId}
          ref={textareaRef}
          className="conversation-textarea"
          aria-label="Chat message"
          aria-describedby={`${inputId}-hint`}
          placeholder="Ask a question or share a file…"
          rows={1}
          value={message}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          onCompositionStart={() => { isComposing.current = true; }}
          onCompositionEnd={() => { isComposing.current = false; }}
        />

        <div className="conversation-toolbar">
          <div className="conversation-toolbar-tools" role="group" aria-label="Message tools">
            <button type="button" className="conversation-icon-action" onClick={handleFileClick}
              aria-label="Attach file" title="Attach file">
              <FontAwesomeIcon icon={faPaperclip} aria-hidden="true" />
            </button>
            <button type="button" className="conversation-icon-action conversation-toolbar-optional"
              aria-label="Copy draft" title="Copy draft" disabled={!message.trim()} onClick={handleCopyText}>
              <FontAwesomeIcon icon={faCopy} aria-hidden="true" />
            </button>
            {recognition && (
              <select aria-label="Speech input language" value={currentLanguage}
                onChange={(e) => setCurrentLanguage(e.target.value)}>
                <option value="en-US">EN</option>
                <option value="hi-IN">HI</option>
                <option value="mr-IN">MR</option>
              </select>
            )}
            <button type="button" className="conversation-icon-action" data-recording={isListening || isRecording}
              aria-label={microphoneLabel} title={microphoneLabel} onClick={handleMicrophoneClick}>
              <FontAwesomeIcon icon={isListening || isRecording ? faStop : faMicrophone} aria-hidden="true" />
            </button>
            <button type="button" className="conversation-icon-action conversation-toolbar-optional"
              aria-label={isExpanded ? "Collapse composer" : "Expand composer"}
              aria-expanded={isExpanded} aria-controls={inputId} onClick={toggleExpanded}>
              <FontAwesomeIcon icon={isExpanded ? faCompress : faExpand} aria-hidden="true" />
            </button>
          </div>
          <button type="button" className="ui-button ui-button--primary conversation-send"
            aria-label="Send message" aria-busy={isSending || undefined} disabled={!canSend}
            onClick={() => {
              if (canSend && !isComposing.current) onSendMessage();
            }}>
            {isSending ? <span className="conversation-send-spinner" aria-hidden="true" />
              : <FontAwesomeIcon icon={faArrowUp} aria-hidden="true" />}
          </button>

          {/* Integrated Send button inside composer */}
          <BubblyButton
            onClick={onSendMessage}
            variant="primary"
            className="ml-1.5 sm:ml-2 send-button flex items-center justify-center transition-all duration-200 touch-target flex-shrink-0 hover:brightness-110 active:scale-95 focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-400/70 disabled:opacity-45 disabled:cursor-not-allowed"
            disabled={!message.trim() && attachments.length === 0}
            aria-label="Send message"
            style={{
              width: window.innerWidth < 640 ? '36px' : '40px',
              height: window.innerWidth < 640 ? '36px' : '40px',
              borderRadius: '50%',
              background: (message.trim() || attachments.length > 0)
                ? 'linear-gradient(135deg, #7c3aed 0%, #6366f1 55%, #0891b2 100%)'
                : 'rgba(75, 85, 99, 0.45)',
              border: (message.trim() || attachments.length > 0)
                ? '1px solid rgba(196, 181, 253, 0.35)'
                : '1px solid rgba(156, 163, 175, 0.2)',
              boxShadow: (message.trim() || attachments.length > 0)
                ? '0 4px 12px rgba(124, 58, 237, 0.32)'
                : 'none',
            }}
          >
            <FontAwesomeIcon
              className={`transition-all duration-200 ${
                (message.trim() || attachments.length > 0) ? 'text-white text-sm sm:text-base' : 'text-gray-400 text-xs sm:text-sm'
              }`}
              icon={faArrowUp}
            />
          </BubblyButton>
        </div>
      </div>

      <div className="conversation-composer-foot">
        <p id={`${inputId}-hint`} className="conversation-keyboard-hint">Enter to send · Shift+Enter for a new line</p>
        {charCount > 100 && <span className="conversation-character-count">{charCount}/{maxChars}</span>}
        <span className="conversation-composer-status" role="status">
          {isSending ? "Sending message…" : isListening ? "Listening…" : isRecording ? "Recording…" : showSpeechBadge ? "Speech input active" : ""}
        </span>
      </div>

      <input ref={fileInputRef} type="file" accept=".pdf,.doc,.docx,.txt,image/*" onChange={handleFileChange} hidden />
    </div>
  );
};

export default EnhancedChatInput;
