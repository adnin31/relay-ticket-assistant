import { useEffect, useRef, useState } from "react";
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

const EXAMPLES = [
  "What is open for my team about VPN?",
  "Summarise ticket 7 and suggest a reply.",
  "Add a note to ticket 2 saying the printer vendor is coming Thursday.",
  "Close ticket 4 as a duplicate of ticket 1.",
];

const ACTION_STYLE: Record<string, string> = {
  pending: "border-amber-200 bg-amber-50 text-amber-950",
  busy: "border-amber-200 bg-amber-50 text-amber-950",
  done: "border-emerald-200 bg-emerald-50 text-emerald-900",
  dismissed: "border-slate-200 bg-slate-50 text-slate-500",
  failed: "border-rose-200 bg-rose-50 text-rose-800",
};

// Everything here renders as text: replies can quote customer-written tickets.
export function Assistant({ onChange }: { onChange: () => void }) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Braces matter: newer browsers return a Promise from scrollIntoView.
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries, sending]);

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
    <section className="flex min-h-0 flex-col border-l border-slate-200 bg-white">
      <div className="border-b border-slate-100 px-4 py-3">
        <h3 className="text-sm font-semibold">Assistant</h3>
        <p className="text-xs text-slate-500">Changes only happen when you press Confirm.</p>
      </div>
      <div className="min-h-0 flex-1 space-y-3 overflow-auto p-4">
        {entries.length === 0 && (
          <div className="space-y-2">
            <p className="text-sm text-slate-500">Try asking:</p>
            {EXAMPLES.map((ex) => (
              <button key={ex} onClick={() => setMessage(ex)}
                      className="block w-full rounded-lg border border-slate-200 px-3 py-2 text-left text-sm text-slate-700 hover:border-indigo-300 hover:bg-indigo-50">
                {ex}
              </button>
            ))}
          </div>
        )}
        {entries.map((x, i) =>
          x.kind === "action" ? (
            <div key={i} className={`rounded-xl border p-3 text-sm ${ACTION_STYLE[x.action.state ?? "pending"]}`}>
              <p className="mb-1 text-xs font-medium tracking-wide uppercase opacity-70">
                {x.action.state && x.action.state !== "busy" ? x.action.state : "Needs your confirmation"}
              </p>
              <p className="whitespace-pre-wrap">{x.action.summary}</p>
              {(!x.action.state || x.action.state === "busy") && (
                <div className="mt-3 flex gap-2">
                  <button className="btn-primary" disabled={!!x.action.state}
                          onClick={() => decide(x.action, "confirm")}>Confirm</button>
                  <button className="btn-secondary" disabled={!!x.action.state}
                          onClick={() => decide(x.action, "dismiss")}>Dismiss</button>
                </div>
              )}
            </div>
          ) : (
            <p key={i} className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-sm whitespace-pre-wrap ${
              x.kind === "user" ? "ml-auto bg-indigo-600 text-white"
                : x.error ? "bg-rose-50 text-rose-700" : "bg-slate-100 text-slate-800"}`}>
              {x.text}
            </p>
          ),
        )}
        {sending && <p className="animate-pulse text-sm text-slate-400">Thinking…</p>}
        <div ref={bottom} />
      </div>
      <form onSubmit={send} className="flex gap-2 border-t border-slate-100 p-3">
        <input className="field" value={message} onChange={(e) => setMessage(e.target.value)}
               placeholder="Ask about your tickets…" disabled={sending} />
        <button className="btn-primary shrink-0" disabled={sending || !message.trim()}>Send</button>
      </form>
    </section>
  );
}
