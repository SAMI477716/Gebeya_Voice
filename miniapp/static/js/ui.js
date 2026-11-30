// Small DOM helpers. Text is always inserted as text nodes, never as HTML, so user-supplied
// words (crop names, transcripts, names) cannot inject markup.

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (key === "class") el.className = value;
    else if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2), value);
    else if (value === true) el.setAttribute(key, "");
    else el.setAttribute(key, String(value));
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

/** Replace an element's children. Unlike replaceChildren it flattens arrays and skips null/false,
 *  which replaceChildren would turn into the literal text "null". */
export function fill(el, ...children) {
  el.replaceChildren(...children.flat(Infinity)
    .filter((c) => c !== null && c !== undefined && c !== false)
    .map((c) => (c instanceof Node ? c : document.createTextNode(String(c)))));
}

/** Amharic on top, English underneath. `m` is {am, en} (also what the server returns). */
export function bi(m, tag = "span") {
  return h(tag, { class: "bi" }, h("span", { class: "am" }, m.am), h("span", { class: "en" }, m.en));
}

export const M = (am, en) => ({ am, en });

const ICONS = {
  home: '<path d="M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10"/>',
  mic: '<rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  trend: '<path d="M3 17l6-6 4 4 8-9M15 6h6v6"/>',
  box: '<path d="M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10"/>',
  check: '<path d="M5 13l4 4L19 7"/>',
  chevron: '<path d="M9 6l6 6-6 6"/>',
  play: '<path d="M7 5l12 7-12 7z"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
};

export function icon(name) {
  const span = document.createElement("span");
  span.className = "icon";
  span.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`; // static, trusted markup only
  return span;
}

let toastTimer;
export function toast(message, ms = 3500) {
  const el = document.getElementById("toast");
  el.replaceChildren(typeof message === "string" ? message : bi(message));
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, ms);
}

export const banner = (kind, content) => h("div", { class: `banner ${kind}`, role: kind === "error" ? "alert" : null }, content);

export function formatNumber(value) {
  if (value === null || value === undefined) return "";
  return Number(value).toLocaleString("en-US", { maximumFractionDigits: 2 });
}

export function errorMessage(error) {
  return error && error.message && error.message.am ? error.message
    : M("ችግር ተፈጥሯል። እባክዎ እንደገና ይሞክሩ።", "Something went wrong. Please try again.");
}

const CROP_KEYS = new Set(["teff", "maize", "onion", "coffee", "beloke", "wheat", "berbere", "garlic", "lentils", "ginger"]);

/** A photo for a crop, or nothing when we have none (so an unknown crop never shows a broken image). */
export function cropPhoto(key, size = "md") {
  if (!CROP_KEYS.has(key)) return null;
  const img = h("img", { class: `crop-photo ${size}`, src: `/static/img/crops/${key}.jpg`, alt: "", loading: "lazy", decoding: "async" });
  img.addEventListener("error", () => img.remove());
  return img;
}
