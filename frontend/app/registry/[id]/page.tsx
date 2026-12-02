"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { API_URL, api, apiKey, translateError } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";

type Version = {
  version: number;
  state: string;
  content_hash: string | null;
  locked_at: string | null;
  payload: {
    title: string;
    tissue: string;
    species: string;
    contrast: string;
    hypothesis: string;
    analysis_plan: string;
    primary_endpoint: string;
    declared_layers: string[];
    edges: { source: string; target: string; relation: string }[];
  };
  validation: {
    concordance: number;
    band: string;
    formula_en: string;
    formula_fa: string;
    edges: { source: string; target: string; relation: string; status: string; sentence_en: string; sentence_fa: string }[];
  } | null;
  fit: {
    total: number;
    ready: boolean;
    note_en: string;
    note_fa: string;
    parts: { id: string; points: number; max: number; label_en: string; label_fa: string }[];
  } | null;
};

type RecordView = {
  id: string;
  status: string;
  example: boolean;
  owned: boolean;
  investigator_alias: string;
  version: Version;
  versions: Version[];
};

const STATUS: Record<string, { fa: string; en: string }> = {
  supported: { fa: "هم‌سو", en: "supported" },
  contradicted: { fa: "ناسازگار", en: "contradicted" },
  indirect: { fa: "غیرمستقیم", en: "indirect" },
  direction_mismatch: { fa: "جهت فرق دارد", en: "direction differs" },
  tissue_mismatch: { fa: "بافت فرق دارد", en: "other tissue" },
  species_mismatch: { fa: "گونه فرق دارد", en: "other species" },
  unsupported: { fa: "بدون شاهد", en: "unsupported" },
};

export default function HypothesisPage() {
  const params = useParams<{ id: string }>();
  const { lang, t } = useI18n();
  const [record, setRecord] = useState<RecordView | null>(null);
  const [error, setError] = useState("");
  const [report, setReport] = useState<{ reproducible: boolean; reasons: string[] } | null>(null);

  function load() {
    const headers: Record<string, string> = { "X-API-Key": apiKey() };
    api<RecordView>(`/hypotheses/${params.id}`, { headers })
      .then((data) => {
        setRecord(data);
        setError("");
      })
      .catch((err) => setError(translateError(err instanceof Error ? err.message : "", lang)));
  }

  useEffect(() => {
    load();
    // The id is the only input that should reload the record.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.id]);

  async function lock() {
    try {
      const data = await api<RecordView>(`/hypotheses/${params.id}/lock`, { method: "POST" }, true);
      setRecord(data);
      setError("");
    } catch (err) {
      setError(translateError(err instanceof Error ? err.message : "", lang));
    }
  }

  async function reproduce() {
    try {
      const data = await api<{ reproducible: boolean; reasons: string[] }>(`/hypotheses/${params.id}/reproduce`, { method: "POST" });
      setReport(data);
    } catch (err) {
      setError(translateError(err instanceof Error ? err.message : "", lang));
    }
  }

  if (!record) return <p className={error ? "alert" : ""}>{error || t("در حال خواندن…", "Loading…")}</p>;
  const version = record.version;
  return (
    <div className="stack">
      {error ? <p className="alert">{error}</p> : null}
      <header>
        <p className="kicker">
          {record.id} · v{version.version} · {version.state}
          {record.example ? ` · ${t("نمونه", "example")}` : ""}
        </p>
        <h1>{version.payload.title}</h1>
        <p>
          {version.payload.tissue} · {version.payload.species} · {version.payload.contrast}
        </p>
      </header>
      <article className="panel">
        <h2>{t("متن قفل‌شونده", "Text that locks")}</h2>
        <p>{version.payload.hypothesis}</p>
        <p className="note">{version.payload.analysis_plan}</p>
        <p>
          {t("پیامد", "Endpoint")}: {version.payload.primary_endpoint}
        </p>
        <p className="mono">{version.payload.declared_layers.join(" · ")}</p>
        {version.content_hash ? <p className="hash">sha256 {version.content_hash}</p> : null}
        {version.locked_at ? <p className="note">{version.locked_at}</p> : null}
      </article>
      {version.validation && version.fit ? (
        <section className="grid-2">
          <article className="panel">
            <p className="kicker">{t("هم‌خوانی", "Concordance")}</p>
            <p className="stat">
              <b>{version.validation.concordance}</b>
              <span className={`pill ${version.validation.band}`}>{version.validation.band}</span>
            </p>
            <p>{lang === "fa" ? version.validation.formula_fa : version.validation.formula_en}</p>
          </article>
          <article className="panel">
            <p className="kicker">SI-3</p>
            <p className="stat">
              <b>{version.fit.total}</b>
              <span>{version.fit.ready ? t("در دامنه", "In scope") : t("بیرون دامنه", "Out of scope")}</span>
            </p>
            <div className="bars">
              {version.fit.parts.map((part) => (
                <div className="bar-row" key={part.id}>
                  <span>{lang === "fa" ? part.label_fa : part.label_en}</span>
                  <div className="track">
                    <span style={{ width: `${(part.points / part.max) * 100}%` }} />
                  </div>
                  <span>
                    {part.points}/{part.max}
                  </span>
                </div>
              ))}
            </div>
            <p className="note">{lang === "fa" ? version.fit.note_fa : version.fit.note_en}</p>
          </article>
        </section>
      ) : null}
      {version.validation ? (
        <table>
          <thead>
            <tr>
              <th>{t("یال", "Edge")}</th>
              <th>{t("وضعیت", "Status")}</th>
              <th>{t("توضیح", "Explanation")}</th>
            </tr>
          </thead>
          <tbody>
            {version.validation.edges.map((edge) => (
              <tr key={`${edge.source}-${edge.relation}-${edge.target}`}>
                <td className="mono">
                  {edge.source} {edge.relation} {edge.target}
                </td>
                <td>
                  <span className={`pill ${edge.status}`}>
                    {STATUS[edge.status] ? (lang === "fa" ? STATUS[edge.status].fa : STATUS[edge.status].en) : edge.status}
                  </span>
                </td>
                <td>{lang === "fa" ? edge.sentence_fa : edge.sentence_en}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <ul>
          {version.payload.edges.map((edge) => (
            <li key={`${edge.source}-${edge.relation}-${edge.target}`} className="mono">
              {edge.source} {edge.relation} {edge.target}
            </li>
          ))}
        </ul>
      )}
      <div className="actions">
        {record.owned && version.state === "draft" ? (
          <button type="button" onClick={lock}>
            {t("قفل این نسخه", "Lock this version")}
          </button>
        ) : null}
        {version.state === "locked" ? (
          <button type="button" className="secondary" onClick={reproduce}>
            {t("بررسی بازتولید", "Check reproducibility")}
          </button>
        ) : null}
        <a className="button secondary" href={`${API_URL}/hypotheses/${record.id}/export`}>
          {t("استناد", "Citation")}
        </a>
      </div>
      {report ? (
        <p className={report.reproducible ? "ok" : "alert"}>
          {report.reproducible
            ? t("نتیجه با همین تصویر پیشین تکرار شد.", "The result repeated on this prior snapshot.")
            : t(`تفاوت: ${report.reasons.join(", ")}`, `Drift: ${report.reasons.join(", ")}`)}
        </p>
      ) : null}
      {record.versions.length > 1 ? (
        <p className="note">
          {t("نسخه‌ها", "Versions")}: {record.versions.map((item) => `${item.version}:${item.state}`).join(" · ")}
        </p>
      ) : null}
    </div>
  );
}
