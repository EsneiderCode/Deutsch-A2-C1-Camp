// Thin typed wrapper around the FastAPI backend.

export type Level = "A1" | "A2" | "B1" | "B2" | "C1";
export type Gender = "m" | "f" | "n" | "pl";
export type Grade = "again" | "hard" | "good" | "easy";

export interface LessonSummary {
  id: string;
  title: string;
  summary: string;
  views: string[];
  exercises_total: number;
  exercises_solved: number;
  completed: boolean;
}
export interface ModuleSummary {
  id: string;
  title: string;
  level: Level;
  description: string;
  lessons: LessonSummary[];
  done: number;
  total: number;
}
export interface RoadmapLevel {
  level: Level;
  title: string;
  goal: string;
  exam: string;
  planned: string[];
  modules: ModuleSummary[];
}
export interface SkillScore {
  skill: string;
  name: string;
  correct: number;
  total: number;
  pct: number;
  weak: boolean;
  lessons: string[];
}
export interface DiagnosticResult {
  score: number;
  total: number;
  pct: number;
  skills: SkillScore[];
  plan: { lesson_id: string | null; title: string; module_id: string | null; reason: string }[];
  review: { id: string; prompt: string; text: string | null; given: string | null; correct: string; explanation: string }[];
  ts?: string;
}
export interface Exercise {
  id: string;
  type: "gap" | "choice" | "order" | "transform";
  prompt: string;
  hint?: string | null;
  text?: string | null;
  options?: string[];
  tokens?: string[];
  source?: string;
  gaps?: number;
}
export interface CardView {
  id: string;
  deck: string;
  kind: string;
  front: string;
  back: string;
  gender: Gender | null;
  lemma: string | null;
  origin: string;
  context_de: string | null;
  text_id: string | null;
  in_srs?: boolean;
  due?: string | null;
  interval?: number | null;
}
export interface Redemittel {
  de: string;
  es: string;
  situation: string;
  tone: "formal" | "neutral" | "informal";
}
export interface LessonProgress {
  views: string[];
  solved: string[];
  exercises_total: number;
  exercises_solved: number;
  completed: boolean;
}
export interface Lesson {
  id: string;
  title: string;
  level: Level;
  summary: string;
  module: { id: string; title: string };
  prev: string | null;
  next: string | null;
  grammar_md: string;
  cheatsheet_md: string;
  exercises: Exercise[];
  cards: CardView[];
  redemittel: Redemittel[];
  progress: LessonProgress;
}
export interface CheckResult {
  correct: boolean;
  feedback: string;
  expected: string[];
  explanation: string;
  details: { gap: number; given: string; correct: boolean; expected: string; hint: string | null }[];
  progress: LessonProgress;
}
export interface Token {
  t: string;
  ws: string;
  w?: 1;
  l?: string;
  p?: string;
  g?: Gender;
  pl?: 1;
  c?: string;
  s?: string;
}
export interface Illustration {
  file: string;
  url: string;
  caption: string;
  credit: string;
  license: string;
  source_url: string;
  after_paragraph: number;
}
export interface Coverage {
  words: number;
  unique: number;
  known_pct: number;
  studying_pct: number;
}
export interface LibraryItem extends Coverage {
  id: string;
  title: string;
  author: string;
  level: Level;
  kind: string;
  description: string;
  license: string;
  cover: string | null;
  illustrated: boolean;
  origin: "content" | "user";
  parts: number;
}
export interface Source {
  name: string;
  url: string;
  levels: Level[];
  license: string;
  illustrated: boolean;
  usage: "included" | "link-only" | "dictionary" | "import" | "purchase";
  notes: string;
}
export interface ReaderText {
  id: string;
  title: string;
  author: string;
  level: Level;
  kind: string;
  year: number | null;
  license: string;
  source_url: string;
  notes: string | null;
  verse: boolean;
  paragraphs: Token[][][];
  illustrations: Illustration[];
  questions: { q: string; options: string[]; answer: number; explanation?: string | null }[];
  known: string[];
  ignored: string[];
  studying: string[];
  coverage: Coverage;
  nlp_model: string;
  part: number;
  parts: string[];
  origin: "content" | "user";
  position: { part: number; paragraph: number; finished: number };
}
export interface Lookup {
  word: string;
  lemma: string;
  pos: string | null;
  gender: Gender | null;
  plural: string | null;
  praeteritum: string | null;
  partizip2: string | null;
  auxiliary: string | null;
  separable: boolean;
  es_context: string | null;
  es: string[];
  gloss_de: string | null;
  example: string | null;
  ipa: string | null;
  note: string | null;
  dictionary: "full" | "starter" | "none";
  found: boolean;
}
export interface DueCard extends CardView {
  intervals: Record<Grade, number>;
  is_new: boolean;
}
export interface SrsStats {
  total: number;
  due: number;
  new: number;
  mature: number;
}
export interface DailyPlan {
  date: string;
  level: Level;
  cards: { due: number; done: boolean };
  drill: { lesson_id: string | null; lesson_title: string | null; reason: string | null; exercises: (Exercise & { lesson_id: string })[]; done: boolean };
  reading: { text_id: string; title: string; level: Level; part: number; part_title: string; from: number; to: number; words: number; preview: string; done: boolean } | null;
  minutes: number;
  complete: boolean;
}
export interface History {
  days: { day: string; total: number; kinds: Record<string, number> }[];
  streak: number;
  best_streak: number;
  active_days: number;
  totals: Record<string, number>;
  diagnostics: { ts: string; score: number; total: number; pct: number }[];
  srs: SrsStats;
  writing_errors: { rule_id: string; rule: string; n: number }[];
}
export interface WritingTask {
  id: string;
  level: Level;
  kind: string;
  title: string;
  situation: string;
  points: string[];
  min_words: number;
  max_words: number;
  redemittel: string[];
  data: string | null;
  best_score: number | null;
}
export interface WritingError {
  original: string;
  correction: string;
  rule_id: string;
  rule: string;
  explanation: string;
}
export interface WritingResult {
  score: number;
  cefr_estimate: string;
  summary: string;
  task_fulfilment?: string;
  errors: WritingError[];
  corrected_text: string;
  improved_text: string;
  useful_phrases: string[];
  new_cards?: CardView[];
  submission_id?: number;
}
export interface ChatMsg {
  role: "user" | "assistant";
  content: string;
}
export type TutorContext =
  | { kind: "exercise"; lesson_id: string; exercise_id: string; student_answer?: string }
  | { kind: "writing"; task_id?: string; draft: string }
  | { kind: "reading"; passage: string }
  | { kind: "lesson"; lesson_id: string };

