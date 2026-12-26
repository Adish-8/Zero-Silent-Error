import type { Case, DecisionStatus } from "./types";

const API = import.meta.env.VITE_API_URL ?? "/api";
const requestOptions: RequestInit = { credentials: "include" };

async function responseError(response: Response, fallback: string): Promise<string> {
  const text = await response.text();
  if (text.trim()) {
    try {
      const body: unknown = JSON.parse(text);
      if (typeof body === "object" && body !== null && "detail" in body) {
        const detail = body.detail;
        if (typeof detail === "string" && detail.trim()) return detail;
      }
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
    return text.trim().slice(0, 300);
  }
  if (response.status >= 500) {
    return `${fallback}. The API may be offline; start the backend at http://127.0.0.1:8000 and retry.`;
  }
  return `${fallback} (HTTP ${response.status})`;
}

export interface UserSession {
  username: string;
  role: "user" | "admin";
  name: string;
}

export async function login(username: string, password: string): Promise<UserSession> {
  const response = await fetch(`${API}/auth/login`, {
    ...requestOptions,
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!response.ok) {
    throw new Error(await responseError(response, "Sign-in failed"));
  }
  return response.json();
}

export async function getSession(): Promise<UserSession | null> {
  const response = await fetch(`${API}/auth/me`, requestOptions);
  if (response.status === 401) return null;
  if (!response.ok) {
    throw new Error(await responseError(response, "Could not check your sign-in session"));
  }
  return response.json();
}

export async function logout(): Promise<void> {
  const response = await fetch(`${API}/auth/logout`, { ...requestOptions, method: "POST" });
  if (!response.ok) throw new Error(await responseError(response, "Could not sign out"));
  const result: unknown = await response.json();
  if (typeof result === "object" && result !== null && "redirect_url" in result
      && typeof result.redirect_url === "string") {
    window.location.assign(result.redirect_url);
  }
}

export async function uploadCase(file: File): Promise<Case> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`${API}/documents/upload`, { ...requestOptions, method: "POST", body: form });
  if (!response.ok) throw new Error(await responseError(response, "Document upload failed"));
  return response.json();
}

export async function listCases(status?: string): Promise<Case[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : "";
  const response = await fetch(`${API}/cases${query}`, requestOptions);
  if (!response.ok) throw new Error(await responseError(response, "Could not load cases"));
  return response.json();
}

export async function evaluateDemo(scenario: string): Promise<Case> {
  const response = await fetch(`${API}/cases/evaluate`, {
    ...requestOptions,
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      case_id: `${scenario}-${Date.now()}`,
      scenario,
    }),
  });
  if (!response.ok) throw new Error(await responseError(response, "Demo scenario failed"));
  return response.json();
}

export async function reviewCase(
  id: string,
  reviewerId: string,
  reason: string,
  newValue: DecisionStatus,
  action: "DECISION" | "REQUEST_REUPLOAD" = "DECISION",
): Promise<Case> {
  const response = await fetch(`${API}/cases/${id}/review`, {
    ...requestOptions,
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reviewer_id: reviewerId, reason, new_value: newValue, action }),
  });
  if (!response.ok) throw new Error(await responseError(response, "Review action failed"));
  return response.json();
}

export async function askAssistant(id: string, question: string): Promise<{ answer: string; model: string; provider: string }> {
  const response = await fetch(`${API}/cases/${id}/assistant`, {
    ...requestOptions,
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!response.ok) throw new Error(await responseError(response, "Reviewer assistant failed"));
  return response.json();
}
