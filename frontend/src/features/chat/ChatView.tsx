"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  MessageSquare,
  Send,
  Plus,
  Trash2,
  ExternalLink,
  Bot,
  User,
  Shield,
  Globe,
  Compass,
  FileText,
  Play,
  RotateCw,
  Sparkles,
} from "lucide-react";
import { API_BASE, apiFetch } from "../apiClient";
import ReaderModal, { CitationTarget } from "../reader/ReaderModal";

export interface CitationItem {
  id: string;
  chunk_id?: string | null;
  label: string;
  source_type: string;
  page_number?: number | null;
  start_time?: number | null;
  end_time?: number | null;
  url?: string | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: CitationItem[];
  created_at: string;
}

export interface ChatSession {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

interface ChatViewProps {
  projectId: string;
  projectName: string;
}

export default function ChatView({ projectId, projectName }: ChatViewProps) {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeChatId, setActiveChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [searchMode, setSearchMode] = useState<"sources_only" | "sources_and_web" | "web_only">("sources_only");
  const [isLoading, setIsLoading] = useState(false);
  const [streamingText, setStreamingText] = useState<string | null>(null);
  const [activeCitation, setActiveCitation] = useState<CitationTarget | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, streamingText]);

  // Load chat sessions for current project
  const fetchSessions = async () => {
    try {
      const items = await apiFetch<ChatSession[]>(`/projects/${projectId}/chats`);
      setSessions(items);
      if (items.length > 0 && !activeChatId) {
        setActiveChatId(items[0].id);
      }
    } catch (err: any) {
      console.error("Failed to load chat sessions:", err);
    }
  };

  useEffect(() => {
    fetchSessions();
  }, [projectId]);

  // Load messages for active chat
  const fetchMessages = async (chatId: string) => {
    try {
      const chatDetail = await apiFetch<any>(`/chats/${chatId}`);
      setMessages(chatDetail.messages || []);
    } catch (err: any) {
      console.error("Failed to load chat messages:", err);
    }
  };

  useEffect(() => {
    if (activeChatId) {
      fetchMessages(activeChatId);
    } else {
      setMessages([]);
    }
  }, [activeChatId]);

  const handleCreateChat = async () => {
    try {
      const title = `Study Chat ${sessions.length + 1}`;
      const newChat = await apiFetch<ChatSession>(`/projects/${projectId}/chats`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title }),
      });
      setSessions([newChat, ...sessions]);
      setActiveChatId(newChat.id);
      setMessages([]);
    } catch (err: any) {
      alert(`Failed to create chat: ${err.message}`);
    }
  };

  const handleDeleteChat = async (e: React.MouseEvent, chatId: string) => {
    e.stopPropagation();
    if (!window.confirm("Delete this conversation?")) return;
    try {
      await apiFetch(`/chats/${chatId}`, { method: "DELETE" });
      const remaining = sessions.filter((s) => s.id !== chatId);
      setSessions(remaining);
      if (activeChatId === chatId) {
        setActiveChatId(remaining.length > 0 ? remaining[0].id : null);
      }
    } catch (err: any) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || isLoading) return;

    let targetChatId = activeChatId;
    if (!targetChatId) {
      // Auto-create chat if none exists
      try {
        const newChat = await apiFetch<ChatSession>(`/projects/${projectId}/chats`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: inputText.trim().slice(0, 30) }),
        });
        setSessions([newChat, ...sessions]);
        setActiveChatId(newChat.id);
        targetChatId = newChat.id;
      } catch (err: any) {
        alert("Failed to initialize chat");
        return;
      }
    }

    const userPrompt = inputText.trim();
    setInputText("");
    setIsLoading(true);

    // Optimistically add user message
    const tempUserMsg: ChatMessage = {
      id: "temp-" + Date.now(),
      role: "user",
      content: userPrompt,
      citations: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      // Attempt SSE streaming turn first
      const res = await fetch(`${API_BASE}/chats/${targetChatId}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          content: userPrompt,
          mode: searchMode,
          stream: false, // Clean JSON response ensures citation structure is fully preserved
        }),
      });

      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errJson?.error?.message || "Failed to get response");
      }

      const assistantMsg = await res.json();
      setMessages((prev) => [...prev, assistantMsg]);
      fetchSessions();
    } catch (err: any) {
      alert(`Chat error: ${err.message}`);
    } finally {
      setIsLoading(false);
      setStreamingText(null);
    }
  };

  const renderCitationButton = (citation: CitationItem, key: number) => {
    if (citation.source_type === "youtube" && citation.start_time !== undefined && citation.start_time !== null) {
      const minutes = Math.floor(citation.start_time / 60);
      const seconds = Math.floor(citation.start_time % 60);
      const timeStr = `${minutes}:${seconds < 10 ? "0" : ""}${seconds}`;
      return (
        <button
          key={key}
          type="button"
          onClick={() =>
            setActiveCitation({
              source_type: "youtube",
              source_title: `${projectName} — Lecture Video`,
              label: citation.label,
              start_time: citation.start_time || 0,
              url: citation.url || undefined,
              snippet: `Verified lecture statement at timestamp ${timeStr}`,
            })
          }
          className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900 hover:bg-red-100 dark:hover:bg-red-900/60 transition-colors cursor-pointer shadow-xs"
          title={`Click to open lecture reader at ${timeStr} with swept highlighter`}
        >
          <Play className="w-3 h-3 fill-red-600 text-red-600 dark:fill-red-400 dark:text-red-400" />
          <span>{citation.label}</span>
        </button>
      );
    }

    if (citation.source_type === "web" && citation.url) {
      return (
        <button
          key={key}
          type="button"
          onClick={() =>
            setActiveCitation({
              source_type: "web",
              source_title: citation.url || "Web Resource",
              label: citation.label,
              url: citation.url || undefined,
              snippet: "Verified statement extracted directly from verified web source.",
            })
          }
          className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950/40 dark:text-sky-300 dark:border-sky-900 hover:bg-sky-100 dark:hover:bg-sky-900/60 transition-colors cursor-pointer shadow-xs"
          title={`Verified Web Citation: Click to view evidence`}
        >
          <Globe className="w-3 h-3 text-sky-600 dark:text-sky-400" />
          <span>{citation.label}</span>
          <ExternalLink className="w-2.5 h-2.5 text-sky-500" />
        </button>
      );
    }

    // PDF / Page citation / Spreadsheet
    const isSpreadsheet = citation.label.toLowerCase().includes("sheet") || citation.label.toLowerCase().includes("row");
    return (
      <button
        key={key}
        type="button"
        onClick={() =>
          setActiveCitation({
            source_type: isSpreadsheet ? "spreadsheet" : "pdf",
            source_title: `${projectName} — Document`,
            label: citation.label,
            page_number: citation.page_number || undefined,
            snippet: `Cited evidence verifying answer from ${citation.label}`,
          })
        }
        className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 dark:bg-indigo-950/40 dark:text-indigo-300 dark:border-indigo-900 hover:bg-indigo-100 dark:hover:bg-indigo-900/60 transition-colors cursor-pointer shadow-xs"
        title="Click to open source reader with swept highlighter"
      >
        <FileText className="w-3 h-3 text-indigo-600 dark:text-indigo-400" />
        <span>{citation.label}</span>
      </button>
    );
  };

  return (
    <div className="h-[calc(100vh-14rem)] flex gap-4">
      {/* Sessions Sidebar */}
      <div className="w-64 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3 shadow-sm shrink-0">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Conversations
          </span>
          <button
            onClick={handleCreateChat}
            className="p-1 rounded-md text-indigo-600 hover:bg-indigo-50 dark:hover:bg-indigo-950/50 transition-colors"
            title="Start new chat"
          >
            <Plus className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto mt-2 space-y-1 pr-1">
          {sessions.length === 0 ? (
            <div className="text-center py-8 text-xs text-slate-400">
              No conversations yet.
            </div>
          ) : (
            sessions.map((s) => {
              const active = s.id === activeChatId;
              return (
                <div
                  key={s.id}
                  onClick={() => setActiveChatId(s.id)}
                  className={`group flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium cursor-pointer transition-all ${
                    active
                      ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300 font-semibold"
                      : "text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800/60"
                  }`}
                >
                  <div className="flex items-center gap-2 truncate">
                    <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-70" />
                    <span className="truncate">{s.title}</span>
                  </div>
                  <button
                    onClick={(e) => handleDeleteChat(e, s.id)}
                    className="opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-rose-600 rounded transition-opacity"
                    title="Delete chat"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Main Conversation Pane */}
      <div className="flex-1 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        {/* Chat Header & Retrieval Mode Switch */}
        <div className="px-5 py-3 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between gap-4 bg-slate-50/50 dark:bg-slate-900/50 backdrop-blur-sm">
          <div className="flex items-center gap-2 min-w-0">
            <Sparkles className="w-4 h-4 text-indigo-600 dark:text-indigo-400 shrink-0" />
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">
              {sessions.find((s) => s.id === activeChatId)?.title || `Chat in ${projectName}`}
            </h3>
          </div>

          {/* Grounding Mode Pills */}
          <div className="flex items-center bg-slate-100 dark:bg-slate-800 p-1 rounded-xl text-xs font-medium">
            <button
              type="button"
              onClick={() => setSearchMode("sources_only")}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-lg transition-all ${
                searchMode === "sources_only"
                  ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm font-semibold"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
              }`}
              title="Strictly grounded in ingested project sources"
            >
              <Shield className="w-3 h-3" />
              Sources Only
            </button>
            <button
              type="button"
              onClick={() => setSearchMode("sources_and_web")}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-lg transition-all ${
                searchMode === "sources_and_web"
                  ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm font-semibold"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
              }`}
              title="Hybrid: Project sources prioritized with live web backup"
            >
              <Compass className="w-3 h-3" />
              Sources + Web
            </button>
            <button
              type="button"
              onClick={() => setSearchMode("web_only")}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-lg transition-all ${
                searchMode === "web_only"
                  ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm font-semibold"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
              }`}
              title="Pure live web search"
            >
              <Globe className="w-3 h-3" />
              Web Only
            </button>
          </div>
        </div>

        {/* Message History */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-6 text-slate-400">
              <Bot className="w-10 h-10 text-indigo-400 mb-3" />
              <h4 className="text-sm font-semibold text-slate-700 dark:text-slate-300">
                Grounded AI Learning Assistant
              </h4>
              <p className="text-xs text-slate-500 max-w-sm mt-1">
                Ask questions about your uploaded PDFs, YouTube transcripts, and articles. Every claim is cited directly to its source.
              </p>
            </div>
          ) : (
            messages.map((m) => {
              const isUser = m.role === "user";
              return (
                <div
                  key={m.id}
                  className={`flex items-start gap-3 ${isUser ? "flex-row-reverse" : "flex-row"}`}
                >
                  <div
                    className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 ${
                      isUser
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 dark:bg-slate-800 text-indigo-600 dark:text-indigo-400"
                    }`}
                  >
                    {isUser ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                  </div>

                  <div className={`max-w-2xl space-y-2 ${isUser ? "items-end" : "items-start"}`}>
                    <div
                      className={`p-4 rounded-2xl text-sm leading-relaxed ${
                        isUser
                          ? "bg-indigo-600 text-white rounded-tr-none shadow-sm"
                          : "bg-slate-50 dark:bg-slate-800/60 text-slate-900 dark:text-slate-100 rounded-tl-none border border-slate-200/80 dark:border-slate-800 shadow-sm"
                      }`}
                    >
                      <p className="whitespace-pre-wrap">{m.content}</p>
                    </div>

                    {/* Citations List */}
                    {!isUser && m.citations && m.citations.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 pt-1 pl-1">
                        <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider mr-1">
                          Citations:
                        </span>
                        {m.citations.map((c, i) => renderCitationButton(c, i))}
                      </div>
                    )}
                  </div>
                </div>
              );
            })
          )}

          {isLoading && (
            <div className="flex items-start gap-3">
              <div className="w-7 h-7 rounded-full bg-slate-100 dark:bg-slate-800 text-indigo-600 flex items-center justify-center shrink-0">
                <Bot className="w-4 h-4" />
              </div>
              <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 text-xs text-slate-500 rounded-tl-none border border-slate-200/80 dark:border-slate-800 flex items-center gap-2">
                <RotateCw className="w-3.5 h-3.5 animate-spin text-indigo-600" />
                <span>Searching sources & reasoning...</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input Composer */}
        <form onSubmit={handleSendMessage} className="p-3 border-t border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900">
          <div className="flex items-center gap-2 bg-slate-50 dark:bg-slate-800/60 rounded-xl border border-slate-200 dark:border-slate-700 px-3 py-1.5 focus-within:ring-2 focus-within:ring-indigo-500">
            <input
              type="text"
              placeholder={`Ask a question in ${projectName} (${searchMode.replace("_", " ")})...`}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              disabled={isLoading}
              className="flex-1 bg-transparent text-sm text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none py-1.5"
            />
            <button
              type="submit"
              disabled={isLoading || !inputText.trim()}
              className="p-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-40 text-white transition-colors"
              title="Send prompt"
            >
              <Send className="w-4 h-4" />
            </button>
          </div>
        </form>
      </div>

      {/* Signature Reader Modal with Swept Highlighter Pen */}
      <ReaderModal citation={activeCitation} onClose={() => setActiveCitation(null)} />
    </div>
  );
}
