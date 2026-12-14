/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: "#0B0D12",
          surface: "#12151E",
          elevated: "#181C27",
          hover: "#1F2433",
        },
        border: {
          subtle: "#222736",
          strong: "#2E3548",
        },
        accent: {
          blue: "#3B82F6",
          violet: "#7C3AED",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
      },
    },
  },
  plugins: [],
};
