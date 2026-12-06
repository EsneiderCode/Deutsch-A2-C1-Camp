// Web Speech API: free, local German voices from the operating system.

export function germanVoices(): SpeechSynthesisVoice[] {
  if (!("speechSynthesis" in window)) return [];
  return window.speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith("de"));
}

export function ttsAvailable(): boolean {
  return "speechSynthesis" in window;
}

export function speak(text: string, opts: { rate?: number; voice?: string | null; onEnd?: () => void } = {}) {
  if (!ttsAvailable()) return;
  const synth = window.speechSynthesis;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "de-DE";
  u.rate = opts.rate ?? 0.9;
  const voices = germanVoices();
  const voice = voices.find((v) => v.name === opts.voice) ?? voices.find((v) => v.lang === "de-DE") ?? voices[0];
  if (voice) u.voice = voice;
  if (opts.onEnd) {
    u.onend = opts.onEnd;
    u.onerror = opts.onEnd;
  }
  synth.speak(u);
}

export function stopSpeaking() {
  if (ttsAvailable()) window.speechSynthesis.cancel();
}
