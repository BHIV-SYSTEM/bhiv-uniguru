/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    "./src/**/*.{html,js,jsx,ts,tsx}",
  ],
  theme: {
    screens: {
      'xs': '475px',
      'sm': '640px',
      'md': '768px',
      'lg': '1024px',
      'xl': '1280px',
      '2xl': '1536px',
      'mobile': {'max': '640px'},
      'tablet': {'min': '641px', 'max': '1024px'},
      'desktop': {'min': '1025px'},
      'touch': {'raw': '(hover: none) and (pointer: coarse)'},
      'no-touch': {'raw': '(hover: hover) and (pointer: fine)'},
    },
    extend: {
      colors: {
        canvas: 'var(--bg-canvas)',
        surface: {
          DEFAULT: 'var(--bg-surface)',
          elevated: 'var(--bg-surface-elevated)',
          muted: 'var(--bg-muted)',
          subtle: 'var(--bg-subtle)',
          hover: 'var(--bg-hover)',
        },
        line: {
          subtle: 'var(--border-subtle)',
          strong: 'var(--border-strong)',
        },
        ink: {
          DEFAULT: 'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          muted: 'var(--text-muted)',
        },
        accent: {
          DEFAULT: 'var(--accent-primary)',
          hover: 'var(--accent-primary-hover)',
          cyan: 'var(--accent-cyan)',
          teal: 'var(--accent-teal)',
          violet: 'var(--accent-violet)',
          magenta: 'var(--accent-magenta)',
          coral: 'var(--accent-coral)',
          secondary: 'var(--accent-secondary)',
          soft: 'var(--accent-soft)',
          foreground: 'var(--accent-foreground)',
          warm: 'var(--accent-warm)',
        },
        status: {
          success: 'var(--status-success)',
          'success-soft': 'var(--status-success-soft)',
          warning: 'var(--status-warning)',
          'warning-soft': 'var(--status-warning-soft)',
          danger: 'var(--status-danger)',
          'danger-soft': 'var(--status-danger-soft)',
          info: 'var(--status-info)',
          'info-soft': 'var(--status-info-soft)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      spacing: {
        '18': '4.5rem',
        '88': '22rem',
        '128': '32rem',
      },
      boxShadow: {
        'saas-sm': 'var(--shadow-sm)',
        'saas-md': 'var(--shadow-md)',
        'saas-lg': 'var(--shadow-lg)',
        'aurora-glow': '0 10px 36px -8px rgba(37, 99, 235, 0.28), 0 0 24px -6px rgba(6, 182, 212, 0.22)',
      },
      animation: {
        'fade-in': 'fadeIn 0.25s ease-out',
        'slide-up': 'slideUp 0.28s cubic-bezier(0.16, 1, 0.3, 1)',
        'aurora-drift': 'auroraDrift 16s ease-in-out infinite',
        'aurora-pulse': 'auroraPulse 8s ease-in-out infinite',
        'gradient-flow': 'gradientFlow 6s ease infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0', transform: 'translateY(6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translateY(14px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        auroraDrift: {
          '0%, 100%': { transform: 'translate3d(0, 0, 0) scale(1)' },
          '33%': { transform: 'translate3d(24px, -18px, 0) scale(1.05)' },
          '66%': { transform: 'translate3d(-18px, 14px, 0) scale(0.97)' },
        },
        auroraPulse: {
          '0%, 100%': { opacity: '0.55' },
          '50%': { opacity: '0.85' },
        },
        gradientFlow: {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
        },
      },
    },
  },
  plugins: [],
}
