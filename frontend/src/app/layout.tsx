import type { Metadata, Viewport } from "next";
import Image from "next/image";
import "./globals.css";
import { ThemeProvider } from "../context/ThemeContext";
import { ThemeToggle } from "../components/ThemeToggle";

export const metadata: Metadata = {
  title: "LearnOS — Personal AI Learning Workspace",
  description: "Single-user, local-first workspace for learning from YouTube, PDFs, spreadsheets, websites, and lecture recordings.",
};

export const viewport: Viewport = {
  themeColor: "#000000",
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className="dark"
      style={{ backgroundColor: "#000000", colorScheme: "dark" }}
    >
      <head>
        <meta name="theme-color" content="#000000" />
        <script
          dangerouslySetInnerHTML={{
            __html: `
              (function() {
                try {
                  var theme = localStorage.getItem('learnos_theme') || 'black';
                  var resolved = theme;
                  if (theme === 'system') {
                    resolved = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'black' : 'light';
                  }
                  if (resolved === 'black' || resolved === 'dark') {
                    document.documentElement.classList.add('dark');
                    document.documentElement.style.colorScheme = 'dark';
                    document.documentElement.style.backgroundColor = '#000000';
                  } else {
                    document.documentElement.classList.remove('dark');
                    document.documentElement.style.colorScheme = 'light';
                    document.documentElement.style.backgroundColor = '#F6F7F5';
                  }
                  document.documentElement.removeAttribute('data-intro');
                } catch(e) {}
              })();
            `,
          }}
        />
      </head>
      <body className="w-screen h-[100dvh] overflow-hidden bg-bg text-text antialiased selection:bg-accent/30 selection:text-text">
        <ThemeProvider>
          <div className="w-full h-full flex flex-col overflow-hidden">
            <main className="flex-1 w-full h-full overflow-hidden">
              {children}
            </main>
          </div>
        </ThemeProvider>
      </body>
    </html>
  );
}
