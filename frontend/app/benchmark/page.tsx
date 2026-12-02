"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type CaseRow = {
  id: string;
  expected_band: string;
  band: string;
  concordance: number;
  expected_status: string | null;
  statuses: string[];
  pass: boolean;
};

type Report = {
  accuracy: number;
  passes_acceptance: boolean;
  what_this_measures_en: string;
  what_this_measures_fa: string;
  cases: CaseRow[];
};

export default function BenchmarkPage() {
  const { lang, t } = useI18n();
  const [report, setReport] = useState<Report | null>(null);

  useEffect(() => {
    api<Report>("/benchmark").then(setReport).catch(() => setReport(null));
  }, []);

  return (
    <div className="stack">
      <header>
        <p className="kicker">Reproducibility checker</p>
        <h1>{t("این عدد دقت آینده‌نگر نیست.", "This number is not prospective accuracy.")}</h1>
        <p className="lede">
          {report ? (lang === "fa" ? report.what_this_measures_fa : report.what_this_measures_en) : t("سنجش در دسترس نیست.", "The benchmark is not reachable.")}
        </p>
      </header>
      {report ? (
        <>
          <p className="stat">
            <b>{Math.round(report.accuracy * 100)}%</b>
            <span>{report.passes_acceptance ? t("آستانه پذیرش برآورده شد", "Acceptance gate passed") : t("آستانه پذیرش برآورده نشد", "Acceptance gate failed")}</span>
          </p>
          <table>
            <thead>
              <tr>
                <th>{t("مورد", "Case")}</th>
                <th>{t("انتظار", "Expected")}</th>
                <th>{t("نتیجه", "Result")}</th>
                <th>{t("وضعیت یال", "Edge status")}</th>
              </tr>
            </thead>
            <tbody>
              {report.cases.map((row) => (
                <tr key={row.id}>
                  <td className="mono">{row.id}</td>
                  <td>{row.expected_band}</td>
                  <td>
                    <span className={`pill ${row.band}`}>{row.concordance}</span> {row.pass ? t("قبول", "pass") : t("رد", "fail")}
                  </td>
                  <td>{row.statuses.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      <p className="note">
        {t(
          "بازتولید یک ثبت قفل‌شده در صفحه همان شناسه است: هش بدنه، تصویر پیشین، نسخه موتور و هش نتیجه باید یکی بماند.",
          "Reproduction of a locked record lives on that record's page: body hash, prior snapshot, engine version, and result hash must agree."
        )}
      </p>
    </div>
  );
}
