import { api } from "../api.js";
import { banner, bi, cropPhoto, errorMessage, formatNumber, h, M } from "../ui.js?v=3";
import { state } from "../state.js";

const STATUS = {
  fresh: M("የመጨረሻው የተመዘገበ ዋጋ", "Latest recorded price"),
  stale: M("ያረጀ የተመዘገበ ዋጋ", "Outdated recorded price"),
  unavailable: M("ዋጋ አልተገኘም", "Price unavailable"),
  need_crop: M("ሰብል ይምረጡ", "Choose a crop"),
  ambiguous: M("አንድ በአንድ ይጠይቁ", "Ask one at a time"),
};

const CAVEAT = {
  fresh: M("ይህ የተመዘገበ ዘገባ ነው፤ የቀጥታ የገበያ ዋጋ አይደለም።", "This is a recorded observation, not a live market price."),
  stale: M("ይህ ዘገባ ያረጀ ነው፤ የአሁኑን ገበያ ላያንጸባርቅ ይችላል።", "This observation is old and may not reflect the market now."),
};

function resultCard(data, cropKey) {
  const obs = data.observation;
  const badges = h("div", { class: "badges" },
    data.status === "fresh" ? h("span", { class: "badge fresh" }, "ወቅታዊ ዘገባ / Recent") : null,
    data.status === "stale" ? h("span", { class: "badge stale" }, "ያረጀ / Outdated") : null,
    obs && obs.is_demo ? h("span", { class: "badge demo" }, "ናሙና / DEMO") : null);
  return h("article", { class: `card status-${data.status}` },
    cropPhoto(obs ? obs.crop.key : cropKey, "wide"),
    h("div", { class: "card-head" }, bi(STATUS[data.status] || STATUS.unavailable), badges),
    obs ? h("div", { class: "price", style: "margin:10px 0" },
      h("div", {}, h("strong", {}, formatNumber(obs.price)), ` ETB / ${obs.unit}`),
      h("div", { class: "meta" }, `${obs.crop.am} · ${obs.crop.en} — ${obs.market.am} / ${obs.market.en}`),
      h("div", { class: "meta" }, `የተመዘገበበት ቀን / Observed on ${obs.observed_on}${data.age_days !== null ? ` (${data.age_days} d)` : ""}`),
      h("div", { class: "meta" }, `ምንጭ / Source: ${obs.source_name}`)) : null,
    obs && CAVEAT[data.status]
      ? h("p", { class: "hint" }, bi(CAVEAT[data.status]))
      : h("p", { class: "hint" }, data.message.am, h("br"), data.message.en));
}

export default async function prices() {
  let crop = ""; let market = "";
  const result = h("div", { "aria-live": "polite" });
  const marketSelect = h("select", { "aria-label": "Market" }, h("option", { value: "" }, "ማንኛውም ገበያ / Any market"),
    state.ref.markets.map((m) => h("option", { value: m.key }, `${m.am} · ${m.en}`)));
  const chips = h("div", { class: "chips" });

  async function lookup() {
    if (!crop) { result.replaceChildren(banner("info", bi(M("የየትኛው ሰብል ዋጋ ይፈልጋሉ? ከላይ ይምረጡ።", "Which crop price do you want? Choose one above.")))); return; }
    result.replaceChildren(h("div", { class: "skeleton" }));
    try { result.replaceChildren(resultCard(await api.prices({ crop, market }), crop)); }
    catch (error) {
      result.replaceChildren(banner("error", bi(errorMessage(error))),
        h("button", { class: "btn block", type: "button", onclick: lookup }, bi(M("እንደገና ሞክር", "Try again"))));
    }
  }
  function drawChips() {
    chips.replaceChildren(...state.ref.crops.map((c) => h("button", { class: "chip", type: "button", "aria-pressed": String(c.key === crop),
      onclick: () => { crop = c.key; drawChips(); lookup(); } }, cropPhoto(c.key, "dot"), `${c.am} / ${c.en}`)));
  }
  marketSelect.addEventListener("change", () => { market = marketSelect.value; lookup(); });
  drawChips();
  lookup();
  return { title: M("የገበያ ዋጋዎች", "Market prices"), node: h("div", {}, chips, marketSelect, h("div", { class: "spacer" }), result,
    banner("info", bi(M("ይህ የተመዘገበ ዘገባ ነው፤ የቀጥታ የገበያ ዋጋ አይደለም። የሻጮች መጠየቂያ ዋጋ ከዚህ የተለየ ነው።",
      "These are recorded observations, not live prices. Sellers' asking prices are separate.")))) };
}
