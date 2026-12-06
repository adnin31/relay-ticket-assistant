import { useEffect, useState } from "react";
import { Ticket, addNote, closeTicket, getTicket } from "./api";

export function TicketDetail({ id, onChange }: { id: number; onChange: () => void }) {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  async function run(action: () => Promise<unknown>) {
    setError("");
    try {
      await action();
    } catch (err: any) {
      setError(err.message);
    }
  }

  const load = () => run(async () => setTicket(await getTicket(id)));

  useEffect(() => {
    load();
  }, [id]);

  if (!ticket) return <p className="text-sm text-slate-400">{error || "Loading…"}</p>;

  const open = ticket.status === "open";

  return (
    <article className="mx-auto max-w-3xl space-y-6">
      <div className="space-y-2">
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-xl font-semibold tracking-tight">
            <span className="mr-2 font-mono text-base text-slate-400">#{ticket.id}</span>
            {ticket.title}
          </h2>
          {open && (
            <button
              className="btn-secondary shrink-0"
              onClick={() =>
                run(async () => {
                  await closeTicket(id, "Closed by agent");
                  await load();
                  onChange();
                })
              }
            >
              Close ticket
            </button>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
            open ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>
            {ticket.status}
          </span>
          <span>{ticket.requester_email}</span>
          <span>· {new Date(ticket.created_at).toLocaleString()}</span>
          {ticket.close_reason && <span>· {ticket.close_reason}</span>}
        </div>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <p className="mb-2 text-xs font-medium tracking-wide text-slate-400 uppercase">From the customer</p>
        {/* Customer-written: always render as text, never as HTML. */}
        <p className="text-sm leading-relaxed whitespace-pre-wrap">{ticket.body}</p>
      </section>

      <section className="space-y-3">
        <h3 className="text-sm font-semibold">
          Internal notes <span className="font-normal text-slate-400">({ticket.notes?.length ?? 0})</span>
        </h3>
        <ul className="space-y-2">
          {ticket.notes?.map((n) => (
            <li key={n.id} className="rounded-lg border border-amber-100 bg-amber-50/60 px-4 py-3 text-sm">
              <div className="mb-1 text-xs text-slate-500">
                <span className="font-medium text-slate-700">{n.author}</span> ·{" "}
                {new Date(n.created_at).toLocaleString()}
              </div>
              <p className="whitespace-pre-wrap">{n.text}</p>
            </li>
          ))}
        </ul>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!note.trim()) return;
            run(async () => {
              await addNote(id, note);
              setNote("");
              await load();
            });
          }}
        >
          <input className="field" value={note} onChange={(e) => setNote(e.target.value)}
                 placeholder="Add an internal note…" />
          <button className="btn-primary shrink-0" disabled={!note.trim()}>Add note</button>
        </form>
        {error && <p className="text-sm text-rose-600">{error}</p>}
      </section>
    </article>
  );
}
