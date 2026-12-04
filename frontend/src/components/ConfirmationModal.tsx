import React, { useId, useLayoutEffect, useRef } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faTrash, faTimes } from '@fortawesome/free-solid-svg-icons';

interface ConfirmationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  message: React.ReactNode;
  confirmText?: string;
  cancelText?: string;
  type?: 'danger' | 'warning' | 'info';
  icon?: any;
  closeOnBackdrop?: boolean;
  showCloseButton?: boolean;
}

const ConfirmationModal: React.FC<ConfirmationModalProps> = ({
  isOpen,
  onClose,
  onConfirm,
  title,
  message,
  confirmText = 'Delete',
  cancelText = 'Cancel',
  type = 'danger',
  icon = faTrash,
  closeOnBackdrop = true,
  showCloseButton = true
}) => {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const messageId = useId();

  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    if (!isOpen || !dialog) return;

    const opener = document.activeElement;
    dialog.showModal();
    cancelRef.current?.focus();

    return () => {
      dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, [isOpen]);

  if (!isOpen) return null;

  const getTypeStyles = () => {
    switch (type) {
      case 'danger':
        return {
          iconColor: 'text-red-400',
          confirmButton: 'ui-button--danger'
        };
      case 'warning':
        return {
          iconColor: 'text-yellow-400',
          confirmButton: 'ui-button--warning'
        };
      case 'info':
        return {
          iconColor: 'text-blue-400',
          confirmButton: 'ui-button--primary'
        };
      default:
        return {
          iconColor: 'text-red-400',
          confirmButton: 'ui-button--danger'
        };
    }
  };

  const styles = getTypeStyles();

  const handleBackdropClick = (e: React.MouseEvent) => {
    if (closeOnBackdrop && e.target === e.currentTarget) {
      onClose();
    }
  };

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      aria-describedby={messageId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      className="fixed inset-0 h-full max-h-none w-full max-w-none overflow-y-auto bg-transparent p-4 text-white backdrop:bg-black/50 backdrop:backdrop-blur-sm open:flex"
      onClick={handleBackdropClick}
    >
      <div 
        className="ui-card ui-dialog-panel relative m-auto w-full max-w-md [overflow-wrap:anywhere]"
      >
        {/* Close button */}
        {showCloseButton && (
          <button
            type="button"
            aria-label="Close confirmation"
            onClick={onClose}
            className="ui-button ui-button--icon ui-button--ghost absolute right-3 top-3"
          >
            <FontAwesomeIcon icon={faTimes} size="sm" />
          </button>
        )}

        {/* Content */}
        <div>
          {/* Icon */}
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--ui-raised)]">
            <FontAwesomeIcon 
              icon={icon} 
              className={`text-2xl ${styles.iconColor}`}
            />
          </div>

          {/* Title */}
          <h3 id={titleId} className="ui-title mb-2 text-center">
            {title}
          </h3>

          {/* Message */}
          <div id={messageId} className="ui-muted mb-6 text-center leading-relaxed">
            {message}
          </div>

          {/* Buttons */}
          <div className="ui-dialog-actions">
            <button
              ref={cancelRef}
              type="button"
              onClick={onClose}
              className="ui-button ui-button--secondary"
            >
              {cancelText}
            </button>
            <button
              type="button"
              onClick={() => {
                onConfirm();
                onClose();
              }}
              className={`ui-button ${styles.confirmButton}`}
            >
              {confirmText}
            </button>
          </div>
        </div>
      </div>
    </dialog>
  );
};

export default ConfirmationModal;
