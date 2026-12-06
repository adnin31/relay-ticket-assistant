const API = "http://localhost:8000";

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

function headers(): Record<string, string> {
  const token = localStorage.getItem("token");
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

export async function login(email: string, password: string): Promise<User> {
  const r = await fetch(`${API}/auth/login`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ email, password }),
  });
  if (!r.ok) throw new Error("Wrong email or password");
  const data = await r.json();
  localStorage.setItem("token", data.token);
  localStorage.setItem("user", JSON.stringify(data.user));
  return data.user;
}

export async function listTickets(): Promise<Ticket[]> {
  const r = await fetch(`${API}/tickets`, { headers: headers() });
  return r.json();
}

export async function searchTickets(q: string): Promise<Ticket[]> {
  const r = await fetch(`${API}/tickets/search?q=${q}`, { headers: headers() });
  return r.json();
}

export async function getTicket(id: number): Promise<Ticket> {
  const r = await fetch(`${API}/tickets/${id}`, { headers: headers() });
  return r.json();
}

export async function addNote(id: number, text: string): Promise<void> {
  await fetch(`${API}/tickets/${id}/notes`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ text }),
  });
}

export async function closeTicket(id: number, reason: string): Promise<void> {
  await fetch(`${API}/tickets/${id}/close`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ reason }),
  });
}
