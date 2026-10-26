"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  RefreshCw,
  Database,
  Cpu,
  ShieldCheck,
  Trash2,
  Sparkles,
  HardDrive,
  Activity,
} from "lucide-react";
import { apiFetch } from "../apiClient";

interface HealthData {
  status: "ok" | "degraded" | "unhealthy";
  version: string;
  timestamp: string;
  database: {
    connected: boolean;
    latency_ms: number;
    pgvector_installed: boolean;
    pgvector_version?: string | null;
    error?: string | null;
  };
  config: {
    app_env: string;
    gpu_vram_gb: number;
    embedding_model: string;
    embedding_dimension: number;
    llm_provider: string;
    llm_model: string;
    web_search_enabled: boolean;
  };
}

interface SweepResult {
  message: string;
  purged_assets_count: number;
  purged_vectors_count: number;
  purged_files_count: number;
}

export default function DiagnosticsView() {
  const [data, setData] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  // Sweep state
  const [isSweeping, setIsSweeping] = useState(false);
  const [sweepReceipt, setSweepReceipt] = useState<SweepResult | null>(null);

  const fetchHealth = async () => {
    setLoading(true);
    setFetchError(null);
    try {
      const json = await apiFetch<HealthData>("/health");
      setData(json);
    } catch (err: any) {
      setFetchError(err.message || "Failed to reach backend API at http://127.0.0.1:8000");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHealth();
  }, []);

  const handleSweepOrphans = async () => {
    setIsSweeping(true);
    try {
      const res = await apiFetch<SweepResult>("/maintenance/sweep", { method: "POST" });
      setSweepReceipt(res);
      await fetchHealth();
    } catch (err: any) {
      alert(`Maintenance sweep failed: ${err.message}`);
    } finally {
      setIsSweeping(false);
    }
  };

  const getStatusBadge = () => {
    if (loading) {
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
          <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Probing hardware & database...
        </span>
      );
    }
    if (fetchError || !data || data.status === "unhealthy") {
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-400 dark:border-rose-900">
          <XCircle className="w-4 h-4 text-rose-600 dark:text-rose-400" /> System Unhealthy
        </span>
      );
    }
    if (data.status === "degraded") {
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-950/40 dark:text-amber-400 dark:border-amber-900">
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400" /> System Degraded (pgvector missing)
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-400 dark:border-emerald-900">
        <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" /> All Systems Operational
      </span>
    );
  };

  return (
    <div className="space-y-6">
      {/* Title */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200 dark:border-slate-800">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            System Diagnostics & Maintenance
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time status of FastAPI, PostgreSQL, pgvector extension, RTX 3050 VRAM budget, and orphan sweep engine.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {getStatusBadge()}
          <button
            onClick={fetchHealth}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-white text-slate-700 border border-slate-300 hover:bg-slate-50 disabled:opacity-50 dark:bg-slate-900 dark:text-slate-300 dark:border-slate-700 dark:hover:bg-slate-800 transition-colors shadow-sm"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Sweep Receipt Banner */}
      {sweepReceipt && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl dark:bg-emerald-950/30 dark:border-emerald-900 flex items-start justify-between">
          <div className="flex gap-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
            <div className="text-sm text-emerald-900 dark:text-emerald-200">
              <span className="font-semibold">Maintenance Sweep Completed:</span>
              <p className="mt-1 text-xs text-emerald-700 dark:text-emerald-400">
                Purged {sweepReceipt.purged_assets_count} unreferenced assets, {sweepReceipt.purged_vectors_count} orphaned vectors, and {sweepReceipt.purged_files_count} orphaned physical files.
              </p>
            </div>
          </div>
          <button
            onClick={() => setSweepReceipt(null)}
            className="text-xs text-emerald-700 hover:underline dark:text-emerald-400 ml-4"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Error state */}
      {fetchError && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 dark:bg-rose-950/30 dark:border-rose-900 text-sm text-rose-800 dark:text-rose-300 flex items-start gap-3">
          <XCircle className="w-5 h-5 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-semibold">Backend Unreachable</p>
            <p className="text-xs">{fetchError}</p>
            <p className="text-xs font-mono bg-rose-100 dark:bg-rose-900/40 p-2 rounded mt-2">
              Run: backend\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
            </p>
          </div>
        </div>
      )}

      {/* Hardware & Diagnostics Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Backend Server */}
        <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">FastAPI Core</span>
            <ShieldCheck className="w-4 h-4 text-indigo-500" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-lg font-bold text-slate-900 dark:text-slate-100">
              {data ? `v${data.version}` : "Disconnected"}
            </span>
            <span className={`text-xs px-2.5 py-0.5 rounded-full font-medium ${data ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300" : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"}`}>
              {data ? "Online" : "Offline"}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Strict single-user bound to <code className="text-[11px] bg-slate-100 dark:bg-slate-800 px-1 py-0.5 rounded">127.0.0.1:8000</code>.
          </p>
        </div>

        {/* Database & pgvector */}
        <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Vector Database</span>
            <Database className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-lg font-bold text-slate-900 dark:text-slate-100">
              {data?.database.connected ? "Connected" : "Disconnected"}
            </span>
            {data?.database.connected && (
              <span className="text-xs font-mono text-slate-500">
                {data.database.latency_ms} ms
              </span>
            )}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 space-y-1">
            <div className="flex justify-between">
              <span>pgvector extension:</span>
              <span className="font-semibold text-slate-800 dark:text-slate-200">
                {data?.database.pgvector_installed ? `Active (${data.database.pgvector_version})` : "Missing / Mock"}
              </span>
            </div>
          </div>
        </div>

        {/* Hardware & VRAM Target */}
        <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Hardware & VRAM</span>
            <Cpu className="w-4 h-4 text-amber-500" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-lg font-bold text-slate-900 dark:text-slate-100">
              {data ? `${data.config.gpu_vram_gb} GB VRAM` : "—"}
            </span>
            <span className="text-xs px-2.5 py-0.5 rounded-full font-medium bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300">
              RTX 3050 Target
            </span>
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 space-y-0.5">
            <p>Embeddings: {data ? `${data.config.embedding_model} (${data.config.embedding_dimension}d)` : "—"}</p>
            <p>LLM: {data ? `${data.config.llm_model} via ${data.config.llm_provider}` : "—"}</p>
          </div>
        </div>
      </div>

      {/* Maintenance Controls */}
      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-slate-100 flex items-center gap-2">
              <Trash2 className="w-4 h-4 text-rose-500" />
              Complete Deletion & Orphan Sweeper Engine
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-xl">
              Per LearnOS project rules, projects cascade immediately in DB, purge unreferenced assets and vector embeddings, delete files under data/, and write audit receipts without secrets. Run manual sweep below to clean any dangling items.
            </p>
          </div>

          <button
            onClick={handleSweepOrphans}
            disabled={isSweeping}
            className="inline-flex items-center gap-2 px-4 py-2 bg-slate-900 hover:bg-slate-800 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-200 text-white rounded-xl text-xs font-semibold shadow-sm transition-colors shrink-0"
          >
            {isSweeping ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            {isSweeping ? "Sweeping Orphans..." : "Sweep Orphaned Assets Now"}
          </button>
        </div>
      </div>
    </div>
  );
}
