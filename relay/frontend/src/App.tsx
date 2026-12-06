import { useEffect, useState } from "react";
import { Ticket, User, listTickets, login, searchTickets } from "./api";
import { TicketDetail } from "./TicketDetail";
import { Assistant } from "./Assistant";

const TEAMS: Record<number, string> = { 1: "IT Support", 2: "HR Systems", 3: "Finance Systems" };

function Login({ onDone }: { onDone: (u: User) => void }) {
  const [email, setEmail] = useState("dewi@relay.test");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <div className="grid min-h-screen place-items-center px-4">
      <form
        className="w-full max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-8 shadow-sm"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError("");
          try {
            onDone(await login(email, password));
          } catch (err: any) {
            setError(err.message);
          } finally {
            setBusy(false);
          }
        }}
      >
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Relay</h1>
          <p className="text-sm text-slate-500">Sign in to your support desk</p>
        </div>
        <input className="field" value={email} onChange={(e) => setEmail(e.target.value)}
               placeholder="Email" autoComplete="username" />
        <input className="field" type="password" value={password}
               onChange={(e) => setPassword(e.target.value)} placeholder="Password"
               autoComplete="current-password" />
        <button className="btn-primary w-full" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        {error && <p className="text-sm text-rose-600">{error}</p>}
      </form>
    </div>
  );
}

export function App() {
  const saved = localStorage.getItem("user");
  const [user, setUser] = useState<User | null>(saved ? JSON.parse(saved) : null);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [q, setQ] = useState("");
  const [version, setVersion] = useState(0); // bumps when the assistant changes a ticket

  async function reload() {
    setTickets(q ? await searchTickets(q) : await listTickets());
  }

  useEffect(() => {
    if (user) reload();
  }, [user]);

  if (!user) return <Login onDone={setUser} />;

  const open = tickets.filter((t) => t.status === "open").length;

  return (
    <div className="grid h-screen grid-cols-[300px_1fr_380px] grid-rows-[56px_1fr]">
      <header className="col-span-3 flex items-center gap-4 border-b border-slate-200 bg-white px-5">
        <span className="text-lg font-semibold tracking-tight">Relay</span>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
          {user.role === "admin" ? "All teams" : TEAMS[user.team_id ?? 0]}
        </span>
        <span className="ml-auto text-sm text-slate-600">{user.name}</span>
        <button
          className="btn-secondary py-1.5"
          onClick={() => {
            localStorage.clear();
            setUser(null);
          }}
        >
          Sign out
        </button>
      </header>

      <aside className="flex min-h-0 flex-col border-r border-slate-200 bg-white">
        <form
          className="border-b border-slate-100 p-3"
          onSubmit={(e) => {
            e.preventDefault();
            reload();
          }}
        >
          <input className="field" value={q} onChange={(e) => setQ(e.target.value)}
                 placeholder="Search tickets…" />
        </form>
        <p className="px-4 pt-3 pb-1 text-xs font-medium tracking-wide text-slate-400 uppercase">
          {open} open · {tickets.length} total
        </p>
        <ul className="min-h-0 flex-1 overflow-auto px-2 pb-2">
          {tickets.map((t) => (
            <li key={t.id}>
              <button
                onClick={() => setSelected(t.id)}
                className={`flex w-full items-start gap-2.5 rounded-lg px-3 py-2.5 text-left text-sm transition ${
                  selected === t.id ? "bg-indigo-50 text-indigo-900" : "hover:bg-slate-50"
                } ${t.status === "closed" ? "text-slate-400" : ""}`}
              >
                <span className={`mt-1.5 size-2 shrink-0 rounded-full ${
                  t.status === "open" ? "bg-emerald-500" : "bg-slate-300"}`} />
                <span>
                  <span className="mr-1 font-mono text-xs text-slate-400">#{t.id}</span>
                  {t.title}
                </span>
              </button>
            </li>
          ))}
          {tickets.length === 0 && <li className="px-3 py-6 text-center text-sm text-slate-400">No tickets</li>}
        </ul>
      </aside>

      <main className="min-h-0 overflow-auto p-6">
        {selected ? (
          <TicketDetail key={`${selected}-${version}`} id={selected} onChange={reload} />
        ) : (
          <div className="grid h-full place-items-center text-sm text-slate-400">
            Select a ticket, or ask the assistant →
          </div>
        )}
      </main>

      <Assistant
        onChange={() => {
          reload();
          setVersion((v) => v + 1);
        }}
      />
    </div>
  );
}
