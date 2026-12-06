import { useEffect, useRef, useState } from "react";
import { Button, Card, ErrorBox, Loading, Multiline } from "../components/ui";
import { api, type CardView, type SrsStats } from "../lib/api";

export default function CardsPage() {
  const [data, setData] = useState<{ cards: CardView[]; stats: SrsStats; decks: Record<string, string> } | null>(null);
  const [deck, setDeck] = useState<string>("all");
  const [onlySrs, setOnlySrs] = useState(false);
  const [q, setQ] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [importDeck, setImportDeck] = useState("vocab");
  const fileRef = useRef<HTMLInputElement>(null);

  const load = () => api.cards().then(setData).catch((e) => setError(String(e)));
  useEffect(() => { load(); }, []);

  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;

  const cards = data.cards.filter(
    (c) => (deck === "all" || c.deck === deck) && (!onlySrs || c.in_srs) && (!q || (c.front + c.back).toLowerCase().includes(q.toLowerCase())),
  );

  const toggle = async (c: CardView) => {
    if (c.in_srs) await api.removeFromSrs(c.id);
    else await api.addToSrs(c.id);
    load();
  };
  const doImport = async (f: File | undefined) => {
    if (!f) return;
    try {
      const r = await api.importAnki(f, importDeck);
      setMsg(`Importadas ${r.imported} tarjetas${r.skipped ? ` (${r.skipped} repetidas omitidas)` : ""}.`);
      load();
    } catch (e) {
      setMsg(String(e));
    }
    if (fileRef.current) fileRef.current.value = "";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Tarjetas</h1>
          <p className="text-sm text-zinc-400">{data.stats.total} en repaso · {data.stats.due} pendientes hoy · {data.stats.mature} maduras (≥ 21 días)</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="p-4">
          <h2 className="font-medium">Exportar a Anki</h2>
          <p className="mt-1 text-sm text-zinc-400">El .apkg crea los mazos «Deutsch Hub::…» directamente. El .txt se importa con Archivo → Importar.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <a href="/api/anki/export?format=apkg&scope=srs"><Button>.apkg (en repaso)</Button></a>
            <a href="/api/anki/export?format=csv&scope=srs"><Button variant="ghost">.txt (en repaso)</Button></a>
            <a href="/api/anki/export?format=apkg&scope=all"><Button variant="subtle">.apkg (todas)</Button></a>
          </div>
        </Card>
        <Card className="p-4">
          <h2 className="font-medium">Importar desde Anki</h2>
          <p className="mt-1 text-sm text-zinc-400">Un .apkg o un .txt/.csv (anverso ⇥ reverso). Se usan los dos primeros campos de cada nota.</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <select value={importDeck} onChange={(e) => setImportDeck(e.target.value)} className="rounded-md border border-zinc-700 bg-zinc-800 px-2 py-2 text-sm">
              {Object.entries(data.decks).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <input ref={fileRef} type="file" accept=".apkg,.colpkg,.txt,.csv,.tsv" onChange={(e) => doImport(e.target.files?.[0])} className="text-sm text-zinc-400 file:mr-3 file:rounded-md file:border-0 file:bg-zinc-700 file:px-3 file:py-2 file:text-zinc-100" />
          </div>
          {msg && <p className="mt-2 text-sm text-emerald-400">{msg}</p>}
        </Card>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button onClick={() => setDeck("all")} className={`rounded-full px-3 py-1 text-sm ${deck === "all" ? "bg-zinc-700" : "bg-zinc-900 text-zinc-400"}`}>Todas</button>
        {Object.entries(data.decks).map(([k, v]) => (
          <button key={k} onClick={() => setDeck(k)} className={`rounded-full px-3 py-1 text-sm ${deck === k ? "bg-zinc-700" : "bg-zinc-900 text-zinc-400"}`}>{v}</button>
        ))}
        <label className="ml-2 flex items-center gap-2 text-sm text-zinc-400"><input type="checkbox" checked={onlySrs} onChange={(e) => setOnlySrs(e.target.checked)} /> solo en repaso</label>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar…" className="ml-auto rounded-md border border-zinc-700 bg-zinc-800 px-3 py-1.5 text-sm outline-none" />
      </div>

      <div className="overflow-hidden rounded-xl border border-zinc-800">
        <table className="w-full text-sm">
          <thead className="bg-zinc-900 text-left text-zinc-400">
            <tr><th className="p-3">Anverso</th><th className="p-3">Reverso</th><th className="p-3">Origen</th><th className="p-3">Repaso</th><th /></tr>
          </thead>
          <tbody>
            {cards.map((c) => (
              <tr key={c.id} className="border-t border-zinc-800 align-top">
                <td className="p-3"><Multiline text={c.front} /></td>
                <td className="p-3 text-zinc-300"><Multiline text={c.back} /></td>
                <td className="p-3 text-xs text-zinc-500">{c.origin === "user" ? (c.text_id ? `lector · ${c.text_id}` : "tuya") : c.origin.replace("lesson:", "lección · ").replace("deck:", "mazo · ")}</td>
                <td className="whitespace-nowrap p-3 text-xs">
                  <button onClick={() => toggle(c)} className={c.in_srs ? "text-emerald-400" : "text-zinc-500 hover:text-zinc-200"}>
                    {c.in_srs ? `✓ ${c.interval ? `cada ${c.interval} d` : "nueva"}` : "+ añadir"}
                  </button>
                </td>
                <td className="p-3">
                  {c.origin === "user" && (
                    <button className="text-xs text-zinc-600 hover:text-red-400" onClick={async () => { if (confirm("¿Borrar esta tarjeta?")) { await api.deleteCard(c.id); load(); } }}>borrar</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {cards.length === 0 && <p className="p-6 text-center text-zinc-500">No hay tarjetas con este filtro.</p>}
      </div>
    </div>
  );
}
