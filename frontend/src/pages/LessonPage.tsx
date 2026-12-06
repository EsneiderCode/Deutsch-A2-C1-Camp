import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import Practice from "../components/Practice";
import { Button, Card, ErrorBox, LevelBadge, Loading, Markdown, Multiline } from "../components/ui";
import { api, type CardView, type Lesson } from "../lib/api";
import { useSettings } from "../lib/settings";
import { speak } from "../lib/tts";

const TABS = [
  { id: "grammar", label: "Gramática" },
  { id: "cheatsheet", label: "Resumen" },
  { id: "practice", label: "Práctica" },
  { id: "flashcards", label: "Flashcards" },
  { id: "redemittel", label: "Redemittel" },
] as const;
type Tab = (typeof TABS)[number]["id"];

export default function LessonPage() {
  const { id = "" } = useParams();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [tab, setTab] = useState<Tab>("grammar");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLesson(null);
    setTab("grammar");
    api.lesson(id).then(setLesson).catch((e) => setError(String(e)));
  }, [id]);

  useEffect(() => {
    if (!lesson) return;
    if (tab === "grammar" || tab === "cheatsheet" || tab === "redemittel") {
      api.markView(lesson.id, tab).then((p) => setLesson((l) => (l ? { ...l, progress: p } : l))).catch(() => {});
    }
    window.scrollTo({ top: 0 });
  }, [tab, lesson?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <ErrorBox error={error} />;
  if (!lesson) return <Loading />;
  const p = lesson.progress;

  return (
    <div>
      <div className="mb-4 text-sm text-zinc-500">
        <Link to="/" className="hover:text-zinc-300">Ruta</Link> / {lesson.module.title}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <LevelBadge level={lesson.level} />
        <h1 className="text-2xl font-semibold">{lesson.title}</h1>
        {p.completed && <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-xs text-emerald-300">✓ completada</span>}
      </div>
      <p className="mt-1 text-zinc-400">{lesson.summary}</p>

      <div className="sticky top-[49px] z-20 -mx-4 mt-5 border-b border-zinc-900 bg-zinc-950/90 px-4 backdrop-blur">
        <div className="flex gap-1 overflow-x-auto">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`flex items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-2.5 text-sm transition ${tab === t.id ? "border-amber-400 text-white" : "border-transparent text-zinc-400 hover:text-zinc-200"}`}
            >
              {p.views.includes(t.id) && <span className="text-emerald-400">✓</span>}
              {t.label}
              {t.id === "practice" && <span className="text-xs text-zinc-500">{p.exercises_solved}/{p.exercises_total}</span>}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-6">
        {tab === "grammar" && (
          <div className="mx-auto max-w-3xl">
            <Markdown>{lesson.grammar_md}</Markdown>
            <div className="mt-8 flex justify-end"><Button onClick={() => setTab("cheatsheet")}>Ver resumen →</Button></div>
          </div>
        )}
        {tab === "cheatsheet" && (
          <div className="mx-auto max-w-3xl">
            <Markdown>{lesson.cheatsheet_md}</Markdown>
            <div className="mt-8 flex justify-end"><Button onClick={() => setTab("practice")}>Practicar →</Button></div>
          </div>
        )}
        {tab === "practice" && (
          <Practice lessonId={lesson.id} exercises={lesson.exercises} progress={p} onProgress={(np) => setLesson({ ...lesson, progress: np })} />
        )}
        {tab === "flashcards" && <LessonCards lesson={lesson} onChange={setLesson} />}
        {tab === "redemittel" && <RedemittelView lesson={lesson} />}
      </div>

      <div className="mx-auto mt-12 flex max-w-3xl justify-between border-t border-zinc-900 pt-4 text-sm">
        {lesson.prev ? <Link className="text-zinc-400 hover:text-white" to={`/leccion/${lesson.prev}`}>← Lección anterior</Link> : <span />}
        {lesson.next ? <Link className="text-zinc-400 hover:text-white" to={`/leccion/${lesson.next}`}>Siguiente lección →</Link> : <span />}
      </div>
    </div>
  );
}

function LessonCards({ lesson, onChange }: { lesson: Lesson; onChange: (l: Lesson) => void }) {
  const [msg, setMsg] = useState<string | null>(null);
  const addAll = async () => {
    const r = await api.addLessonCards(lesson.id);
    setMsg(r.added ? `${r.added} tarjetas añadidas a tu repaso.` : "Ya estaban todas en tu repaso.");
    onChange({ ...lesson, cards: lesson.cards.map((c) => ({ ...c, in_srs: true })), progress: { ...lesson.progress, views: [...new Set([...lesson.progress.views, "flashcards"])] } });
  };
  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-zinc-400">Pulsa una tarjeta para darle la vuelta. Al añadirlas, aparecerán en tu repaso diario.</p>
        <div className="flex items-center gap-3">
          {msg && <span className="text-sm text-emerald-400">{msg}</span>}
          <Button onClick={addAll}>Añadir todas al repaso</Button>
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {lesson.cards.map((c) => <FlipCard key={c.id} card={c} />)}
      </div>
    </div>
  );
}

export function FlipCard({ card }: { card: CardView }) {
  const [flipped, setFlipped] = useState(false);
  const { settings } = useSettings();
  const color = card.gender && flipped && settings.color_genders ? settings.gender_colors[card.gender] : undefined;
  return (
    <button onClick={() => setFlipped(!flipped)} className="min-h-36 rounded-xl border border-zinc-800 bg-zinc-900/60 p-4 text-left transition hover:border-zinc-600">
      <div className="mb-2 flex justify-between text-xs text-zinc-500">
        <span>{card.deck}</span>
        {card.in_srs && <span className="text-emerald-400">en repaso</span>}
      </div>
      <Multiline text={flipped ? card.back : card.front} className={`${flipped ? "font-serif text-lg" : "text-base"}`} />
      {color && <div className="mt-3 h-1 w-10 rounded-full" style={{ background: color }} />}
    </button>
  );
}

function RedemittelView({ lesson }: { lesson: Lesson }) {
  const { settings } = useSettings();
  const groups = lesson.redemittel.reduce<Record<string, typeof lesson.redemittel>>((acc, r) => {
    (acc[r.situation] ||= []).push(r);
    return acc;
  }, {});
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      {Object.entries(groups).map(([situation, items]) => (
        <Card key={situation} className="p-4">
          <h3 className="mb-2 text-xs uppercase tracking-wide text-amber-400">{situation}</h3>
          <ul className="space-y-2">
            {items.map((r) => (
              <li key={r.de} className="flex items-start gap-3">
                <button className="mt-1 text-zinc-500 hover:text-amber-400" title="Escuchar" onClick={() => speak(r.de, { rate: settings.tts_rate, voice: settings.tts_voice })}>🔊</button>
                <div className="flex-1">
                  <div className="font-serif text-lg">{r.de}</div>
                  <div className="text-sm text-zinc-400">{r.es}</div>
                </div>
                {r.tone !== "neutral" && <span className="rounded bg-zinc-800 px-1.5 py-0.5 text-xs text-zinc-400">{r.tone}</span>}
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  );
}
