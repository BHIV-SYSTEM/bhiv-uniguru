/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./src/**/*.{html,js,jsx,ts,tsx}",  // Add file extensions as needed
  ],
  theme: {
    screens: {
      'xs': '475px',
      'sm': '640px',
      'md': '768px',
      'lg': '1024px',
      'xl': '1280px',
      '2xl': '1536px',
      // Mobile-first breakpoints
      'mobile': {'max': '640px'},
      'tablet': {'min': '641px', 'max': '1024px'},
      'desktop': {'min': '1025px'},
      // Touch device detection
      'touch': {'raw': '(hover: none) and (pointer: coarse)'},
      'no-touch': {'raw': '(hover: hover) and (pointer: fine)'},
    },
    extend: {
      colors: {
        // Glassmorphism card colors (only for the card, not background)
        glass: {
          card: 'var(--ui-surface)', // Shared loading surfaces
          border: 'var(--ui-border)', // Shared loading borders
          input: 'var(--ui-field)',
          sidebar: 'rgba(26, 26, 46, 0.95)', // Sidebar background
          'sidebar-light': 'rgba(255, 255, 255, 0.05)', // Light sidebar elements
          'sidebar-border': 'rgba(255, 255, 255, 0.1)', // Sidebar borders
        },
        // Text colors for glassmorphism
        text: {
          glass: 'rgb(var(--ui-text-rgb) / <alpha-value>)',
          placeholder: 'var(--ui-muted)',
          button: 'var(--ui-on-light)',
        }
      },
      fontFamily: {
        sans: ['var(--ui-font-body)'],
        heading: ['var(--ui-font-heading)'],
        // Compatibility for existing auth route utilities.
        poppins: ['var(--ui-font-body)'],
      },
      spacing: {
        '18': '4.5rem',
        '88': '22rem',
        '128': '32rem',
      },
      borderRadius: {
        glass: 'var(--ui-radius-card)',
      },
      boxShadow: {
        glass: 'var(--ui-shadow-card)',
      },
      backdropBlur: {
        'glass': '10px', // Glass backdrop blur
      },
      animation: {
        'fade-in': 'fadeIn 0.5s ease-in-out',
        'slide-up': 'slideUp 0.3s ease-out',
        'float': 'float 6s ease-in-out infinite',
        'gradient': 'gradient-shift 4s ease-in-out infinite',
        'pulse-glow': 'pulse-glow 3s ease-in-out infinite',
        'shimmer': 'shimmer 2s infinite',
        'gradient-advanced': 'gradient-shift-advanced 3s ease infinite',
        'mega-pulse': 'mega-pulse-glow 2s ease-in-out infinite',
        'sparkle-float': 'sparkle-float 3s ease-in-out infinite',
        'text-glow': 'text-glow 1.5s ease-in-out infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translateY(20px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-20px)' },
        },
      },
    },
  },
  plugins: [],
}

