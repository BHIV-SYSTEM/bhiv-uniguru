import React from "react";
import { cn } from "../../utils/cn";

export type BadgeVariant =
  | "default"
  | "accent"
  | "cyan"
  | "violet"
  | "coral"
  | "sage"
  | "warm"
  | "gold"
  | "success"
  | "warning"
  | "danger"
  | "outline";
export type BadgeSize = "sm" | "md";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: BadgeSize;
  dot?: boolean;
}

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  default: "bg-surface-muted/80 text-ink-secondary border-line-subtle",
  accent: "bg-accent-soft text-accent border-accent/25",
  cyan: "bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border-cyan-500/30",
  violet: "bg-violet-500/10 text-violet-700 dark:text-violet-300 border-violet-500/30",
  coral: "bg-orange-500/10 text-orange-700 dark:text-orange-300 border-orange-500/30",
  sage: "bg-teal-500/10 text-teal-700 dark:text-teal-300 border-teal-500/30",
  warm: "bg-violet-500/10 text-violet-700 dark:text-violet-300 border-violet-500/30",
  gold: "bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border-cyan-500/30",
  success: "bg-status-success-soft text-status-success border-status-success/25",
  warning: "bg-status-warning-soft text-status-warning border-status-warning/25",
  danger: "bg-status-danger-soft text-status-danger border-status-danger/25",
  outline: "bg-transparent text-ink-secondary border-line-strong",
};

const SIZE_CLASSES: Record<BadgeSize, string> = {
  sm: "px-2.5 py-0.5 text-[11px]",
  md: "px-3 py-1 text-xs",
};

export const Badge: React.FC<BadgeProps> = ({
  variant = "default",
  size = "sm",
  dot = false,
  className,
  children,
  ...props
}) => (
  <span
    className={cn(
      "inline-flex items-center gap-1.5 rounded-full border font-medium leading-none whitespace-nowrap",
      VARIANT_CLASSES[variant],
      SIZE_CLASSES[size],
      className
    )}
    {...props}
  >
    {dot && (
      <span
        className="h-1.5 w-1.5 rounded-full bg-current shrink-0"
        aria-hidden="true"
      />
    )}
    {children}
  </span>
);
