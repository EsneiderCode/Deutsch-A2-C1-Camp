import { Fragment, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import TutorChat, { useAiStatus } from "../components/TutorChat";
import { Bar, Button, Card, ErrorBox, Kbd, LevelBadge, Loading } from "../components/ui";
import { api, ARTICLE, type Gender, type Lookup, type ReaderText, type Token } from "../lib/api";
import { useSettings } from "../lib/settings";
import { speak, stopSpeaking, ttsAvailable } from "../lib/tts";

type Pos = { p: number; s: number; t: number };
const sentenceText = (toks: Token[]) => toks.map((t) => t.t + t.ws).join("").replace(/\s+/g, " ").trim();
const key = (t: Token) => (t.s || t.l || t.t).toLowerCase();

export default function ReaderPage() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const part = Number(params.get("part") ?? 0);
  const from = params.get("from") !== null ? Number(params.get("from")) : null;
  const to = params.get("to") !== null ? Number(params.get("to")) : null;
  const daily = params.get("daily") === "1";
  const { settings, update } = useSettings();
  const [text, setText] = useState<ReaderText | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<Pos | null>(null);
  const [info, setInfo] = useState<Lookup | null>(null);
  const [speaking, setSpeaking] = useState<string | null>(null); // "p" or "p-s"
  const [known, setKnown] = useState<Set<string>>(new Set());
  const [studying, setStudying] = useState<Set<string>>(new Set());

  useEffect(() => {
    setText(null);
    setActive(null);
    api.text(id, part).then((t) => {
      setText(t);
      setKnown(new Set(t.known.map((x) => x.toLowerCase())));
      setStudying(new Set(t.studying.map((x) => x.toLowerCase())));
    }).catch((e) => setError(String(e)));
    return () => stopSpeaking();
  }, [id, part]);

  useEffect(() => {
    if (text && from !== null) setTimeout(() => document.getElementById(`p-${from}`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 200);
  }, [text, from]);

  const activeTok = active && text ? text.paragraphs[active.p][active.s][active.t] : null;
  const activeSentence = active && text ? sentenceText(text.paragraphs[active.p][active.s]) : "";

  useEffect(() => {
    if (!activeTok || !text) return;
    setInfo(null);
    api.lookup({ word: activeTok.t, lemma: activeTok.l, pos: activeTok.p, sep: activeTok.s, text_id: text.id }).then(setInfo).catch(() => {});
  }, [activeTok, text]);

  // keyboard: Esc closes, ←/→ move between words
  const wordPositions = useMemo(() => {
    const out: Pos[] = [];
    text?.paragraphs.forEach((para, p) => para.forEach((sent, s) => sent.forEach((t, ti) => t.w && out.push({ p, s, t: ti }))));
    return out;
  }, [text]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT") return;
      if (e.key === "Escape") setActive(null);
      if (!active) return;
      const i = wordPositions.findIndex((w) => w.p === active.p && w.s === active.s && w.t === active.t);
      if (e.key === "ArrowRight" && i < wordPositions.length - 1) setActive(wordPositions[i + 1]);
      if (e.key === "ArrowLeft" && i > 0) setActive(wordPositions[i - 1]);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [active, wordPositions]);

  const coverage = useMemo(() => {
    if (!text) return { known: 0, studying: 0 };
    let total = 0, k = 0, s = 0;
    for (const para of text.paragraphs) for (const sent of para) for (const t of sent) {
      if (!t.w || t.p === "PROPN") continue;
      total++;
      if (known.has(key(t))) k++;
      else if (studying.has(key(t))) s++;
    }
    return { known: total ? Math.round((100 * k) / total) : 0, studying: total ? Math.round((100 * s) / total) : 0 };
  }, [text, known, studying]);

  if (error) return <ErrorBox error={error} />;
  if (!text) return <Loading />;

  const say = (s: string, tag: string) => {
    setSpeaking(tag);
    speak(s, { rate: settings.tts_rate, voice: settings.tts_voice, onEnd: () => setSpeaking(null) });
  };
  const color = (t: Token): string | undefined => {
    if (!settings.color_genders || t.p !== "NOUN") return undefined;
    const g: Gender | undefined = t.pl ? "pl" : t.g;
    return g ? settings.gender_colors[g] : undefined;
  };

  return (
    <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-8">
      <article>
        <div className="text-sm text-zinc-500"><Link to="/biblioteca" className="hover:text-zinc-300">Biblioteca</Link></div>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <LevelBadge level={text.level} />
          <h1 className="text-2xl font-semibold">{text.title}</h1>
        </div>
        <p className="text-sm text-zinc-400">
          {text.author}{text.year ? ` · ${text.year}` : ""} · {text.license} · <a className="underline hover:text-zinc-200" href={text.source_url} target="_blank" rel="noreferrer">fuente</a>
        </p>
        {text.notes && <p className="mt-2 max-w-2xl text-xs text-zinc-500">{text.notes}</p>}
        {text.parts.length > 1 && (
          <div className="mt-3 flex items-center gap-2 text-sm">
            <span className="text-zinc-500">Parte</span>
            <select value={text.part} onChange={(e) => navigate(`/leer/${text.id}?part=${e.target.value}`)} className="max-w-md rounded-md border border-zinc-700 bg-zinc-800 px-2 py-1">
              {text.parts.map((t, i) => <option key={i} value={i}>{i + 1}. {t}</option>)}
            </select>
            <span className="text-zinc-500">de {text.parts.length}</span>
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-4 rounded-lg bg-zinc-900 px-4 py-3 text-sm">
          <div className="flex min-w-48 flex-1 items-center gap-2">
            <span className="text-zinc-400">Conocidas</span>
            <Bar value={coverage.known} />
            <span className="whitespace-nowrap">{coverage.known} %</span>
          </div>
          {coverage.studying > 0 && <span className="text-amber-300">+{coverage.studying} % en estudio</span>}
          <label className="flex items-center gap-2 text-zinc-400">
            <input type="checkbox" checked={settings.color_genders} onChange={(e) => update({ color_genders: e.target.checked })} /> color por género
          </label>
          <span className="flex gap-2 text-xs">
            <span style={{ color: settings.gender_colors.m }}>der</span>
            <span style={{ color: settings.gender_colors.f }}>die</span>
            <span style={{ color: settings.gender_colors.n }}>das</span>
            <span style={{ color: settings.gender_colors.pl }}>pl.</span>
          </span>
        </div>
        {!ttsAvailable() && <p className="mt-2 text-xs text-zinc-500">Tu navegador no tiene síntesis de voz.</p>}

        <div className={`mt-6 font-serif text-[1.3rem] leading-[1.9] text-zinc-100 ${text.verse ? "" : "text-pretty"}`}>
          {text.paragraphs.map((para, pi) => (
            <Fragment key={pi}>
              <div id={`p-${pi}`} className={`group relative mb-6 pl-9 transition ${from !== null && to !== null ? (pi >= from && pi < to ? "border-l-2 border-amber-500/60" : "opacity-40") : ""}`}>
                <button
                  className={`absolute left-0 top-1 rounded-md px-1.5 text-base transition ${speaking === `${pi}` ? "text-amber-400" : "text-zinc-600 hover:text-amber-400"}`}
                  title="Escuchar párrafo"
                  onClick={() => (speaking === `${pi}` ? (stopSpeaking(), setSpeaking(null)) : say(para.map(sentenceText).join(" "), `${pi}`))}
                >
                  {speaking === `${pi}` ? "■" : "▶"}
                </button>
                <p className={text.verse ? "whitespace-pre-wrap" : ""}>
                  {para.map((sent, si) => (
                    <span key={si} className={`reading-line ${speaking === `${pi}-${si}` || speaking === `${pi}` ? "speaking" : ""}`}>
                      {sent.map((t, ti) => {
                        if (!t.w) return <Fragment key={ti}>{t.t}{t.ws}</Fragment>;
                        const isActive = active?.p === pi && active.s === si && active.t === ti;
                        const sameSep = activeTok?.s && t.s === activeTok.s && active?.p === pi && active.s === si;
                        const isStudying = settings.highlight_studying && studying.has(key(t));
                        return (
                          <Fragment key={ti}>
                            <span
                              className={`word ${isActive || sameSep ? "active" : ""} ${isStudying ? "studying" : ""}`}
                              style={{ color: color(t) }}
                              onClick={() => setActive({ p: pi, s: si, t: ti })}
                            >
                              {t.t}
                            </span>
                            {t.ws}
                          </Fragment>
                        );
                      })}
                    </span>
                  ))}
                </p>
              </div>
              {text.illustrations.filter((il) => il.after_paragraph === pi).map((il) => (
                <figure key={il.file} className="mb-8 ml-9">
                  <img src={il.url} alt={il.caption} className="max-h-96 rounded-lg bg-white p-2" onError={(e) => ((e.target as HTMLElement).closest("figure")!.style.display = "none")} />
                  <figcaption className="mt-1 font-sans text-xs text-zinc-500">
                    {il.caption} · {il.credit} · {il.license} · <a className="underline" href={il.source_url} target="_blank" rel="noreferrer">Commons</a>
                  </figcaption>
                </figure>
              ))}
            </Fragment>
          ))}
        </div>

        <ReadingFooter text={text} from={from} to={to} daily={daily} onGo={(q) => navigate(`/leer/${text.id}?${q}`)} onDailyDone={() => navigate("/")} />
        {text.questions.length > 0 && <Questions questions={text.questions} />}
        <TutorChat
          label="Tutor de lectura"
          context={{ kind: "reading", passage: activeSentence ? `Frase: ${activeSentence}\n\nPárrafo: ${active ? text.paragraphs[active.p].map(sentenceText).join(" ") : ""}` : text.paragraphs.slice(from ?? 0, to ?? 4).map((p) => p.map(sentenceText).join(" ")).join("\n\n").slice(0, 3500) }}
          intro="¿Hay una frase que no entiendes? Pulsa en una palabra de esa frase y pregúntame: te ayudo a descifrarla paso a paso."
        />
        <p className="mt-10 text-xs text-zinc-600">Análisis: {text.nlp_model}. Pulsa una palabra para ver su significado · <Kbd>←</Kbd> <Kbd>→</Kbd> palabra anterior/siguiente · <Kbd>Esc</Kbd> cerrar.</p>
      </article>

      <aside className={`${active ? "fixed inset-x-0 bottom-0 z-40 max-h-[60vh] overflow-y-auto border-t border-zinc-800 bg-zinc-950 p-4" : "hidden"} lg:sticky lg:top-20 lg:block lg:max-h-[calc(100vh-6rem)] lg:self-start lg:overflow-y-auto lg:border-0 lg:bg-transparent lg:p-0`}>
        {activeTok ? (
          <WordPanel
            tok={activeTok}
            info={info}
            sentence={activeSentence}
            textId={text.id}
            isKnown={known.has(key(activeTok))}
            onClose={() => setActive(null)}
            onSpeak={(s) => say(s, active ? `${active.p}-${active.s}` : "x")}
            onKnown={async (k) => {
              const lemma = activeTok.s || activeTok.l || activeTok.t;
              await api.wordStatus(lemma, k ? "known" : null);
              setKnown((prev) => { const n = new Set(prev); if (k) n.add(lemma.toLowerCase()); else n.delete(lemma.toLowerCase()); return n; });
            }}
            onCard={(lemma) => setStudying((prev) => new Set(prev).add(lemma.toLowerCase()))}
          />
        ) : (
          <Card className="p-5 text-sm text-zinc-400">
            <p className="font-medium text-zinc-200">Lector interactivo</p>
            <ul className="mt-2 list-disc space-y-1 pl-4">
              <li>Pulsa cualquier palabra: verás su forma base, artículo, plural o formas del verbo y la traducción.</li>
              <li>Añádela a tus flashcards con la frase del texto como contexto.</li>
              <li>▶ lee el párrafo en voz alta (voz alemana del sistema).</li>
              <li>Las palabras <span className="underline decoration-amber-500 decoration-dotted underline-offset-4">subrayadas</span> ya están en tu repaso.</li>
            </ul>
          </Card>
        )}
      </aside>
    </div>
  );
}

function WordPanel({
  tok, info, sentence, textId, isKnown, onClose, onSpeak, onKnown, onCard,
}: {
  tok: Token; info: Lookup | null; sentence: string; textId: string; isKnown: boolean;
  onClose: () => void; onSpeak: (s: string) => void; onKnown: (k: boolean) => void; onCard: (lemma: string) => void;
}) {
  const { settings } = useSettings();
  const [es, setEs] = useState("");
  const [saved, setSaved] = useState<string | null>(null);
  const ai = useAiStatus();
  const [aiInfo, setAiInfo] = useState<Record<string, string | boolean | null> | null>(null);
  const [aiBusy, setAiBusy] = useState(false);
  const askAi = async () => {
    setAiBusy(true);
    try {
      const r = await api.aiLookup(tok.t, sentence);
      setAiInfo(r);
      if (r.es_context) setEs(String(r.es_context));
    } catch (e) {
      setAiInfo({ explanation: String(e) });
    } finally {
      setAiBusy(false);
    }
  };
  useEffect(() => {
    setSaved(null);
    setAiInfo(null);
    setEs(info ? info.es_context || info.es.slice(0, 3).join(", ") : "");
  }, [info]);

  const gender: Gender | null = info?.gender ?? tok.g ?? null;
  const isNoun = (info?.pos ?? "") === "noun" || tok.p === "NOUN";
  const isVerb = (info?.pos ?? "") === "verb" || tok.p === "VERB";
  const lemma = info?.lemma ?? tok.s ?? tok.l ?? tok.t;
  const aux = info?.auxiliary === "sein" ? "ist" : info?.auxiliary === "haben" ? "hat" : info?.auxiliary ? "hat/ist" : "";

  const addCard = async () => {
    const body: Record<string, unknown> = { es: es || undefined, lemma, context_de: sentence, text_id: textId };
    if (isNoun && gender) Object.assign(body, { kind: "noun", gender, plural: info?.plural || undefined });
    else if (isVerb) Object.assign(body, { kind: "verb", praeteritum: info?.praeteritum, partizip2: info?.partizip2, auxiliary: info?.auxiliary && ["haben", "sein", "haben/sein"].includes(info.auxiliary) ? info.auxiliary : undefined, separable: info?.separable });
    else Object.assign(body, { kind: "word" });
    if (!es) { setSaved("Escribe una traducción para la tarjeta."); return; }
    try {
      await api.createCard(body);
      setSaved("✓ Añadida a tus flashcards");
      onCard(lemma);
    } catch (e) {
      setSaved(String(e));
    }
  };

  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-xs text-zinc-500">«{tok.t}»{info?.ipa ? ` · ${info.ipa}` : ""}</div>
          <div className="mt-1 font-serif text-2xl" style={{ color: isNoun && gender && settings.color_genders ? settings.gender_colors[gender] : undefined }}>
            {isNoun && gender ? `${ARTICLE[gender]} ` : ""}{lemma}
          </div>
          {isNoun && info?.plural && <div className="text-sm text-zinc-400">Plural: die {info.plural}</div>}
          {tok.c && isNoun && <div className="text-xs text-zinc-500">Aquí: {({ Nom: "nominativo", Acc: "acusativo", Dat: "dativo", Gen: "genitivo" } as Record<string, string>)[tok.c] ?? tok.c}{tok.pl ? ", plural" : ""}</div>}
        </div>
        <button onClick={onClose} className="text-zinc-500 hover:text-zinc-200" title="Cerrar (Esc)">✕</button>
      </div>

      {isVerb && info && (info.praeteritum || info.partizip2) && (
        <div className="mt-3 rounded-lg bg-zinc-900 p-3 text-sm">
          <div className="font-serif">{lemma} – {info.praeteritum ?? "?"} – {aux} {info.partizip2 ?? "?"}</div>
          {info.separable && <div className="mt-1 text-xs text-amber-300">Verbo separable: el prefijo va al final de la frase.</div>}
        </div>
      )}

      {!info ? (
        <p className="mt-4 text-sm text-zinc-500">Buscando…</p>
      ) : (
        <div className="mt-4 space-y-3 text-sm">
          {info.es_context && (
            <div>
              <div className="text-xs uppercase tracking-wide text-amber-400">En este texto</div>
              <div className="text-base text-zinc-100">{info.es_context}</div>
            </div>
          )}
          {info.note && <p className="text-zinc-400">💡 {info.note}</p>}
          {info.es.length > 0 && (
            <div>
              <div className="text-xs uppercase tracking-wide text-zinc-500">Diccionario</div>
              <div className="text-zinc-200">{info.es.join(", ")}</div>
            </div>
          )}
          {info.gloss_de && <p className="text-zinc-400"><span className="text-zinc-500">DE:</span> {info.gloss_de}</p>}
          {info.example && <p className="font-serif italic text-zinc-400">«{info.example}»</p>}
          {!info.found && (
            <p className="text-zinc-500">
              No está en el diccionario{info.dictionary !== "full" ? " de inicio. Ejecuta `make dict` para instalar el diccionario completo (≈1 millón de entradas)." : "."}
            </p>
          )}
        </div>
      )}

      {aiInfo && (
        <div className="mt-3 rounded-lg border border-amber-900/60 bg-amber-950/20 p-3 text-sm">
          <div className="text-xs uppercase tracking-wide text-amber-400">IA en contexto</div>
          {aiInfo.lemma && <div className="font-serif">{aiInfo.gender ? `${ARTICLE[aiInfo.gender as Gender] ?? ""} ` : ""}{String(aiInfo.lemma)}{aiInfo.plural ? ` · Pl. ${aiInfo.plural}` : ""}{aiInfo.partizip2 ? ` · ${aiInfo.praeteritum ?? ""} – ${aiInfo.partizip2}` : ""}{aiInfo.preposition ? ` · ${aiInfo.preposition}` : ""}</div>}
          {aiInfo.es_context && <div className="text-zinc-100">{String(aiInfo.es_context)}</div>}
          {aiInfo.explanation && <div className="mt-1 text-zinc-400">{String(aiInfo.explanation)}</div>}
        </div>
      )}
      {ai?.available && !aiInfo && (
        <button onClick={askAi} disabled={aiBusy} className="mt-3 text-sm text-amber-400 hover:underline">{aiBusy ? "Preguntando…" : "✨ Preguntar a la IA por esta palabra en esta frase"}</button>
      )}

      <div className="mt-4 rounded-lg border border-zinc-800 p-3">
        <div className="text-xs text-zinc-500">Frase</div>
        <p className="mt-1 font-serif text-zinc-300">{sentence}</p>
      </div>

      <div className="mt-4 space-y-2">
        <label className="block text-xs text-zinc-500">Traducción para la tarjeta</label>
        <input value={es} onChange={(e) => setEs(e.target.value)} className="w-full rounded-md border border-zinc-700 bg-zinc-800 px-2.5 py-1.5 text-sm outline-none focus:border-amber-400" />
        <div className="flex flex-wrap gap-2">
          <Button onClick={addCard}>+ Flashcard</Button>
          <Button variant="subtle" onClick={() => onSpeak(lemma)} title="Escuchar palabra">🔊</Button>
          <Button variant="subtle" onClick={() => onSpeak(sentence)} title="Escuchar frase">🔊 frase</Button>
          <Button variant="ghost" onClick={() => onKnown(!isKnown)}>{isKnown ? "Quitar de conocidas" : "Ya la sé"}</Button>
        </div>
        {saved && <p className="text-sm text-emerald-400">{saved}</p>}
      </div>
    </Card>
  );
}

function Questions({ questions }: { questions: ReaderText["questions"] }) {
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const right = Object.entries(answers).filter(([i, a]) => questions[+i].answer === a).length;
  return (
    <Card className="mt-10 p-6">
      <h2 className="text-lg font-semibold">Comprensión</h2>
      <p className="text-sm text-zinc-500">{Object.keys(answers).length === questions.length ? `${right}/${questions.length} correctas` : "Responde sin volver a mirar el texto."}</p>
      <ol className="mt-4 space-y-5">
        {questions.map((q, i) => (
          <li key={i}>
            <p className="font-medium">{i + 1}. {q.q}</p>
            <div className="mt-2 grid gap-2">
              {q.options.map((o, k) => {
                const chosen = answers[i] === k;
                const show = answers[i] !== undefined;
                const style = show && k === q.answer ? "border-emerald-600 bg-emerald-950/40" : chosen ? "border-red-700 bg-red-950/30" : "border-zinc-700 hover:border-zinc-500";
                return (
                  <button key={k} disabled={show} onClick={() => setAnswers({ ...answers, [i]: k })} className={`rounded-lg border px-3 py-2 text-left text-sm ${style}`}>{o}</button>
                );
              })}
            </div>
            {answers[i] !== undefined && q.explanation && <p className="mt-2 text-sm text-zinc-400">{q.explanation}</p>}
          </li>
        ))}
      </ol>
    </Card>
  );
}

function ReadingFooter({ text, from, to, daily, onGo, onDailyDone }: {
  text: ReaderText; from: number | null; to: number | null; daily: boolean; onGo: (query: string) => void; onDailyDone: () => void;
}) {
  const [saved, setSaved] = useState<string | null>(null);
  const lastPart = text.part >= text.parts.length - 1;
  const finishFragment = async () => {
    await api.readingProgress({ text_id: text.id, part: text.part, paragraph: to ?? text.paragraphs.length, finished: lastPart && (to ?? 0) >= text.paragraphs.length, daily });
    if (daily) onDailyDone();
    else setSaved("✓ Guardado");
  };
  const finishPart = async () => {
    await api.readingProgress({ text_id: text.id, part: lastPart ? text.part : text.part + 1, paragraph: 0, finished: lastPart });
    if (lastPart) setSaved("✓ Texto terminado. ¡Bien hecho!");
    else onGo(`part=${text.part + 1}`);
  };
  return (
    <div className="mt-8 flex flex-wrap items-center gap-3 border-t border-zinc-900 pt-6 font-sans">
      {from !== null && to !== null ? (
        <>
          <Button onClick={finishFragment}>✓ Terminar fragmento{daily ? " (sesión de hoy)" : ""}</Button>
          <Button variant="ghost" onClick={() => onGo(`part=${text.part}`)}>Ver la parte entera</Button>
        </>
      ) : (
        <>
          {text.part > 0 && <Button variant="ghost" onClick={() => onGo(`part=${text.part - 1}`)}>← Parte anterior</Button>}
          <Button onClick={finishPart}>{lastPart ? "✓ Marcar texto como leído" : "✓ Leída · siguiente parte →"}</Button>
        </>
      )}
      {saved && <span className="text-sm text-emerald-400">{saved}</span>}
      {text.position.finished ? <span className="text-sm text-zinc-500">Ya lo terminaste antes.</span> : null}
    </div>
  );
}
