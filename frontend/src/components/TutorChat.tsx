import { useEffect, useRef, useState } from "react";
import { api, type ChatMsg, type TutorContext } from "../lib/api";
import { Button } from "./ui";

let aiCache: { available: boolean; provider: string | null } | null = null;

export function useAiStatus() {
  const [status, setStatus] = useState(aiCache);
  useEffect(() => {
    if (!aiCache) api.aiStatus().then((s) => { aiCache = s; setStatus(s); }).catch(() => setStatus({ available: false, provider: null }));
  }, []);
  return status;
}

/** Floating Socratic tutor. It guides with questions; it never gives the answer away. */
export default function TutorChat({ context, label = "Tutor", intro }: { context: TutorContext; label?: string; intro?: string }) {
  const ai = useAiStatus();
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const ctxKey = JSON.stringify({ ...context, draft: undefined, student_answer: undefined, passage: undefined });

  useEffect(() => { setMsgs([]); setError(null); }, [ctxKey]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  const send = async (text: string) => {
    if (!text.trim() || busy) return;
    const next: ChatMsg[] = [...msgs, { role: "user", content: text.trim() }];
    setMsgs(next);
    setInput("");
    setBusy(true);
    setError(null);
    try {
      const r = await api.tutor(context, next);
      setMsgs([...next, { role: "assistant", content: r.reply }]);
    } catch (e) {
      setError(String(e).replace(/^Error: /, ""));
    } finally {
      setBusy(false);
    }
  };

  if (!open)
    return (
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-5 left-5 z-40 flex items-center gap-2 rounded-full border border-amber-500/40 bg-zinc-900 px-4 py-2.5 text-sm text-amber-200 shadow-lg shadow-black/40 hover:bg-zinc-800"
        title="Tutor socrático: te guía con preguntas, sin darte la respuesta"
      >
        🧑‍🏫 {label}
      </button>
    );

  return (
    <div className="fixed bottom-5 left-5 z-40 flex h-[32rem] max-h-[80vh] w-[22rem] max-w-[calc(100vw-2.5rem)] flex-col rounded-xl border border-zinc-700 bg-zinc-950 shadow-2xl shadow-black/60">
      <div className="flex items-center justify-between border-b border-zinc-800 px-4 py-2.5">
        <div>
          <div className="text-sm font-medium">🧑‍🏫 Tutor socrático</div>
          <div className="text-xs text-zinc-500">{ai?.available ? `Con ${ai.provider}. Te guía, no te da la respuesta.` : "IA no configurada"}</div>
        </div>
        <button onClick={() => setOpen(false)} className="text-zinc-500 hover:text-zinc-200">✕</button>
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto p-4 text-sm">
        {ai && !ai.available && (
          <p className="rounded-lg bg-zinc-900 p-3 text-zinc-400">
            Para usar el tutor añade <code>ANTHROPIC_API_KEY=…</code> (o <code>OPENAI_API_KEY</code>) al archivo <code>.env</code> de la app y reiníciala con <code>make start</code>.
          </p>
        )}
        {msgs.length === 0 && ai?.available && (
          <div className="space-y-2 text-zinc-400">
            <p>{intro ?? "Cuéntame qué no entiendes o qué has pensado. Te ayudo a llegar tú a la respuesta."}</p>
            <div className="flex flex-wrap gap-1.5">
              {["No entiendo la regla", "¿Por qué está mal lo que puse?", "Dame una pista"].map((q) => (
                <button key={q} onClick={() => send(q)} className="rounded-full border border-zinc-700 px-2.5 py-1 text-xs hover:border-amber-500">{q}</button>
              ))}
            </div>
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`whitespace-pre-wrap rounded-lg px-3 py-2 ${m.role === "user" ? "ml-8 bg-amber-500/15 text-amber-50" : "mr-4 bg-zinc-900 text-zinc-200"}`}>{m.content}</div>
        ))}
        {busy && <div className="mr-4 rounded-lg bg-zinc-900 px-3 py-2 text-zinc-500">Pensando…</div>}
        {error && <div className="rounded-lg border border-red-900 bg-red-950/40 p-2 text-xs text-red-300">{error}</div>}
        <div ref={endRef} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex gap-2 border-t border-zinc-800 p-3">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.stopPropagation()}
          disabled={!ai?.available}
          placeholder="Escribe tu duda…"
          className="flex-1 rounded-md border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm outline-none focus:border-amber-400"
        />
        <Button type="submit" disabled={busy || !ai?.available}>↑</Button>
      </form>
    </div>
  );
}
