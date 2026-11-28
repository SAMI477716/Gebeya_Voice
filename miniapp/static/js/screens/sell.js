import { api } from "../api.js";
import { Recorder, formatTime, micErrorMessage, micSupported } from "../recorder.js";
import { banner, bi, errorMessage, fill, h, icon, M } from "../ui.js";
import { state } from "../state.js";

const EXAMPLE = "ነጭ ጤፍ 5 ኩንታል አዳማ ገበያ 9500 ብር";

function voicePanel(onError, goReview) {
  const recorder = new Recorder();
  let phase = "idle"; // idle | recording | recorded | processing
  let blob = null;
  const root = h("div", { class: "card" });

  function stopAndKeep() {
    recorder.stop().then((recorded) => { blob = recorded; phase = "recorded"; draw(); });
  }

  async function toggle() {
    if (phase === "recording") { stopAndKeep(); return; }
    try {
      await recorder.start((seconds) => { const t = root.querySelector(".timer"); if (t) t.textContent = formatTime(seconds); }, stopAndKeep);
      phase = "recording";
      draw();
    } catch (error) {
      onError(micErrorMessage(error));
    }
  }

  async function use() {
    phase = "processing"; draw();
    try {
      const { review } = await api.createVoiceDraft(blob);
      state.voiceBlob = blob;
      goReview(review.draft_id);
    } catch (error) {
      phase = "recorded"; draw();
      onError(errorMessage(error));
    }
  }

  function draw() {
    const recording = phase === "recording";
    const audioUrl = blob ? URL.createObjectURL(blob) : null;
    fill(root,
      h("div", { class: "mic-wrap" },
        h("button", { class: `mic${recording ? " recording" : ""}`, type: "button", onclick: toggle,
                      disabled: phase === "processing", "aria-label": recording ? "Stop recording" : "Start recording" },
          icon(recording ? "stop" : "mic"))),
      h("div", { class: "timer", "aria-live": "off" }, formatTime(0)),
      h("div", { class: "center", "aria-live": "polite" }, bi(
        phase === "recording" ? M("እየቀዳሁ ነው… ለማቆም ይጫኑ", "Recording… tap to stop")
        : phase === "processing" ? M("እያዳመጥኩ ነው… ትንሽ ይጠብቁ", "Listening… please wait")
        : phase === "recorded" ? M("ቅጂው ዝግጁ ነው", "Recording ready")
        : M("ለመናገር ይጫኑ", "Tap to record"))),
      phase === "recorded" ? h("div", { class: "stack", style: "margin-top:12px" },
        h("audio", { controls: true, src: audioUrl, style: "width:100%" }),
        h("button", { class: "btn primary block", type: "button", onclick: use }, icon("check"), bi(M("ይህን ድምፅ ተጠቀም", "Use this voice note"))),
        h("button", { class: "btn danger block", type: "button", onclick: () => { blob = null; phase = "idle"; draw(); } },
          icon("trash"), bi(M("አጥፋና እንደገና ቅዳ", "Discard and record again")))) : null,
      h("div", { class: "example" }, bi(M("ምሳሌ", "Example")), h("div", {}, `“${EXAMPLE}”`)));
    if (phase === "idle") root.querySelector(".timer").textContent = formatTime(0);
  }
  draw();
  return root;
}

function textPanel(onError, goReview) {
  const input = h("textarea", { id: "sell-text", maxlength: "2000", placeholder: EXAMPLE, "aria-label": "Listing text" });
  const button = h("button", { class: "btn primary block", type: "button" }, bi(M("ወደ ማረጋገጫ ቀጥል", "Review listing")));
  button.addEventListener("click", async () => {
    if (!input.value.trim()) { onError(M("እባክዎ መጀመሪያ ይጻፉ።", "Please type something first.")); return; }
    button.disabled = true;
    try {
      const { review } = await api.createDraft(input.value);
      goReview(review.draft_id);
    } catch (error) {
      onError(errorMessage(error));
    } finally { button.disabled = false; }
  });
  return h("div", { class: "card stack" },
    h("label", { class: "field", for: "sell-text" }, bi(M("ምን መሸጥ ይፈልጋሉ?", "What do you want to sell?"))),
    input,
    h("div", { class: "hint" }, "ምርት፣ መጠን፣ ገበያ እና ዋጋ ይጥቀሱ · Mention the crop, amount, market and price."),
    button);
}

export default async function sell() {
  if (!state.me.can_submit) {
    return { title: M("ምርት ሽጥ", "Sell"), node: banner("warn", bi(M(
      "መመዝገብ ለጊዜው ለተፈቀደላቸው የሙከራ ተጠቃሚዎች ብቻ ነው።", "Listing is limited to approved demo users for now."))) };
  }
  const message = h("div", { "aria-live": "assertive" });
  const onError = (m) => message.replaceChildren(banner("error", bi(m)));
  const goReview = (id) => { location.hash = `#/review/${id}`; };
  const panel = h("div", {});
  const tabVoice = h("button", { role: "tab", type: "button" }, icon("mic"), " ", bi(M("በድምፅ", "Voice")));
  const tabText = h("button", { role: "tab", type: "button" }, bi(M("በጽሑፍ", "Text")));
  function select(mode) {
    tabVoice.setAttribute("aria-selected", String(mode === "voice"));
    tabText.setAttribute("aria-selected", String(mode === "text"));
    message.replaceChildren();
    panel.replaceChildren(mode === "voice" ? voicePanel((m) => { onError(m); }, goReview) : textPanel(onError, goReview));
  }
  tabVoice.addEventListener("click", () => select(micSupported() ? "voice" : "text"));
  tabText.addEventListener("click", () => select("text"));
  const node = h("div", {}, h("div", { class: "tabs", role: "tablist" }, tabVoice, tabText), message, panel);
  if (micSupported()) select("voice");
  else { select("text"); onError(M("ይህ መሣሪያ ድምፅ መቅዳት አይደግፍም። እባክዎ ይጻፉ።", "This device cannot record audio. Please type instead.")); }
  return { title: M("ምርት ሽጥ", "Sell"), node };
}
