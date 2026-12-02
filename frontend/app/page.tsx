"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useI18n } from "../lib/i18n";

type Health = { services: Record<string, string>; model: string };
type Bench = { accuracy: number; passes_acceptance: boolean };

export default function HomePage() {
  const { t } = useI18n();
  const [health, setHealth] = useState<Health | null>(null);
  const [count, setCount] = useState<number | null>(null);
  const [accuracy, setAccuracy] = useState<number | null>(null);

  useEffect(() => {
    api<Health>("/health").then(setHealth).catch(() => setHealth(null));
    api<{ hypotheses: unknown[] }>("/hypotheses").then((data) => setCount(data.hypotheses.length)).catch(() => setCount(null));
    api<Bench>("/benchmark").then((data) => setAccuracy(data.accuracy)).catch(() => setAccuracy(null));
  }, []);

  return (
    <div className="stack">
      <section className="hero">
        <div>
          <p className="kicker">SI-3 · Adipose · Liver · Pancreas</p>
          <h1>{t("فرضیه شبکه را پیش از آزمایش گران قفل کنید.", "Lock the network hypothesis before the expensive experiment.")}</h1>
          <p className="lede">
            {t(
              "ImmunoMetaboNet یک فرضیه سیتوکین–متابولیت را در چربی، کبد یا پانکراس ثبت می‌کند و همان گراف را با یک پیشین نسخه‌دار، نه با یک نمره پنهان، می‌سنجد.",
              "ImmunoMetaboNet registers a cytokine–metabolite hypothesis in adipose, liver, or pancreas and screens that graph against a versioned prior, not a hidden grade."
            )}
          </p>
          <div className="actions">
            <Link className="button" href="/build">
              {t("ساخت فرضیه", "Build a hypothesis")}
            </Link>
            <Link className="button secondary" href="/registry">
              {t("دفتر ثبت", "Open the registry")}
            </Link>
          </div>
        </div>
        <aside className="panel">
          <p className="kicker">{t("وضعیت سرویس", "Service status")}</p>
          {health ? (
            <ul>
              <li>Neo4j: {health.services.neo4j}</li>
              <li>Vector: {health.services.weaviate}</li>
              <li>Cache: {health.services.redis}</li>
              <li>Queue: {health.services.queue}</li>
              <li>LLM: {health.services.llm}</li>
              <li className="mono">{health.model}</li>
            </ul>
          ) : (
            <p>{t("API در دسترس نیست. uvicorn را روی درگاه ۸۰۹۲ روشن کنید.", "The API is not reachable. Start uvicorn on port 8092.")}</p>
          )}
        </aside>
      </section>

      <section className="grid-3">
        <article className="panel stat">
          <b>{accuracy === null ? "—" : `${Math.round(accuracy * 100)}%`}</b>
          <span>{t("بازیابی فرضیه‌های ثابت در پیشین", "Fixed hypotheses recovered by the prior")}</span>
        </article>
        <article className="panel stat">
          <b>{count === null ? "—" : count}</b>
          <span>{t("پرونده قابل مشاهده در دفتر", "Records visible in the registry")}</span>
        </article>
        <article className="panel stat">
          <b>50</b>
          <span>{t("هدف پیش‌نگر در شش ماه؛ هدف تجاری، نه سنجش این مخزن", "Six-month pre-registration target; a commercial goal, not a score of this repository")}</span>
        </article>
      </section>

      <section className="modules">
        <h2>{t("پنج ماژول", "Five modules")}</h2>
        {[
          ["01", t("تلفیق چنداومیکی", "Multi-omics integrator"), t("GEO، ArrayExpress، MetaboLights و PRIDE با قاعده پوشش، نه فراخوان افتراقی.", "GEO, ArrayExpress, MetaboLights, and PRIDE as coverage, not differential calls.")],
          ["02", t("سازنده فرضیه", "Hypothesis builder"), t("گراف سیتوکین–متابولیت با کشیدن یا لمس.", "A cytokine–metabolite graph by drag or press.")],
          ["03", t("ثبت پیش‌نگر", "Pre-registration"), t("شناسه IMN، نسخه، و هش پیش از دیدن نتیجه تازه.", "An IMN id, a version, and a hash before any new result.")],
          ["04", t("امتیاز SI-3", "SI-3 fit"), t("شبکه، بافت متابولیک، اتصال متابولیت، و دقت ثبت.", "Network, metabolic tissue, metabolite coupling, and registration rigor.")],
          ["05", t("بازتولید", "Reproducibility"), t("همان بدنه، همان تصویر پیشین، همان هش نتیجه.", "The same body, the same prior snapshot, the same result hash.")],
        ].map(([num, title, body]) => (
          <article className="module" key={num}>
            <span className="num">{num}</span>
            <div>
              <h3>{title}</h3>
              <p>{body}</p>
            </div>
          </article>
        ))}
      </section>
      <p className="note">
        {t(
          "بدون Docker، پایگاه SQLite و گراف داخل حافظه کار می‌کند. Neo4j، Weaviate، Redis و Celery با docker compose وصل می‌شوند. عدد صفحه سنجش دقت آینده‌نگر نیست. رکورد بلوغ ۵ در صفحه بلوغ است.",
          "Without Docker the app uses SQLite and an in-memory graph. Neo4j, Weaviate, Redis, and Celery attach through docker compose. The benchmark figure is not prospective accuracy. The TRL 5 record is on the readiness page."
        )}{" "}
        <Link href="/validation">{t("رکورد بلوغ", "Readiness record")}</Link>
      </p>
    </div>
  );
}
