import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAiStatus } from "../components/TutorChat";
import { Bar, Button, Card, ErrorBox, LevelBadge, Loading } from "../components/ui";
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
  const load = () => api.library().then(setData).catch((e) => setError(String(e)));

  useEffect(() => {
    load();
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
                {t.origin === "user" && !t.cover ? (
                  <span className="text-5xl">{t.kind === "generated" ? "✨" : "📚"}</span>
                ) : t.cover ? (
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
                <p className="mt-1 text-xs text-zinc-600">{t.parts > 1 ? `${t.parts} partes · 1.ª parte: ` : ""}{t.words} palabras · {t.unique} distintas · {t.license}</p>
                {t.origin === "user" && (
                  <button
                    onClick={async (e) => { e.preventDefault(); if (confirm(`¿Quitar «${t.title}» de tu biblioteca?`)) { await api.deleteBook(t.id); load(); } }}
                    className="mt-2 text-xs text-zinc-600 hover:text-red-400"
                  >quitar de la biblioteca</button>
                )}
              </div>
            </Link>
          ))}
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <ImportCard onDone={load} />
        <GenerateCard onDone={load} />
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

const LEVELS = ["A2", "B1", "B2", "C1"];

function ImportCard({ onDone }: { onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [author, setAuthor] = useState("");
  const [level, setLevel] = useState("B1");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (!file) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api.importBook(file, { title, author, level });
      setMsg(`✓ «${r.title}» importado en ${r.parts} parte(s).`);
      setFile(null); setTitle(""); setAuthor("");
      onDone();
    } catch (e) { setMsg(String(e)); } finally { setBusy(false); }
  };
  return (
    <Card className="p-5">
      <h2 className="font-semibold">Importar un libro tuyo</h2>
      <p className="mt-1 text-sm text-zinc-400">EPUB, PDF o TXT que hayas comprado o descargado. Se procesa en tu ordenador (data/user_library) y no se comparte.</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <input type="file" accept=".epub,.pdf,.txt,.md" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="text-sm text-zinc-400 file:mr-3 file:rounded-md file:border-0 file:bg-zinc-700 file:px-3 file:py-2 file:text-zinc-100 sm:col-span-2" />
        <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Título (opcional)" className="rounded-md border border-zinc-700 bg-zinc-800 px-3 py-2 text-sm" />
        <input value={author} onChange={(e) => setAuthor(e.target.value)} placeholder="Autor (opcional)" className="rounded-md border border-zinc-700 bg-zinc-800 px-3 py-2 text-sm" />
        <select value={level} onChange={(e) => setLevel(e.target.value)} className="rounded-md border border-zinc-700 bg-zinc-800 px-2 py-2 text-sm">{LEVELS.map((l) => <option key={l}>{l}</option>)}</select>
        <Button onClick={submit} disabled={!file || busy}>{busy ? "Importando…" : "Importar"}</Button>
      </div>
      {msg && <p className="mt-2 text-sm text-emerald-400">{msg}</p>}
    </Card>
  );
}

function GenerateCard({ onDone }: { onDone: () => void }) {
  const ai = useAiStatus();
  const [level, setLevel] = useState("A2");
  const [topic, setTopic] = useState("");
  const [words, setWords] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ideas = ["Arzttermin wegen Rückenschmerzen", "Wohnungsbesichtigung in Stralsund", "Erster Tag in einer neuen Firma", "Ärger mit dem Internetanbieter", "Elternabend in der Kita"];
  const submit = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api.generateText({ level, topic, words: words.split(",").map((w) => w.trim()).filter(Boolean) });
      setMsg(`✓ «${r.title}» añadido a tu biblioteca.`);
      setTopic(""); setWords("");
      onDone();
    } catch (e) { setMsg(String(e)); } finally { setBusy(false); }
  };
  return (
    <Card className="p-5">
      <h2 className="font-semibold">Generar una lectura a tu nivel ✨</h2>
      <p className="mt-1 text-sm text-zinc-400">La IA escribe un texto graduado sobre tu vida en Alemania, con glosario y preguntas, usando el vocabulario que quieras practicar.</p>
      {ai && !ai.available ? (
        <p className="mt-3 text-sm text-amber-300">Necesita una API key en <code>.env</code> (ANTHROPIC_API_KEY u OPENAI_API_KEY).</p>
      ) : (
        <>
          <div className="mt-3 grid gap-2 sm:grid-cols-[6rem_1fr]">
            <select value={level} onChange={(e) => setLevel(e.target.value)} className="rounded-md border border-zinc-700 bg-zinc-800 px-2 py-2 text-sm">{LEVELS.map((l) => <option key={l}>{l}</option>)}</select>
            <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="Tema: p. ej. cita en el Bürgeramt" className="rounded-md border border-zinc-700 bg-zinc-800 px-3 py-2 text-sm" />
            <input value={words} onChange={(e) => setWords(e.target.value)} placeholder="Palabras objetivo (separadas por comas, opcional)" className="rounded-md border border-zinc-700 bg-zinc-800 px-3 py-2 text-sm sm:col-span-2" />
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {ideas.map((i) => <button key={i} onClick={() => setTopic(i)} className="rounded-full border border-zinc-700 px-2.5 py-0.5 text-xs text-zinc-400 hover:border-amber-500">{i}</button>)}
          </div>
          <Button className="mt-3" onClick={submit} disabled={!topic.trim() || busy}>{busy ? "Escribiendo… (≈30 s)" : "Generar texto"}</Button>
        </>
      )}
      {msg && <p className="mt-2 text-sm text-emerald-400">{msg}</p>}
    </Card>
  );
}
