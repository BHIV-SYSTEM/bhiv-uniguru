import React, { useState } from "react";
import { Sparkles, User } from "lucide-react";

interface SafeImageProps {
  src: string;
  alt?: string;
  className?: string;
  fallbackType?: "guru" | "user";
  fallbackClassName?: string;
}

/**
 * Renders an <img> with a clean Lucide icon fallback if the image fails to load,
 * preventing broken-image `alt` text glitches inside compact UI containers.
 */
export const SafeImage: React.FC<SafeImageProps> = ({
  src,
  alt = "",
  className = "",
  fallbackType = "guru",
  fallbackClassName = "",
}) => {
  const [hasError, setHasError] = useState(false);

  if (hasError || !src) {
    const Icon = fallbackType === "user" ? User : Sparkles;
    return (
      <span
        aria-hidden={alt === ""}
        aria-label={alt || undefined}
        className={`inline-flex items-center justify-center rounded-full bg-gradient-to-br from-purple-500/40 to-cyan-500/30 text-purple-100 border border-purple-400/30 flex-shrink-0 ${fallbackClassName || className}`}
      >
        <Icon className="w-[60%] h-[60%]" />
      </span>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      onError={() => setHasError(true)}
      className={className}
    />
  );
};

export default SafeImage;
