import React from "react";

interface LoadingSpinnerProps {
  size?: "small" | "medium" | "large" | "xl";
  variant?: "default" | "dots" | "pulse" | "orbit" | "gradient-ring";
  text?: string;
  fullScreen?: boolean;
  className?: string;
}

const LoadingSpinner: React.FC<LoadingSpinnerProps> = ({
  size = "medium",
  variant = "default",
  text,
  fullScreen = false,
  className = "",
}) => {
  const getSizeClasses = () => {
    switch (size) {
      case "small":
        return "w-4 h-4";
      case "medium":
        return "w-8 h-8";
      case "large":
        return "w-11 h-11";
      case "xl":
        return "w-14 h-14";
      default:
        return "w-8 h-8";
    }
  };

  const getTextSize = () => {
    switch (size) {
      case "small":
        return "text-xs";
      case "medium":
        return "text-sm";
      case "large":
        return "text-sm";
      case "xl":
        return "text-base";
      default:
        return "text-sm";
    }
  };

  const renderSpinner = () => {
    const sizeClasses = getSizeClasses();

    if (variant === "dots") {
      return (
        <div className="flex items-center space-x-1.5" aria-hidden="true">
          <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" />
          <span
            className="w-2 h-2 bg-cyan-400 rounded-full animate-bounce"
            style={{ animationDelay: "0.12s" }}
          />
          <span
            className="w-2 h-2 bg-violet-500 rounded-full animate-bounce"
            style={{ animationDelay: "0.24s" }}
          />
        </div>
      );
    }

    if (variant === "pulse") {
      return (
        <div
          className={`${sizeClasses} rounded-full bg-gradient-to-tr from-blue-500 via-cyan-400 to-violet-500 animate-pulse`}
          aria-hidden="true"
        />
      );
    }

    return (
      <div
        className={`${sizeClasses} relative rounded-full bg-gradient-to-tr from-blue-600 via-cyan-400 to-violet-600 animate-spin`}
        aria-hidden="true"
      >
        <div className="absolute inset-[3px] rounded-full bg-canvas" />
      </div>
    );
  };

  const content = (
    <div className={`flex flex-col items-center justify-center space-y-3 ${className}`}>
      <div className="relative">{renderSpinner()}</div>
      {text && (
        <p className={`${getTextSize()} text-ink-secondary font-medium`}>
          {text}
        </p>
      )}
    </div>
  );

  if (fullScreen) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-canvas/85 backdrop-blur-md">
        <div className="glass-surface rounded-2xl p-8 border border-line-subtle shadow-saas-lg">
          {content}
        </div>
      </div>
    );
  }

  return content;
};

export default LoadingSpinner;
