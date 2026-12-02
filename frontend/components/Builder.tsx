"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, setApiKey, translateError } from "../lib/api";
import { useI18n } from "../lib/i18n";

type CatalogNode = { symbol: string; kind: string; name_en: string; name_fa: string };
type GraphNode = { symbol: string; x: number; y: number };
type GraphEdge = { source: string; target: string; relation: "induces" | "inhibits" };
type Template = { id: string; tissue: string; species: string; nodes: GraphNode[]; edges: GraphEdge[] };
type FitPart = { id: string; points: number; max: number; label_en: string; label_fa: string };
type Screen = {
  validation: {
    concordance: number;
    band: string;
    formula_en: string;
    formula_fa: string;
    narrative_source: string;
    edges: {
      source: string;
      target: string;
      relation: string;
      status: string;
      sentence_en: string;
      sentence_fa: string;
    }[];
  };
  fit: { total: number; ready: boolean; parts: FitPart[]; note_en: string; note_fa: string };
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

export function Builder() {
  const { lang, t } = useI18n();
  const router = useRouter();
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const [nodesCatalog, setNodesCatalog] = useState<CatalogNode[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [tissue, setTissue] = useState("adipose");
  const [species, setSpecies] = useState("human");
  const [title, setTitle] = useState("");
  const [contrast, setContrast] = useState("");
  const [hypothesis, setHypothesis] = useState("");
  const [analysis, setAnalysis] = useState("");
  const [endpoint, setEndpoint] = useState("");
  const [alias, setAlias] = useState("lab.demo");
  const [institution, setInstitution] = useState("");
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [layers, setLayers] = useState<string[]>(["transcriptome", "metabolome"]);
  const [key, setKey] = useState("imn_demo_dev");
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<GraphEdge[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [link, setLink] = useState<{ source: string; target: string } | null>(null);
  const [screen, setScreen] = useState<Screen | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem("immunomet-key");
    if (saved) setKey(saved);
    api<{ nodes: CatalogNode[]; templates: Template[] }>("/catalog")
      .then((data) => {
        setNodesCatalog(data.nodes);
        setTemplates(data.templates);
      })
      .catch(() => setError(t("کاتالوگ در دسترس نیست.", "The catalog is not reachable.")));
  }, [t]);

  function addNode(symbol: string, x = 48, y = 48) {
    setNodes((current) => {
      if (current.some((node) => node.symbol === symbol)) return current;
      return [...current, { symbol, x: Math.max(8, x), y: Math.max(8, y) }];
    });
  }

  function onDrop(event: React.DragEvent) {
    event.preventDefault();
    const symbol = event.dataTransfer.getData("text/symbol");
    if (!symbol || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    addNode(symbol, event.clientX - rect.left - 46, event.clientY - rect.top - 18);
  }

  function onNodePointerDown(event: React.PointerEvent, symbol: string) {
    const startX = event.clientX;
    const startY = event.clientY;
    const origin = nodes.find((node) => node.symbol === symbol);
    if (!origin) return;
    let moved = false;
    const move = (ev: PointerEvent) => {
      const dx = ev.clientX - startX;
      const dy = ev.clientY - startY;
      if (Math.abs(dx) + Math.abs(dy) > 4) moved = true;
      setNodes((current) =>
        current.map((node) => (node.symbol === symbol ? { ...node, x: origin.x + dx, y: origin.y + dy } : node))
      );
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      if (!moved) {
        setSelected((current) => {
          if (current && current !== symbol) {
            setLink({ source: current, target: symbol });
            return null;
          }
          setLink(null);
          return current === symbol ? null : symbol;
        });
      }
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  }

  function connect(relation: "induces" | "inhibits") {
    if (!link) return;
    setEdges((current) => {
      if (current.some((edge) => edge.source === link.source && edge.target === link.target && edge.relation === relation)) {
        return current;
      }
      return [...current, { source: link.source, target: link.target, relation }];
    });
    setLink(null);
  }

  function applyTemplate(id: string) {
    const template = templates.find((item) => item.id === id);
    if (!template) return;
    setTissue(template.tissue);
    setSpecies(template.species);
    setNodes(template.nodes.map((node) => ({ ...node })));
    setEdges(template.edges.map((edge) => ({ ...edge })));
    setScreen(null);
    setLink(null);
    setSelected(null);
  }

  function payload() {
    return {
      title,
      tissue,
      species,
      contrast,
      hypothesis,
      analysis_plan: analysis,
      primary_endpoint: endpoint,
      declared_layers: layers,
      nodes,
      edges,
    };
  }

  async function validateGraph() {
    setBusy(true);
    setError("");
    setApiKey(key);
    try {
      const data = await api<Screen>("/validate", { method: "POST", body: JSON.stringify(payload()) }, true);
      setScreen(data);
    } catch (err) {
      setError(translateError(err instanceof Error ? err.message : "", lang));
    } finally {
      setBusy(false);
    }
  }

  async function saveDraft() {
    setBusy(true);
    setError("");
    setApiKey(key);
    try {
      const data = await api<{ id: string }>(
        "/hypotheses",
        {
          method: "POST",
          body: JSON.stringify({ ...payload(), investigator_alias: alias, institution, email: email || null, consent }),
        },
        true
      );
      router.push(`/registry/${data.id}`);
    } catch (err) {
      setError(translateError(err instanceof Error ? err.message : "", lang));
    } finally {
      setBusy(false);
    }
  }

  function toggleLayer(layer: string) {
    setLayers((current) => (current.includes(layer) ? current.filter((item) => item !== layer) : [...current, layer]));
  }

  const kindOf = (symbol: string) => nodesCatalog.find((node) => node.symbol === symbol)?.kind || "cytokine";
  const labelOf = (symbol: string) => {
    const node = nodesCatalog.find((item) => item.symbol === symbol);
    if (!node) return symbol;
    return lang === "fa" ? node.name_fa : node.name_en;
  };

  return (
    <div className="stack">
      {error ? <p className="alert">{error}</p> : null}
      <section className="grid-2">
        <label>
          {t("الگوی آماده", "Template")}
          <select defaultValue="" onChange={(event) => applyTemplate(event.target.value)}>
            <option value="">{t("بوم خالی", "Empty canvas")}</option>
            {templates.map((template) => (
              <option key={template.id} value={template.id}>
                {template.id}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("کلید API", "API key")}
          <input value={key} onChange={(event) => setKey(event.target.value)} autoComplete="off" />
        </label>
      </section>

      <fieldset>
        <legend>{t("نمادها را بکشید یا لمس کنید", "Drag a symbol, or press it")}</legend>
        <div className="chips">
          {nodesCatalog.map((node) => (
            <button
              key={node.symbol}
              type="button"
              className={`chip ${node.kind}`}
              draggable
              onDragStart={(event) => event.dataTransfer.setData("text/symbol", node.symbol)}
              onClick={() => addNode(node.symbol, 40 + nodes.length * 28, 40 + (nodes.length % 4) * 36)}
            >
              {lang === "fa" ? node.name_fa : node.name_en}
            </button>
          ))}
        </div>
      </fieldset>

      <div
        className="canvas"
        ref={canvasRef}
        onDragOver={(event) => event.preventDefault()}
        onDrop={onDrop}
        aria-label={t("بوم شبکه", "Network canvas")}
      >
        <svg aria-hidden="true">
          {edges.map((edge) => {
            const source = nodes.find((node) => node.symbol === edge.source);
            const target = nodes.find((node) => node.symbol === edge.target);
            if (!source || !target) return null;
            return (
              <line
                key={`${edge.source}-${edge.target}-${edge.relation}`}
                className={`edge-line ${edge.relation}`}
                x1={source.x + 54}
                y1={source.y + 22}
                x2={target.x + 54}
                y2={target.y + 22}
              />
            );
          })}
        </svg>
        {nodes.map((node) => (
          <button
            key={node.symbol}
            type="button"
            className={`graph-node ${kindOf(node.symbol)}`}
            style={{ left: node.x, top: node.y }}
            aria-pressed={selected === node.symbol}
            onPointerDown={(event) => onNodePointerDown(event, node.symbol)}
          >
            {labelOf(node.symbol)}
          </button>
        ))}
      </div>

      {link ? (
        <div className="panel">
          <p>
            {labelOf(link.source)} → {labelOf(link.target)}
          </p>
          <div className="actions">
            <button type="button" onClick={() => connect("induces")}>
              {t("القای مثبت", "Induces")}
            </button>
            <button type="button" className="secondary" onClick={() => connect("inhibits")}>
              {t("مهار", "Inhibits")}
            </button>
            <button type="button" className="ghost" onClick={() => setLink(null)}>
              {t("لغو", "Cancel")}
            </button>
          </div>
        </div>
      ) : (
        <p className="note">{t("برای یال، یک نماد را لمس کنید و بعد نماد دوم را.", "To draw an edge, press one symbol and then a second.")}</p>
      )}

      <ul className="list-reset">
        {edges.map((edge) => (
          <li key={`${edge.source}-${edge.relation}-${edge.target}`}>
            <span className="mono">
              {edge.source} {edge.relation} {edge.target}
            </span>{" "}
            <button
              type="button"
              className="secondary"
              onClick={() => setEdges((current) => current.filter((item) => item !== edge))}
            >
              {t("حذف یال", "Remove edge")}
            </button>
          </li>
        ))}
      </ul>
      {selected ? (
        <button
          type="button"
          className="secondary"
          onClick={() => {
            setNodes((current) => current.filter((node) => node.symbol !== selected));
            setEdges((current) => current.filter((edge) => edge.source !== selected && edge.target !== selected));
            setSelected(null);
          }}
        >
          {t("حذف نماد انتخاب‌شده", "Remove the selected symbol")}
        </button>
      ) : null}

      <div className="grid-2">
        <label>
          {t("بافت", "Tissue")}
          <select value={tissue} onChange={(event) => setTissue(event.target.value)}>
            <option value="adipose">{t("چربی", "Adipose")}</option>
            <option value="liver">{t("کبد", "Liver")}</option>
            <option value="pancreas">{t("پانکراس", "Pancreas")}</option>
          </select>
        </label>
        <label>
          {t("گونه", "Species")}
          <select value={species} onChange={(event) => setSpecies(event.target.value)}>
            <option value="human">{t("انسان", "Human")}</option>
            <option value="mouse">{t("موش", "Mouse")}</option>
          </select>
        </label>
        <label>
          {t("عنوان", "Title")}
          <input value={title} onChange={(event) => setTitle(event.target.value)} />
        </label>
        <label>
          {t("مقایسه", "Contrast")}
          <input value={contrast} onChange={(event) => setContrast(event.target.value)} />
        </label>
      </div>
      <label>
        {t("فرضیه", "Hypothesis")}
        <textarea value={hypothesis} onChange={(event) => setHypothesis(event.target.value)} />
      </label>
      <label>
        {t("طرح تحلیل", "Analysis plan")}
        <textarea value={analysis} onChange={(event) => setAnalysis(event.target.value)} />
      </label>
      <label>
        {t("پیامد اصلی", "Primary endpoint")}
        <input value={endpoint} onChange={(event) => setEndpoint(event.target.value)} />
      </label>
      <fieldset>
        <legend>{t("لایه‌هایی که فرضیه به آن‌ها تکیه می‌کند", "Layers the hypothesis claims")}</legend>
        {["transcriptome", "proteome", "metabolome"].map((layer) => (
          <label key={layer} className="check">
            <input type="checkbox" checked={layers.includes(layer)} onChange={() => toggleLayer(layer)} />
            {layer}
          </label>
        ))}
      </fieldset>
      <div className="grid-2">
        <label>
          {t("نام مستعار", "Alias")}
          <input value={alias} onChange={(event) => setAlias(event.target.value)} />
        </label>
        <label>
          {t("نهاد", "Institution")}
          <input value={institution} onChange={(event) => setInstitution(event.target.value)} />
        </label>
        <label>
          {t("ایمیل، اختیاری", "Email, optional")}
          <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" />
        </label>
        <label className="check">
          <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />
          {t("با ذخیره نام مستعار برای این ثبت پژوهشی موافقم.", "I agree to store the alias for this research registration.")}
        </label>
      </div>
      <div className="actions">
        <button type="button" onClick={validateGraph} disabled={busy || edges.length === 0}>
          {t("اعتبارسنجی اولیه", "Run the initial screen")}
        </button>
        <button type="button" className="secondary" onClick={saveDraft} disabled={busy || !consent || edges.length === 0}>
          {t("ذخیره پیش‌نویس", "Save draft")}
        </button>
      </div>

      {screen ? (
        <section className="grid-2">
          <article className="panel">
            <p className="kicker">{t("هم‌خوانی با پیشین", "Prior concordance")}</p>
            <p className="stat">
              <b>{screen.validation.concordance}</b>
              <span className={`pill ${screen.validation.band}`}>{screen.validation.band}</span>
            </p>
            <p>{lang === "fa" ? screen.validation.formula_fa : screen.validation.formula_en}</p>
          </article>
          <article className="panel">
            <p className="kicker">{t("امتیاز SI-3", "SI-3 fit")}</p>
            <p className="stat">
              <b>{screen.fit.total}</b>
              <span>{screen.fit.ready ? t("در دامنه SI-3", "In SI-3 scope") : t("هنوز در دامنه نیست", "Not in scope yet")}</span>
            </p>
            <div className="bars">
              {screen.fit.parts.map((part) => (
                <div className="bar-row" key={part.id}>
                  <span>{lang === "fa" ? part.label_fa : part.label_en}</span>
                  <div className="track" aria-hidden="true">
                    <span style={{ width: `${(part.points / part.max) * 100}%` }} />
                  </div>
                  <span className="mono">
                    {part.points}/{part.max}
                  </span>
                </div>
              ))}
            </div>
            <p className="note">{lang === "fa" ? screen.fit.note_fa : screen.fit.note_en}</p>
          </article>
          <div className="panel" style={{ gridColumn: "1 / -1" }}>
            <table>
              <thead>
                <tr>
                  <th>{t("یال", "Edge")}</th>
                  <th>{t("وضعیت", "Status")}</th>
                  <th>{t("توضیح", "Explanation")}</th>
                </tr>
              </thead>
              <tbody>
                {screen.validation.edges.map((edge) => (
                  <tr key={`${edge.source}-${edge.relation}-${edge.target}`}>
                    <td className="mono">
                      {edge.source} {edge.relation} {edge.target}
                    </td>
                    <td>
                      <span className={`pill ${edge.status}`}>{STATUS[edge.status] ? t(STATUS[edge.status].fa, STATUS[edge.status].en) : edge.status}</span>
                    </td>
                    <td>{lang === "fa" ? edge.sentence_fa : edge.sentence_en}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </div>
  );
}
