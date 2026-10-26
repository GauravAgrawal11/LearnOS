import type { Metadata } from "next";
import Image from "next/image";
import "./globals.css";

export const metadata: Metadata = {
  title: "LearnOS — Personal AI Learning Workspace",
  description: "Single-user, local-first workspace for learning from YouTube, PDFs, spreadsheets, websites, and lecture recordings.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-paper-light dark:bg-paper-dark text-ink-light dark:text-ink-dark antialiased transition-colors duration-150">
        <header className="border-b border-rule-light dark:border-rule-dark bg-panel-light/90 dark:bg-panel-dark/90 backdrop-blur-md sticky top-0 z-40">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
            <div className="flex items-center space-x-3">
              {/* Mascot Logo Icon */}
              <div className="relative w-8 h-8 rounded-lg overflow-hidden border border-lagoon/30 shadow-xs bg-white">
                <Image
                  src="/learnos_logo.png"
                  alt="LearnOS Mascot"
                  fill
                  sizes="32px"
                  className="object-cover"
                  priority
                />
              </div>
              <span className="font-bold text-base tracking-tight text-ink-light dark:text-ink-dark">
                LearnOS
              </span>
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-lagoon-50 text-lagoon dark:bg-lagoon-900/40 dark:text-lagoon-light font-medium border border-lagoon/20">
                Local-First Workspace
              </span>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-[11px] text-slate-400 font-mono hidden sm:inline-block">
                Press <kbd className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 border border-rule-light dark:border-rule-dark text-slate-600 dark:text-slate-300">Ctrl+K</kbd> for commands
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400 font-mono">
                127.0.0.1:8000
              </span>
            </div>
          </div>
        </header>
        <main className="max-w-7xl mx-auto px-4 sm:px-6 py-5">
          {children}
        </main>
      </body>
    </html>
  );
}
