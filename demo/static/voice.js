// Everything the robot says goes through speak(). The page already shows the sentence, so for now there is nothing left to do.
//
// To give it a voice, play the sound of `text` here and return a promise that settles when the sound has ended:
//   const res = await fetch("/api/speak", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
//   const audio = new Audio(URL.createObjectURL(await res.blob()));
//   await new Promise((done) => { audio.onended = audio.onerror = done; audio.play().catch(done); });
// The page does not listen until the promise settles, so the robot never hears itself.
export async function speak(text) {}
