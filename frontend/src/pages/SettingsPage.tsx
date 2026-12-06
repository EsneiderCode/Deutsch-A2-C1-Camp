import { useEffect, useState } from "react";
import { Button, Card } from "../components/ui";
import { api, type Gender } from "../lib/api";
import { useSettings } from "../lib/settings";
import { germanVoices, speak } from "../lib/tts";

const LABEL: Record<Gender, string> = { m: "der (masculino)", f: "die (femenino)", n: "das (neutro)", pl: "plural" };

export default function SettingsPage() {
  const { settings, update } = useSettings();
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [health, setHealth] = useState<{ nlp: string; dictionary: string } | null>(null);

  useEffect(() => {
    const load = () => setVoices(germanVoices());
    load();
    if ("speechSynthesis" in window) window.speechSynthesis.onvoiceschanged = load;
    api.health().then(setHealth).catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold">Ajustes</h1>

      <Card className="p-5">
        <h2 className="font-medium">Colores por género</h2>
        <label className="mt-3 flex items-center gap-2 text-sm text-zinc-300">
          <input type="checkbox" checked={settings.color_genders} onChange={(e) => update({ color_genders: e.target.checked })} /> Colorear sustantivos en el lector
        </label>
        <div className="mt-4 grid grid-cols-2 gap-3">
          {(Object.keys(LABEL) as Gender[]).map((g) => (
            <label key={g} className="flex items-center gap-3 rounded-lg bg-zinc-900 p-3 text-sm">
              <input type="color" value={settings.gender_colors[g]} onChange={(e) => update({ gender_colors: { ...settings.gender_colors, [g]: e.target.value } })} className="h-8 w-10 cursor-pointer rounded bg-transparent" />
              <span style={{ color: settings.gender_colors[g] }}>{LABEL[g]}</span>
            </label>
          ))}
        </div>
        <label className="mt-4 flex items-center gap-2 text-sm text-zinc-300">
          <input type="checkbox" checked={settings.highlight_studying} onChange={(e) => update({ highlight_studying: e.target.checked })} /> Subrayar las palabras que estoy estudiando
        </label>
      </Card>

      <Card className="p-5">
        <h2 className="font-medium">Voz (Web Speech API)</h2>
        {voices.length === 0 ? (
          <p className="mt-2 text-sm text-zinc-400">No encuentro voces alemanas. En macOS: Ajustes del Sistema → Accesibilidad → Contenido leído → Voz del sistema → Gestionar voces → Deutsch (p. ej. «Anna»).</p>
        ) : (
          <select value={settings.tts_voice ?? ""} onChange={(e) => update({ tts_voice: e.target.value || null })} className="mt-3 w-full rounded-md border border-zinc-700 bg-zinc-800 px-2 py-2 text-sm">
            <option value="">Automática</option>
            {voices.map((v) => <option key={v.name} value={v.name}>{v.name} ({v.lang})</option>)}
          </select>
        )}
        <label className="mt-4 block text-sm text-zinc-300">Velocidad: {settings.tts_rate.toFixed(2)}×</label>
        <input type="range" min={0.5} max={1.3} step={0.05} value={settings.tts_rate} onChange={(e) => update({ tts_rate: Number(e.target.value) })} className="w-full" />
        <Button variant="subtle" className="mt-3" onClick={() => speak("Guten Tag! Wie geht es Ihnen heute?", { rate: settings.tts_rate, voice: settings.tts_voice })}>🔊 Probar</Button>
      </Card>

      <Card className="p-5 text-sm text-zinc-400">
        <h2 className="font-medium text-zinc-200">Motor del lector</h2>
        <p className="mt-2">Análisis: <span className="text-zinc-200">{health?.nlp ?? "…"}</span></p>
        <p>Diccionario: <span className="text-zinc-200">{health?.dictionary === "full" ? "completo (Wiktionary, CC BY-SA 4.0)" : health?.dictionary === "starter" ? "de inicio — ejecuta `make dict` para el completo" : "no instalado"}</span></p>
      </Card>
    </div>
  );
}
