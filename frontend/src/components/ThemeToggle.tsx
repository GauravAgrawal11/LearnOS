"use client";

import React, { useState, useRef, useEffect } from "react";
import { Moon, Sun, Monitor, Check } from "lucide-react";
import { useTheme, Theme } from "../context/ThemeContext";

interface ThemeToggleProps {
  className?: string;
  variant?: "dropdown" | "segmented";
}

export function ThemeToggle({ className = "", variant = "segmented" }: ThemeToggleProps) {
  const { theme, resolvedTheme, setTheme } = useTheme();
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close dropdown on click outside
  useEffect(() => {
    if (!isOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [isOpen]);

  // Black listed first per Section 1 & Section 3 requirements
  const options: { id: Theme; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: "black", label: "Black", icon: Moon },
    { id: "light", label: "Light", icon: Sun },
    { id: "system", label: "System", icon: Monitor },
  ];

  const isCurrent = (id: Theme) => {
    if (id === "black") return theme === "black" || theme === "dark";
    return theme === id;
  };

  if (variant === "segmented") {
    return (
      <div
        role="radiogroup"
        aria-label="Theme selector"
        className={`inline-flex items-center p-0.5 rounded-xl bg-surface-2 border border-border ${className}`}
      >
        {options.map((opt) => {
          const Icon = opt.icon;
          const isSelected = isCurrent(opt.id);
          return (
            <button
              key={opt.id}
              role="radio"
              aria-checked={isSelected}
              onClick={() => setTheme(opt.id)}
              className={`flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-lg transition-all cursor-pointer ${
                isSelected
                  ? "bg-surface text-accent shadow-xs font-semibold"
                  : "text-text-muted hover:text-text hover:bg-surface/50"
              }`}
              title={`${opt.label} mode${opt.id === "black" ? " (Default)" : ""}`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">{opt.label}</span>
            </button>
          );
        })}
      </div>
    );
  }

  // Dropdown variant
  return (
    <div ref={dropdownRef} className={`relative inline-block ${className}`}>
      <button
        onClick={() => setIsOpen((prev) => !prev)}
        className="flex items-center gap-1.5 p-2 rounded-xl text-text-muted hover:text-text hover:bg-surface-2 transition-colors border border-border/40"
        title={`Current theme: ${theme} (Click to change)`}
        aria-expanded={isOpen}
        aria-haspopup="true"
      >
        {resolvedTheme === "black" ? (
          <Moon className="w-4 h-4 text-accent" />
        ) : (
          <Sun className="w-4 h-4 text-warning" />
        )}
      </button>

      {isOpen && (
        <div
          role="menu"
          className="absolute right-0 mt-2 w-36 py-1 bg-surface border border-border rounded-xl shadow-xl z-50 animate-in fade-in zoom-in-95 duration-150"
        >
          {options.map((opt) => {
            const Icon = opt.icon;
            const isSelected = isCurrent(opt.id);
            return (
              <button
                key={opt.id}
                role="menuitem"
                onClick={() => {
                  setTheme(opt.id);
                  setIsOpen(false);
                }}
                className={`w-full flex items-center justify-between px-3 py-1.5 text-xs text-left transition-colors cursor-pointer ${
                  isSelected
                    ? "bg-surface-2 text-accent font-semibold"
                    : "text-text-muted hover:text-text hover:bg-surface-2/60"
                }`}
              >
                <div className="flex items-center gap-2">
                  <Icon className="w-3.5 h-3.5" />
                  <span>{opt.label}</span>
                </div>
                {isSelected && <Check className="w-3.5 h-3.5 text-accent" />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
