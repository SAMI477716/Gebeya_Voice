// Microphone recording with MediaRecorder. Audio stays in the browser until the user chooses
// "Use this voice note", then it is sent once to our own server.

const PREFERRED_TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];
export const MAX_SECONDS = 120;

export const micSupported = () => Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);

export class Recorder {
  constructor() { this.stream = null; this.recorder = null; this.chunks = []; this.timer = null; }

  async start(onTick, onAutoStop) {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeType = PREFERRED_TYPES.find((type) => MediaRecorder.isTypeSupported(type));
    this.recorder = new MediaRecorder(this.stream, mimeType ? { mimeType } : undefined);
    this.chunks = [];
    this.recorder.addEventListener("dataavailable", (event) => { if (event.data.size) this.chunks.push(event.data); });
    this.recorder.start();
    const started = Date.now();
    this.timer = setInterval(() => {
      const seconds = Math.floor((Date.now() - started) / 1000);
      onTick(seconds);
      if (seconds >= MAX_SECONDS) onAutoStop();
    }, 250);
  }

  stop() {
    return new Promise((resolve) => {
      clearInterval(this.timer);
      this.recorder.addEventListener("stop", () => {
        this.stream.getTracks().forEach((track) => track.stop());
        resolve(new Blob(this.chunks, { type: this.recorder.mimeType || "audio/webm" }));
      }, { once: true });
      this.recorder.stop();
    });
  }

  cancel() {
    clearInterval(this.timer);
    if (this.recorder && this.recorder.state !== "inactive") this.recorder.stop();
    if (this.stream) this.stream.getTracks().forEach((track) => track.stop());
  }
}

export const formatTime = (seconds) => `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;

export function micErrorMessage(error) {
  if (error && (error.name === "NotAllowedError" || error.name === "SecurityError")) {
    return { am: "ማይክሮፎን አልተፈቀደም። እባክዎ በጽሑፍ ይጻፉ ወይም በቴሌግራም ቅንብር ማይክሮፎኑን ይፍቀዱ።",
             en: "Microphone access was blocked. Please type instead, or allow the microphone in Telegram settings." };
  }
  return { am: "ማይክሮፎን አልተገኘም። እባክዎ በጽሑፍ ይጻፉ።", en: "No microphone was found. Please type instead." };
}
