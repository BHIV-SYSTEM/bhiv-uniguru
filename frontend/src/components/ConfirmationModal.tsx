import React from "react";
import { AlertTriangle, Info, Trash2 } from "lucide-react";
import { Button, Modal } from "./ui";

interface ConfirmationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  type?: "danger" | "warning" | "info";
  icon?: unknown;
}

const ConfirmationModal: React.FC<ConfirmationModalProps> = ({
  isOpen,
  onClose,
  onConfirm,
  title,
  message,
  confirmText = "Delete",
  cancelText = "Cancel",
  type = "danger",
}) => {
  const IconComponent =
    type === "warning" ? AlertTriangle : type === "info" ? Info : Trash2;
  const iconBadgeClass =
    type === "warning"
      ? "bg-status-warning-soft text-status-warning"
      : type === "info"
        ? "bg-status-info-soft text-status-info"
        : "bg-status-danger-soft text-status-danger";

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      size="sm"
      showCloseButton={true}
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={onClose}>
            {cancelText}
          </Button>
          <Button
            variant={type === "danger" ? "danger" : "primary"}
            size="sm"
            onClick={() => {
              onConfirm();
              onClose();
            }}
          >
            {confirmText}
          </Button>
        </>
      }
    >
      <div className="flex flex-col items-center text-center space-y-3 py-1">
        <div
          className={`w-12 h-12 rounded-2xl flex items-center justify-center ${iconBadgeClass}`}
        >
          <IconComponent className="w-5 h-5" aria-hidden="true" />
        </div>
        <h3 className="text-base font-semibold text-ink">{title}</h3>
        <p className="text-sm text-ink-secondary leading-relaxed">{message}</p>
      </div>
    </Modal>
  );
};

export default ConfirmationModal;
