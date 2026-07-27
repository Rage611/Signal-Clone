import type { Config } from 'tailwindcss';

const config: Config = {
  darkMode: 'class',
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        sidebar: 'var(--color-bg-sidebar)',
        main: 'var(--color-bg-main)',
        accent: 'var(--color-accent)',
        'bubble-sent': 'var(--color-bubble-sent-bg)',
        'bubble-received': 'var(--color-bubble-received-bg)',
        'text-primary': 'var(--color-text-primary)',
        'text-secondary': 'var(--color-text-secondary)',
        primary: 'var(--color-text-primary)',
        secondary: 'var(--color-text-secondary)',
        border: 'var(--color-border)',
        'border-color': 'var(--color-border)',
        'online-indicator': 'var(--color-online-indicator)',
        'unread-badge': 'var(--color-unread-badge)',
      },
    },
  },
  plugins: [],
};

export default config;
