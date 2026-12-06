import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Practice from "../components/Practice";
import { Bar, Button, Card, ErrorBox, LevelBadge, Loading } from "../components/ui";
import { api, type DailyPlan, type History } from "../lib/api";

export default function DailyPage() {
  const [plan, setPlan] = useState<DailyPlan | null>(null);
  const [hist, setHist] = useState<History | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [drillOpen, setDrillOpen] = useState(false);
  const [answered, setAnswered] = useState<Record<string, boolean>>({});

  const load = () => {
    api.daily().then(setPlan).catch((e) => setError(String(e)));
    api.history().then(setHist).catch(() => {});
  };
  useEffect(load, []);

  if (error) return <ErrorBox error={error} />;
  if (!plan) return <Loading />;

  const steps = [plan.cards.done, plan.drill.done, plan.reading?.done ?? true];
  const doneCount = steps.filter(Boolean).length;

  const onChecked = async (id: string, correct: boolean) => {
    const next = { ...answered, [id]: correct || answered[id] };
    setAnswered(next);
    if (Object.keys(next).length >= plan.drill.exercises.length && !plan.drill.done) {
      const ok = Object.values(next).filter(Boolean).length;
      setPlan(await api.dailyStep("drill", { correct: ok, total: plan.drill.exercises.length }));
    }
  };

  return (
    <div className="space-y-6">
      <section className="grid gap-4 md:grid-cols-3">
        <Card className="p-6 md:col-span-2">
          <p className="text-sm text-zinc-400">{new Date().toLocaleDateString("es-ES", { weekday: "long", day: "numeric", month: "long" })} · tu nivel de trabajo: <LevelBadge level={plan.level} /></p>
          <h1 className="mt-2 text-2xl font-semibold">{plan.complete ? "¡Sesión de hoy completada! 🎉" : `Sesión de hoy · ~${plan.minutes} min`}</h1>
          <p className="mt-1 text-zinc-400">{plan.complete ? "Vuelve mañana para mantener la racha. Si te apetece más, abre el lector o una lección." : "Tres pasos: repaso de tarjetas, un ejercicio de tu punto débil y un fragmento de lectura."}</p>
          <div className="mt-4 flex items-center gap-3"><Bar value={(100 * doneCount) / 3} /><span className="text-sm text-zinc-400">{doneCount}/3</span></div>
        </Card>
        <Card className="grid grid-cols-2 gap-3 p-5 text-center">
          <Stat label="racha" value={`${hist?.streak ?? 0} 🔥`} />
          <Stat label="mejor racha" value={hist?.best_streak ?? 0} />
          <Stat label="días activos" value={hist?.active_days ?? 0} />
          <Stat label="tarjetas" value={hist?.srs.total ?? 0} />
        </Card>
      </section>

      <Step n={1} done={plan.cards.done} title="Repaso de tarjetas" subtitle={plan.cards.due ? `${plan.cards.due} tarjetas pendientes` : "No tienes tarjetas pendientes hoy"}>
        {!plan.cards.done && <Link to="/repaso?daily=1"><Button>Repasar</Button></Link>}
      </Step>

      <Step n={2} done={plan.drill.done} title={`Punto débil: ${plan.drill.lesson_title ?? "—"}`} subtitle={`${plan.drill.reason ?? ""} · ${plan.drill.exercises.length} ejercicios`}>
        {!plan.drill.done && plan.drill.exercises.length > 0 && <Button onClick={() => setDrillOpen(!drillOpen)}>{drillOpen ? "Ocultar" : "Empezar"}</Button>}
        {plan.drill.lesson_id && <Link to={`/leccion/${plan.drill.lesson_id}`}><Button variant="ghost">Ver la lección</Button></Link>}
      </Step>
      {drillOpen && !plan.drill.done && plan.drill.lesson_id && (
        <Practice
          lessonId={plan.drill.lesson_id}
          exercises={plan.drill.exercises}
          progress={{ views: [], solved: Object.entries(answered).filter(([, v]) => v).map(([k]) => k), exercises_total: plan.drill.exercises.length, exercises_solved: Object.values(answered).filter(Boolean).length, completed: false }}
          onProgress={() => {}}
          onChecked={onChecked}
        />
      )}

      {plan.reading && (
        <Step n={3} done={plan.reading.done} title={`Lectura: ${plan.reading.title}`} subtitle={`${plan.reading.part_title !== plan.reading.title ? plan.reading.part_title + " · " : ""}párrafos ${plan.reading.from + 1}–${plan.reading.to} · ~${plan.reading.words} palabras`}>
          {!plan.reading.done && (
            <Link to={`/leer/${plan.reading.text_id}?part=${plan.reading.part}&from=${plan.reading.from}&to=${plan.reading.to}&daily=1`}><Button>Leer</Button></Link>
          )}
        </Step>
      )}
      {plan.reading && !plan.reading.done && <p className="-mt-3 ml-14 font-serif text-zinc-400">«{plan.reading.preview}…»</p>}

      <div className="flex flex-wrap gap-3 pt-2 text-sm">
        <Link to="/ruta" className="text-amber-400 hover:underline">Ver la ruta completa →</Link>
        <Link to="/escritura" className="text-amber-400 hover:underline">Practicar escritura →</Link>
        <Link to="/historial" className="text-amber-400 hover:underline">Historial y calendario →</Link>
      </div>
    </div>
  );
}

function Step({ n, done, title, subtitle, children }: { n: number; done: boolean; title: string; subtitle: string; children?: React.ReactNode }) {
  return (
    <Card className={`flex flex-wrap items-center gap-4 p-5 ${done ? "opacity-70" : ""}`}>
      <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${done ? "bg-emerald-500 text-zinc-950" : "border border-zinc-600 text-zinc-300"}`}>{done ? "✓" : n}</span>
      <div className="min-w-48 flex-1">
        <div className="font-medium">{title}</div>
        <div className="text-sm text-zinc-500">{subtitle}</div>
      </div>
      <div className="flex gap-2">{children}</div>
    </Card>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg bg-zinc-900 p-3">
      <div className="text-xl font-semibold">{value}</div>
      <div className="text-xs text-zinc-500">{label}</div>
    </div>
  );
}
