"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Split = { n: number; accuracy: number; misses: string[] };
type Loo = { id: string; hidden: string[]; full_band: string; loo_band: string; full_score: number; loo_score: number };
type Report = {
  status?: string;
  passed?: boolean;
  claim?: string;
  claim_fa?: string;
  not_claimed?: string;
  not_claimed_fa?: string;
  checks?: Record<string, boolean>;
  splits?: Record<string, Split>;
  leave_one_out?: Loo[];
  rubric_agreement?: { agreement: number; role: string };
  resolved_pmids?: number;
  accessions?: string[];
};

export default function ValidationPage() {
  const { lang, t } = useI18n();
  const [report, setReport] = useState<Report | null>(null);

  useEffect(() => {
    api<Report>("/validation").then(setReport).catch(() => setReport({ status: "not_generated", passed: false }));
  }, []);

  if (!report) {
    return <p>{t("در حال خواندن رکورد بلوغ.", "Reading the readiness record.")}</p>;
  }

  return (
    <div className="stack">
      <header>
        <p className="kicker">TRL 5</p>
        <h1>{t("بلوغ ۵ زیرسیستم نرم‌افزار.", "TRL 5 of the software subsystem.")}</h1>
        <p className="lede">
          {report.status === "not_generated"
            ? t("رکورد هنوز نوشته نشده است. python scripts/validate_trl5.py را اجرا کنید.", "The record has not been written. Run python scripts/validate_trl5.py.")
            : lang === "fa"
              ? report.claim_fa
              : report.claim}
        </p>
      </header>
      {report.status !== "not_generated" ? (
        <>
          <p className="stat">
            <b>{report.passed ? t("گیت‌ها گذشت", "Gates passed") : t("گیت‌ها نگذشت", "Gates did not pass")}</b>
            <span>{lang === "fa" ? report.not_claimed_fa : report.not_claimed}</span>
          </p>
          <section className="grid-3">
            {Object.entries(report.checks || {}).map(([name, ok]) => (
              <article className="panel" key={name}>
                <strong>{ok ? t("قبول", "Pass") : t("رد", "Fail")}</strong>
                <div className="note mono">{name}</div>
              </article>
            ))}
          </section>
          <h2>{t("باندهای از پیش مشخص", "Pre-specified bands")}</h2>
          <ul>
            {Object.entries(report.splits || {}).map(([name, split]) => (
              <li key={name}>
                {name}: {split.accuracy} / {split.n}
                {split.misses.length ? ` · ${split.misses.join(", ")}` : ""}
              </li>
            ))}
          </ul>
          <h2>{t("حذف یک یال پیشین", "Leave one prior edge out")}</h2>
          <table>
            <thead>
              <tr>
                <th>{t("مورد", "Case")}</th>
                <th>{t("یال پنهان", "Hidden edge")}</th>
                <th>{t("کامل", "Full")}</th>
                <th>{t("بعد از حذف", "After hiding")}</th>
              </tr>
            </thead>
            <tbody>
              {(report.leave_one_out || []).map((row) => (
                <tr key={row.id}>
                  <td className="mono">{row.id}</td>
                  <td>{row.hidden.join(", ")}</td>
                  <td>
                    {row.full_score} {row.full_band}
                  </td>
                  <td>
                    {row.loo_score} {row.loo_band}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="note">
            {t("دسترسی‌های دانلودشده", "Downloaded accessions")}: {(report.accessions || []).join(", ") || "—"}. PMID {report.resolved_pmids ?? 0}.{" "}
            {report.rubric_agreement
              ? `${t("سازگاری برچسب مصنوعی", "Synthetic label agreement")} ${report.rubric_agreement.agreement}. ${report.rubric_agreement.role}`
              : ""}
          </p>
        </>
      ) : null}
    </div>
  );
}
