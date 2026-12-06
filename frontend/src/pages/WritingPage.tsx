import { Fragment, useEffect, useMemo, useState } from "react";
import TutorChat from "../components/TutorChat";
import { Button, Card, ErrorBox, LevelBadge, Loading, Multiline } from "../components/ui";
import { api, type WritingResult, type WritingTask } from "../lib/api";

const KIND_ES: Record<string, string> = {
  email_formal: "correo formal",
  email_informal: "correo informal",
  opinion: "opinión",
  complaint: "queja",
  description: "descripción",
  graph: "gráfico",
  essay: "texto argumentativo",
  message: "mensaje",
};

type Data = Awaited<ReturnType<typeof api.writingTasks>>;

export default function WritingPage() {
  const [data, setData] = useState<Data | null>(null);
  const [task, setTask] = useState<WritingTask | null>(null);
  const [free, setFree] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [past, setPast] = useState<{ text: string; result: WritingResult } | null>(null);

  const load = () => api.writingTasks().then(setData).catch((e) => setError(String(e)));
  useEffect(() => { load(); }, []);

  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;
  if (task || free) return <Editor task={task} ai={data.ai.available} onBack={() => { setTask(null); setFree(false); load(); }} />;
  if (past) return (
    <div className="mx-auto max-w-4xl space-y-4">
      <Button variant="ghost" onClick={() => setPast(null)}>← Volver</Button>
      <ResultView text={past.text} result={past.result} />
    </div>
  );

  const levels = ["A2", "B1", "B2", "C1"];
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Escritura</h1>
          <p className="text-sm text-zinc-400">Tareas tipo examen (Goethe/telc). La IA marca cada error con su regla, lo explica en español y te da la versión corregida. Los errores que repites se convierten en tarjetas.</p>
        </div>
        <Button variant="ghost" onClick={() => setFree(true)}>Texto libre</Button>
      </div>
      {!data.ai.available && (
        <Card className="border-amber-900 p-4 text-sm text-amber-200">
          Para corregir con IA añade <code>ANTHROPIC_API_KEY=…</code> (o <code>OPENAI_API_KEY=…</code>) al archivo <code>.env</code> en la carpeta de la app y reinicia con <code>make start</code>. Mientras tanto puedes escribir y usar los Redemittel.
        </Card>
      )}
      {levels.map((lvl) => (
        <section key={lvl}>
          <h2 className="mb-3 flex items-center gap-2 font-semibold"><LevelBadge level={lvl} /> Tareas {lvl}</h2>
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {data.tasks.filter((t) => t.level === lvl).map((t) => (
              <button key={t.id} onClick={() => setTask(t)} className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4 text-left transition hover:border-zinc-600">
                <div className="flex justify-between text-xs text-zinc-500"><span>{KIND_ES[t.kind] ?? t.kind} · {t.min_words}–{t.max_words} palabras</span>{t.best_score != null && <span className="text-emerald-400">mejor: {t.best_score}/10</span>}</div>
                <div className="mt-1 font-medium">{t.title}</div>
                <div className="mt-1 line-clamp-2 text-sm text-zinc-400">{t.situation}</div>
              </button>
            ))}
          </div>
        </section>
      ))}
      {data.history.length > 0 && (
        <section>
          <h2 className="mb-3 font-semibold">Tus correcciones</h2>
          <ul className="space-y-2">
            {data.history.map((h) => (
              <li key={h.id}>
                <button onClick={async () => { const s = await api.writingSubmission(h.id); setPast({ text: s.text, result: s.result }); }} className="flex w-full items-center gap-3 rounded-lg border border-zinc-800 p-3 text-left text-sm hover:border-zinc-600">
                  <span className="text-zinc-500">{h.ts.slice(0, 10)}</span>
                  <span className="flex-1 truncate text-zinc-300">{h.preview}</span>
                  {h.score != null && <span className="text-amber-300">{h.score}/10</span>}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Editor({ task, ai, onBack }: { task: WritingTask | null; ai: boolean; onBack: () => void }) {
  const key = `dh-draft-${task?.id ?? "free"}`;
  const [text, setText] = useState(() => { try { return localStorage.getItem(key) ?? ""; } catch { return ""; } });
  const [level, setLevel] = useState(task?.level ?? "B1");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<WritingResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;

  useEffect(() => { try { localStorage.setItem(key, text); } catch { /* storage unavailable */ } }, [key, text]);

  const correct = async () => {
    setBusy(true); setError(null);
    try {
      setResult(await api.correctWriting({ text, task_id: task?.id, level }));
    } catch (e) {
      setError(String(e).replace(/^Error: /, ""));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <Button variant="ghost" onClick={onBack}>← Tareas</Button>
      <div className="grid gap-5 lg:grid-cols-[1fr_18rem]">
        <div className="space-y-4">
          {task ? (
            <Card className="p-5">
              <div className="flex items-center gap-2"><LevelBadge level={task.level} /><h1 className="text-xl font-semibold">{task.title}</h1></div>
              <p className="mt-2 text-zinc-300">{task.situation}</p>
              {task.data && <p className="mt-3 rounded-lg bg-zinc-900 p-3 font-mono text-sm text-zinc-300">{task.data}</p>}
              <ul className="mt-3 list-disc space-y-1 pl-5 font-serif text-zinc-200">{task.points.map((p) => <li key={p}>{p}</li>)}</ul>
            </Card>
          ) : (
            <Card className="flex items-center gap-3 p-5">
              <h1 className="flex-1 text-xl font-semibold">Texto libre</h1>
              <label className="text-sm text-zinc-400">Nivel objetivo</label>
              <select value={level} onChange={(e) => setLevel(e.target.value as typeof level)} className="rounded-md border border-zinc-700 bg-zinc-800 px-2 py-1.5 text-sm">
                {["A2", "B1", "B2", "C1"].map((l) => <option key={l}>{l}</option>)}
              </select>
            </Card>
          )}
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={14}
            spellCheck={false}
            placeholder="Schreiben Sie hier Ihren Text…"
            className="w-full rounded-xl border border-zinc-700 bg-zinc-900 p-4 font-serif text-lg leading-relaxed outline-none focus:border-amber-400"
          />
          <div className="flex flex-wrap items-center gap-3">
            <span className={`text-sm ${task && (words < task.min_words || words > task.max_words) ? "text-amber-400" : "text-zinc-400"}`}>{words} palabras{task ? ` (objetivo ${task.min_words}–${task.max_words})` : ""}</span>
            <div className="flex-1" />
            <Button onClick={correct} disabled={busy || words < 5 || !ai}>{busy ? "Corrigiendo…" : "Corregir con IA"}</Button>
          </div>
          {error && <ErrorBox error={error} />}
        </div>
        <aside className="space-y-4">
          {task && task.redemittel.length > 0 && (
            <Card className="p-4">
              <h3 className="text-xs uppercase tracking-wide text-amber-400">Redemittel útiles</h3>
              <ul className="mt-2 space-y-2 font-serif text-sm">
                {task.redemittel.map((r) => (
                  <li key={r}><button onClick={() => setText((t) => (t ? t.trimEnd() + " " : "") + r)} className="text-left text-zinc-200 hover:text-amber-300" title="Insertar en el texto">{r}</button></li>
                ))}
              </ul>
            </Card>
          )}
          <Card className="p-4 text-sm text-zinc-400">
            <p>¿Bloqueado? El tutor te hace preguntas para que encuentres tú las ideas y las palabras.</p>
          </Card>
        </aside>
      </div>
      {result && <ResultView text={text} result={result} />}
      <TutorChat label="Tutor de escritura" context={{ kind: "writing", task_id: task?.id, draft: text }} intro="Cuéntame qué quieres decir o pega una frase que no sepas formular. Te ayudo con preguntas, sin escribirla por ti." />
    </div>
  );
}

function highlight(text: string, errors: WritingResult["errors"]) {
  const parts: { s: string; err?: number }[] = [];
  let rest = text;
  let guard = 0;
  while (rest && guard++ < 500) {
    let best = -1, bestIdx = Infinity;
    errors.forEach((e, i) => {
      const k = rest.indexOf(e.original);
      if (k >= 0 && k < bestIdx) { bestIdx = k; best = i; }
    });
    if (best < 0) { parts.push({ s: rest }); break; }
    if (bestIdx > 0) parts.push({ s: rest.slice(0, bestIdx) });
    parts.push({ s: errors[best].original, err: best });
    rest = rest.slice(bestIdx + errors[best].original.length);
  }
  return parts;
}

export function ResultView({ text, result }: { text: string; result: WritingResult }) {
  const [active, setActive] = useState<number | null>(null);
  const parts = useMemo(() => highlight(text, result.errors), [text, result]);
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex flex-wrap items-baseline gap-4">
          <span className="text-3xl font-semibold text-amber-300">{result.score}/10</span>
          <span className="text-sm text-zinc-400">Nivel estimado: {result.cefr_estimate} · {result.errors.length} errores</span>
        </div>
        <p className="mt-2 text-zinc-300">{result.summary}</p>
        {result.task_fulfilment && <p className="mt-1 text-sm text-zinc-400">Tarea: {result.task_fulfilment}</p>}
        {result.new_cards && result.new_cards.length > 0 && (
          <p className="mt-3 rounded-lg bg-amber-500/10 p-3 text-sm text-amber-200">Repites algunos errores: {result.new_cards.length} tarjeta(s) nuevas en el mazo «Mis errores».</p>
        )}
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h3 className="text-xs uppercase tracking-wide text-zinc-500">Tu texto</h3>
          <p className="mt-2 whitespace-pre-wrap font-serif text-lg leading-relaxed">
            {parts.map((p, i) => p.err === undefined ? <Fragment key={i}>{p.s}</Fragment> : (
              <button key={i} onClick={() => setActive(p.err!)} className={`rounded px-0.5 underline decoration-red-400 decoration-wavy underline-offset-4 ${active === p.err ? "bg-red-500/20" : ""}`}>{p.s}</button>
            ))}
          </p>
        </Card>
        <Card className="max-h-[32rem] overflow-y-auto p-5">
          <h3 className="text-xs uppercase tracking-wide text-zinc-500">Errores y reglas</h3>
          <ol className="mt-2 space-y-3">
            {result.errors.map((e, i) => (
              <li key={i} onClick={() => setActive(i)} className={`cursor-pointer rounded-lg p-3 text-sm ${active === i ? "bg-zinc-800" : "bg-zinc-900"}`}>
                <div className="font-serif"><span className="text-red-400 line-through">{e.original}</span> → <span className="text-emerald-400">{e.correction}</span></div>
                <div className="mt-1 text-xs uppercase tracking-wide text-amber-400">{e.rule}</div>
                <div className="mt-1 text-zinc-300">{e.explanation}</div>
              </li>
            ))}
            {result.errors.length === 0 && <li className="text-zinc-400">¡Sin errores! 🎉</li>}
          </ol>
        </Card>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5"><h3 className="text-xs uppercase tracking-wide text-zinc-500">Versión corregida</h3><Multiline text={result.corrected_text} className="mt-2 font-serif text-lg leading-relaxed" /></Card>
        <Card className="p-5"><h3 className="text-xs uppercase tracking-wide text-zinc-500">Versión mejorada</h3><Multiline text={result.improved_text} className="mt-2 font-serif text-lg leading-relaxed text-zinc-300" /></Card>
      </div>
      {result.useful_phrases?.length > 0 && (
        <Card className="p-5">
          <h3 className="text-xs uppercase tracking-wide text-zinc-500">Frases para la próxima vez</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 font-serif">{result.useful_phrases.map((p) => <li key={p}>{p}</li>)}</ul>
        </Card>
      )}
    </div>
  );
}
