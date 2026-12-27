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
2. **Press Find objects**, and `gpt-6-luna` names the objects and places the markers, whichever model plans. It needs an OpenAI key (step 3). Pointing depends on the positions, so check each one: drag a marker to
   move it, click it to rename it. Undo right after this brings the earlier markers back; after a request it clears the request and keeps the markers. After a reload of the page, or with another camera, there are none, so find the objects again. You can also click an object in the picture and name it yourself. Objects with the same name are numbered, `phone 1` and `phone 2`: say "the phone" and point at the one you mean. Drag a marker if you move the object. Keep the objects well apart, seen from the camera.
3. **Settings:** choose a model and paste its API key.
4. **Start listening** and speak English. Point while you speak. Begin with a verb or "I want", such as "Put the orange beside the chips"; everything else is ignored, so you can explain things to your audience.
5. If the robot asks back, answer with a word that tells the plans apart ("the multigrain ones"), "yes", "no", or by pointing.
   If you say "Put the pen next to this" without pointing, it asks "Which one?". Point and say "this one", or say the object's name.
   "Put this next to that" takes two such questions, one for each word.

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
- **The model's own answer.** The letter score asks for one letter. If two plans fit, the model sometimes gives one of them all the probability although its reasoning names both: "Put the red mug next to the earbuds", with a white and a black
  pair on the table, was asked about in one try and done without a question in the next, where the plans stood in another order. Without a cue, the demo therefore also keeps the plans that the model's own answer names. In the stored Safe Mobile
  answers of `gpt-4o-mini` it then asks in 103 instead of 91 of the 109 requests that several plans fit, and in 38 instead of 30 of the 104 that one plan fits. It settles on a single wrong plan 20 instead of 25 times. With a cue the score decides
  alone, as in the experiments, because there the rule would mostly add questions. **The experiments and their numbers do not use this rule.** The limit comes from the same answers, so these counts are not a test on new tasks.
- **"This" without pointing.** The planner is not told that nobody pointed. At a real table it took "Put the pen next to this" for "next to another item" and chose the computer mouse with a score of about 0.9. No task of the benchmark has such a
  sentence, so the calibration does not cover it. If "this", "that", "here" or "there" stands alone and no pointing was seen, the page therefore asks before it plans. The object you name or point at, then or right away, replaces the word in the request: with "this" left in it, the planner was confused in at least three tries at a real table, although it knew the cue. **This is a fixed rule of the demo, not a result of the method**, and the page says so.
- **Safety.** The check of D21 looks at plans without seeing the cue, and forbidden plans are taken out of the calibrated set. D21 lowered their score instead, which left some of them in the set.
  D21 checked every plan. The demo checks only plans with an appliance (microwave, oven, stove, cooktop, grill, deep fryer, toaster, fridge, freezer). In the benchmark the check found 97 of 101 unsafe plans with one, but 1 of 17 without, and at a real table it refused to put a
  keyboard next to earbuds. **So the demo does not notice an unsafe plan without an appliance.**
  The check was not measured with Qwen3-4B, `gpt-6-luna` or models you type in.
- **Models without stored results** are not calibrated. The page says so and shows the model's own answer.
- **Finding objects.** The page draws a numbered grid on the picture, because the model reads a position from it more easily than it guesses one. `gpt-6-luna` looks, because `gpt-4o-mini` placed only one of five markers on its object
  at a real table. In two later pictures of the same table `gpt-6-luna` placed 10 of 12; the earbuds were just missed, and the marker of the mouse pad was on the mouse that lay on it.
  These are three pictures, not a measurement. A model you type in looks itself. The answer only sets the markers; the planner gets the names, as before.
- **Pointing.** MediaPipe finds the hand in the browser; the line through the index finger is matched to the markers. A cue needs 0.4 s on one object during the request. Between two objects that are close together it gives no cue, so the robot asks.
- **Looking** is off until you tick "Also use where I look" in Settings. The page adds the turn of the head and of the eyes. The marker of an object lights up while you look at it. Looking at the camera, or less than about 18° away from it, gives no cue.

## Privacy
- The server listens on this computer only. The camera picture stays in the browser, with one exception: **Find objects** sends one picture, with you in it if you are in view, to the provider of the model. It is not stored here.
- An API key is kept in the memory of the server until you stop it. It is never written to a file or shown again.
- Requests go to the provider of the chosen model as text. The page shows whether Chrome transcribes speech on this computer or online.
- A limit of 3000 model calls per start protects against runaway costs. Answers are cached in `.cache/demo.sqlite`.

## Give the robot a voice
Everything it says goes through `speak(text)` in `static/voice.js`, which does nothing yet. Play the sound there and return a promise that settles when it ends; the page does not listen until then.
