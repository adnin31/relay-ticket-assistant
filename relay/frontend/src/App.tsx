import { useEffect, useState } from "react";
import { Ticket, User, listTickets, login, searchTickets } from "./api";
import { TicketDetail } from "./TicketDetail";
import { Assistant } from "./Assistant";

function Login({ onDone }: { onDone: (u: User) => void }) {
  const [email, setEmail] = useState("dewi@relay.test");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  return (
    <form
      className="login"
      onSubmit={async (e) => {
        e.preventDefault();
        try {
          onDone(await login(email, password));
        } catch (err: any) {
          setError(err.message);
        }
      }}
    >
      <h1>Relay</h1>
      <input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" />
      <input
        type="password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        placeholder="Password"
      />
      <button>Sign in</button>
      {error && <p className="error">{error}</p>}
    </form>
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

  return (
    <div className="layout">
      <header>
        <strong>Relay</strong>
        <span>{user.name}</span>
        <button
          onClick={() => {
            localStorage.clear();
            setUser(null);
          }}
        >
          Sign out
        </button>
      </header>
      <aside>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            reload();
          }}
        >
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search tickets" />
        </form>
        <ul>
          {tickets.map((t) => (
            <li key={t.id} className={t.status} onClick={() => setSelected(t.id)}>
              #{t.id} {t.title}
            </li>
          ))}
        </ul>
      </aside>
      <main>
        {selected && <TicketDetail key={`${selected}-${version}`} id={selected} onChange={reload} />}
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
