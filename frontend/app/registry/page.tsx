"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, apiKey } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Card = {
  id: string;
  title: string;
  tissue: string;
  species: string;
  status: string;
  example: boolean;
  concordance: number | null;
  band: string | null;
  fit: number | null;
  investigator_alias: string;
};

export default function RegistryPage() {
  const { t } = useI18n();
  const [rows, setRows] = useState<Card[]>([]);

  useEffect(() => {
    const headers: Record<string, string> = {};
    const key = apiKey();
    if (key) headers["X-API-Key"] = key;
    api<{ hypotheses: Card[] }>("/hypotheses", { headers }).then((data) => setRows(data.hypotheses)).catch(() => setRows([]));
  }, []);

  return (
    <div className="stack">
      <header>
        <p className="kicker">Pre-registration</p>
        <h1>{t("دفتر فرضیه‌های قفل‌شده.", "The ledger of locked hypotheses.")}</h1>
        <p className="lede">
          {t(
            "پیش‌نویس فقط با کلید ثبت‌کننده دیده می‌شود. پس از قفل، شناسه و هش عمومی است و نتیجه بعدی متن قفل‌شده را بازنویسی نمی‌کند.",
            "A draft is visible only to the registering key. After lock, the identifier and hash are public, and a later result does not rewrite the locked text."
          )}
        </p>
      </header>
      <table>
        <thead>
          <tr>
            <th>{t("شناسه", "Id")}</th>
            <th>{t("عنوان", "Title")}</th>
            <th>{t("بافت", "Tissue")}</th>
            <th>{t("هم‌خوانی", "Concordance")}</th>
            <th>SI-3</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td>
                <Link href={`/registry/${row.id}`}>{row.id}</Link>
                {row.example ? <div className="note">{t("نمونه", "Example")}</div> : null}
                {row.status === "draft" ? <div className="note">{t("پیش‌نویس", "Draft")}</div> : null}
              </td>
              <td>{row.title}</td>
              <td>
                {row.tissue} · {row.species}
              </td>
              <td>{row.concordance === null ? "—" : <span className={`pill ${row.band}`}>{row.concordance}</span>}</td>
              <td>{row.fit === null ? "—" : row.fit}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 ? <p>{t("هنوز پرونده‌ای دیده نمی‌شود. API را روشن کنید.", "No records are visible yet. Start the API.")}</p> : null}
    </div>
  );
}
