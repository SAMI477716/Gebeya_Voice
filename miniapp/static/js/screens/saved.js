import { bi, cropPhoto, formatNumber, h, icon, M } from "../ui.js";
import { state } from "../state.js";

export default async function saved() {
  const item = state.saved;
  const node = h("div", { class: "center" },
    h("div", { class: "saved-icon" }, icon("check")),
    h("h2", {}, "ዝርዝርዎ ተቀምጧል!"), h("p", {}, "Your listing is saved."),
    h("p", { class: "hint" }, "ገዢዎች አሁን ይህን ዝርዝር ማግኘት ይችላሉ። · Buyers can now find this listing."),
    item ? h("div", { class: "card", style: "text-align:left" }, cropPhoto(item.crop.key, "wide"), h("dl", { class: "receipt" },
      h("dt", {}, "ምርት / Crop"), h("dd", {}, `${item.crop.am} · ${item.crop.en}`),
      h("dt", {}, "መጠን / Quantity"), h("dd", {}, `${formatNumber(item.quantity)} ${item.unit}`),
      h("dt", {}, "ገበያ / Market"), h("dd", {}, `${item.market.am} · ${item.market.en}`),
      h("dt", {}, "የመጠየቂያ ዋጋ / Asking price"),
      h("dd", {}, item.asking_price === null ? "አልተጠቀሰም / not stated" : `${formatNumber(item.asking_price)} ETB`))) : null,
    h("div", { class: "stack" },
      h("a", { class: "btn primary block", href: "#/mine" }, bi(M("የእኔ ዝርዝሮች", "My listings"))),
      h("a", { class: "btn block", href: "#/sell" }, bi(M("ሌላ ሽጥ", "Sell another"))),
      h("a", { class: "btn ghost block", href: "#/" }, bi(M("ወደ መነሻ", "Home")))));
  return { title: M("ተቀምጧል", "Saved"), node };
}
