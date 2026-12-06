import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, type DiagnosticResult } from "../lib/api";
import { Bar, Button, Card, ErrorBox, Kbd, Loading } from "../components/ui";

type Q = { id: string; skill: string; prompt: string; text: string | null; options: string[] };

const TESTS = [
  { id: "a1-a2", label: "A1–A2 (lagunas de base)" },
  { id: "b1-c1", label: "B1–C1 (nivel avanzado)" },
];

export default function DiagnosticPage() {
  const [params, setParams] = useSearchParams();
  const testId = params.get("test") === "b1-c1" ? "b1-c1" : "a1-a2";
  const [data, setData] = useState<{ title: string; intro: string; questions: Q[]; latest: DiagnosticResult | null } | null>(null);
  const [started, setStarted] = useState(false);
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<DiagnosticResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setData(null); setStarted(false); setI(0); setAnswers({}); setResult(null);
    api.diagnostic(testId).then(setData).catch((e) => setError(String(e)));
  }, [testId]);

  const choose = useCallback(
    (opt: number) => {
      if (!data) return;
      const q = data.questions[i];
      const next = { ...answers, [q.id]: opt };
      setAnswers(next);
      if (i + 1 < data.questions.length) setI(i + 1);
      else api.submitDiagnostic(testId, next).then(setResult).catch((e) => setError(String(e)));
    },
    [data, i, answers, testId],
  );

  useEffect(() => {
    if (!started || result || !data) return;
    const h = (e: KeyboardEvent) => {
      const n = Number(e.key);
      if (n >= 1 && n <= data.questions[i].options.length) choose(n - 1);
      if (e.key === "Backspace" && i > 0) setI(i - 1);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [started, result, data, i, choose]);

  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;
  if (result) return <Result testId={testId} result={result} onRetry={() => { setResult(null); setAnswers({}); setI(0); }} />;

  if (!started)
    return (
      <div className="mx-auto max-w-2xl">
        <div className="mb-4 flex gap-1 rounded-lg bg-zinc-900 p-1 text-sm">
          {TESTS.map((t) => (
            <button key={t.id} onClick={() => setParams({ test: t.id })} className={`flex-1 rounded-md px-3 py-1.5 ${testId === t.id ? "bg-zinc-700 text-white" : "text-zinc-400"}`}>{t.label}</button>
          ))}
        </div>
        <Card className="p-8">
          <h1 className="text-2xl font-semibold">{data.title}</h1>
          <p className="mt-3 text-zinc-300">{data.intro}</p>
          <p className="mt-4 text-sm text-zinc-500">Responde con el ratón o con las teclas <Kbd>1</Kbd> <Kbd>2</Kbd> <Kbd>3</Kbd>. <Kbd>⌫</Kbd> vuelve atrás.</p>
          <div className="mt-6 flex gap-3">
            <Button onClick={() => setStarted(true)}>Empezar</Button>
            {data.latest && <Button variant="ghost" onClick={() => setResult(data.latest)}>Ver último resultado</Button>}
          </div>
        </Card>
      </div>
    );

  const q = data.questions[i];
  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-4 flex items-center gap-3 text-sm text-zinc-500">
        <span>{i + 1} / {data.questions.length}</span>
        <Bar value={(100 * i) / data.questions.length} />
      </div>
      <Card className="p-8">
        <p className="text-sm text-zinc-400">{q.prompt}</p>
        {q.text && <p className="mt-3 font-serif text-2xl">{q.text}</p>}
        <div className="mt-6 grid gap-2">
          {q.options.map((o, k) => (
            <button
              key={k}
              onClick={() => choose(k)}
              className={`flex items-center gap-3 rounded-lg border px-4 py-3 text-left transition hover:border-amber-500 ${answers[q.id] === k ? "border-amber-500 bg-amber-500/10" : "border-zinc-700"}`}
            >
              <Kbd>{k + 1}</Kbd>
              <span>{o}</span>
            </button>
          ))}
        </div>
      </Card>
    </div>
  );
}

function Result({ result, onRetry, testId }: { result: DiagnosticResult; onRetry: () => void; testId: string }) {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Card className="p-6">
        <h1 className="text-2xl font-semibold">Resultado: {result.score}/{result.total} · {result.pct} %</h1>
        <div className="mt-4 space-y-3">
          {result.skills.map((s) => (
            <div key={s.skill}>
              <div className="flex justify-between text-sm">
                <span>{s.weak ? "⚠️" : "✅"} {s.name}</span>
                <span className="text-zinc-400">{s.correct}/{s.total}</span>
              </div>
              <Bar value={s.pct} className="mt-1" />
            </div>
          ))}
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold">Tu plan de refuerzo</h2>
        {result.plan.length === 0 ? (
          <p className="mt-2 text-zinc-300">¡Base sólida! {testId === "a1-a2" ? <>Haz ahora el <Link className="text-amber-400 underline" to="/diagnostico?test=b1-c1">test B1–C1</Link>.</> : "Sigue con la ruta, la escritura y lecturas originales."}</p>
        ) : (
          <ol className="mt-3 space-y-2">
            {result.plan.map((p, k) => (
              <li key={k} className="flex items-center gap-3 rounded-lg border border-zinc-800 p-3">
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-zinc-800 text-xs">{k + 1}</span>
                <div className="flex-1">
                  <div className="text-sm font-medium">{p.title}</div>
                  <div className="text-xs text-zinc-500">{p.reason}</div>
                </div>
                {p.lesson_id ? (
                  <Link to={`/leccion/${p.lesson_id}`} className="text-sm text-amber-400 hover:underline">Abrir →</Link>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </Card>

      {result.review.length > 0 && (
        <Card className="p-6">
          <h2 className="text-lg font-semibold">Repasa tus fallos</h2>
          <ul className="mt-3 space-y-3">
            {result.review.map((r) => (
              <li key={r.id} className="rounded-lg bg-zinc-900 p-3 text-sm">
                <div className="text-zinc-400">{r.prompt} {r.text && <span className="font-serif text-zinc-200">{r.text}</span>}</div>
                <div className="mt-1"><span className="text-red-400 line-through">{r.given ?? "—"}</span> → <span className="text-emerald-400">{r.correct}</span></div>
                <div className="mt-1 text-zinc-400">{r.explanation}</div>
              </li>
            ))}
          </ul>
        </Card>
      )}
      <div className="flex gap-3">
        <Link to="/ruta"><Button>Ir a la ruta</Button></Link>
        <Button variant="ghost" onClick={onRetry}>Repetir diagnóstico</Button>
      </div>
    </div>
  );
}
