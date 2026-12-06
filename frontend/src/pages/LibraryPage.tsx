import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, Card, ErrorBox, LevelBadge, Loading } from "../components/ui";
import { api, type LibraryItem, type Source } from "../lib/api";

const USAGE: Record<Source["usage"], string> = {
  included: "Incluido en la app",
  dictionary: "Diccionario offline",
  "link-only": "Leer en su web",
  import: "Importar en local",
  purchase: "Lecturas recomendadas para comprar",
};

export default function LibraryPage() {
  const [data, setData] = useState<{ texts: LibraryItem[]; sources: Source[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [level, setLevel] = useState<string>("all");

  useEffect(() => {
    api.library().then(setData).catch((e) => setError(String(e)));
  }, []);
  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;

  const texts = data.texts.filter((t) => level === "all" || t.level === level);
  const groups = Object.entries(USAGE).map(([u, title]) => ({ title, items: data.sources.filter((s) => s.usage === u) }));

  return (
    <div className="space-y-10">
      <section>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold">Biblioteca</h1>
            <p className="text-sm text-zinc-400">Elige textos donde conozcas ~90 % de las palabras: es la zona en la que más se aprende leyendo.</p>
          </div>
          <div className="flex gap-1 rounded-lg bg-zinc-900 p-1 text-sm">
            {["all", "A2", "B1", "B2", "C1"].map((l) => (
              <button key={l} onClick={() => setLevel(l)} className={`rounded-md px-3 py-1 ${level === l ? "bg-zinc-700 text-white" : "text-zinc-400"}`}>
                {l === "all" ? "Todos" : l}
              </button>
            ))}
          </div>
        </div>
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {texts.map((t) => (
            <Link key={t.id} to={`/leer/${t.id}`} className="group overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900/60 transition hover:border-zinc-600">
              <div className={`flex h-44 items-center justify-center overflow-hidden ${t.cover ? "bg-zinc-100" : "bg-zinc-900"}`}>
                {t.cover ? (
                  <img src={t.cover} alt="" className="h-full w-full object-contain p-2 transition group-hover:scale-105" onError={(e) => ((e.target as HTMLImageElement).style.display = "none")} />
                ) : (
                  <span className="text-5xl">📖</span>
                )}
              </div>
              <div className="p-4">
                <div className="flex items-center gap-2"><LevelBadge level={t.level} /><span className="text-xs text-zinc-500">{t.kind === "adapted" ? "adaptado" : t.kind === "original" ? "original" : t.kind}</span></div>
                <h3 className="mt-2 font-semibold">{t.title}</h3>
                <p className="text-xs text-zinc-500">{t.author}</p>
                <p className="mt-2 line-clamp-3 text-sm text-zinc-400">{t.description}</p>
                <div className="mt-3 flex items-center gap-2 text-xs text-zinc-400">
                  <Bar value={t.known_pct} />
                  <span className="whitespace-nowrap">{t.known_pct} % conocidas</span>
                </div>
                <p className="mt-1 text-xs text-zinc-600">{t.words} palabras · {t.unique} distintas · {t.license}</p>
              </div>
            </Link>
          ))}
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold">Fuentes</h2>
        <p className="text-sm text-zinc-400">Solo se incluyen en la app textos de dominio público o con licencia abierta. El resto se enlaza.</p>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          {groups.filter((g) => g.items.length).map((g) => (
            <Card key={g.title} className="p-4">
              <h3 className="mb-3 text-xs uppercase tracking-wide text-amber-400">{g.title}</h3>
              <ul className="space-y-3">
                {g.items.map((s) => (
                  <li key={s.name}>
                    <a href={s.url} target="_blank" rel="noreferrer" className="font-medium hover:text-amber-300">{s.name} ↗</a>
                    <div className="text-xs text-zinc-500">{s.levels.join(" · ")} · {s.license}{s.illustrated ? " · ilustrado" : ""}</div>
                    <div className="text-sm text-zinc-400">{s.notes}</div>
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
