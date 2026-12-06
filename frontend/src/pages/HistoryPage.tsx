import { useEffect, useMemo, useState } from "react";
import { Card, ErrorBox, Loading } from "../components/ui";
import { api, type History } from "../lib/api";

const KIND_ES: Record<string, string> = {
  review: "repasos",
  exercise: "ejercicios",
  reading: "lectura",
  writing: "escritura",
  tutor: "tutor",
  card_added: "tarjetas nuevas",
  diagnostic: "diagnóstico",
  generated_text: "textos generados",
  daily_cards: "sesión: tarjetas",
  daily_drill: "sesión: ejercicios",
  daily_reading: "sesión: lectura",
};

export default function HistoryPage() {
  const [h, setH] = useState<History | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  useEffect(() => { api.history().then(setH).catch((e) => setError(String(e))); }, []);

  const weeks = useMemo(() => {
    if (!h) return [];
    const map = new Map(h.days.map((d) => [d.day, d]));
    const today = new Date();
    const start = new Date(today);
    start.setDate(start.getDate() - 7 * 52 - ((today.getDay() + 6) % 7));
    const cols: { day: string; total: number; future: boolean }[][] = [];
    for (let w = 0; w < 53; w++) {
      const col = [];
      for (let d = 0; d < 7; d++) {
        const dt = new Date(start);
        dt.setDate(start.getDate() + w * 7 + d);
        const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
        col.push({ day: key, total: map.get(key)?.total ?? 0, future: dt > today });
      }
      cols.push(col);
    }
    return cols;
  }, [h]);

  if (error) return <ErrorBox error={error} />;
  if (!h) return <Loading />;
  const level = (n: number) => (n === 0 ? "bg-zinc-800/70" : n < 10 ? "bg-amber-900" : n < 30 ? "bg-amber-700" : n < 60 ? "bg-amber-500" : "bg-amber-300");
  const hovered = h.days.find((d) => d.day === hover);
  const t = h.totals;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Historial</h1>
      <div className="grid gap-3 sm:grid-cols-4">
        <Big label="racha actual" value={`${h.streak} 🔥`} />
        <Big label="mejor racha" value={h.best_streak} />
        <Big label="días activos" value={h.active_days} />
        <Big label="sesiones diarias completas" value={t.daily_complete} />
      </div>

      <Card className="overflow-x-auto p-5">
        <div className="flex gap-[3px]">
          {weeks.map((col, i) => (
            <div key={i} className="flex flex-col gap-[3px]">
              {col.map((c) => (
                <div key={c.day} onMouseEnter={() => setHover(c.day)} className={`h-3 w-3 rounded-[3px] ${c.future ? "bg-transparent" : level(c.total)}`} title={`${c.day}: ${c.total}`} />
              ))}
            </div>
          ))}
        </div>
        <div className="mt-3 h-5 text-sm text-zinc-400">
          {hover && (hovered ? `${hover}: ${Object.entries(hovered.kinds).map(([k, v]) => `${v} ${KIND_ES[k] ?? k}`).join(" · ")}` : `${hover}: sin actividad`)}
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="p-5">
          <h2 className="font-medium">Totales</h2>
          <dl className="mt-3 grid grid-cols-2 gap-y-2 text-sm">
            <dt className="text-zinc-400">Repasos de tarjetas</dt><dd>{t.reviews}</dd>
            <dt className="text-zinc-400">Ejercicios</dt><dd>{t.exercises} ({t.exercises ? Math.round((100 * t.exercises_correct) / t.exercises) : 0} % bien)</dd>
            <dt className="text-zinc-400">Textos corregidos</dt><dd>{t.writings}</dd>
            <dt className="text-zinc-400">Lecturas terminadas</dt><dd>{t.texts_finished}</dd>
            <dt className="text-zinc-400">Palabras marcadas como sabidas</dt><dd>{t.known_words}</dd>
            <dt className="text-zinc-400">Tarjetas maduras (≥ 21 días)</dt><dd>{h.srs.mature} / {h.srs.total}</dd>
          </dl>
        </Card>
        <Card className="p-5">
          <h2 className="font-medium">Tus errores más repetidos al escribir</h2>
          {h.writing_errors.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">Aún no hay correcciones. Cuando repitas un error, se convertirá en tarjeta del mazo «Mis errores».</p>
          ) : (
            <ul className="mt-3 space-y-2 text-sm">
              {h.writing_errors.slice(0, 8).map((e) => (
                <li key={e.rule_id} className="flex items-center gap-3">
                  <span className="w-48 truncate text-zinc-300">{e.rule}</span>
                  <div className="h-2 flex-1 rounded-full bg-zinc-800"><div className="h-2 rounded-full bg-red-400/70" style={{ width: `${(100 * e.n) / h.writing_errors[0].n}%` }} /></div>
                  <span className="w-6 text-right text-zinc-400">{e.n}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {h.diagnostics.length > 0 && (
        <Card className="p-5">
          <h2 className="font-medium">Diagnósticos</h2>
          <ul className="mt-2 space-y-1 text-sm text-zinc-300">
            {h.diagnostics.map((d) => <li key={d.ts}>{d.ts.slice(0, 10)} · {d.score}/{d.total} ({d.pct} %)</li>)}
          </ul>
        </Card>
      )}
    </div>
  );
}

function Big({ label, value }: { label: string; value: string | number }) {
  return (
    <Card className="p-4 text-center">
      <div className="text-2xl font-semibold">{value}</div>
      <div className="text-xs text-zinc-500">{label}</div>
    </Card>
  );
}
