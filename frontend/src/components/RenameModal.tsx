import React, { useState, useLayoutEffect, useId, useRef } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faEdit, faTimes } from '@fortawesome/free-solid-svg-icons';

interface RenameModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (newName: string) => void;
  title: string;
  currentName: string;
  placeholder?: string;
  confirmText?: string;
  cancelText?: string;
}

const RenameModal: React.FC<RenameModalProps> = ({
  isOpen,
  onClose,
  onConfirm,
  title,
  currentName,
  placeholder = "Enter new name...",
  confirmText = 'Rename',
  cancelText = 'Cancel'
}) => {
  const [newName, setNewName] = useState(currentName);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const titleId = useId();
  const errorId = useId();

  useLayoutEffect(() => {
    if (isOpen) setNewName(currentName);
  }, [isOpen, currentName]);

  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    if (!isOpen || !dialog) return;

    const opener = document.activeElement;
    dialog.showModal();
    inputRef.current?.focus();
    inputRef.current?.select();

    return () => {
      dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmedName = newName.trim();
    if (trimmedName && trimmedName !== currentName) {
      onConfirm(trimmedName);
    }
    onClose();
  };

  const handleBackdropClick = (e: React.MouseEvent) => {
    if (e.target === e.currentTarget) {
      onClose();
    }
  };

  const isValid = newName.trim().length > 0;
  const hasChanged = newName.trim() !== currentName;

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      className="fixed inset-0 h-full max-h-none w-full max-w-none overflow-y-auto bg-transparent p-4 text-white backdrop:bg-black/50 backdrop:backdrop-blur-sm open:flex"
      onClick={handleBackdropClick}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div 
        className="ui-card ui-dialog-panel relative m-auto w-full max-w-md [overflow-wrap:anywhere]"
      >
        {/* Close button */}
        <button
          type="button"
          aria-label="Close rename dialog"
          onClick={onClose}
          className="ui-button ui-button--icon ui-button--ghost absolute right-3 top-3"
        >
          <FontAwesomeIcon icon={faTimes} size="sm" aria-hidden="true" />
        </button>

        {/* Content */}
        <form onSubmit={handleSubmit}>
          {/* Icon */}
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--ui-raised)]">
            <FontAwesomeIcon 
              icon={faEdit} 
              className="text-2xl text-purple-400"
            />
          </div>

          {/* Title */}
          <h3 id={titleId} className="ui-title mb-4 text-center">
            {title}
          </h3>

          {/* Input Field */}
          <div className="mb-6">
            <input
              ref={inputRef}
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder={placeholder}
              aria-label={placeholder}
              aria-invalid={!isValid}
              aria-describedby={!isValid ? errorId : undefined}
              className="ui-input"
              maxLength={100}
            />
            <div className="flex justify-between items-center mt-2">
              <span className="text-xs text-gray-400">
                {newName.length}/100 characters
              </span>
              {!isValid && (
                <span id={errorId} className="ui-field-error">
                  Name cannot be empty
                </span>
              )}
            </div>
          </div>

          {/* Buttons */}
          <div className="ui-dialog-actions">
            <button
              type="button"
              onClick={onClose}
              className="ui-button ui-button--secondary"
            >
              {cancelText}
            </button>
            <button
              type="submit"
              disabled={!isValid || !hasChanged}
              className="ui-button ui-button--primary"
            >
              {confirmText}
            </button>
          </div>
        </form>
      </div>
    </dialog>
  );
};

export default RenameModal;
