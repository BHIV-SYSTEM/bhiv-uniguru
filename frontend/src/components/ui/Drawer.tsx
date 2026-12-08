import React, { useId, useRef } from "react";
import { X } from "lucide-react";
import { cn } from "../../utils/cn";
import { useDialogA11y } from "./useDialogA11y";

export type DrawerSide = "left" | "right";
export type DrawerSize = "sm" | "md" | "lg";

export interface DrawerProps {
  isOpen: boolean;
  onClose: () => void;
  side?: DrawerSide;
  size?: DrawerSize;
  title?: string;
  description?: string;
  closeOnBackdrop?: boolean;
  closeOnEscape?: boolean;
  showCloseButton?: boolean;
  children: React.ReactNode;
  footer?: React.ReactNode;
  className?: string;
}

const SIZE_CLASSES: Record<DrawerSize, string> = {
  sm: "w-[280px] max-w-[85vw]",
  md: "w-[340px] max-w-[90vw]",
  lg: "w-[440px] max-w-[92vw]",
};

export const Drawer: React.FC<DrawerProps> = ({
  isOpen,
  onClose,
  side = "left",
  size = "md",
  title,
  description,
  closeOnBackdrop = true,
  closeOnEscape = true,
  showCloseButton = true,
  children,
  footer,
  className,
}) => {
  const panelRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const descriptionId = useId();

  useDialogA11y({
    isOpen,
    onClose,
    containerRef: panelRef,
    closeOnEscape,
  });

  if (!isOpen) return null;

  const handleBackdropMouseDown = (event: React.MouseEvent<HTMLDivElement>) => {
    if (closeOnBackdrop && event.target === event.currentTarget) {
      onClose();
    }
  };

  return (
    <div
      className={cn(
        "fixed inset-0 z-[100] flex bg-black/55 backdrop-blur-sm animate-fade-in",
        side === "right" ? "justify-end" : "justify-start"
      )}
      onMouseDown={handleBackdropMouseDown}
      role="presentation"
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={title ? titleId : undefined}
        aria-describedby={description ? descriptionId : undefined}
        tabIndex={-1}
        className={cn(
          "relative flex h-full flex-col bg-surface-elevated text-ink shadow-saas-lg focus:outline-none",
          side === "left" ? "border-r border-line-subtle" : "border-l border-line-subtle",
          SIZE_CLASSES[size],
          className
        )}
      >
        {(title || description || showCloseButton) && (
          <div className="flex items-start justify-between gap-3 px-5 py-4 border-b border-line-subtle">
            <div className="min-w-0 flex-1">
              {title && (
                <h2 id={titleId} className="text-base font-semibold text-ink truncate">
                  {title}
                </h2>
              )}
              {description && (
                <p id={descriptionId} className="mt-0.5 text-xs text-ink-secondary">
                  {description}
                </p>
              )}
            </div>
            {showCloseButton && (
              <button
                type="button"
                onClick={onClose}
                aria-label="Close panel"
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-ink-muted hover:text-ink hover:bg-surface-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
          </div>
        )}

        <div className="flex-1 overflow-y-auto p-5">{children}</div>

        {footer && (
          <div className="border-t border-line-subtle px-5 py-4 bg-surface-muted/50">{footer}</div>
        )}
      </div>
    </div>
  );
};
