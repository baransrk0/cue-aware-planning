// Speech recognition of the browser. Uses the recogniser on this computer when Chrome has one, else Chrome's online service.
const Recognition = window.SpeechRecognition ?? window.webkitSpeechRecognition;
const LANGUAGE = "en-US";

export class Ears {
  /** on.start(), on.partial(text), on.final(text), on.problem(text), on.note(text) */
  constructor(on) { this.on = on; this.wanted = false; this.running = false; this.local = false; this.prepared = false; }
  static supported = Boolean(Recognition);

  async prepare() {
    if (this.prepared) return;
    this.prepared = true;
    const pack = { langs: [LANGUAGE], processLocally: true };
    try {
      const state = await Recognition.available(pack);
      if (state === "available") this.local = true;
      else if (state !== "unavailable") {
        this.on.note("Chrome is downloading its speech model. This happens once.");
        this.local = await Recognition.install(pack);
      }
    } catch { this.local = false; }  // an older Chrome, or Safari
  }

  async start() {
    this.wanted = true;
    await this.prepare();
    this.on.note(this.local ? "Listening. Your speech stays on this computer." : "Listening. Chrome sends your speech to its online service.");
    this.#run();
  }

  /** Stops hearing at once and drops what was not finished. */
  stop() { this.wanted = false; this.rec?.abort(); }

  #run() {
    if (!this.wanted || this.running) return;
    const rec = this.rec = new Recognition();
    Object.assign(rec, { lang: LANGUAGE, continuous: true, interimResults: true });
    if (this.local) rec.processLocally = true;
    let talking = false;
    rec.onresult = (e) => {
      if (!this.wanted) return;
      if (!talking) { talking = true; this.on.start(); }
      let partial = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const text = e.results[i][0].transcript.trim();
        if (!e.results[i].isFinal) partial += ` ${text}`;
        else if (text) { talking = false; this.on.final(text); }
      }
      if (partial && this.wanted) this.on.partial(partial.trim());
    };
    rec.onerror = (e) => {
      if (e.error === "no-speech" || e.error === "aborted") return;
      if (this.local && ["service-not-allowed", "language-not-supported"].includes(e.error)) { this.local = false; return; }
      this.wanted = false;
      this.on.problem({ "not-allowed": "Chrome may not use the microphone. Allow it next to the address bar, then start listening again.",
        "audio-capture": "No microphone was found.", network: "Chrome's speech service cannot be reached. Type your request instead." }[e.error]
        ?? `Speech recognition stopped (${e.error}). Start listening again.`);
    };
    rec.onend = () => { this.running = false; if (this.wanted) setTimeout(() => this.#run(), 150); };  // Chrome ends a session now and then
    this.running = true;
    rec.start();
  }
}
