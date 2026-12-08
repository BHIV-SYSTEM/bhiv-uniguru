import React from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import { ThemeMode, useTheme } from "../../context/ThemeContext";
import { cn } from "../../utils/cn";

export interface ThemeToggleProps {
  variant?: "segmented" | "compact";
  showLabels?: boolean;
  className?: string;
}

const OPTIONS: Array<{ value: ThemeMode; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
];

export const ThemeToggle: React.FC<ThemeToggleProps> = ({
  variant = "segmented",
  showLabels = true,
  className,
}) => {
  const { theme, resolvedTheme, setTheme, toggleTheme } = useTheme();

  if (variant === "compact") {
    const isDark = resolvedTheme === "dark";
    return (
      <button
        type="button"
        onClick={toggleTheme}
        aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
        title={isDark ? "Switch to light theme" : "Switch to dark theme"}
        className={cn(
          "inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line-subtle",
          "bg-surface text-ink-secondary hover:text-ink hover:bg-surface-subtle",
          "focus:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors",
          className
        )}
      >
        {isDark ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
      </button>
    );
  }

  return (
    <div
      role="radiogroup"
      aria-label="Theme preference"
      className={cn(
        "inline-flex items-center gap-0.5 rounded-lg bg-surface-subtle p-0.5 border border-line-subtle",
        className
      )}
    >
      {OPTIONS.map(({ value, label, icon: Icon }) => {
        const checked = theme === value;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={checked}
            aria-label={`${label} theme`}
            onClick={() => setTheme(value)}
            className={cn(
              "inline-flex items-center justify-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition-all duration-150",
              "focus:outline-none focus-visible:ring-2 focus-visible:ring-accent",
              checked
                ? "bg-surface text-ink shadow-saas-sm"
                : "text-ink-secondary hover:text-ink"
            )}
          >
            <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {showLabels && <span>{label}</span>}
          </button>
        );
      })}
    </div>
  );
};
