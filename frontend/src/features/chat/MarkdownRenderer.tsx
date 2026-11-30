'use client';

import React, { useMemo, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import { Copy, Check, FileText, Youtube, Globe, Table as TableIcon, Code as CodeIcon, ExternalLink } from 'lucide-react';
import { CitationItem } from './ChatView';

interface MarkdownRendererProps {
  content: string;
  isStreaming?: boolean;
  citations?: CitationItem[];
  onCitationClick?: (citation: CitationItem) => void;
}

/**
 * Normalisation step in code (not LLM) before rendering:
 * - convert • and * bullets to -
 * - ensure a blank line before lists, tables, and headings
 * - strip trailing spaces
 * - collapse 3+ blank lines
 * - fix **text ** spacing
 * - remove zero-width characters
 */
export function normalizeMarkdown(text: string): string {
  if (!text) return '';

  let s = text
    .replace(/\u200B/g, '')
    .replace(/\uFEFF/g, '')
    .replace(/\u200E/g, '')
    .replace(/\u200F/g, '');

  // Fix **text ** -> **text**
  s = s.replace(/\*\*([^\*\n]+?)\s+\*\*/g, '**$1** ');

  const lines = s.split('\n');
  const cleaned: string[] = [];

  for (let i = 0; i < lines.length; i++) {
    let line = lines[i].trimEnd();

    // Convert bullet points • or * at line start to -
    const bulletMatch = line.match(/^(\s*)[•\*]\s+(.*)$/);
    if (bulletMatch) {
      line = `${bulletMatch[1]}- ${bulletMatch[2]}`;
    }

    // Ensure blank line before headings #
    if (/^#{1,6}\s+/.test(line) && cleaned.length > 0 && cleaned[cleaned.length - 1].trim() !== '') {
      cleaned.push('');
    }

    // Ensure blank line before list item if previous line was a normal paragraph
    if (/^\s*[-*+]\s+/.test(line) && cleaned.length > 0) {
      const prev = cleaned[cleaned.length - 1];
      if (prev.trim() !== '' && !/^\s*[-*+]\s+/.test(prev) && !/^\s*\d+\.\s+/.test(prev)) {
        cleaned.push('');
      }
    }

    // Ensure blank line before table
    if (line.startsWith('|') && cleaned.length > 0) {
      const prev = cleaned[cleaned.length - 1];
      if (prev.trim() !== '' && !prev.trim().startsWith('|')) {
        cleaned.push('');
      }
    }

    cleaned.push(line);
  }

  return cleaned.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

/**
 * Streaming-safe healer to prevent flashing raw markers:
 * Heals unclosed code fences ```, unclosed backticks, unclosed bold **, and table rows
 */
export function healStreamingMarkdown(text: string): string {
  if (!text) return '';
  let healed = text;

  // Unclosed code fences
  const codeFences = (healed.match(/```/g) || []).length;
  if (codeFences % 2 !== 0) {
    healed += '\n```';
  } else {
    // Unclosed inline backticks
    const inlineTicks = (healed.match(/`/g) || []).length;
    if (inlineTicks % 2 !== 0) {
      healed += '`';
    }
  }

  // Unclosed bold **
  const boldMatches = (healed.match(/\*\*/g) || []).length;
  if (boldMatches % 2 !== 0) {
    healed += '**';
  }

  // Incomplete table row
  const lines = healed.split('\n');
  if (lines.length > 0) {
    const last = lines[lines.length - 1];
    if (/^\s*\|?[\s\-:]+(\|[\s\-:]*)+$/.test(last) && !last.trimEnd().endsWith('|')) {
      lines[lines.length - 1] = `${last} |`;
      healed = lines.join('\n');
    }
  }

  return healed;
}

/**
 * Component to render a code block with language header and 1-click Copy button
 */
function CodeBlock({ language, code }: { language: string; code: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="my-3 rounded-xl border border-border bg-surface-2/80 overflow-hidden text-xs shadow-xs font-mono">
      <div className="flex items-center justify-between px-3 py-1.5 bg-surface-3/70 border-b border-border/70 text-text-muted">
        <span className="font-semibold text-[11px] uppercase tracking-wider text-accent flex items-center gap-1.5">
          <CodeIcon className="w-3.5 h-3.5" />
          {language || 'text'}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="flex items-center gap-1 px-2 py-0.5 rounded-md hover:bg-surface hover:text-text transition text-[11px] border border-transparent hover:border-border"
          title="Copy code"
        >
          {copied ? (
            <>
              <Check className="w-3.5 h-3.5 text-success" />
              <span className="text-success font-medium">Copied</span>
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <div className="p-3.5 overflow-x-auto text-[12.5px] leading-relaxed text-text">
        <pre>
          <code>{code}</code>
        </pre>
      </div>
    </div>
  );
}

/**
 * Interactive Numbered Citation Chip (Superscript style [n]) with hover card
 */
function InlineCitationChip({
  marker,
  citation,
  onClick,
}: {
  marker: number;
  citation?: CitationItem;
  onClick?: (c: CitationItem) => void;
}) {
  const [showCard, setShowCard] = useState(false);

  const getSourceIcon = (type?: string) => {
    switch (type?.toLowerCase()) {
      case 'youtube':
        return <Youtube className="w-3.5 h-3.5 text-danger" />;
      case 'web':
        return <Globe className="w-3.5 h-3.5 text-accent" />;
      case 'spreadsheet':
      case 'sheet':
        return <TableIcon className="w-3.5 h-3.5 text-success" />;
      default:
        return <FileText className="w-3.5 h-3.5 text-accent" />;
    }
  };

  const locationText = useMemo(() => {
    if (!citation) return '';
    if (citation.page_number) return `Page ${citation.page_number}`;
    if (citation.start_time !== undefined && citation.start_time !== null) {
      const mins = Math.floor(citation.start_time / 60);
      const secs = Math.floor(citation.start_time % 60);
      return `${mins}:${secs.toString().padStart(2, '0')}`;
    }
    if (citation.url) {
      try {
        return new URL(citation.url).hostname;
      } catch {
        return citation.url;
      }
    }
    return '';
  }, [citation]);

  return (
    <span
      className="relative inline-block align-super"
      onMouseEnter={() => setShowCard(true)}
      onMouseLeave={() => setShowCard(false)}
    >
      <button
        type="button"
        onClick={() => citation && onClick?.(citation)}
        className="inline-flex items-center justify-center min-w-[17px] h-[17px] px-1 text-[10.5px] font-bold rounded-md bg-accent/15 text-accent hover:bg-accent hover:text-accent-contrast border border-accent/30 transition-all mx-0.5 shadow-2xs hover:scale-105 active:scale-95"
        title={citation?.label || `Citation [${marker}]`}
      >
        {marker}
      </button>

      {/* Hover popover card */}
      {showCard && citation && (
        <div className="absolute z-50 bottom-full left-1/2 -translate-x-1/2 mb-2 w-64 p-3 rounded-xl bg-surface-2 border border-border shadow-xl text-left pointer-events-none animate-in fade-in zoom-in-95 duration-150">
          <div className="flex items-start gap-2 mb-1.5">
            <span className="p-1 rounded-md bg-surface-3 shrink-0">
              {getSourceIcon(citation.source_type)}
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-xs font-bold text-text truncate">
                {citation.label}
              </div>
              {locationText && (
                <div className="text-[10px] text-accent font-semibold flex items-center gap-1">
                  <span>{locationText}</span>
                  {citation.url && <ExternalLink className="w-2.5 h-2.5" />}
                </div>
              )}
            </div>
          </div>
          {citation.url && (
            <div className="text-[10px] text-text-muted/80 truncate">
              {citation.url}
            </div>
          )}
        </div>
      )}
    </span>
  );
}

/**
 * Text node parser that replaces [1], [2] with InlineCitationChip
 */
function renderTextWithCitationChips(
  rawText: string,
  citations?: CitationItem[],
  onCitationClick?: (c: CitationItem) => void,
): React.ReactNode {
  if (!rawText) return null;

  const parts = rawText.split(/(\[\d+\])/g);
  if (parts.length === 1) {
    return rawText;
  }

  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const marker = parseInt(match[1], 10);
      const cite = citations && citations[marker - 1] ? citations[marker - 1] : undefined;
      return (
        <InlineCitationChip
          key={`cite-${i}-${marker}`}
          marker={marker}
          citation={cite}
          onClick={onCitationClick}
        />
      );
    }
    return part;
  });
}

/**
 * Master Markdown Renderer component
 */
export default function MarkdownRenderer({
  content,
  isStreaming = false,
  citations = [],
  onCitationClick,
}: MarkdownRendererProps) {
  const preparedText = useMemo(() => {
    let text = content;
    if (isStreaming) {
      text = healStreamingMarkdown(text);
    }
    return normalizeMarkdown(text);
  }, [content, isStreaming]);

  try {
    return (
      <div className="text-[13.5px] leading-relaxed text-text selection:bg-accent/30 selection:text-text font-sans break-words space-y-2">
        <ReactMarkdown
          remarkPlugins={[remarkGfm, remarkMath]}
          rehypePlugins={[rehypeKatex]}
          components={{
            p: ({ children }) => {
              const parsedChildren = React.Children.map(children, (child) => {
                if (typeof child === 'string') {
                  return renderTextWithCitationChips(child, citations, onCitationClick);
                }
                return child;
              });
              return <p className="my-2 leading-relaxed">{parsedChildren}</p>;
            },
            li: ({ children }) => {
              const parsedChildren = React.Children.map(children, (child) => {
                if (typeof child === 'string') {
                  return renderTextWithCitationChips(child, citations, onCitationClick);
                }
                return child;
              });
              return <li className="leading-relaxed">{parsedChildren}</li>;
            },
            h1: ({ children }) => (
              <h1 className="text-base font-bold text-text mt-4 mb-2 border-b border-border/50 pb-1">
                {children}
              </h1>
            ),
            h2: ({ children }) => (
              <h2 className="text-sm font-bold text-text mt-3 mb-1.5">
                {children}
              </h2>
            ),
            h3: ({ children }) => (
              <h3 className="text-xs font-bold text-text mt-2.5 mb-1 text-accent">
                {children}
              </h3>
            ),
            ul: ({ children }) => (
              <ul className="list-disc list-outside pl-5 my-2 space-y-1 text-text">
                {children}
              </ul>
            ),
            ol: ({ children }) => (
              <ol className="list-decimal list-outside pl-5 my-2 space-y-1 text-text">
                {children}
              </ol>
            ),
            blockquote: ({ children }) => (
              <blockquote className="border-l-4 border-accent/60 pl-3.5 my-2 text-text-muted italic bg-surface-2/30 py-1 rounded-r-md">
                {children}
              </blockquote>
            ),
            table: ({ children }) => (
              <div className="overflow-x-auto my-3 rounded-lg border border-border bg-surface-2/40 shadow-xs">
                <table className="w-full text-left text-xs border-collapse">
                  {children}
                </table>
              </div>
            ),
            thead: ({ children }) => (
              <thead className="bg-surface-3/80 text-text font-semibold border-b border-border">
                {children}
              </thead>
            ),
            th: ({ children }) => (
              <th className="px-3 py-2 text-text font-semibold text-xs border-b border-border">
                {children}
              </th>
            ),
            td: ({ children }) => (
              <td className="px-3 py-2 border-b border-border/40 text-text/90 text-xs">
                {children}
              </td>
            ),
            a: ({ href, children }) => (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="text-accent underline hover:text-accent-hover transition font-medium inline-flex items-center gap-0.5"
              >
                <span>{children}</span>
                <ExternalLink className="w-2.5 h-2.5 inline" />
              </a>
            ),
            code: ({ inline, className, children, ...props }: any) => {
              const match = /language-(\w+)/.exec(className || '');
              const codeString = String(children).replace(/\n$/, '');

              if (!inline && (match || codeString.includes('\n'))) {
                return (
                  <CodeBlock
                    language={match ? match[1] : ''}
                    code={codeString}
                  />
                );
              }

              return (
                <code
                  className="px-1.5 py-0.5 rounded-md bg-surface-3 font-mono text-[12px] text-accent border border-border/40 font-semibold"
                  {...props}
                >
                  {children}
                </code>
              );
            },
          }}
        >
          {preparedText}
        </ReactMarkdown>
      </div>
    );
  } catch (err) {
    // Graceful fallback to pre-wrapped text if Markdown parsing fails
    return (
      <p className="whitespace-pre-wrap selection:bg-accent/30 selection:text-text font-sans text-[13.5px] leading-relaxed text-text">
        {content}
      </p>
    );
  }
}
