import { api, health, setInitData, hasInitData } from "./api.js";
import { banner, bi, errorMessage, h, icon, M } from "./ui.js";
import { state } from "./state.js";
import home from "./screens/home.js?v=3";
import sell from "./screens/sell.js";
import review from "./screens/review.js?v=3";
import saved from "./screens/saved.js";
import find from "./screens/find.js?v=3";
import prices from "./screens/prices.js?v=3";
import mine from "./screens/mine.js";

const tg = window.Telegram && window.Telegram.WebApp;
const insideTelegram = Boolean(tg && tg.initData && tg.isVersionAtLeast && tg.isVersionAtLeast("6.1"));
const screen = document.getElementById("screen");
const subtitle = document.getElementById("subtitle");

const ROUTES = { "": home, sell, review, saved, find, prices, mine };
const NAV = [
  ["", "home", M("መነሻ", "Home")],
  ["sell", "mic", M("ሽጥ", "Sell")],
  ["find", "search", M("ፈልግ", "Find")],
  ["prices", "trend", M("ዋጋ", "Prices")],
  ["mine", "box", M("የእኔ", "Mine")],
];

function renderNav(active) {
  const nav = document.getElementById("nav");
  nav.replaceChildren(...NAV.map(([path, ico, label]) => h("a", {
    href: `#/${path}`, "aria-current": path === active ? "page" : null,
  }, icon(ico), h("span", {}, label.am), h("span", { class: "en", style: "font-size:10px" }, label.en))));
}

async function route() {
  const [name = "", ...params] = location.hash.replace(/^#\/?/, "").split("/");
  const render = ROUTES[name] || home;
  const active = ROUTES[name] ? name : "";
  renderNav(["review", "saved"].includes(active) ? "sell" : active);
  if (insideTelegram && tg.BackButton) { active ? tg.BackButton.show() : tg.BackButton.hide(); }
  screen.replaceChildren();
  try {
    const view = await render(params);
    subtitle.replaceChildren(view.title.am + " / " + view.title.en);
    screen.replaceChildren(view.node);
    screen.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  } catch (error) {
    screen.replaceChildren(banner("error", bi(errorMessage(error))));
  }
}

function showFatal(message) {
  document.getElementById("nav").replaceChildren();
  screen.replaceChildren(h("div", { class: "card center" }, bi(message, "p")));
}

/** Use the whole screen like a native app: expand, stop swipe-down from closing the app, and (Telegram 8.0+) go fullscreen. */
function openFullScreen() {
  try { tg.expand(); } catch { /* ignore */ }
  try { if (tg.isVersionAtLeast("7.7") && tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch { /* ignore */ }
  try {
    if (tg.isVersionAtLeast("8.0") && tg.requestFullscreen && !tg.isFullscreen) tg.requestFullscreen();
  } catch { /* some clients refuse; the expanded view still works */ }
}

async function boot() {
  if (tg) tg.ready();
  if (insideTelegram) {
    openFullScreen();
    if (tg.BackButton) tg.BackButton.onClick(() => history.back());
    try { tg.setHeaderColor("#1b4332"); } catch { /* older Telegram versions */ }
    // Telegram shows its own "Cancel / Close anyway" box, so a half-finished review is not lost by an accidental close.
    try { if (tg.enableClosingConfirmation) tg.enableClosingConfirmation(); } catch { /* older Telegram versions */ }
  }
  setInitData(tg && tg.initData);
  if (!hasInitData()) {
    // Only the local preview server (scripts/dev_miniapp.py) ever provides this.
    const info = await health().catch(() => ({}));
    setInitData(info.dev_init_data);
  }
  if (!hasInitData()) {
    showFatal(M("እባክዎ ይህን ገጽ ከቴሌግራም ቦት ይክፈቱ።", "Please open this page from the Telegram bot."));
    return;
  }
  try {
    [state.me, state.ref] = await Promise.all([api.me(), api.reference()]);
  } catch (error) {
    showFatal(errorMessage(error));
    return;
  }
  window.addEventListener("hashchange", route);
  route();
}

boot();
