import { useState } from "react";
import { request } from "./api";

type Action = { id: string; summary: string; state?: "busy" | "done" | "dismissed" | "failed" };
type Entry =
  | { kind: "user" | "assistant"; text: string; error?: boolean }
  | { kind: "action"; action: Action };
type ChatResponse = {
  reply: string;
  conversation_id: string;
  pending_actions: Action[];
  error?: string;
};

// Everything here renders as text: replies can quote customer-written tickets.
export function Assistant({ onChange }: { onChange: () => void }) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const text = message.trim();
    if (!text || sending) return;
    setEntries((xs) => [...xs, { kind: "user", text }]);
    setMessage("");
    setSending(true);
    try {
      const r = await request<ChatResponse>("/assistant/chat", {
        message: text,
        conversation_id: conversationId,
      });
      setConversationId(r.conversation_id);
      setEntries((xs) => [
        ...xs,
        { kind: "assistant", text: r.reply, error: !!r.error },
        ...r.pending_actions.map((action) => ({ kind: "action" as const, action })),
      ]);
    } catch (err: any) {
      setEntries((xs) => [...xs, { kind: "assistant", text: err.message, error: true }]);
    } finally {
      setSending(false);
    }
  }

  async function decide(action: Action, verb: "confirm" | "dismiss") {
    const update = (state: Action["state"], summary = action.summary) =>
      setEntries((xs) =>
        xs.map((x) =>
          x.kind === "action" && x.action.id === action.id
            ? { kind: "action", action: { ...action, state, summary } }
            : x,
        ),
      );
    update("busy");
    try {
      await request(`/assistant/actions/${action.id}/${verb}`, {});
      update(verb === "confirm" ? "done" : "dismissed");
      if (verb === "confirm") onChange();
    } catch (err: any) {
      update("failed", `${action.summary} (${err.message})`);
    }
  }

  return (
    <section className="assistant">
      <h3>Assistant</h3>
      <div className="chat">
        {entries.length === 0 && (
          <p className="meta">Ask about your team's tickets, or ask me to add a note or close one.</p>
        )}
        {entries.map((x, i) =>
          x.kind === "action" ? (
            <div key={i} className={`action ${x.action.state ?? ""}`}>
              <p>{x.action.summary}</p>
              {!x.action.state || x.action.state === "busy" ? (
                <>
                  <button disabled={!!x.action.state} onClick={() => decide(x.action, "confirm")}>
                    Confirm
                  </button>{" "}
                  <button disabled={!!x.action.state} onClick={() => decide(x.action, "dismiss")}>
                    Dismiss
                  </button>
                </>
              ) : (
                <small>{x.action.state}</small>
              )}
            </div>
          ) : (
            <p key={i} className={`${x.kind}${x.error ? " error" : ""}`}>
              {x.text}
            </p>
          ),
        )}
        {sending && <p className="meta">Thinking…</p>}
      </div>
      <form onSubmit={send}>
        <input
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Ask the assistant"
          disabled={sending}
        />
      </form>
    </section>
  );
}
