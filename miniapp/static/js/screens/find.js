import { api } from "../api.js";
import { Recorder, micErrorMessage, micSupported } from "../recorder.js";
import { banner, bi, cropPhoto, errorMessage, fill, formatNumber, h, icon, M } from "../ui.js?v=3";
import { state } from "../state.js";

export function listingCard(item) {
  return h("article", { class: "card listing" },
    h("div", { class: "card-head" },
      cropPhoto(item.crop.key, "sm"),
      h("div", { class: "grow" }, h("h3", {}, `${item.crop.am} · ${item.crop.en}`),
        h("div", { class: "meta" }, `${formatNumber(item.quantity)} ${item.unit} · ${item.market.am} / ${item.market.en}`)),
      h("div", { class: "badges" },
        item.status !== "published" ? h("span", { class: "badge withdrawn" }, "ተወግዷል / Withdrawn") : null,
        item.is_demo ? h("span", { class: "badge demo" }, "ናሙና / DEMO") : null)),
    h("div", { class: "price" },
      h("div", { class: "hint" }, "የሻጭ መጠየቂያ ዋጋ (የገበያ ዋጋ አይደለም) · Seller's asking price (not a market price)"),
      item.asking_price === null ? h("div", {}, "ዋጋ አልተጠቀሰም / Asking price not stated")
        : h("div", {}, h("strong", {}, formatNumber(item.asking_price)), ` ETB / ${item.unit}`)),
    h("div", { class: "hint" }, `የተመዘገበው / Recorded ${item.confirmed_at.slice(0, 10)}`));
}

export default async function find([startCrop] = []) {
  let crop = state.ref.crops.some((c) => c.key === startCrop) ? startCrop : ""; let market = "";
  const results = h("div", { "aria-live": "polite" });
  const input = h("input", { type: "search", placeholder: "ጤፍ አዳማ · teff in Adama", "aria-label": "Search", enterkeyhint: "search" });
  const marketSelect = h("select", { "aria-label": "Market" }, h("option", { value: "" }, "ሁሉም ገበያዎች / All markets"),
    state.ref.markets.map((m) => h("option", { value: m.key }, `${m.am} · ${m.en}`)));
  const chips = h("div", { class: "chips" });

  function drawChips() {
    const all = [{ key: "", am: "ሁሉም", en: "All" }, ...state.ref.crops];
    chips.replaceChildren(...all.map((c) => h("button", { class: "chip", type: "button", "aria-pressed": String(c.key === crop),
      onclick: () => { crop = c.key; drawChips(); search(); } }, cropPhoto(c.key, "dot"), `${c.am} / ${c.en}`)));
  }

  async function search(heard) {
    results.replaceChildren(h("div", { class: "skeleton" }), h("div", { class: "skeleton" }));
    try {
      const text = input.value.trim();
      const data = await api.listings(text ? { q: text } : { crop, market });
      const notes = data.messages.map((m) => h("div", { class: "hint" }, `${m.am} · ${m.en}`));
      const understood = data.status !== "not_understood" && data.status !== "ambiguous";
      fill(results,
        heard ? banner("info", [bi(M("የሰማሁት", "I heard")), h("div", { class: "transcript" }, `“${heard}”`)]) : null,
        ...data.listings.map(listingCard),
        data.listings.length ? h("div", { class: "stack" }, ...notes)
          : h("div", { class: "empty" },
              understood ? h("h4", {}, "ምንም የተመዘገበ ምርት አልተገኘም / No matching listing recorded") : null,
              ...notes));
    } catch (error) {
      results.replaceChildren(banner("error", bi(errorMessage(error))),
        h("button", { class: "btn block", type: "button", onclick: () => search() }, bi(M("እንደገና ሞክር", "Try again"))));
    }
  }

  const recorder = new Recorder();
  let recording = false;
  const mic = h("button", { class: "btn", type: "button", "aria-label": "Search by voice" }, icon("mic"));
  mic.addEventListener("click", async () => {
    if (!recording) {
      try { await recorder.start(() => {}, () => mic.click()); recording = true; mic.classList.add("accent"); }
      catch (error) { results.replaceChildren(banner("error", bi(micErrorMessage(error)))); }
      return;
    }
    recording = false; mic.classList.remove("accent"); mic.disabled = true;
    try {
      const { text } = await api.transcribe(await recorder.stop());
      input.value = text;
      await search(text);
    } catch (error) { results.replaceChildren(banner("error", bi(errorMessage(error)))); }
    finally { mic.disabled = false; }
  });

  input.addEventListener("keydown", (event) => { if (event.key === "Enter") search(); });
  marketSelect.addEventListener("change", () => { market = marketSelect.value; if (!input.value.trim()) search(); });
  const go = h("button", { class: "btn primary", type: "button", onclick: () => search(), "aria-label": "Search" }, icon("search"));
  const node = h("div", {},
    h("div", { class: "search" }, input, go, micSupported() ? mic : null),
    h("div", { class: "spacer" }), marketSelect, chips, results);
  drawChips();
  search();
  return { title: M("ምርት ፈልግ", "Find products"), node };
}
