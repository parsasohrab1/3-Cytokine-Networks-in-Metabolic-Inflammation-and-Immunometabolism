"use client";

import { Builder } from "../../components/Builder";
import { useI18n } from "../../lib/i18n";

export default function BuildPage() {
  const { t } = useI18n();
  return (
    <div className="stack">
      <header>
        <p className="kicker">Network Hypothesis Builder</p>
        <h1>{t("گراف را بسازید، بعد قفل کنید.", "Draw the graph, then lock it.")}</h1>
        <p className="lede">
          {t(
            "اعتبارسنجی اولیه فرضیه را عوض نمی‌کند. جدول یال منبع توضیح است. اگر مدل زبانی روشن باشد، فقط همان جدول را بازنویسی می‌کند.",
            "The initial screen does not rewrite the hypothesis. The edge table is the explanation. If a language model is configured, it may only paraphrase that table."
          )}
        </p>
      </header>
      <Builder />
    </div>
  );
}
