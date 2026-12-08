import React from "react";
import uniLogo from "../../assets/uni-logo.png";

interface LotusGeometryProps {
  className?: string;
}

/**
 * Lightweight inline SVG sacred-geometry motif used as a subtle
 * ambient watermark across hero and auth stages.
 */
export const LotusGeometryPattern: React.FC<LotusGeometryProps> = ({
  className = "",
}) => {
  return (
    <svg
      viewBox="0 0 600 600"
      fill="none"
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    >
      <defs>
        <radialGradient id="auroraLotusGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="currentColor" stopOpacity="0.24" />
          <stop offset="65%" stopColor="currentColor" stopOpacity="0.06" />
          <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
        </radialGradient>
      </defs>

      <circle cx="300" cy="300" r="260" fill="url(#auroraLotusGlow)" />
      <circle
        cx="300"
        cy="300"
        r="240"
        stroke="currentColor"
        strokeWidth="1"
        strokeOpacity="0.22"
        strokeDasharray="4 6"
      />
      <circle
        cx="300"
        cy="300"
        r="185"
        stroke="currentColor"
        strokeWidth="1"
        strokeOpacity="0.18"
      />
      <circle
        cx="300"
        cy="300"
        r="125"
        stroke="currentColor"
        strokeWidth="1"
        strokeOpacity="0.22"
      />
      <circle
        cx="300"
        cy="300"
        r="64"
        stroke="currentColor"
        strokeWidth="1.2"
        strokeOpacity="0.28"
      />

      {[0, 45, 90, 135, 180, 225, 270, 315].map((angle) => (
        <g key={angle} transform={`rotate(${angle} 300 300)`}>
          <path
            d="M300 112 C328 168 328 228 300 284 C272 228 272 168 300 112 Z"
            stroke="currentColor"
            strokeWidth="1"
            strokeOpacity="0.2"
          />
          <line
            x1="300"
            y1="60"
            x2="300"
            y2="112"
            stroke="currentColor"
            strokeWidth="1"
            strokeOpacity="0.16"
          />
        </g>
      ))}
    </svg>
  );
};

interface UniGuruLogoLockupProps {
  size?: "sm" | "md" | "lg";
  subtitle?: string;
  className?: string;
}

export const UniGuruLogoLockup: React.FC<UniGuruLogoLockupProps> = ({
  size = "md",
  subtitle,
  className = "",
}) => {
  const boxSize =
    size === "sm" ? "w-8 h-8" : size === "lg" ? "w-11 h-11" : "w-9 h-9";
  const iconSize =
    size === "sm" ? "w-5 h-5" : size === "lg" ? "w-7 h-7" : "w-6 h-6";
  const titleSize =
    size === "sm" ? "text-lg" : size === "lg" ? "text-2xl" : "text-xl";

  return (
    <div className={`inline-flex items-center gap-2.5 ${className}`}>
      <div
        className={`${boxSize} relative flex items-center justify-center rounded-xl bg-gradient-to-br from-blue-600/15 via-cyan-500/15 to-violet-600/20 p-1.5 ring-1 ring-blue-500/30 dark:ring-cyan-400/35 shrink-0`}
      >
        <img
          src={uniLogo}
          alt="UniGuru"
          className={`${iconSize} object-contain`}
        />
      </div>
      <div className="text-left leading-tight">
        <span
          className={`${titleSize} font-bold tracking-tight text-ink block`}
        >
          Uni<span className="aurora-text">Guru</span>
        </span>
        {subtitle && (
          <span className="text-[11px] font-medium tracking-wide uppercase text-ink-muted block">
            {subtitle}
          </span>
        )}
      </div>
    </div>
  );
};
