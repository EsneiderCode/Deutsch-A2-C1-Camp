import { useEffect, useMemo, useRef, useState } from "react";
import { api, type CheckResult, type Exercise, type LessonProgress } from "../lib/api";
import TutorChat from "./TutorChat";
import { Bar, Button, Card, Kbd } from "./ui";

const TYPE_LABEL: Record<Exercise["type"], string> = {
  gap: "Lückentext",
  choice: "Elige",
  order: "Satzbau",
  transform: "Transforma",
};

export default function Practice({
  lessonId,
  exercises,
  progress,
  onProgress,
  onChecked,
  tutor = true,
}: {
  lessonId: string;
  exercises: (Exercise & { lesson_id?: string })[];
  progress: LessonProgress;
  onProgress: (p: LessonProgress) => void;
  onChecked?: (exerciseId: string, correct: boolean) => void;
  tutor?: boolean;
}) {
  const firstUnsolved = Math.max(0, exercises.findIndex((e) => !progress.solved.includes(e.id)));
  const [idx, setIdx] = useState(firstUnsolved);
  const ex = exercises[idx];
  const [result, setResult] = useState<CheckResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [lastAnswer, setLastAnswer] = useState<string>("");

  // answers per type
  const [gaps, setGaps] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [picked, setPicked] = useState<number[]>([]); // order: indices into tokens
  const firstInput = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setResult(null);
    setGaps(Array(ex?.gaps ?? 0).fill(""));
    setText("");
    setPicked([]);
    setLastAnswer("");
    setTimeout(() => firstInput.current?.focus(), 30);
  }, [idx, ex, attempt]);

  const answer = (): string | number | string[] => {
    if (ex.type === "gap") return gaps;
    if (ex.type === "order") return picked.map((i) => ex.tokens![i]);
    return text;
  };

  const check = async (forced?: number) => {
    if (busy || result) return;
    setBusy(true);
    try {
      const given = forced ?? answer();
      const r = await api.check(ex.lesson_id ?? lessonId, ex.id, given);
      setResult(r);
      setLastAnswer(typeof given === "number" ? ex.options?.[given] ?? "" : Array.isArray(given) ? given.join(" | ") : given);
      onProgress(r.progress);
      onChecked?.(ex.id, r.correct);
    } finally {
      setBusy(false);
    }
  };
  const next = () => setIdx((i) => Math.min(exercises.length - 1, i + 1));
  const prev = () => setIdx((i) => Math.max(0, i - 1));

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.tagName === "INPUT";
      if (e.key === "Enter") {
        e.preventDefault();
        if (result) next();
        else if (ex.type !== "choice") check();
        return;
      }
      if (ex.type === "choice" && !result && !typing) {
        const n = Number(e.key);
        if (n >= 1 && n <= (ex.options?.length ?? 0)) check(n - 1);
      }
      if (ex.type === "order" && !result && !typing) {
        if (e.key === "Backspace") setPicked((p) => p.slice(0, -1));
        const n = Number(e.key);
        if (n >= 1 && n <= (ex.tokens?.length ?? 0) && !picked.includes(n - 1)) setPicked((p) => [...p, n - 1]);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  });

  const solvedCount = progress.exercises_solved;
  const gapParts = useMemo(() => (ex?.type === "gap" ? (ex.text ?? "").split("___") : []), [ex]);
  if (!ex) return null;

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-3 flex items-center gap-3 text-sm text-zinc-500">
        <span className="whitespace-nowrap">Ejercicio {idx + 1}/{exercises.length}</span>
        <Bar value={(100 * solvedCount) / exercises.length} />
        <span className="whitespace-nowrap">{solvedCount} ✓</span>
      </div>
      <div className="mb-3 flex flex-wrap gap-1">
        {exercises.map((e, k) => (
          <button
            key={e.id}
            onClick={() => setIdx(k)}
            className={`h-2 w-6 rounded-full ${k === idx ? "bg-amber-400" : progress.solved.includes(e.id) ? "bg-emerald-500" : "bg-zinc-800"}`}
            title={`${k + 1}`}
          />
        ))}
      </div>

      <Card className="p-6">
        <div className="mb-2 text-xs uppercase tracking-wide text-amber-400">{TYPE_LABEL[ex.type]}</div>
        <p className="text-zinc-300">{ex.prompt}</p>

        {ex.type === "choice" && (
          <>
            {ex.text && <p className="mt-4 font-serif text-2xl">{ex.text}</p>}
            <div className="mt-5 grid gap-2 sm:grid-cols-3">
              {ex.options!.map((o, k) => {
                const isCorrect = result && result.expected[0] === o;
                return (
                  <button
                    key={k}
                    disabled={!!result}
                    onClick={() => check(k)}
                    className={`flex items-center justify-center gap-2 rounded-lg border px-4 py-3 text-lg transition ${
                      isCorrect ? "border-emerald-500 bg-emerald-500/10" : "border-zinc-700 hover:border-amber-500"
                    }`}
                  >
                    <Kbd>{k + 1}</Kbd> {o}
                  </button>
                );
              })}
            </div>
          </>
        )}

        {ex.type === "gap" && (
          <p className="mt-5 font-serif text-2xl leading-loose">
            {gapParts.map((part, k) => (
              <span key={k}>
                {part}
                {k < gapParts.length - 1 && (
                  <input
                    ref={k === 0 ? firstInput : undefined}
                    value={gaps[k] ?? ""}
                    disabled={!!result}
                    onChange={(e) => setGaps((g) => g.map((v, j) => (j === k ? e.target.value : v)))}
                    className={`mx-1 w-32 rounded-md border-b-2 bg-zinc-800 px-2 py-0.5 text-center font-sans text-xl outline-none focus:border-amber-400 ${
                      result ? (result.details[k]?.correct ? "border-emerald-500 text-emerald-300" : "border-red-500 text-red-300") : "border-zinc-600"
                    }`}
                    style={{ width: `${Math.max(5, (gaps[k]?.length ?? 0) + 2)}ch` }}
                    autoComplete="off"
                    spellCheck={false}
                  />
                )}
              </span>
            ))}
          </p>
        )}

        {ex.type === "order" && (
          <>
            <div className="mt-5 min-h-14 rounded-lg border border-dashed border-zinc-700 p-3 font-serif text-xl">
              {picked.length === 0 && <span className="font-sans text-sm text-zinc-500">Pulsa los bloques en orden (o sus números). <Kbd>⌫</Kbd> quita el último.</span>}
              {picked.map((ti, k) => (
                <button key={k} disabled={!!result} onClick={() => setPicked((p) => p.filter((_, j) => j !== k))} className="m-1 rounded-md bg-amber-500/15 px-2.5 py-1 text-amber-100 hover:bg-amber-500/25">
                  {ex.tokens![ti]}
                </button>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {ex.tokens!.map((t, k) => (
                <button
                  key={k}
                  disabled={picked.includes(k) || !!result}
                  onClick={() => setPicked((p) => [...p, k])}
                  className="flex items-center gap-2 rounded-md border border-zinc-700 px-3 py-1.5 font-serif text-lg transition hover:border-amber-500 disabled:opacity-25"
                >
                  <Kbd>{k + 1}</Kbd> {t}
                </button>
              ))}
            </div>
          </>
        )}

        {ex.type === "transform" && (
          <>
            <p className="mt-4 font-serif text-2xl text-zinc-200">{ex.source}</p>
            <input
              ref={firstInput}
              value={text}
              disabled={!!result}
              onChange={(e) => setText(e.target.value)}
              placeholder="Escribe la nueva frase…"
              className="mt-4 w-full rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-2.5 font-serif text-xl outline-none focus:border-amber-400"
              autoComplete="off"
              spellCheck={false}
            />
          </>
        )}

        {ex.hint && !result && (
          <details className="mt-4 text-sm text-zinc-400">
            <summary className="cursor-pointer select-none text-zinc-500">Pista</summary>
            <p className="mt-1">{ex.hint}</p>
          </details>
        )}

        {result && (
          <div className={`mt-5 rounded-lg border p-4 ${result.correct ? "border-emerald-700 bg-emerald-950/40" : "border-red-800 bg-red-950/30"}`}>
            <div className={`font-semibold ${result.correct ? "text-emerald-300" : "text-red-300"}`}>{result.correct ? "¡Correcto!" : "No exactamente"}</div>
            {!result.correct && <p className="mt-1 text-sm text-zinc-300">{result.feedback}</p>}
            <p className="mt-2 text-sm text-zinc-300">{result.explanation}</p>
          </div>
        )}

        <div className="mt-6 flex items-center justify-between">
          <Button variant="ghost" onClick={prev} disabled={idx === 0}>← Anterior</Button>
          <div className="flex items-center gap-2">
            {!result && ex.type !== "choice" && (
              <Button onClick={() => check()} disabled={busy}>Corregir <Kbd>Enter</Kbd></Button>
            )}
            {result && idx < exercises.length - 1 && <Button onClick={next}>Siguiente <Kbd>Enter</Kbd></Button>}
            {result && !result.correct && <Button variant="subtle" onClick={() => setAttempt((a) => a + 1)} title="Intentar de nuevo">↺ Reintentar</Button>}
          </div>
        </div>
      </Card>
      {result && !result.correct && (
        <p className="mt-3 text-center text-xs text-zinc-500">¿No ves por qué? Pregúntale al tutor (abajo a la derecha): te guía sin darte la respuesta.</p>
      )}
      {tutor && (
        <TutorChat
          label="Tutor del ejercicio"
          context={{ kind: "exercise", lesson_id: ex.lesson_id ?? lessonId, exercise_id: ex.id, student_answer: lastAnswer || undefined }}
          intro="Dime qué has pensado para este ejercicio o qué parte no entiendes. Te ayudaré con preguntas y pistas."
        />
      )}
    </div>
  );
}
