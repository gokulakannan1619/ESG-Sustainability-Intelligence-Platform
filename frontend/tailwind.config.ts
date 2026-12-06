import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        sidebar: {
          DEFAULT: '#101B2D',
          hover: '#17263C',
        },
        workspace: '#F5F7FA',
        primary: {
          DEFAULT: '#0F766E',
          hover: '#0D655E',
          light: '#CCFBF1',
        },
        secondary: {
          DEFAULT: '#2563EB',
          hover: '#1D4ED8',
          light: '#DBEAFE',
        },
        success: {
          DEFAULT: '#16A34A',
          light: '#DCFCE7',
        },
        warning: {
          DEFAULT: '#D97706',
          light: '#FEF3C7',
        },
        danger: {
          DEFAULT: '#DC2626',
          light: '#FEE2E2',
        },
        text: {
          main: '#172033',
          secondary: '#64748B',
        },
        border: {
          DEFAULT: '#E2E8F0',
        },
        card: '#FFFFFF',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
      },
      borderRadius: {
        card: '10px',
      },
      boxShadow: {
        card: '0 1px 3px 0 rgba(16, 27, 45, 0.06), 0 1px 2px -1px rgba(16, 27, 45, 0.04)',
      },
    },
  },
  plugins: [],
};

export default config;
