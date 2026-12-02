"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Board = {
  locked: number;
  by_tissue: Record<string, number>;
  by_band: Record<string, number>;
  mean_concordance: number | null;
  mean_fit: number | null;
  low_concordance: number;
};

type Kpi = {
  prospective: {
    target_preregistrations_6_months: number;
    target_pharma_contracts: number;
    locked_non_example: number;
    note_en: string;
    note_fa: string;
  };
};

export default function LicensePage() {
  const { lang, t } = useI18n();
  const [board, setBoard] = useState<Board | null>(null);
  const [kpi, setKpi] = useState<Kpi | null>(null);

  useEffect(() => {
    api<Board>("/publisher").then(setBoard).catch(() => setBoard(null));
    api<Kpi>("/kpi").then(setKpi).catch(() => setKpi(null));
  }, []);

  return (
    <div className="stack">
      <header>
        <p className="kicker">Publisher API · Pharma license</p>
        <h1>{t("سه مسیر درآمد، یک دفتر.", "Three revenue paths, one ledger.")}</h1>
        <p className="lede">
          {t(
            "اشتراک آزمایشگاهی برای دفتر و امتیاز SI-3، لایسنس داده‌ای برای داروسازی متابولیک، و API ناشر برای همین نمای تجمعی.",
            "A lab subscription for the ledger and the SI-3 score, a data license for metabolic pharma, and a publisher API for this aggregate view."
          )}
        </p>
      </header>
      <section className="grid-3">
        <article className="panel">
          <h2>{t("اشتراک آکادمیک", "Academic subscription")}</h2>
          <p>{t("ثبت، قفل، اصلاحیه، و امتیاز دامنه SI-3.", "Registration, lock, amendment, and the SI-3 scope score.")}</p>
        </article>
        <article className="panel">
          <h2>{t("لایسنس داده‌ای", "Data license")}</h2>
          <p>{t("دسترسی سازمانی به پیشین نسخه‌دار و دفتر قفل‌شده، بدون ماتریس خام اهداکننده.", "Organizational access to the versioned prior and the locked ledger, without donor matrices.")}</p>
        </article>
        <article className="panel">
          <h2>{t("قرارداد ناشر", "Publisher contract")}</h2>
          <p>{t("نمای تجمعی بافت، باند، و ثبت‌های کم‌هم‌خوان برای ویراستار SI-3.", "Aggregate tissue, band, and low-concordance counts for an SI-3 editor.")}</p>
        </article>
      </section>
      {kpi ? <p className="note">{lang === "fa" ? kpi.prospective.note_fa : kpi.prospective.note_en}</p> : null}
      {board ? (
        <article className="panel">
          <p>
            {t("قفل‌شده", "Locked")}: {board.locked}
          </p>
          <p>
            {t("میانگین هم‌خوانی", "Mean concordance")}: {board.mean_concordance ?? "—"} · {t("میانگین SI-3", "Mean SI-3")}: {board.mean_fit ?? "—"}
          </p>
          <p>
            {t("هم‌خوانی زیر ۴۰", "Concordance under 40")}: {board.low_concordance}
          </p>
          <p className="mono">{JSON.stringify(board.by_tissue)} {JSON.stringify(board.by_band)}</p>
        </article>
      ) : (
        <p>{t("نمای ناشر در دسترس نیست.", "The publisher view is not reachable.")}</p>
      )}
    </div>
  );
}
