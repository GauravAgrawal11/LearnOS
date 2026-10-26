export const API_BASE = "http://127.0.0.1:8000";

export interface ApiError {
  error: {
    code: string;
    message: string;
    details?: any;
  };
}

export async function apiFetch<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE}${endpoint.startsWith("/") ? endpoint : `/${endpoint}`}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (!res.ok) {
    let errJson: ApiError | null = null;
    try {
      errJson = await res.json();
    } catch {
      // not json
    }
    const msg = errJson?.error?.message || `Request failed with status ${res.status}`;
    throw new Error(msg);
  }

  if (res.status === 204) {
    return {} as T;
  }

  return res.json() as Promise<T>;
}

export async function apiUpload<T>(endpoint: string, formData: FormData): Promise<T> {
  const url = `${API_BASE}${endpoint.startsWith("/") ? endpoint : `/${endpoint}`}`;
  const res = await fetch(url, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    let errJson: ApiError | null = null;
    try {
      errJson = await res.json();
    } catch {
      // not json
    }
    const msg = errJson?.error?.message || `Upload failed with status ${res.status}`;
    throw new Error(msg);
  }

  return res.json() as Promise<T>;
}

export interface StreamEvent {
  event: "meta" | "thinking" | "delta" | "done" | "error";
  grounded?: boolean;
  citations?: any[];
  text?: string;
  message_id?: string;
  code?: string;
  message?: string;
}

export async function streamChatNDJSON(
  chatId: string,
  content: string,
  mode: string = "sources_only",
  resourceIds?: string[],
  signal?: AbortSignal,
  onEvent?: (event: StreamEvent) => void
): Promise<void> {
  const url = `${API_BASE}/chats/${chatId}/messages`;
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      content,
      mode,
      resource_ids: resourceIds,
      stream: true,
    }),
    signal,
  });

  if (!res.ok) {
    throw new Error(`Chat stream request failed (${res.status})`);
  }

  if (!res.body) {
    throw new Error("No readable stream received");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) continue;
      try {
        const parsed: StreamEvent = JSON.parse(trimmed);
        if (onEvent) onEvent(parsed);
      } catch (err) {
        console.warn("Failed to parse NDJSON line:", trimmed, err);
      }
    }
  }

  if (buffer.trim()) {
    try {
      const parsed: StreamEvent = JSON.parse(buffer.trim());
      if (onEvent) onEvent(parsed);
    } catch {
      // pass
    }
  }
}

export async function downloadProjectZip(projectId: string, projectName: string = "project"): Promise<void> {
  const url = `${API_BASE}/projects/${projectId}/export`;
  const res = await fetch(url);
  if (!res.ok) throw new Error("Failed to export project ZIP");

  const blob = await res.blob();
  const objectUrl = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objectUrl;
  a.download = `learnos_export_${projectName.replace(/\s+/g, "_")}.zip`;
  document.body.appendChild(a);
  a.click();
  window.URL.revokeObjectURL(objectUrl);
  document.body.removeChild(a);
}
