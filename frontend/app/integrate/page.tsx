"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Dataset = {
  accession: string;
  repository: string;
  layer: string;
  tissues: string[];
  species: string;
  title_en: string;
  title_fa: string;
  contrast_en: string;
  contrast_fa: string;
  citation: string;
  url: string;
  caveat_en: string;
  caveat_fa: string;
  mirror_of: string | null;
  counts_as_evidence: boolean;
  metabolites: string[];
  focus_symbols: string[];
  public_record?: { title?: string; source?: string } | null;
};

type Edge = {
  id: string;
  source: string;
  target: string;
  relation: string;
  weight: number;
  tissues: string[];
  claim_en: string;
  claim_fa: string;
  citation: string;
};

type Neighborhood = {
  symbol: string;
  outgoing: Edge[];
  incoming: Edge[];
  backend: string;
};

export default function IntegratePage() {
  const { lang, t } = useI18n();
  const [rows, setRows] = useState<Dataset[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [symbol, setSymbol] = useState("TNF");
  const [neighborhood, setNeighborhood] = useState<Neighborhood | null>(null);
  const [neighborhoodStatus, setNeighborhoodStatus] = useState<"loading" | "ready" | "missing" | "unavailable">("loading");
  const [tissue, setTissue] = useState("");

  useEffect(() => {
    const query = tissue ? `?tissue=${tissue}` : "";
    api<{ datasets: Dataset[] }>(`/datasets${query}`).then((data) => setRows(data.datasets)).catch(() => setRows([]));
  }, [tissue]);

  useEffect(() => {
    api<{ edges: Edge[] }>("/prior").then((data) => setEdges(data.edges)).catch(() => setEdges([]));
  }, []);

  useEffect(() => {
    let live = true;
    setNeighborhoodStatus("loading");
    api<Neighborhood>(`/network/${encodeURIComponent(symbol.trim())}`)
      .then((data) => {
        if (!live) return;
        setNeighborhood(data);
        setNeighborhoodStatus("ready");
      })
      .catch((error: Error) => {
        if (!live) return;
        setNeighborhood(null);
        setNeighborhoodStatus(/unknown symbol|404/i.test(error.message) ? "missing" : "unavailable");
      });
    return () => {
      live = false;
    };
  }, [symbol]);

  return (
    <div className="stack">
      <header>
        <p className="kicker">Multi-omics integrator</p>
        <h1>{t("پوشش داده، نه فراخوان افتراقی.", "Coverage, not a differential call.")}</h1>
        <p className="lede">
          {t(
            "هر رکورد یک دسترسی عمومی است. اگر ژنی در دامنه یک آرایه تمام‌ترانسکریپتوم باشد، یعنی اندازه‌گیری شده است. این محصول آن را افتراقی اعلام نمی‌کند.",
            "Each record is a public accession. A gene in scope of a whole-transcriptome array is treated as measured. This product does not call it differential."
          )}
        </p>
      </header>
      <label>
        {t("بافت", "Tissue")}
        <select value={tissue} onChange={(event) => setTissue(event.target.value)}>
          <option value="">{t("همه", "All")}</option>
          <option value="adipose">{t("چربی", "Adipose")}</option>
          <option value="liver">{t("کبد", "Liver")}</option>
          <option value="pancreas">{t("پانکراس", "Pancreas")}</option>
          <option value="plasma">{t("پلاسما", "Plasma")}</option>
        </select>
      </label>
      <div className="stack">
        {rows.map((row) => (
          <article className="panel" key={row.accession}>
            <p className="kicker">
              {row.repository} · {row.layer} · {row.species}
            </p>
            <h2>
              <a href={row.url}>{row.accession}</a>
            </h2>
            <p>{lang === "fa" ? row.title_fa : row.title_en}</p>
            <p>{lang === "fa" ? row.contrast_fa : row.contrast_en}</p>
            <p className="note">{row.citation}</p>
            {row.public_record?.title ? (
              <p className="note">
                {t("عنوان دانلودشده", "Downloaded title")}: {row.public_record.title}
                {row.public_record.source ? ` · ${row.public_record.source}` : ""}
              </p>
            ) : null}
            <p>{lang === "fa" ? row.caveat_fa : row.caveat_en}</p>
            <p>
              {row.counts_as_evidence
                ? t("در شاهد یال شمرده می‌شود.", "Counted as edge evidence.")
                : t("در فهرست هست و شاهد یال شمرده نمی‌شود.", "Listed, and not counted as edge evidence.")}
              {row.mirror_of ? ` ${t("آینه", "Mirror")} ${row.mirror_of}.` : ""}
            </p>
          </article>
        ))}
      </div>
      <section>
        <h2>{t("پیشین امضاشده", "Signed prior")}</h2>
        <table>
          <thead>
            <tr>
              <th>{t("یال", "Edge")}</th>
              <th>{t("بافت", "Tissue")}</th>
              <th>{t("وزن", "Weight")}</th>
              <th>{t("ادعا", "Claim")}</th>
            </tr>
          </thead>
          <tbody>
            {edges.map((edge) => (
              <tr key={edge.id}>
                <td className="mono">
                  {edge.id} {edge.source} {edge.relation} {edge.target}
                </td>
                <td>{edge.tissues.join(", ")}</td>
                <td>{edge.weight}</td>
                <td>
                  {lang === "fa" ? edge.claim_fa : edge.claim_en}
                  <div className="note">{edge.citation}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className="panel">
        <h2>{t("همسایگی یک نماد", "Neighborhood of a symbol")}</h2>
        <label>
          {t("نماد", "Symbol")}
          <input value={symbol} onChange={(event) => setSymbol(event.target.value.toUpperCase())} />
        </label>
        {neighborhoodStatus === "ready" && neighborhood ? (
          <p>
            {neighborhood.symbol} · {neighborhood.backend} · {t("خروجی", "out")} {neighborhood.outgoing.length} · {t("ورودی", "in")}{" "}
            {neighborhood.incoming.length}
          </p>
        ) : neighborhoodStatus === "missing" ? (
          <p>{t("این نماد در کاتالوگ نیست.", "That symbol is not in the catalog.")}</p>
        ) : neighborhoodStatus === "unavailable" ? (
          <p>{t("همسایگی الان خوانده نشد.", "The neighborhood could not be read.")}</p>
        ) : (
          <p>{t("در حال خواندن همسایگی.", "Reading the neighborhood.")}</p>
        )}
      </section>
    </div>
  );
}
