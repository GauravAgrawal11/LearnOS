"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, AlertTriangle, XCircle, RefreshCw, Database, Cpu, HardDrive, ShieldCheck } from "lucide-react";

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

export default function HealthPage() {
  const [data, setData] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  const fetchHealth = async () => {
    setLoading(true);
    setFetchError(null);
    try {
      const res = await fetch("http://127.0.0.1:8000/health", {
        cache: "no-store",
      });
      const json = await res.json();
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

  const getStatusBadge = () => {
    if (loading) {
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
          <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Checking system health...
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
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-6 border-b border-slate-200 dark:border-slate-800">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            System Diagnostics
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Real-time status of backend API, PostgreSQL, pgvector extension, and hardware configuration.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {getStatusBadge()}
          <button
            onClick={fetchHealth}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-white text-slate-700 border border-slate-300 hover:bg-slate-50 disabled:opacity-50 dark:bg-slate-900 dark:text-slate-300 dark:border-slate-700 dark:hover:bg-slate-800 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {fetchError && (
        <div className="p-4 rounded-lg bg-rose-50 border border-rose-200 dark:bg-rose-950/30 dark:border-rose-900 text-sm text-rose-800 dark:text-rose-300 flex items-start gap-3">
          <XCircle className="w-5 h-5 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-semibold">Backend Unreachable</p>
            <p>{fetchError}</p>
            <p className="text-xs text-rose-700 dark:text-rose-400 mt-2 font-mono">
              Run: backend\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
            </p>
          </div>
        </div>
      )}

      {data && !data.database.connected && (
        <div className="p-4 rounded-lg bg-amber-50 border border-amber-200 dark:bg-amber-950/30 dark:border-amber-900 text-sm text-amber-800 dark:text-amber-300 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-semibold">Database Not Connected</p>
            <p>PostgreSQL with pgvector container is not running or unreachable at 127.0.0.1:5432.</p>
            <p className="text-xs text-amber-700 dark:text-amber-400 mt-2 font-mono">
              Run: docker compose up -d
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {/* Backend API Card */}
        <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">FastAPI Backend</span>
            <ShieldCheck className="w-4 h-4 text-slate-400" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-lg font-semibold text-slate-900 dark:text-slate-100">
              {data ? `v${data.version}` : "Disconnected"}
            </span>
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${data ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300" : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"}`}>
              {data ? "Online" : "Offline"}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Bound strictly to 127.0.0.1:8000 (single-user rule).
          </p>
        </div>

        {/* Database & pgvector Card */}
        <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">PostgreSQL + pgvector</span>
            <Database className="w-4 h-4 text-slate-400" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-lg font-semibold text-slate-900 dark:text-slate-100">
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
              <span className="font-semibold text-slate-700 dark:text-slate-300">
                {data?.database.pgvector_installed ? `Active (${data.database.pgvector_version})` : "Missing"}
              </span>
            </div>
            {data?.database.error && (
              <p className="text-rose-600 dark:text-rose-400 truncate text-[11px] mt-1" title={data.database.error}>
                {data.database.error}
              </p>
            )}
          </div>
        </div>

        {/* Hardware & Models Card */}
        <div className="p-5 rounded-xl bg-white border border-slate-200 shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Hardware & Models</span>
            <Cpu className="w-4 h-4 text-slate-400" />
          </div>
          <div className="flex items-baseline justify-between">
            <span className="text-lg font-semibold text-slate-900 dark:text-slate-100">
              {data ? `${data.config.gpu_vram_gb} GB VRAM` : "—"}
            </span>
            <span className="text-xs px-2 py-0.5 rounded-full font-medium bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300">
              RTX 3050 Target
            </span>
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 space-y-0.5">
            <p>Embeddings: {data ? `${data.config.embedding_model} (${data.config.embedding_dimension}d)` : "—"}</p>
            <p>LLM: {data ? `${data.config.llm_model} via ${data.config.llm_provider}` : "—"}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
