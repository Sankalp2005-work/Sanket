import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

type Locale = "hi" | "en";
const LOCALE_KEY = "sanket.locale";

interface LocaleSettings {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (hindi: string, english: string) => string;
}

const LocaleContext = createContext<LocaleSettings | null>(null);

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>(() => {
    try {
      return localStorage.getItem(LOCALE_KEY) === "en" ? "en" : "hi";
    } catch {
      return "hi";
    }
  });

  useEffect(() => {
    document.documentElement.lang = locale;
    try {
      localStorage.setItem(LOCALE_KEY, locale);
    } catch {
      // The selection remains usable for this visit when storage is unavailable.
    }
  }, [locale]);

  const value = useMemo<LocaleSettings>(() => ({
    locale,
    setLocale,
    t: (hindi, english) => locale === "hi" ? hindi : english,
  }), [locale]);

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export function useLocale() {
  const settings = useContext(LocaleContext);
  if (!settings) throw new Error("LocaleProvider is missing");
  return settings;
}
