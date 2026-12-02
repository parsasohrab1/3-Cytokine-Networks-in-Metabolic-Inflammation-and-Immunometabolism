"use client";

import { API_URL } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

const ROWS = [
  ["GET /health", "سرویس‌ها و تصویر پیشین", "Services and the prior snapshot"],
  ["GET /catalog", "نمادها و الگوهای هم‌سو", "Symbols and aligned templates"],
  ["GET /datasets", "رکوردهای GEO و ArrayExpress و MetaboLights و PRIDE", "GEO, ArrayExpress, MetaboLights, and PRIDE records"],
  ["GET /prior", "یال‌های امضاشده", "Signed edges"],
  ["GET /network/{symbol}", "همسایگی در Neo4j یا حافظه", "Neighborhood in Neo4j or memory"],
  ["POST /validate", "غربال؛ کلید لازم است", "Screen; key required"],
  ["POST /hypotheses", "پیش‌نویس", "Draft"],
  ["POST /hypotheses/{id}/lock", "قفل و هش", "Lock and hash"],
  ["POST /hypotheses/{id}/reproduce", "تکرار نتیجه قفل‌شده", "Repeat the locked result"],
  ["GET /hypotheses/{id}/export", "استناد", "Citation"],
  ["GET /benchmark", "بازیابی موارد ثابت", "Recovery of the fixed cases"],
  ["GET /validation", "رکورد بلوغ ۵", "TRL 5 record"],
  ["GET /publisher", "نمای تجمعی ناشر", "Publisher aggregate"],
];

export default function DevelopersPage() {
  const { t } = useI18n();
  return (
    <div className="stack">
      <header>
        <p className="kicker">API</p>
        <h1>{t("همان دفتر، برای ناشر و آزمایشگاه.", "The same ledger, for a publisher and a lab.")}</h1>
        <p>
          {t("پایه", "Base")}: <span className="mono">{API_URL}</span>
        </p>
        <p>
          {t("کلید توسعه", "Development key")}: <span className="mono">imn_demo_dev</span> · {t("سرآیند", "header")} <span className="mono">X-API-Key</span>
        </p>
        <p>
          <a href={`${API_URL}/docs`}>{t("مستند تعاملی", "Interactive docs")}</a>
        </p>
      </header>
      <table>
        <tbody>
          {ROWS.map(([path, fa, en]) => (
            <tr key={path}>
              <td className="mono">{path}</td>
              <td>{t(fa, en)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note">
        {t(
          "صف پیش‌فرض inline است و یک ردیف کار می‌نویسد. با IMN_QUEUE=celery و Redis، celery -A app.worker.celery_app worker همان تابع را می‌گیرد.",
          "The default queue is inline and still writes a job row. With IMN_QUEUE=celery and Redis, celery -A app.worker.celery_app worker runs the same function."
        )}
      </p>
    </div>
  );
}
