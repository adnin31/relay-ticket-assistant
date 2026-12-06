/// <reference types="vite/client" />
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type User = { id: number; name: string; role: string; team_id: number | null };

export type Ticket = {
  id: number;
  team_id: number;
  title: string;
  body: string;
  requester_email: string;
  status: "open" | "closed";
  close_reason: string | null;
  created_at: string;
  notes?: { id: number; text: string; author: string; created_at: string }[];
};

export async function request<T>(path: string, body?: unknown): Promise<T> {
  const token = localStorage.getItem("token");
  const r = await fetch(`${API}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (r.status === 401 && token) {
    // Session expired: back to the sign-in screen.
    localStorage.clear();
    location.reload();
  }
  if (!r.ok) {
    const data = await r.json().catch(() => ({}));
    throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${r.status})`);
  }
  return r.json();
}

export async function login(email: string, password: string): Promise<User> {
  const data = await request<{ token: string; user: User }>("/auth/login", { email, password });
  localStorage.setItem("token", data.token);
  localStorage.setItem("user", JSON.stringify(data.user));
  return data.user;
}

export const listTickets = () => request<Ticket[]>("/tickets");
export const searchTickets = (q: string) =>
  request<Ticket[]>(`/tickets/search?q=${encodeURIComponent(q)}`);
export const getTicket = (id: number) => request<Ticket>(`/tickets/${id}`);
export const addNote = (id: number, text: string) =>
  request<void>(`/tickets/${id}/notes`, { text });
export const closeTicket = (id: number, reason: string) =>
  request<void>(`/tickets/${id}/close`, { reason });
