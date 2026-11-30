import { api } from "../api.js";
import { banner, bi, cropPhoto, errorMessage, fill, h, icon, M } from "../ui.js?v=3";
import { state } from "../state.js";

const LABELS = {
  crop: M("ምርት", "Crop"), quantity: M("መጠን", "Quantity"), unit: M("መለኪያ", "Unit"),
  market: M("ገበያ", "Market"), asking_price: M("የሚጠይቁት ዋጋ (ብር)", "Asking price (ETB)"),
  listing_date: M("ቀን", "Date"),
};

function statusBadge(field) {
  if (field.value === null || field.value === undefined) {
    if (field.status === "uncertain") return h("span", { class: "badge missing" }, "ግልጽ አይደለም / Unclear");
    return field.required ? h("span", { class: "badge required" }, "ያስፈልጋል / Required") : h("span", { class: "badge optional" }, "አማራጭ / Optional");
  }
  return field.status === "user_provided" ? h("span", { class: "badge set" }, "በእርስዎ የተሞላ / Set by you")
    : h("span", { class: "badge proposed" }, "የተጠቆመ፣ ያረጋግጡ / Proposed, please check");
}

function cropPicker(field, ref, onChange) {
  return h("div", { class: "crop-grid", role: "listbox", "aria-label": "Crop" },
    ref.crops.map((item) => h("button", {
      type: "button",
      class: "crop-card",
      "aria-pressed": String(item.key === field.value),
      onclick: () => { if (item.key !== field.value) onChange(field.name, item.key); },
    }, cropPhoto(item.key, "cover"), h("span", { class: "crop-name" }, item.am, h("small", {}, item.en)))));
}

function control(field, ref, onChange) {
  const id = `f-${field.name}`;
  const emit = (el) => onChange(field.name, el.value);
  const value = field.value === null || field.value === undefined ? "" : String(field.value);
  if (["crop", "market", "unit"].includes(field.name)) {
    const items = field.name === "crop" ? ref.crops : field.name === "market" ? ref.markets : ref.units;
    const select = h("select", { id }, h("option", { value: "" }, "— ምረጥ / choose —"),
      items.map((item) => h("option", { value: item.key }, `${item.am} · ${item.en}`)));
    select.value = value;
    select.addEventListener("change", () => emit(select));
    return select;
  }
  const type = field.name === "listing_date" ? "date" : "number";
  const input = h("input", { id, type, value, inputmode: type === "number" ? "decimal" : null, min: type === "number" ? "0" : null, step: type === "number" ? "any" : null });
  input.addEventListener("change", () => emit(input));
  return input;
}

export default async function review([draftId]) {
  const id = Number(draftId);
  let data = (await api.getDraft(id)).review;
  let busy = 0;
  let problems = {};
  const root = h("div", {});

  async function correct(name, value) {
    busy += 1; draw();
    try {
      data = (await api.correct(id, { [name]: value })).review;
      problems = {};
    } catch (error) {
      problems = error.problems && Object.keys(error.problems).length ? error.problems : { _: errorMessage(error).en };
    } finally { busy -= 1; draw(); }
  }

  async function save() {
    busy += 1; draw();
    try {
      const { listing } = await api.confirm(id);
      state.saved = listing; state.voiceBlob = null;
      location.hash = `#/saved/${listing.id}`;
    } catch (error) {
      busy -= 1;
      problems = error.problems && Object.keys(error.problems).length ? error.problems : { _: errorMessage(error).en };
      draw();
    }
  }

  async function cancel() {
    try { await api.cancel(id); } catch { /* already handled elsewhere */ }
    state.voiceBlob = null;
    location.hash = "#/";
  }

  function draw() {
    if (data.status !== "pending_review") {
      fill(root, banner("info", bi(M("ይህ ጥያቄ አስቀድሞ ተስተናግዷል።", "This request was already handled."))),
        h("a", { class: "btn block", href: "#/" }, bi(M("ወደ መነሻ", "Home"))));
      return;
    }
    const checkbox = h("input", { type: "checkbox", id: "confirm-ok" });
    const saveButton = h("button", { class: "btn primary block", type: "button", disabled: true, onclick: save },
      icon("check"), bi(M("አረጋግጥና አስቀምጥ", "Confirm and save")));
    const refresh = () => { saveButton.disabled = !(checkbox.checked && data.can_confirm && busy === 0); };
    checkbox.addEventListener("change", refresh);
    const wasChecked = root.querySelector("#confirm-ok")?.checked;

    fill(root,
      data.input_type === "voice" && data.transcript ? h("div", { class: "card" },
        bi(M("የሰማሁት", "What I heard")), h("div", { class: "transcript" }, `“${data.transcript}”`),
        state.voiceBlob ? h("audio", { controls: true, src: URL.createObjectURL(state.voiceBlob), style: "width:100%" }) : null,
        h("div", { class: "hint" }, "ድምፁ በማሽን የተተረጎመ ነው፤ ስህተት ሊኖረው ይችላል። · Machine transcription can contain mistakes.")) : null,
      banner("warn", bi(M("እባክዎ ዝርዝሩን ያረጋግጡ። እስኪያረጋግጡ ድረስ ምንም አይቀመጥም።", "Please check the details. Nothing is saved until you confirm."))),
      problems._ ? banner("error", problems._) : null,
      data.fields.map((field) => h(field.name === "crop" ? "div" : "label", { class: "field", for: field.name === "crop" ? null : `f-${field.name}` },
        h("span", { class: "field-head" }, bi(LABELS[field.name]), statusBadge(field)),
        field.name === "crop" ? cropPicker(field, state.ref, correct) : control(field, state.ref, correct),
        field.note ? h("div", { class: "hint" }, field.note) : null,
        field.candidates.length ? h("div", { class: "hint" }, `ምናልባት / Possible: ${field.candidates.join(", ")}`) : null,
        problems[field.name] ? h("div", { class: "error-text", role: "alert" }, problems[field.name]) : null)),
      data.missing_required.length ? banner("error", [bi(M("ለማረጋገጥ የሚያስፈልጉ፦", "Still needed before you can confirm:")),
        data.missing_required.map((name) => h("div", {}, "• ", LABELS[name].am, " / ", LABELS[name].en))]) : null,
      h("div", { class: "checkrow" }, checkbox, h("label", { for: "confirm-ok" }, bi(M(
        "መረጃው ትክክል መሆኑን አረጋግጣለሁ", "I confirm these listing details are correct")))),
      saveButton,
      h("div", { class: "spacer" }),
      h("button", { class: "btn danger block", type: "button", onclick: cancel, disabled: busy > 0 }, bi(M("ሰርዝ", "Cancel"))));
    if (wasChecked) checkbox.checked = true;
    refresh();
  }
  draw();
  return { title: M("ዝርዝሩን ያረጋግጡ", "Review listing"), node: root };
}
