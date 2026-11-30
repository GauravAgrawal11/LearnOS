import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/features/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // Semantic Tokens (CSS Variables)
        bg: "var(--bg)",
        surface: {
          DEFAULT: "var(--surface)",
          2: "var(--surface-2)",
          3: "var(--surface-3)",
        },
        border: "var(--border)",
        text: {
          DEFAULT: "var(--text)",
          muted: "var(--text-muted)",
        },
        accent: {
          DEFAULT: "var(--accent)",
          hover: "var(--accent-hover)",
          contrast: "var(--accent-contrast)",
        },
        danger: "var(--danger)",
        success: "var(--success)",
        warning: "var(--warning)",

        // Backward-compatible aliases
        ink: {
          DEFAULT: "var(--text)",
          light: "#1B2430",
          dark: "#EDEDEF",
        },
        paper: {
          DEFAULT: "var(--bg)",
          light: "#F6F7F5",
          dark: "#000000",
        },
        panel: {
          DEFAULT: "var(--surface)",
          light: "#FFFFFF",
          dark: "#0A0A0B",
        },
        rule: {
          DEFAULT: "var(--border)",
          light: "#D9DEE3",
          dark: "#26262B",
        },
        lagoon: {
          DEFAULT: "var(--accent)",
          hover: "var(--accent-hover)",
          light: "#3FB8C4",
          50: "#EEF8F9",
          100: "#D3EFF1",
          900: "#0D353A",
        },
        signal: {
          DEFAULT: "var(--danger)",
          light: "#F08A82",
          50: "#FDF2F2",
        },
        highlight: {
          yellow: "var(--hl-yellow)",
          mint: "var(--hl-mint)",
          pink: "var(--hl-pink)",
          blue: "var(--hl-blue)",
          lavender: "var(--hl-lavender)",
        },
      },
      keyframes: {
        "marker-sweep": {
          "0%": { backgroundSize: "0% 100%" },
          "100%": { backgroundSize: "100% 100%" },
        },
        "fade-in": {
          "0%": { opacity: "0", transform: "translateY(4px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "slide-down": {
          "0%": { opacity: "0", transform: "translateY(-10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "marker-sweep": "marker-sweep 0.4s ease-out forwards",
        "fade-in": "fade-in 0.25s cubic-bezier(0.16, 1, 0.3, 1) forwards",
        "slide-down": "slide-down 0.2s ease-out forwards",
      },
    },
  },
  plugins: [],
};
export default config;
