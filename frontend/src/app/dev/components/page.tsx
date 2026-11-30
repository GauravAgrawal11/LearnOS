"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Moon,
  Sun,
  Monitor,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Info,
  Youtube,
  Globe,
  Upload,
  ArrowRight,
  Search,
  Sparkles,
  FileText,
  Trash2,
  Download,
  Copy,
} from "lucide-react";
import { useTheme } from "../../../context/ThemeContext";
import { ThemeToggle } from "../../../components/ThemeToggle";

export default function DevComponentsPage() {
  const { theme, resolvedTheme, setTheme } = useTheme();
  const [inputText, setInputText] = useState("Explain backpropagation algorithm");
  const [activeTab, setActiveTab] = useState<"youtube" | "web" | "upload">("youtube");

  const tokens = [
    { name: "--bg", light: "#F6F7F5", dark: "#000000", desc: "Page background (Pure Black)" },
    { name: "--surface", light: "#FFFFFF", dark: "#0A0A0B", desc: "Panel & card surface" },
    { name: "--surface-2", light: "#F0F2F1", dark: "#121214", desc: "Raised / hover surface" },
    { name: "--surface-3", light: "#E8EBEA", dark: "#1A1A1D", desc: "Inputs & selected items" },
    { name: "--border", light: "#D9DEE3", dark: "#26262B", desc: "Dividers & borders" },
    { name: "--text", light: "#1B2430", dark: "#EDEDEF", desc: "Primary text (WCAG AAA)" },
    { name: "--text-muted", light: "#5B6672", dark: "#A0A0A8", desc: "Secondary / helper text" },
    { name: "--accent", light: "#1F6F78", dark: "#3FB8C4", desc: "Primary teal accent" },
    { name: "--accent-contrast", light: "#FFFFFF", dark: "#031316", desc: "Text on accent" },
    { name: "--danger", light: "#B3261E", dark: "#FF8A80", desc: "Destructive / errors" },
    { name: "--success", light: "#2E7D5B", dark: "#5CC49A", desc: "Success confirmations" },
    { name: "--warning", light: "#8A5A00", dark: "#E3B34F", desc: "Warnings & cautionary" },
  ];

  const highlights = [
    { name: "Sunny Yellow", key: "yellow", hex: "#FFE066" },
    { name: "Mint Sage", key: "mint", hex: "#A8E6CF" },
    { name: "Blush Coral", key: "pink", hex: "#FFB3C1" },
    { name: "Lagoon Sky", key: "blue", hex: "#A5D8FF" },
    { name: "Lavender", key: "lavender", hex: "#D0BFFF" },
  ];

  return (
    <div className="space-y-10 pb-16">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-6 bg-surface border border-border rounded-2xl shadow-xs">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-bold tracking-tight text-text">LearnOS Component Gallery</h1>
            <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-accent/15 text-accent font-semibold border border-accent/25">
              Module U1 (Black Theme & Full Window)
            </span>
          </div>
          <p className="text-xs text-text-muted mt-1">
            Design tokens, pure black #000000 background, 1px dividers, and WCAG AA contrast compliance.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link
            href="/"
            className="px-3.5 py-1.5 text-xs font-semibold rounded-xl border border-border text-text hover:bg-surface-2 transition-colors"
          >
            ← Return to Workspace
          </Link>
          <div className="flex items-center gap-2">
            <span className="text-xs text-text-muted">Theme:</span>
            <ThemeToggle variant="segmented" />
          </div>
        </div>
      </div>

      {/* 1. Semantic Design Tokens */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-text flex items-center gap-2">
            <span>1. Semantic Token Registry (Section 3 Spec)</span>
            <span className="text-xs font-normal text-text-muted">
              (Current Mode: <strong className="capitalize text-accent">{resolvedTheme}</strong>)
            </span>
          </h2>
          <span className="text-xs font-mono text-text-muted">WCAG AA Contrast Compliant</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3.5">
          {tokens.map((tok) => {
            const hex = resolvedTheme === "black" ? tok.dark : tok.light;
            return (
              <div
                key={tok.name}
                className="p-3.5 rounded-xl border border-border bg-surface shadow-xs flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="font-mono text-xs font-bold text-text truncate">{tok.name}</div>
                  <div className="text-[11px] text-text-muted truncate">{tok.desc}</div>
                  <div className="text-[10px] font-mono text-accent mt-1">{hex}</div>
                </div>
                <div
                  className="w-10 h-10 rounded-lg shrink-0 border border-border shadow-xs"
                  style={{ backgroundColor: hex }}
                  title={`${tok.name}: ${hex}`}
                />
              </div>
            );
          })}
        </div>
      </section>

      {/* 2. Side-by-Side Theme Comparator */}
      <section className="space-y-4">
        <h2 className="text-base font-bold text-text">2. Live Dual-Theme Sandbox (Light vs Pure Black)</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Light Sandbox */}
          <div className="p-6 rounded-2xl border border-[#D9DEE3] bg-[#F6F7F5] text-[#1B2430] shadow-sm space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-[#D9DEE3]">
              <div className="flex items-center gap-2">
                <Sun className="w-4 h-4 text-[#8A5A00]" />
                <h3 className="text-sm font-bold text-[#1B2430]">Light Mode Canvas</h3>
              </div>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white text-[#5B6672] border border-[#D9DEE3]">
                #F6F7F5
              </span>
            </div>
            <div className="p-4 rounded-xl bg-white border border-[#D9DEE3] space-y-3">
              <h4 className="text-xs font-bold text-[#1B2430]">Surface Card</h4>
              <p className="text-xs text-[#5B6672]">
                High-contrast typography with teal accent #1F6F78.
              </p>
              <div className="flex gap-2">
                <button className="px-3 py-1.5 bg-[#1F6F78] hover:bg-[#17575E] text-white text-xs font-semibold rounded-lg shadow-xs">
                  Primary Accent
                </button>
                <button className="px-3 py-1.5 bg-[#F0F2F1] text-[#1B2430] hover:bg-[#E2E6E8] text-xs font-medium rounded-lg border border-[#D9DEE3]">
                  Secondary
                </button>
              </div>
            </div>
          </div>

          {/* Pure Black Sandbox */}
          <div className="p-6 rounded-2xl border border-[#26262B] bg-[#000000] text-[#EDEDEF] shadow-sm space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-[#26262B]">
              <div className="flex items-center gap-2">
                <Moon className="w-4 h-4 text-[#3FB8C4]" />
                <h3 className="text-sm font-bold text-[#EDEDEF]">Black Mode Canvas (Default Non-Negotiable)</h3>
              </div>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#0A0A0B] text-[#A0A0A8] border border-[#26262B]">
                #000000
              </span>
            </div>
            <div className="p-4 rounded-xl bg-[#0A0A0B] border border-[#26262B] space-y-3">
              <h4 className="text-xs font-bold text-[#EDEDEF]">Surface Card (#0A0A0B)</h4>
              <p className="text-xs text-[#A0A0A8]">
                Pure black background (#000000) with surface (#0A0A0B) and teal (#3FB8C4).
              </p>
              <div className="flex gap-2">
                <button className="px-3 py-1.5 bg-[#3FB8C4] hover:bg-[#4ECEFA] text-[#031316] text-xs font-bold rounded-lg shadow-xs">
                  Primary Accent
                </button>
                <button className="px-3 py-1.5 bg-[#121214] text-[#EDEDEF] hover:bg-[#1A1A1D] text-xs font-medium rounded-lg border border-[#26262B]">
                  Secondary
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 3. Buttons & Interaction States */}
      <section className="space-y-4">
        <h2 className="text-base font-bold text-text">3. Buttons, States & Contrast (No Pink/Red Clashes)</h2>
        <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs space-y-6">
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-text-muted">Action Buttons</h3>
            <div className="flex flex-wrap items-center gap-3">
              <button className="px-4 py-2 bg-accent hover:bg-accent-hover text-accent-contrast text-xs font-semibold rounded-xl shadow-xs transition-colors cursor-pointer">
                Primary Accent
              </button>
              <button className="px-4 py-2 bg-surface-2 hover:bg-surface text-text text-xs font-medium rounded-xl border border-border shadow-xs transition-colors cursor-pointer">
                Secondary Raised
              </button>
              <button className="px-4 py-2 bg-danger/15 hover:bg-danger/25 text-danger border border-danger/30 text-xs font-semibold rounded-xl transition-colors cursor-pointer">
                Destructive / Delete
              </button>
              <button className="px-4 py-2 bg-transparent hover:bg-surface-2 text-text text-xs font-medium rounded-xl border border-border transition-colors cursor-pointer">
                Outline
              </button>
              {/* Disabled button: reduced opacity of accent with visible label per Section 4 */}
              <button
                disabled
                className="px-4 py-2 bg-accent/40 text-accent-contrast/70 text-xs font-medium rounded-xl cursor-not-allowed border border-transparent"
                title="Disabled state using reduced opacity of accent"
              >
                Ingest Source (Disabled)
              </button>
            </div>
          </div>

          {/* Source Input Tabs Spec (YouTube / Web / Upload with accent active state) */}
          <div className="space-y-2 pt-4 border-t border-border">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-text-muted">
              Source Input Tabs (Active Accent Pill Style)
            </h3>
            <div className="flex items-center gap-1.5 p-1 rounded-xl bg-surface-2 border border-border max-w-fit">
              <button
                onClick={() => setActiveTab("youtube")}
                className={`flex items-center gap-2 px-3.5 py-1.5 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                  activeTab === "youtube"
                    ? "bg-accent text-accent-contrast shadow-xs"
                    : "text-text-muted hover:text-text hover:bg-surface/50"
                }`}
              >
                <Youtube className="w-3.5 h-3.5" />
                <span>YouTube Video</span>
              </button>
              <button
                onClick={() => setActiveTab("web")}
                className={`flex items-center gap-2 px-3.5 py-1.5 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                  activeTab === "web"
                    ? "bg-accent text-accent-contrast shadow-xs"
                    : "text-text-muted hover:text-text hover:bg-surface/50"
                }`}
              >
                <Globe className="w-3.5 h-3.5" />
                <span>Web Article</span>
              </button>
              <button
                onClick={() => setActiveTab("upload")}
                className={`flex items-center gap-2 px-3.5 py-1.5 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                  activeTab === "upload"
                    ? "bg-accent text-accent-contrast shadow-xs"
                    : "text-text-muted hover:text-text hover:bg-surface/50"
                }`}
              >
                <Upload className="w-3.5 h-3.5" />
                <span>Upload PDF / Media</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* 4. Citation Highlights with Translucent Dark Overlays */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-text">4. Citation Highlighter Palette (38% Opacity in Dark Mode)</h2>
          <span className="text-xs text-text-muted">Preserves text readability across themes</span>
        </div>

        <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs space-y-4">
          <p className="text-xs text-text leading-relaxed">
            In modern RAG evidence readers, text highlights must never obscure foreground characters.
            In Light mode, citations use full vibrant tones; in Dark mode, tokens automatically resolve to{" "}
            <code className="px-1 py-0.5 rounded bg-surface-2 text-accent font-mono text-[11px]">rgba(..., 0.38)</code> overlays.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {highlights.map((hl) => (
              <div
                key={hl.key}
                className="p-3.5 rounded-xl border border-border bg-surface-2 flex items-center justify-between gap-3"
              >
                <div>
                  <div className="text-xs font-semibold text-text">{hl.name}</div>
                  <div className="text-[11px] font-mono text-text-muted mt-0.5">
                    <span
                      className="px-1.5 py-0.5 rounded font-mono text-text"
                      style={{ backgroundColor: `var(--hl-${hl.key})` }}
                    >
                      [p. 18 ▶ 12:34]
                    </span>
                  </div>
                </div>
                <div
                  className="w-7 h-7 rounded-full border border-border shadow-xs"
                  style={{ backgroundColor: `var(--hl-${hl.key})` }}
                />
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 5. Inputs & Focus Ring Compliance */}
      <section className="space-y-4">
        <h2 className="text-base font-bold text-text">5. Inputs, Focus Rings (2px Accent with Offset)</h2>
        <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-text">Search Query Input</label>
            <div className="relative">
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder="Ask or search across sources..."
                className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-border bg-surface-2 text-text placeholder:text-text-muted focus:outline-none"
              />
              <Search className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-text">Model Selector</label>
            <select className="w-full px-3 py-2 text-xs rounded-xl border border-border bg-surface-2 text-text focus:outline-none">
              <option>qwen2.5:7b (Local GPU)</option>
              <option>qwen2.5:3b (Low VRAM)</option>
              <option>bge-m3 (1024d Dense + Sparse)</option>
            </select>
          </div>
        </div>
      </section>

      {/* 6. Status Chips & System Feedback */}
      <section className="space-y-4">
        <h2 className="text-base font-bold text-text">6. Status Chips & Badges</h2>
        <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-success/15 text-success border border-success/30">
            <CheckCircle2 className="w-3.5 h-3.5" /> Ready (Indexed)
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-warning/15 text-warning border border-warning/30">
            <AlertTriangle className="w-3.5 h-3.5" /> Re-index Needed
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-danger/15 text-danger border border-danger/30">
            <XCircle className="w-3.5 h-3.5" /> Extraction Error
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-accent/15 text-accent border border-accent/30">
            <Sparkles className="w-3.5 h-3.5" /> BGE-M3 (1024d)
          </span>
        </div>
      </section>
    </div>
  );
}