export interface Settings {
  gender_colors: Record<Gender, string>;
  color_genders: boolean;
  highlight_studying: boolean;
  tts_rate: number;
  tts_voice: string | null;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    ...init,
    headers: init?.body instanceof FormData ? init.headers : { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!r.ok) {
    let msg = `${r.status}`;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {
      /* not json */
    }
    throw new Error(msg);
  }
  return r.json() as Promise<T>;
}
const post = <T,>(path: string, body?: unknown) => req<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  health: () => req<{ ok: boolean; nlp: string; dictionary: string }>("/api/health"),
  roadmap: () => req<{ levels: RoadmapLevel[]; diagnostic: DiagnosticResult | null }>("/api/roadmap"),
  lesson: (id: string) => req<Lesson>(`/api/lessons/${id}`),
  check: (lessonId: string, exId: string, answer: string | number | string[]) =>
    post<CheckResult>(`/api/lessons/${lessonId}/exercises/${exId}/check`, { answer }),
  markView: (lessonId: string, view: string) => post<LessonProgress>(`/api/lessons/${lessonId}/views/${view}`),
  addLessonCards: (lessonId: string) => post<{ added: number; total: number }>(`/api/lessons/${lessonId}/cards/add-all`),
  diagnostic: (id: string) =>
    req<{ id: string; title: string; intro: string; questions: { id: string; skill: string; prompt: string; text: string | null; options: string[] }[]; latest: DiagnosticResult | null }>(
      `/api/diagnostic/${id}`,
    ),
  submitDiagnostic: (id: string, answers: Record<string, number>) => post<DiagnosticResult>(`/api/diagnostic/${id}`, { answers }),
  library: () => req<{ texts: LibraryItem[]; sources: Source[] }>("/api/library"),
  text: (id: string, part = 0) => req<ReaderText>(`/api/library/${id}?part=${part}`),
  lookup: (p: { word: string; lemma?: string; pos?: string; sep?: string; text_id?: string }) => {
    const q = new URLSearchParams(Object.entries(p).filter(([, v]) => v) as [string, string][]);
    return req<Lookup>(`/api/lookup?${q}`);
  },
  wordStatus: (lemma: string, status: "known" | "ignored" | null) => post<{ ok: boolean }>("/api/words/status", { lemma, status }),
  createCard: (body: Record<string, unknown>) => post<CardView>("/api/cards", body),
  cards: (deck?: string) => req<{ cards: CardView[]; stats: SrsStats; decks: Record<string, string> }>(`/api/cards${deck ? `?deck=${deck}` : ""}`),
  addToSrs: (id: string) => post<{ added: boolean }>(`/api/cards/${id}/srs`),
  removeFromSrs: (id: string) => req<{ ok: boolean }>(`/api/cards/${id}/srs`, { method: "DELETE" }),
  deleteCard: (id: string) => req<{ ok: boolean }>(`/api/cards/${id}`, { method: "DELETE" }),
  due: () => req<{ cards: DueCard[]; stats: SrsStats }>("/api/review/due"),
  review: (id: string, grade: Grade) => post<{ interval: number; stats: SrsStats }>(`/api/review/${id}`, { grade }),
  stats: () => req<{ srs: SrsStats; streak: number; activity: { day: string; n: number }[] }>("/api/stats"),
  importAnki: (file: File, deck: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("deck", deck);
    return req<{ imported: number; skipped: number }>("/api/anki/import", { method: "POST", body: fd });
  },
  daily: () => req<DailyPlan>("/api/daily"),
  dailyStep: (step: "cards" | "drill" | "reading", data: Record<string, unknown> = {}) => post<DailyPlan>(`/api/daily/${step}`, { data }),
  history: () => req<History>("/api/history"),
  readingProgress: (body: { text_id: string; part: number; paragraph: number; finished?: boolean; daily?: boolean }) =>
    post<{ part: number; paragraph: number; finished: number }>("/api/reading/progress", body),
  importBook: (file: File, meta: { title: string; author: string; level: string }) => {
    const fd = new FormData();
    fd.append("file", file);
    Object.entries(meta).forEach(([k, v]) => fd.append(k, v));
    return req<{ id: string; title: string; parts: number }>("/api/library/import", { method: "POST", body: fd });
  },
  deleteBook: (id: string) => req<{ ok: boolean }>(`/api/library/${id}`, { method: "DELETE" }),
  generateText: (body: { level: string; topic: string; words: string[] }) => post<{ id: string; title: string }>("/api/library/generate", body),
  aiStatus: () => req<{ available: boolean; provider: string | null }>("/api/ai/status"),
  aiLookup: (word: string, sentence: string) => post<Record<string, string | boolean | null>>("/api/lookup/ai", { word, sentence }),
  writingTasks: () => req<{ tasks: WritingTask[]; ai: { available: boolean; provider: string | null }; history: { id: number; task_id: string | null; score: number | null; ts: string; preview: string }[] }>("/api/writing/tasks"),
  correctWriting: (body: { text: string; task_id?: string; level?: string }) => post<WritingResult>("/api/writing/correct", body),
  writingSubmission: (id: number) => req<{ id: number; task_id: string | null; text: string; ts: string; result: WritingResult }>(`/api/writing/submissions/${id}`),
  tutor: (context: TutorContext, messages: ChatMsg[]) => post<{ reply: string }>("/api/tutor", { context, messages }),
  settings: () => req<Settings>("/api/settings"),
  saveSettings: (s: Partial<Settings>) => req<Settings>("/api/settings", { method: "PUT", body: JSON.stringify(s) }),
};

export const ARTICLE: Record<Gender, string> = { m: "der", f: "die", n: "das", pl: "die" };
