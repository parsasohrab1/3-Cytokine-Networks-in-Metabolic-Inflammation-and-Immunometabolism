export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8092";

export function apiKey(): string {
  if (typeof window === "undefined") return "imn_demo_dev";
  return localStorage.getItem("immunomet-key") || "imn_demo_dev";
}

export function setApiKey(value: string) {
  localStorage.setItem("immunomet-key", value.trim() || "imn_demo_dev");
}

export function messageOf(data: unknown): string {
  if (!data || typeof data !== "object") return "";
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => (item && typeof item === "object" && "msg" in item ? String(item.msg) : ""))
      .filter(Boolean)
      .join(" ");
  }
  return "";
}

const KNOWN: Record<string, { fa: string; en: string }> = {
  "X-API-Key header is required": { fa: "کلید API لازم است.", en: "An API key is required." },
  "unknown API key": { fa: "کلید API شناخته نشد.", en: "Unknown API key." },
  "a title is required before lock": { fa: "پیش از قفل، عنوان لازم است.", en: "A title is required before lock." },
  "the hypothesis must be at least 40 characters before lock": {
    fa: "فرضیه پیش از قفل باید دست‌کم ۴۰ نویسه باشد.",
    en: "The hypothesis must be at least 40 characters before lock.",
  },
  "a primary endpoint is required before lock": {
    fa: "پیش از قفل، پیامد اصلی لازم است.",
    en: "A primary endpoint is required before lock.",
  },
  "a contrast is required before lock": { fa: "پیش از قفل، مقایسه لازم است.", en: "A contrast is required before lock." },
  "at least one omics layer must be declared before lock": {
    fa: "پیش از قفل، دست‌کم یک لایه اومیکس را اعلام کنید.",
    en: "At least one omics layer must be declared before lock.",
  },
  "consent is required before a hypothesis can be stored": {
    fa: "بدون رضایت، فرضیه ذخیره نمی‌شود.",
    en: "Consent is required before a hypothesis can be stored.",
  },
  "hypothesis not found": { fa: "فرضیه پیدا نشد.", en: "Hypothesis not found." },
  "only the registering key can change this hypothesis": {
    fa: "فقط کلید ثبت‌کننده می‌تواند این فرضیه را تغییر دهد.",
    en: "Only the registering key can change this hypothesis.",
  },
};

export function translateError(message: string, lang: "fa" | "en"): string {
  if (message.startsWith("unknown symbol:")) {
    const name = message.slice("unknown symbol:".length).trim();
    return lang === "fa" ? `نماد ناشناخته: ${name}` : message;
  }
  const known = KNOWN[message];
  if (known) return known[lang];
  return message;
}

export async function api<T>(path: string, options: RequestInit = {}, auth = false): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (auth) headers.set("X-API-Key", apiKey());
  const response = await fetch(`${API_URL}${path}`, { ...options, headers });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) throw new Error(messageOf(data) || response.statusText);
  return data as T;
}
