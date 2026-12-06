import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type DiagnosticResult, type RoadmapLevel, type SrsStats } from "../lib/api";
import { Bar, Button, Card, ErrorBox, LevelBadge, Loading } from "../components/ui";

export default function HomePage() {
  const [levels, setLevels] = useState<RoadmapLevel[] | null>(null);
  const [diag, setDiag] = useState<DiagnosticResult | null>(null);
  const [stats, setStats] = useState<{ srs: SrsStats; streak: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.roadmap().then((r) => { setLevels(r.levels); setDiag(r.diagnostic); }).catch((e) => setError(String(e)));
    api.stats().then(setStats).catch(() => {});
  }, []);

  if (error) return <ErrorBox error={error} />;
  if (!levels) return <Loading />;

  const nextLesson = diag?.plan.find((p) => p.lesson_id && !levels.flatMap((l) => l.modules).flatMap((m) => m.lessons).find((x) => x.id === p.lesson_id)?.completed);

  return (
    <div className="space-y-8">
      <section className="grid gap-4 md:grid-cols-3">
        <Card className="p-5 md:col-span-2">
          <p className="text-sm text-zinc-400">Hoy</p>
          {stats && stats.srs.due > 0 ? (
            <>
              <h1 className="mt-1 text-2xl font-semibold">Tienes {stats.srs.due} tarjeta{stats.srs.due === 1 ? "" : "s"} para repasar</h1>
              <p className="mt-1 text-zinc-400">Unos {Math.max(1, Math.round(stats.srs.due * 0.2))} minutos. Después, una lección o un capítulo del lector.</p>
              <Link to="/repaso"><Button className="mt-4">Empezar repaso</Button></Link>
            </>
          ) : nextLesson ? (
            <>
              <h1 className="mt-1 text-2xl font-semibold">Siguiente: {nextLesson.title}</h1>
              <p className="mt-1 text-zinc-400">Recomendado por tu diagnóstico ({nextLesson.reason}).</p>
              <Link to={`/leccion/${nextLesson.lesson_id}`}><Button className="mt-4">Abrir lección</Button></Link>
            </>
          ) : (
            <>
              <h1 className="mt-1 text-2xl font-semibold">Willkommen! 👋</h1>
              <p className="mt-1 text-zinc-400">Haz el diagnóstico para saber qué reforzar, o abre el lector.</p>
              <div className="mt-4 flex gap-2">
                <Link to="/diagnostico"><Button>Diagnóstico A1–A2</Button></Link>
                <Link to="/biblioteca"><Button variant="ghost">Ir a la biblioteca</Button></Link>
              </div>
            </>
          )}
        </Card>
        <Card className="grid grid-cols-2 gap-3 p-5 text-center">
          <Stat label="racha" value={`${stats?.streak ?? 0} 🔥`} />
          <Stat label="pendientes" value={stats?.srs.due ?? 0} />
          <Stat label="en repaso" value={stats?.srs.total ?? 0} />
          <Stat label="maduras" value={stats?.srs.mature ?? 0} />
        </Card>
      </section>

      <DiagnosticSummary diag={diag} />

      <section className="space-y-6">
        <h2 className="text-lg font-semibold">Ruta A2 → C1</h2>
        {levels.map((lvl) => (
          <div key={lvl.level} className="relative border-l border-zinc-800 pl-6">
            <div className="absolute -left-[7px] top-1.5 h-3 w-3 rounded-full border-2 border-zinc-950 bg-amber-500" />
            <div className="flex flex-wrap items-baseline gap-3">
              <LevelBadge level={lvl.level} />
              <h3 className="text-base font-semibold">{lvl.title}</h3>
              <span className="text-xs text-zinc-500">{lvl.exam}</span>
            </div>
            <p className="mt-1 max-w-3xl text-sm text-zinc-400">{lvl.goal}</p>

            <div className="mt-3 space-y-3">
              {lvl.modules.map((m) => (
                <Card key={m.id} className="p-4">
                  <div className="flex items-center justify-between gap-4">
                    <div>
                      <h4 className="font-medium">{m.title}</h4>
                      <p className="text-sm text-zinc-400">{m.description}</p>
                    </div>
                    <span className="shrink-0 text-sm text-zinc-400">{m.done}/{m.total}</span>
                  </div>
                  <Bar value={(100 * m.done) / m.total} className="mt-3" />
                  <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                    {m.lessons.map((l, i) => (
                      <li key={l.id}>
                        <Link to={`/leccion/${l.id}`} className="flex items-start gap-3 rounded-lg border border-zinc-800 p-3 transition hover:border-zinc-600 hover:bg-zinc-900">
                          <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs ${l.completed ? "bg-emerald-500 text-zinc-950" : "border border-zinc-600 text-zinc-500"}`}>
                            {l.completed ? "✓" : i + 1}
                          </span>
                          <span className="min-w-0">
                            <span className="block text-sm font-medium">{l.title}</span>
                            <span className="block text-xs text-zinc-500">{l.summary}</span>
                            <span className="mt-1 block text-xs text-zinc-500">Práctica {l.exercises_solved}/{l.exercises_total}</span>
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </Card>
              ))}
              {lvl.planned.length > 0 && (
                <ul className="flex flex-wrap gap-2">
                  {lvl.planned.map((p) => (
                    <li key={p} className="rounded-full border border-dashed border-zinc-800 px-3 py-1 text-xs text-zinc-500">{p}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ))}
      </section>
    </div>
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

function DiagnosticSummary({ diag }: { diag: DiagnosticResult | null }) {
  if (!diag) return null;
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Tu diagnóstico: {diag.score}/{diag.total} ({diag.pct} %)</h2>
        <span className="flex gap-3 text-sm"><Link to="/diagnostico" className="text-amber-400 hover:underline">Test A1–A2</Link><Link to="/diagnostico?test=b1-c1" className="text-amber-400 hover:underline">Test B1–C1</Link></span>
      </div>
      <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {diag.skills.map((s) => (
          <div key={s.skill} className="rounded-lg bg-zinc-900 p-3">
            <div className="flex justify-between text-xs"><span className="text-zinc-300">{s.name}</span><span className={s.weak ? "text-red-400" : "text-emerald-400"}>{s.pct} %</span></div>
            <Bar value={s.pct} className="mt-2" />
          </div>
        ))}
      </div>
    </Card>
  );
}
