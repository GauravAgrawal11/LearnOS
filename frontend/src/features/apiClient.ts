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
