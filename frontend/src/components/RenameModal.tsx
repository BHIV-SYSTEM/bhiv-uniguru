import React, { useEffect, useRef, useState } from "react";
import { Pencil } from "lucide-react";
import { Button, Input, Modal } from "./ui";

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
  confirmText = "Rename",
  cancelText = "Cancel",
}) => {
  const [newName, setNewName] = useState(currentName);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isOpen) {
      setNewName(currentName);
      setTimeout(() => {
        if (inputRef.current) {
          inputRef.current.focus();
          inputRef.current.select();
        }
      }, 60);
    }
  }, [isOpen, currentName]);

  const trimmed = newName.trim();
  const isValid = trimmed.length > 0;
  const hasChanged = trimmed !== currentName;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (isValid && hasChanged) {
      onConfirm(trimmed);
    }
    onClose();
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} size="sm" showCloseButton={true}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-accent-soft text-accent flex items-center justify-center shrink-0">
            <Pencil className="w-4 h-4" aria-hidden="true" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-ink">{title}</h3>
            <p className="text-xs text-ink-muted">
              Update the conversation title ({newName.length}/100)
            </p>
          </div>
        </div>

        <Input
          ref={inputRef}
          type="text"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          placeholder={placeholder}
          maxLength={100}
          error={!isValid ? "Name cannot be empty" : undefined}
        />

        <div className="flex justify-end gap-2.5 pt-1">
          <Button type="button" variant="secondary" size="sm" onClick={onClose}>
            {cancelText}
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            disabled={!isValid || !hasChanged}
          >
            {confirmText}
          </Button>
        </div>
      </form>
    </Modal>
  );
};

export default RenameModal;
