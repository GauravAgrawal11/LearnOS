"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export type Theme = "black" | "light" | "system" | "dark";
export type ResolvedTheme = "black" | "light";

interface ThemeContextType {
  theme: Theme;
  resolvedTheme: ResolvedTheme;
  setTheme: (theme: Theme) => void;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // Default to 'black' per Section 1 non-negotiables
  const [theme, setThemeState] = useState<Theme>("black");
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>("black");
  const [mounted, setMounted] = useState(false);

  // Initialize from localStorage or fallback to black
  useEffect(() => {
    try {
      const stored = localStorage.getItem("learnos_theme") as Theme | null;
      if (stored === "black" || stored === "light" || stored === "system" || stored === "dark") {
        setThemeState(stored === "dark" ? "black" : stored);
      } else {
        setThemeState("black");
      }
    } catch {
      setThemeState("black");
    }
    setMounted(true);
  }, []);

  // Update DOM and resolved theme whenever theme changes
  useEffect(() => {
    const root = document.documentElement;

    const applyTheme = () => {
      let active: ResolvedTheme = "black";
      if (theme === "system") {
        active = window.matchMedia("(prefers-color-scheme: dark)").matches ? "black" : "light";
      } else if (theme === "dark" || theme === "black") {
        active = "black";
      } else {
        active = "light";
      }

      setResolvedTheme(active);

      if (active === "black") {
        root.classList.add("dark");
        root.style.colorScheme = "dark";
        root.style.backgroundColor = "#000000";
      } else {
        root.classList.remove("dark");
        root.style.colorScheme = "light";
        root.style.backgroundColor = "#F6F7F5";
      }
    };

    applyTheme();

    if (theme === "system") {
      const mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
      const handleChange = () => applyTheme();
      mediaQuery.addEventListener("change", handleChange);
      return () => mediaQuery.removeEventListener("change", handleChange);
    }
  }, [theme]);

  const setTheme = (newTheme: Theme) => {
    const normalized = newTheme === "dark" ? "black" : newTheme;
    setThemeState(normalized);
    try {
      localStorage.setItem("learnos_theme", normalized);
    } catch {
      // Ignore quota errors in private browsing
    }
  };

  return (
    <ThemeContext.Provider value={{ theme, resolvedTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return context;
}
