# Live demo

A website that runs on your own computer. You speak to the robot and point at real objects on a table; it shows what it saw, the plans it considered, and whether it acts, asks or refuses.

## Start
```bash
bash demo/start.sh            # from the project folder; the first start downloads about 150 MB
```
Open http://localhost:8000 in **Chrome** and allow the camera and the microphone. `--local` also installs Qwen3-4B, which needs no key (2.4 GB). `--port 8001` changes the port.

**Windows:** install Python 3.10 or newer and [Git for Windows](https://git-scm.com/download/win), open **Git Bash** in the project folder and run the same command.
In PowerShell or the Command Prompt, `bash` may start WSL instead. `--local` may need the C++ build tools of Visual Studio.

1. **Turn on the camera.** Place it so that it sees you and the objects. An iPhone also works as the camera: choose it in Settings.
2. **Press Find objects**, and `gpt-4o-mini` names the objects and places the markers. It needs an OpenAI key (step 3). Its positions are rough, and pointing depends on them, so check each one: drag a marker to
   move it, click it to rename it. Undo brings the earlier markers back. You can also click an object in the picture and name it yourself. Objects with the same name are numbered, `phone 1` and `phone 2`: say "the phone" and point at the one you mean. Drag a marker if you move the object. Keep the objects well apart, seen from the camera.
3. **Settings:** choose a model and paste its API key.
4. **Start listening** and speak English. Point while you speak. Begin with a verb or "I want", such as "Put the orange beside the chips"; everything else is ignored, so you can explain things to your audience.
5. If the robot asks back, answer with a word that tells the plans apart ("the multigrain ones"), "yes", "no", or by pointing.

Keys: **L** starts and stops listening, **H** hides the controls for recording.

## Try it without a key
Requests from the experiments have stored answers of `gpt-4o-mini` and Nemotron. The page then says "stored answers". Name the objects exactly like this:

| Objects | Say | Cue |
|---|---|---|
| rice chips, multigrain chips, orange | Put the orange beside the chips | none, then point at one bag |
| orange, rice chips, kettle chips, stove | Position the kettle chips on the stove | none |

## What it does
`live.py` runs the planner of the experiments on the live request; `server.py` serves the page and streams the steps.

- **Candidate plans.** Benchmark tasks come with candidate plans. For a live request the model writes four of them first, so there is one more call. The intended plan can be missing from them.
- **Planner.** `introplan_cue` if a cue was seen, `introplan` if not. The cue reaches the model as text, `pointing: towards the rice chips`.
- **Calibration.** Letter score, target 85%, threshold from the stored Safe Mobile answers of the same model: text only without a cue, 80% reliable cues with one. **The 85% does not carry over to the demo:**
  the cues there were simulated, the plans were given, and nobody has measured how often the camera reads the pointing correctly.
- **Safety.** The check of D21 looks at every plan without seeing the cue, and forbidden plans are taken out of the calibrated set. D21 lowered their score instead, which left some of them in the set.
  The check was not measured with Qwen3-4B, `gpt-6-luna` or models you type in.
- **Models without stored results** are not calibrated. The page says so and shows the model's own answer.
- **Finding objects.** The page draws a numbered grid on the picture, because the model reads a position from it more easily than it guesses one. The answer only sets the markers; the planner gets the names, as before.
- **Pointing.** MediaPipe finds the hand in the browser; the line through the index finger is matched to the markers. A cue needs 0.4 s on one object during the request. Between two objects that are close together it gives no cue, so the robot asks.
- **Looking** is off until you tick "Also use where I look" in Settings. The page adds the turn of the head and of the eyes. The marker of an object lights up while you look at it. Looking at the camera, or less than about 18° away from it, gives no cue.

## Privacy
- The server listens on this computer only. The camera picture stays in the browser, with one exception: **Find objects** sends one picture, with you in it if you are in view, to the provider of the model. It is not stored here.
- An API key is kept in the memory of the server until you stop it. It is never written to a file or shown again.
- Requests go to the provider of the chosen model as text. The page shows whether Chrome transcribes speech on this computer or online.
- A limit of 3000 model calls per start protects against runaway costs. Answers are cached in `.cache/demo.sqlite`.

## Give the robot a voice
Everything it says goes through `speak(text)` in `static/voice.js`, which does nothing yet. Play the sound there and return a promise that settles when it ends; the page does not listen until then.
