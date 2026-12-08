import React from "react";
import { useTheme } from "../context/ThemeContext";

export type AuroraPalette = "aurora" | "violet" | "teal" | "coral";

interface StarsCanvasProps {
  palette?: AuroraPalette;
}

const AMBIENT_PARTICLES = [
  { top: "14%", left: "12%", size: "w-1.5 h-1.5", color: "bg-cyan-400/60", delay: "0s" },
  { top: "24%", left: "78%", size: "w-2 h-2", color: "bg-blue-500/50", delay: "1.4s" },
  { top: "42%", left: "26%", size: "w-1.5 h-1.5", color: "bg-violet-400/55", delay: "2.6s" },
  { top: "58%", left: "86%", size: "w-1.5 h-1.5", color: "bg-teal-400/55", delay: "0.8s" },
  { top: "74%", left: "18%", size: "w-2 h-2", color: "bg-fuchsia-400/45", delay: "3.2s" },
  { top: "82%", left: "64%", size: "w-1.5 h-1.5", color: "bg-sky-400/55", delay: "1.9s" },
];

const PALETTE_CONFIG: Record<
  AuroraPalette,
  {
    lightBg: string;
    darkBg: string;
    orb1Light: string;
    orb1Dark: string;
    orb2Light: string;
    orb2Dark: string;
    orb3Light: string;
    orb3Dark: string;
  }
> = {
  aurora: {
    lightBg: "linear-gradient(135deg, #EAF2FF 0%, #E6F8FF 48%, #F2ECFF 100%)",
    darkBg: "linear-gradient(135deg, #050817 0%, #09122D 50%, #070B1E 100%)",
    orb1Light: "radial-gradient(circle, rgba(37, 99, 235, 0.34) 0%, rgba(6, 182, 212, 0.24) 55%, transparent 75%)",
    orb1Dark: "radial-gradient(circle, rgba(37, 99, 235, 0.44) 0%, rgba(6, 182, 212, 0.24) 55%, transparent 75%)",
    orb2Light: "radial-gradient(circle, rgba(124, 58, 237, 0.24) 0%, rgba(217, 70, 239, 0.16) 52%, transparent 75%)",
    orb2Dark: "radial-gradient(circle, rgba(124, 58, 237, 0.38) 0%, rgba(217, 70, 239, 0.20) 52%, transparent 75%)",
    orb3Light: "radial-gradient(circle, rgba(13, 148, 136, 0.20) 0%, rgba(56, 189, 248, 0.20) 55%, transparent 78%)",
    orb3Dark: "radial-gradient(circle, rgba(20, 184, 166, 0.28) 0%, rgba(249, 115, 22, 0.12) 58%, transparent 78%)",
  },
  violet: {
    lightBg: "linear-gradient(135deg, #F3EEFF 0%, #FCEEFF 50%, #EBF2FF 100%)",
    darkBg: "linear-gradient(135deg, #09061A 0%, #150C33 50%, #080E26 100%)",
    orb1Light: "radial-gradient(circle, rgba(124, 58, 237, 0.36) 0%, rgba(217, 70, 239, 0.22) 55%, transparent 75%)",
    orb1Dark: "radial-gradient(circle, rgba(139, 92, 246, 0.45) 0%, rgba(217, 70, 239, 0.26) 55%, transparent 75%)",
    orb2Light: "radial-gradient(circle, rgba(236, 72, 153, 0.26) 0%, rgba(59, 130, 246, 0.16) 52%, transparent 75%)",
    orb2Dark: "radial-gradient(circle, rgba(236, 72, 153, 0.35) 0%, rgba(59, 130, 246, 0.22) 52%, transparent 75%)",
    orb3Light: "radial-gradient(circle, rgba(59, 130, 246, 0.22) 0%, rgba(168, 85, 247, 0.18) 55%, transparent 78%)",
    orb3Dark: "radial-gradient(circle, rgba(59, 130, 246, 0.28) 0%, rgba(232, 121, 249, 0.16) 58%, transparent 78%)",
  },
  teal: {
    lightBg: "linear-gradient(135deg, #E6FAF7 0%, #E6F7FF 52%, #EDF4FF 100%)",
    darkBg: "linear-gradient(135deg, #041317 0%, #071D26 52%, #071024 100%)",
    orb1Light: "radial-gradient(circle, rgba(13, 148, 136, 0.34) 0%, rgba(6, 182, 212, 0.24) 55%, transparent 75%)",
    orb1Dark: "radial-gradient(circle, rgba(20, 184, 166, 0.42) 0%, rgba(6, 182, 212, 0.26) 55%, transparent 75%)",
    orb2Light: "radial-gradient(circle, rgba(37, 99, 235, 0.24) 0%, rgba(56, 189, 248, 0.18) 52%, transparent 75%)",
    orb2Dark: "radial-gradient(circle, rgba(37, 99, 235, 0.34) 0%, rgba(34, 211, 238, 0.22) 52%, transparent 75%)",
    orb3Light: "radial-gradient(circle, rgba(16, 185, 129, 0.22) 0%, rgba(6, 182, 212, 0.18) 55%, transparent 78%)",
    orb3Dark: "radial-gradient(circle, rgba(16, 185, 129, 0.26) 0%, rgba(56, 189, 248, 0.18) 58%, transparent 78%)",
  },
  coral: {
    lightBg: "linear-gradient(135deg, #FFF1F5 0%, #FFF4EB 50%, #F2EEFF 100%)",
    darkBg: "linear-gradient(135deg, #160717 0%, #1C0D1E 50%, #0D0B24 100%)",
    orb1Light: "radial-gradient(circle, rgba(236, 72, 153, 0.30) 0%, rgba(249, 115, 22, 0.22) 55%, transparent 75%)",
    orb1Dark: "radial-gradient(circle, rgba(236, 72, 153, 0.40) 0%, rgba(249, 115, 22, 0.24) 55%, transparent 75%)",
    orb2Light: "radial-gradient(circle, rgba(124, 58, 237, 0.24) 0%, rgba(244, 63, 94, 0.16) 52%, transparent 75%)",
    orb2Dark: "radial-gradient(circle, rgba(139, 92, 246, 0.34) 0%, rgba(251, 113, 133, 0.22) 52%, transparent 75%)",
    orb3Light: "radial-gradient(circle, rgba(249, 115, 22, 0.20) 0%, rgba(236, 72, 153, 0.16) 55%, transparent 78%)",
    orb3Dark: "radial-gradient(circle, rgba(249, 115, 22, 0.24) 0%, rgba(217, 70, 239, 0.18) 58%, transparent 78%)",
  },
};

