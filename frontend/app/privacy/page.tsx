"use client";

import { useState } from "react";
import { api, translateError } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

export default function PrivacyPage() {
  const { lang, t } = useI18n();
  const [alias, setAlias] = useState("");
  const [message, setMessage] = useState("");

  async function erase() {
    try {
      const data = await api<{ removed: number }>("/account", { method: "DELETE", body: JSON.stringify({ confirm: alias }) }, true);
      setMessage(t(`${data.removed} پرونده پاک شد.`, `${data.removed} records removed.`));
    } catch (err) {
      setMessage(translateError(err instanceof Error ? err.message : "", lang));
    }
  }

  return (
    <div className="stack">
      <header>
        <p className="kicker">Data security</p>
        <h1>{t("داده شخصی کم است و پاک می‌شود.", "Personal data is small, and it can be erased.")}</h1>
      </header>
      <ul>
        <li>{t("ذخیره فقط با رضایت است.", "Storage requires consent.")}</li>
        <li>{t("شناسه عمومی نام مستعار است، نه نام حقوقی researcher.", "The public identifier is an alias, not a legal name.")}</li>
        <li>{t("ایمیل اختیاری است و در استناد عمومی نمی‌آید.", "Email is optional and is absent from the public citation.")}</li>
        <li>{t("ماتریس خام و شناسه اهداکننده ذخیره نمی‌شود. شاهد، دسترسی عمومی و جمله پیشین است.", "Raw matrices and donor identifiers are not stored. Evidence is a public accession plus a prior sentence.")}</li>
        <li>{t("حذف، فرضیه و نسخه‌ها و بردار همان کلید را پاک می‌کند. هش علمی در گزارش بازتولیدِ نسخه‌ای که دیگر وجود ندارد باقی نمی‌ماند.", "Erasure removes that key's hypotheses, versions, and vectors.")}</li>
      </ul>
      <label>
        {t("برای پاک‌سازی، نام مستعار را بنویسید", "Type the alias to erase")}
        <input value={alias} onChange={(event) => setAlias(event.target.value)} />
      </label>
      <button type="button" className="secondary" onClick={erase}>
        {t("پاک‌سازی حساب", "Erase the account")}
      </button>
      {message ? <p>{message}</p> : null}
    </div>
  );
}
