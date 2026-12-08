import React, { useState, useId } from "react";
import { Eye, EyeOff } from "lucide-react";

interface AuthInputProps {
  type: "text" | "email" | "password";
  name: string;
  placeholder: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  required?: boolean;
  error?: string;
  disabled?: boolean;
  autoComplete?: string;
  className?: string;
  label?: string;
  labelAction?: React.ReactNode;
  helperText?: string;
}

const AuthInput: React.FC<AuthInputProps> = ({
  type,
  name,
  placeholder,
  value,
  onChange,
  required = false,
  error,
  disabled = false,
  autoComplete,
  className = "",
  label,
  labelAction,
  helperText,
}) => {
  const inputId = useId();
  const [showPassword, setShowPassword] = useState(false);
  const isPassword = type === "password";
  const effectiveType = isPassword && showPassword ? "text" : type;

  return (
    <div className={`space-y-1.5 ${className}`}>
      {(label || labelAction) && (
        <div className="flex items-center justify-between gap-2">
          {label && (
            <label
              htmlFor={inputId}
              className="block text-sm font-medium text-ink"
            >
              {label}
            </label>
          )}
          {labelAction}
        </div>
      )}

      <div className="relative">
        <input
          id={inputId}
          type={effectiveType}
          name={name}
          placeholder={placeholder}
          value={value}
          onChange={onChange}
          required={required}
          disabled={disabled}
          autoComplete={autoComplete}
          aria-invalid={Boolean(error)}
          className={`
            block h-11 w-full rounded-xl
            bg-surface/90 dark:bg-surface-subtle
            px-3.5 ${isPassword ? "pr-11" : ""}
            text-sm text-ink placeholder:text-ink-muted
            border transition-all duration-150
            outline-none focus:ring-2
            disabled:opacity-50 disabled:cursor-not-allowed
            ${
              error
                ? "border-status-danger focus:border-status-danger focus:ring-status-danger/20"
                : "border-line-strong focus:border-accent-cyan focus:ring-accent-cyan/25"
            }
          `}
        />

        {isPassword && (
          <button
            type="button"
            onClick={() => setShowPassword((prev) => !prev)}
            disabled={disabled}
            aria-label={showPassword ? "Hide password" : "Show password"}
            className="absolute inset-y-0 right-0 px-3 flex items-center text-ink-muted hover:text-ink transition-colors focus:outline-none focus-visible:text-accent"
          >
            {showPassword ? (
              <EyeOff className="w-4 h-4" />
            ) : (
              <Eye className="w-4 h-4" />
            )}
          </button>
        )}
      </div>

      {helperText && !error && (
        <p className="text-xs text-ink-muted">{helperText}</p>
      )}

      {error && (
        <p
          role="alert"
          className="text-xs font-medium text-status-danger mt-1"
        >
          {error}
        </p>
      )}
    </div>
  );
};

export default AuthInput;
