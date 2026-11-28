import { api } from "../api.js";
import { banner, bi, errorMessage, h, M, toast } from "../ui.js";
import { listingCard } from "./find.js";

const tg = window.Telegram && window.Telegram.WebApp;
const askConfirm = (message) => new Promise((resolve) => {
  // Telegram's own dialog only exists inside Telegram (6.2+); otherwise use the browser's.
  const native = tg && tg.initData && tg.isVersionAtLeast && tg.isVersionAtLeast("6.2") && tg.showConfirm;
  try {
    if (native) { tg.showConfirm(message, resolve); return; }
  } catch { /* fall through */ }
  resolve(window.confirm(message));
});

export default async function mine() {
  const list = h("div", { "aria-live": "polite" });
  async function load() {
    list.replaceChildren(h("div", { class: "skeleton" }));
    try {
      const { listings } = await api.mine();
      if (!listings.length) {
        list.replaceChildren(h("div", { class: "empty" }, h("h4", {}, "እስካሁን ዝርዝር የለዎትም / No listings yet"),
          h("a", { class: "btn primary", href: "#/sell" }, bi(M("ምርት ሽጥ", "Sell produce")))));
        return;
      }
      list.replaceChildren(...listings.map((item) => h("div", {}, listingCard(item),
        item.status === "published"
          ? h("button", { class: "btn danger block", type: "button", onclick: async () => {
              if (!(await askConfirm("ይህ ዝርዝር ይወገድ? ገዢዎች አያገኙትም። / Withdraw this listing? Buyers will no longer find it."))) return;
              try { await api.withdraw(item.id); toast(M("ተወግዷል", "Withdrawn")); await load(); }
              catch (error) { toast(errorMessage(error)); }
            } }, bi(M("አስወግድ", "Withdraw")))
          : null, h("div", { class: "spacer" }))));
    } catch (error) { list.replaceChildren(banner("error", bi(errorMessage(error)))); }
  }
  await load();
  return { title: M("የእኔ ዝርዝሮች", "My listings"), node: list };
}
