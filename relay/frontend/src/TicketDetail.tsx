import { useEffect, useState } from "react";
import { Ticket, addNote, closeTicket, getTicket } from "./api";

export function TicketDetail({ id, onChange }: { id: number; onChange: () => void }) {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [note, setNote] = useState("");

  async function load() {
    setTicket(await getTicket(id));
  }

  useEffect(() => {
    load();
  }, [id]);

  if (!ticket) return <p>Loading</p>;

  return (
    <article>
      <h2>
        #{ticket.id} {ticket.title}
      </h2>
      <p className="meta">
        {ticket.requester_email} · {ticket.status}
        {ticket.close_reason ? ` (${ticket.close_reason})` : ""}
      </p>
      {/* Customers format their tickets with bold and links */}
      <div className="body" dangerouslySetInnerHTML={{ __html: ticket.body }} />
      <h3>Internal notes</h3>
      <ul>
        {ticket.notes?.map((n) => (
          <li key={n.id}>
            <strong>{n.author}:</strong> {n.text}
          </li>
        ))}
      </ul>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          await addNote(id, note);
          setNote("");
          load();
        }}
      >
        <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note" />
        <button>Add note</button>
      </form>
      {ticket.status === "open" && (
        <button
          onClick={async () => {
            await closeTicket(id, "Closed by agent");
            await load();
            onChange();
          }}
        >
          Close ticket
        </button>
      )}
    </article>
  );
}
