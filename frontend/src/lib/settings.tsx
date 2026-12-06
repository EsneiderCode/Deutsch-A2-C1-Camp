import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, type Settings } from "./api";

const DEFAULTS: Settings = {
  gender_colors: { m: "#60a5fa", f: "#f87171", n: "#4ade80", pl: "#c084fc" },
  color_genders: true,
  highlight_studying: true,
  tts_rate: 0.9,
  tts_voice: null,
};

const Ctx = createContext<{ settings: Settings; update: (s: Partial<Settings>) => void }>({
  settings: DEFAULTS,
  update: () => {},
});

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(DEFAULTS);
  useEffect(() => {
    api.settings().then(setSettings).catch(() => {});
  }, []);
  const update = useCallback((s: Partial<Settings>) => {
    setSettings((prev) => ({ ...prev, ...s }));
    api.saveSettings(s).then(setSettings).catch(() => {});
  }, []);
  return <Ctx.Provider value={{ settings, update }}>{children}</Ctx.Provider>;
}

export const useSettings = () => useContext(Ctx);
