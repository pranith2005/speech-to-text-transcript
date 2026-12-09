export interface Transcription {
  id: string;
  title: string;
  text: string;
  languages: string[];
  duration_seconds: number;
  provider: string;
  created_at: string;
  updated_at: string;
}

export interface TranscriptionListResponse {
  items: Transcription[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface TranscriptionCreateInput {
  title: string;
  text: string;
  languages?: string[];
  duration_seconds?: number;
  provider?: string;
}

export interface TranscriptionUpdateInput {
  title?: string;
  text?: string;
  languages?: string[];
  duration_seconds?: number;
}

export interface HealthResponse {
  status: string;
  database: string;
  provider: string;
  gemini_model?: string | null;
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

export function getWebSocketUrl(): string {
  const explicitWs = (import.meta.env.VITE_WS_BASE_URL || "").replace(/\/+$/, "");
  if (explicitWs) {
    return `${explicitWs}/ws/transcribe`;
  }
  if (API_BASE) {
    const wsBase = API_BASE.replace(/^https:/, "wss:").replace(/^http:/, "ws:");
    return `${wsBase}/ws/transcribe`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/transcribe`;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        message = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(message);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`);
  return handleResponse<HealthResponse>(res);
}

export async function listTranscriptions(params: {
  page?: number;
  page_size?: number;
  search?: string;
  language?: string;
  date_from?: string;
  date_to?: string;
}): Promise<TranscriptionListResponse> {
  const qs = new URLSearchParams();
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  if (params.search) qs.set("search", params.search);
  if (params.language) qs.set("language", params.language);
  if (params.date_from) qs.set("date_from", params.date_from);
  if (params.date_to) qs.set("date_to", params.date_to);

  const res = await fetch(`${API_BASE}/api/transcriptions?${qs.toString()}`);
  return handleResponse<TranscriptionListResponse>(res);
}

export async function getTranscription(id: string): Promise<Transcription> {
  const res = await fetch(`${API_BASE}/api/transcriptions/${id}`);
  return handleResponse<Transcription>(res);
}

export async function createTranscription(
  payload: TranscriptionCreateInput
): Promise<Transcription> {
  const res = await fetch(`${API_BASE}/api/transcriptions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<Transcription>(res);
}

export async function updateTranscription(
  id: string,
  payload: TranscriptionUpdateInput
): Promise<Transcription> {
  const res = await fetch(`${API_BASE}/api/transcriptions/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<Transcription>(res);
}

export async function deleteTranscription(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/transcriptions/${id}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}
