import { banner, bi, cropPhoto, h, icon, M } from "../ui.js?v=3";
import { state } from "../state.js";

const tile = (href, ico, title, text) => h("a", { class: "tile", href },
  h("span", { class: "ico" }, icon(ico)),
  h("span", { style: "flex:1" }, bi(title), h("div", { class: "hint" }, text.am, " · ", text.en)),
  icon("chevron"));

export default async function home() {
  const node = h("div", {},
    h("section", { class: "hero" },
      h("div", { class: "badge optional" }, "Amharic voice marketplace"),
      h("h2", {}, "እንኳን ደህና መጡ!"),
      h("p", {}, "ምርትዎን በድምፅ ይመዝግቡ፣ ምርት ይፈልጉ፣ የተመዘገበ ዋጋም ይመልከቱ።"),
      h("p", {}, "Sell by voice, find products, and see recorded prices."),
      h("div", { class: "row" },
        h("a", { class: "btn accent", href: "#/sell" }, icon("mic"), bi(M("ምርት ሽጥ", "Sell"))),
        h("a", { class: "btn", href: "#/find" }, icon("search"), bi(M("ምርት ፈልግ", "Find"))))),
    state.me && !state.me.can_submit
      ? banner("warn", bi(M("መመዝገብ ለጊዜው ለተፈቀደላቸው የሙከራ ተጠቃሚዎች ብቻ ነው። መፈለግና ዋጋ ማየት ይችላሉ።",
          "Listing is limited to approved demo users for now. You can still search and see prices.")))
      : null,
    h("h3", { class: "section-title" }, bi(M("በምርት ይፈልጉ", "Browse by crop"))),
    h("div", { class: "crop-grid" }, state.ref.crops.map((c) => h("a", { class: "crop-card", href: `#/find/${c.key}` },
      cropPhoto(c.key, "cover"), h("span", { class: "crop-name" }, c.am, h("small", {}, c.en))))),
    tile("#/sell", "mic", M("ምርት ሽጥ", "Sell produce"), M("በድምፅ ወይም በጽሑፍ", "By voice or text")),
    tile("#/find", "search", M("ምርቶችን ፈልግ", "Find products"), M("የተረጋገጡ ዝርዝሮች", "Confirmed listings")),
    tile("#/prices", "trend", M("የገበያ ዋጋዎች", "Market prices"), M("ምንጭና ቀን ያላቸው ዘገባዎች", "Recorded, with source and date")),
    tile("#/mine", "box", M("የእኔ ዝርዝሮች", "My listings"), M("ይመልከቱ ወይም ያስወግዱ", "View or withdraw")),
    banner("info", bi(M("የሚታዩ ዋጋዎች የተመዘገቡ ዘገባዎች እንጂ የቀጥታ የገበያ ዋጋ አይደሉም። የናሙና መረጃ በግልጽ ይሰየማል።",
      "Prices shown are recorded observations, not live market prices. Demo data is clearly labelled."))));
  return { title: M("መነሻ", "Home"), node };
}
