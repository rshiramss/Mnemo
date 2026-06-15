/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Calm instrument-console palette. Green is the ONLY brand signal;
        // everything else is a refined warm-green-tinted neutral.
        bg: '#0a0c0a',
        surface: '#0f1210',
        'surface-2': '#151916',
        'surface-3': '#1b201c',
        line: '#1c211d',
        'line-2': '#272e28',
        text: '#e7ece6',
        muted: '#a3afa1',
        faint: '#7b867a',
        accent: '#76b900', // NVIDIA green
        'accent-2': '#93d717', // lighter — text/hover on dark
        warn: '#ef8a6a', // the one warm tone — dead-ends
        info: '#74a9d6', // muted cool — findings
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'monospace'],
      },
      boxShadow: {
        soft: '0 18px 50px -32px rgba(0,0,0,0.85)',
        glow: '0 0 24px -10px rgba(118,185,0,0.5)',
      },
      keyframes: {
        reveal: {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        rise: {
          '0%': { opacity: '0', transform: 'translateY(6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        flash: {
          '0%': { backgroundColor: 'rgba(118,185,0,0.12)' },
          '100%': { backgroundColor: 'transparent' },
        },
        breathe: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.35' },
        },
      },
      animation: {
        reveal: 'reveal 0.55s cubic-bezier(0.2,0.7,0.2,1) both',
        rise: 'rise 0.4s ease-out both',
        flash: 'flash 1.8s ease-out',
        breathe: 'breathe 2.6s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
