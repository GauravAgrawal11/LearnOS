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
        ink: {
          light: "#1B2430",
          dark: "#E6EAEE",
        },
        paper: {
          light: "#F6F7F5",
          dark: "#12171D",
        },
        panel: {
          light: "#FFFFFF",
          dark: "#1A212A",
        },
        rule: {
          light: "#D9DEE3",
          dark: "#2B343F",
        },
        lagoon: {
          DEFAULT: "#1F6F78",
          hover: "#17575E",
          light: "#2FA4B0",
          50: "#EEF8F9",
          100: "#D3EFF1",
          900: "#0D353A",
        },
        signal: {
          DEFAULT: "#B3261E",
          light: "#E05D52",
          50: "#FDF2F2",
        },
        highlight: {
          yellow: "#FFE066",
          mint: "#A8E6CF",
          pink: "#FFB3C1",
          blue: "#A5D8FF",
          lavender: "#D0BFFF",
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
