import { useId, useState } from "react";
import type { ChangeEvent } from "react";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faEye, faEyeSlash } from "@fortawesome/free-solid-svg-icons";

interface AuthInputProps {
  type: "text" | "email" | "password";
  name: string;
  placeholder: string;
  value: string;
  onChange: (e: ChangeEvent<HTMLInputElement>) => void;
  required?: boolean;
  error?: string;
  disabled?: boolean;
  autoComplete?: string;
  className?: string;
  label?: string;
}

export default function AuthInput({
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
}: AuthInputProps) {
  const inputId = useId();
  const errorId = `${inputId}-error`;
  const [showPassword, setShowPassword] = useState(false);
  const isPassword = type === "password";
  const passwordLabel = label?.toLowerCase() ?? "password";

  return (
    <div className={`auth-field ${className}`}>
      {label && (
        <label htmlFor={inputId} className="ui-label">
          {label}
        </label>
      )}

      <div className="auth-field-control">
        <input
          id={inputId}
          type={isPassword && showPassword ? "text" : type}
          name={name}
          placeholder={placeholder}
          value={value}
          onChange={onChange}
          required={required}
          disabled={disabled}
          autoComplete={autoComplete}
          autoCapitalize={isPassword ? "none" : undefined}
          spellCheck={isPassword ? false : undefined}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className={isPassword ? "ui-input auth-password-input" : "ui-input"}
        />
        {isPassword && (
          <button
            type="button"
            className="ui-button ui-button--icon ui-button--ghost auth-password-toggle"
            aria-label={`Show ${passwordLabel}`}
            aria-controls={inputId}
            aria-pressed={showPassword}
            title={`${showPassword ? "Hide" : "Show"} ${passwordLabel}`}
            disabled={disabled}
            onClick={() => setShowPassword((visible) => !visible)}
          >
            <FontAwesomeIcon icon={showPassword ? faEyeSlash : faEye} aria-hidden="true" />
          </button>
        )}
      </div>

      <div aria-live="polite" aria-atomic="true">
        {error && <p id={errorId} className="ui-field-error">{error}</p>}
      </div>
    </div>
  );
}
