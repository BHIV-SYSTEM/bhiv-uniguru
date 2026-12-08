import React from "react";
import { Loader2 } from "lucide-react";

interface AuthButtonProps {
  type?: "button" | "submit" | "reset";
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  loading?: boolean;
  variant?: "primary" | "social";
  className?: string;
}

const AuthButton: React.FC<AuthButtonProps> = ({
  type = "button",
  children,
  onClick,
  disabled = false,
  loading = false,
  variant = "primary",
  className = "",
}) => {
  const isDisabled = disabled || loading;

  const variantClasses =
    variant === "primary"
      ? "w-full h-11 px-4 rounded-xl aurora-btn text-white font-semibold text-sm"
      : "w-full h-11 px-4 rounded-xl bg-surface-subtle hover:bg-surface-hover text-ink border border-line-strong font-medium text-sm";

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={isDisabled}
      className={`
        inline-flex items-center justify-center gap-2
        cursor-pointer transition-all duration-150 active:scale-[0.98]
        focus:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface
        disabled:opacity-50 disabled:cursor-not-allowed
        ${variantClasses}
        ${className}
      `}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {children}
    </button>
  );
};

export default AuthButton;
