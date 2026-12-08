/** @type {import('tailwindcss').Config} */
// Colours and font follow the Figma file (docs/ui_ux_flow_and_dashboard.md §6.3).
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: '#01356D',
        primary: { DEFAULT: '#016CA5', dark: '#01356D' },
        accent: '#0396C7',
        tint: { 100: '#E3F6FB', 200: '#BEEDF4', 300: '#90E0EF' },
        page: '#F4F9FC',
        field: '#F7FBFD',
        line: '#D6E6EF',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans Variable"', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(1,53,109,0.06), 0 8px 24px -4px rgba(1,53,109,0.08)',
      },
    },
  },
  plugins: [],
};
