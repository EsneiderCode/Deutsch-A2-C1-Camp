import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Bar, Button, Card, ErrorBox, Kbd, Loading, Multiline } from "../components/ui";
import { api, type DueCard, type Grade } from "../lib/api";
import { useSettings } from "../lib/settings";
import { speak } from "../lib/tts";

const GRADES: { g: Grade; label: string; key: string; style: string }[] = [
  { g: "again", label: "Otra vez", key: "1", style: "border-red-800 hover:bg-red-950/50" },
  { g: "hard", label: "Difícil", key: "2", style: "border-orange-800 hover:bg-orange-950/50" },
  { g: "good", label: "Bien", key: "3", style: "border-emerald-800 hover:bg-emerald-950/50" },
  { g: "easy", label: "Fácil", key: "4", style: "border-sky-800 hover:bg-sky-950/50" },
];

const fmt = (d: number) => (d === 0 ? "<10 min" : d < 30 ? `${d} d` : d < 365 ? `${Math.round(d / 30)} m` : `${(d / 365).toFixed(1)} a`);

export default function ReviewPage() {
  const { settings } = useSettings();
  const [params] = useSearchParams();
  const daily = params.get("daily") === "1";
  const [queue, setQueue] = useState<DueCard[] | null>(null);
  const [shown, setShown] = useState(false);
  const [done, setDone] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.due().then((r) => setQueue(r.cards)).catch((e) => setError(String(e)));
  }, []);

  const card = queue?.[0];
  const grade = useCallback(
    async (g: Grade) => {
      if (!card) return;
      await api.review(card.id, g);
      setShown(false);
      setDone((d) => d + 1);
      // "Otra vez" → back to the end of today's queue (learning step).
      setQueue((q) => (q ? (g === "again" ? [...q.slice(1), { ...card, is_new: false }] : q.slice(1)) : q));
    },
    [card],
  );

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (!card) return;
      if (e.code === "Space" || e.key === "Enter") {
        e.preventDefault();
        if (!shown) setShown(true);
        else if (e.key === "Enter") grade("good");
      }
      if (shown) {
        const g = GRADES.find((x) => x.key === e.key);
        if (g) grade(g.g);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [card, shown, grade]);

  if (error) return <ErrorBox error={error} />;
  if (!queue) return <Loading />;

  if (!card) {
    if (daily) api.dailyStep("cards", { reviewed: done }).catch(() => {});
    return (
      <div className="mx-auto max-w-xl py-16 text-center">
        <div className="text-5xl">🎉</div>
        <h1 className="mt-4 text-2xl font-semibold">{done ? `¡Hecho! ${done} repasos.` : "No tienes tarjetas pendientes."}</h1>
        <p className="mt-2 text-zinc-400">Añade tarjetas desde las lecciones o desde el lector.</p>
        <div className="mt-6 flex justify-center gap-3">
          {daily ? <Link to="/"><Button>Siguiente paso de hoy →</Button></Link> : <Link to="/biblioteca"><Button>Leer un texto</Button></Link>}
          <Link to="/ruta"><Button variant="ghost">Ver la ruta</Button></Link>
        </div>
      </div>
    );
  }

  const total = done + queue.length;
  const speakable = card.lemma && !card.front.includes("✗");
  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-4 flex items-center gap-3 text-sm text-zinc-500">
        <span className="whitespace-nowrap">{done}/{total}</span>
        <Bar value={(100 * done) / total} />
        <span className="whitespace-nowrap">{card.is_new ? "nueva" : "repaso"} · {card.deck}</span>
      </div>
      <Card className="flex min-h-80 flex-col p-8">
        <Multiline text={card.front} className="text-center font-serif text-2xl leading-relaxed" />
        {shown && (
          <>
            <hr className="my-6 border-zinc-800" />
            <Multiline
              text={card.back}
              className="text-center font-serif text-xl leading-relaxed text-zinc-200"
            />
          </>
        )}
        <div className="flex-1" />
        {shown && speakable && (
          <button className="mx-auto mt-4 text-sm text-zinc-500 hover:text-amber-400" onClick={() => speak(card.context_de || card.lemma || "", { rate: settings.tts_rate, voice: settings.tts_voice })}>🔊 escuchar</button>
        )}
      </Card>

      {!shown ? (
        <div className="mt-5 flex justify-center">
          <Button onClick={() => setShown(true)} className="px-8">Mostrar respuesta <Kbd>Espacio</Kbd></Button>
        </div>
      ) : (
        <div className="mt-5 grid grid-cols-4 gap-2">
          {GRADES.map((g) => (
            <button key={g.g} onClick={() => grade(g.g)} className={`rounded-lg border bg-zinc-900 px-2 py-3 text-sm transition ${g.style}`}>
              <div className="font-medium">{g.label}</div>
              <div className="mt-0.5 text-xs text-zinc-500">{fmt(card.intervals[g.g])} · <Kbd>{g.key}</Kbd></div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