/**
 * Animated aurora-style ambient gradient mesh, soft glowing shapes & luminous particles
 * supporting Light and Dark themes across switchable aurora palettes.
 * Respects prefers-reduced-motion via CSS rules in index.css.
 */
const StarsCanvas: React.FC<StarsCanvasProps> = ({ palette = "aurora" }) => {
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === "dark";
  const cfg = PALETTE_CONFIG[palette] || PALETTE_CONFIG.aurora;

  return (
    <div
      aria-hidden="true"
      className="absolute inset-0 overflow-hidden pointer-events-none select-none transition-all duration-500"
      style={{
        background: isDark ? cfg.darkBg : cfg.lightBg,
      }}
    >
      {/* Top-left Primary Aurora Orb */}
      <div
        className="aurora-orb-1 absolute -top-36 -left-24 w-[560px] h-[560px] rounded-full blur-[110px]"
        style={{
          background: isDark ? cfg.orb1Dark : cfg.orb1Light,
        }}
      />

      {/* Top-right Secondary Aurora Orb */}
      <div
        className="aurora-orb-2 absolute -top-28 -right-28 w-[520px] h-[520px] rounded-full blur-[115px]"
        style={{
          background: isDark ? cfg.orb2Dark : cfg.orb2Light,
        }}
      />

      {/* Lower-center Accent Glow */}
      <div
        className="aurora-orb-3 absolute -bottom-40 left-1/3 w-[580px] h-[460px] rounded-full blur-[120px]"
        style={{
          background: isDark ? cfg.orb3Dark : cfg.orb3Light,
        }}
      />

      {/* Subtle architectural dot grid overlay */}
      <div
        className="absolute inset-0 opacity-[0.36] dark:opacity-[0.22]"
        style={{
          backgroundImage: isDark
            ? "radial-gradient(rgba(125, 211, 252, 0.16) 1px, transparent 1px)"
            : "radial-gradient(rgba(37, 99, 235, 0.12) 1px, transparent 1px)",
          backgroundSize: "32px 32px",
        }}
      />

      {/* Subtle floating luminous particles */}
      {AMBIENT_PARTICLES.map((p, idx) => (
        <span
          key={idx}
          className={`absolute rounded-full ${p.size} ${p.color} animate-aurora-pulse`}
          style={{
            top: p.top,
            left: p.left,
            animationDelay: p.delay,
          }}
        />
      ))}
    </div>
  );
};

export default StarsCanvas;
