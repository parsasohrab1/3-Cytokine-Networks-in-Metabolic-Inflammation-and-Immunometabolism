"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

type Lang = "fa" | "en";

type I18nValue = {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (fa: string, en: string) => string;
};

const I18nContext = createContext<I18nValue>({
  lang: "fa",
  setLang: () => undefined,
  t: (fa) => fa,
});

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("fa");

  useEffect(() => {
    const saved = localStorage.getItem("immunomet-lang");
    if (saved === "en" || saved === "fa") setLangState(saved);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "fa" ? "rtl" : "ltr";
    localStorage.setItem("immunomet-lang", lang);
  }, [lang]);

  const t = useCallback((fa: string, en: string) => (lang === "fa" ? fa : en), [lang]);
  const value = useMemo<I18nValue>(() => ({ lang, setLang: setLangState, t }), [lang, t]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  return useContext(I18nContext);
}
