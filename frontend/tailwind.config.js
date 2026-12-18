/** @type {import('tailwindcss').Config} */
const withOpacity = (variable) => `rgb(var(${variable}) / <alpha-value>)`;

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: withOpacity('--color-bg-canvas'),
        surface: withOpacity('--color-bg-surface'),
        'surface-elevated': withOpacity('--color-bg-elevated'),
        'surface-muted': withOpacity('--color-bg-muted'),
        ink: {
          primary: withOpacity('--color-text-primary'),
          secondary: withOpacity('--color-text-secondary'),
          muted: withOpacity('--color-text-muted'),
        },
        brand: {
          gold: withOpacity('--color-brand-primary'),
          'gold-hover': withOpacity('--color-brand-primary-hover'),
          'gold-soft': withOpacity('--color-brand-soft'),
          soft: withOpacity('--color-brand-soft'),
          amber: withOpacity('--color-accent-primary'),
          'amber-hover': withOpacity('--color-accent-hover'),
          'amber-soft': withOpacity('--color-accent-soft'),
        },
        highlight: {
          DEFAULT: withOpacity('--color-highlight-gold'),
          soft: withOpacity('--color-highlight-gold-soft'),
        },
        border: {
          subtle: withOpacity('--color-border-subtle'),
          strong: withOpacity('--color-border-strong'),
        },
        status: {
          success: withOpacity('--color-status-success'),
          'success-bg': withOpacity('--color-status-success-bg'),
          warning: withOpacity('--color-status-warning'),
          'warning-bg': withOpacity('--color-status-warning-bg'),
          danger: withOpacity('--color-status-danger'),
          'danger-bg': withOpacity('--color-status-danger-bg'),
          info: withOpacity('--color-status-info'),
          'info-bg': withOpacity('--color-status-info-bg'),
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['"Fraunces"', 'Georgia', 'serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      borderRadius: {
        card: 'var(--radius-card)',
        control: 'var(--radius-control)',
        pill: '9999px',
      },
      boxShadow: {
        card: 'var(--shadow-card)',
        elevated: 'var(--shadow-elevated)',
        focus: 'var(--shadow-focus)',
      },
      screens: {
        xs: '480px',
        sm: '640px',
        md: '768px',
        lg: '1024px',
        xl: '1280px',
        '2xl': '1440px',
      },
    },
  },
  plugins: [],
};
