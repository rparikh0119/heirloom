# Shoot · Progress check (Thursday)

*Every working feature, in the order that needs the fewest restarts. Replaces shoot-oct28.md. Everything below was run through the brain on Nov 3 and behaves as written, except where it says "check".*

Every terminal starts with:
```
cd E:\HEIRLOOM\brain
.venv\Scripts\activate
```

---

## 0. Before the headset goes on (10 min)

1. `python scripts\demo_cartridges.py`. Rebuilds the four demo droids so their years end today. Run it again between takes if a take left wear on a droid.
2. `python scripts\meaning_check.py --file scripts\my_lines.txt`. Look at the teaching words near the bottom. "beep boop buddy" scored 0.45 last time and the line is 0.50, so it works but with a thin margin. If one of zoop zoop, bleep bloop, hey noodle or yo pickle scores under 0.40 toward every command, use that one in shot 6 instead.
3. Unity: open the project and press Play once without the headset. The two scripts that changed on Oct 27 already compiled (the build is newer than both), so this is only a glance at the console.
4. **Recording test, 15 seconds.** Run shot 1, capture on the Quest, check the clip on the PC: passthrough, the robot, chirps audible. If the headset capture misses the PC app or its audio, fall back to the Unity Game view in OBS plus a phone filming you from behind.
5. OBS (optional): record the terminal too. The `[event]`, `[understood]`, `[moment]`, `[learn]` lines are good B-roll for a non-robotics audience.
6. Overlay: **W** (Game view focused) shows or hides the wear panel. Hidden for section A, shown from B on.

---

## A · Base features (one run, worn droid)

```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_year1 --clock 13:00
```
Why `--clock 13:00`: this droid has routines at about 10:13, 3:26 pm and 11:26 pm, and each one counts for 45 minutes either side. Filming at the real time, a wave between 9:28 and 10:58, a thumbs up or beckon between 2:41 and 4:11, or "good night" between 10:41 pm and 12:11 am would play a family chirp instead of the normal one. 1 pm is clear of all of them. The panel is hidden here, so the demo clock never shows.

| # | Shot | Do / say | What should happen |
|---|---|---|---|
| 1 | Presence | Walk in from across the room, sit at the desk. Lean left and right. Step away. | Notice chirp at about 2.7 m, head and base follow you, glances around when you leave. |
| 2 | Hands | Wave. Thumbs up. Beckon. Palm out. Heart with both hands. | hello, happy, curious, backs off, love. |
| 3 | Voice, exact | "hello", "good job", "come here" | Same reactions, no wake word needed up close. |
| 4 | Voice, any phrasing | "you're such a good little robot", "I'm so proud of you" | Understood by meaning (terminal: `[understood] ... (meaning 0.6x)`). |
| 5 | It asks instead of guessing | "what's the weather like" | Head tilt, "huh?" chirp. |
| 6 | It learns your word | **Wait 10 s after shot 5** (it only asks "huh?" once every 8 s). Say "beep boop buddy" → "huh?" → wave within 6 s → say "beep boop buddy" again | The "oh, got it" chirp plays **on the wave**. The second time you say it, it answers with hello. Terminal: `[learned]`. |
| 7 | Sulk and forgive | Middle finger (or "get lost"). Thumbs up. Then "I'm sorry" or a heart. | Turns away and sulks, ignores the thumbs up, forgives on sorry or heart. |
| 8 | Sleep and wake | "good night". Thumbs up. "good morning". | Yawns and sleeps, ignores praise, stretches awake. |
| 9 | Voice memory | "remember this", one sentence. Then "let me hear it". | Records, "saved" chirp, plays it back through the tape filter between two soft chirps. |
| 10 | Photo | Two-hand frame (or "take a picture"). Then "show me a memory". Then "not now" while it projects. | Three ticks, shutter, "saved". Photo projected on the desk. "not now" retires that photo for good. |

---

## B · Routines and the family chirp

Overlay on (W).

**B1. Any wave is just hello**
```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_year1 --clock 14:00
```
Real wave with your hand (number keys never count). Core hello chirp. Panel: "14:00 demo clock", ROUTINES list, nothing lit.

**B2. Same wave at its usual time**
```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_year1 --clock 9:58
```
Wave. Panel lights **NOW wave around 10:13**, "family chirp", "seen on ~210 days since Nov 2025", "keeper L1 · a student at a desk". The chirp is the family version of hello. The NOW line stays up for about 90 seconds after the wave.

Say it on camera or in the edit: the time is faked so it can be filmed now, and the panel says "demo clock".

---

## C · Passed down (the core question)

```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_passed_on --clock 9:58
```
The same droid, handed to a new keeper today. Before you wave, ROUTINES shows the old keeper's routines marked "· L1". Wave. Panel: **NOW wave around 10:13**, "family chirp, passed down", "keeper L2 · the next keeper", "passed down from keeper L1 · a student at a desk".

What it learned came with it, on camera.

---

## D · Fresh vs worn, side by side

Two terminals, Unity scene with both droids.
```
python scripts\run.py --body unity --voice --mic 2 --port 8765 --cartridge cartridges\demo\fresh
python scripts\run.py --body unity --port 8766 --cartridge cartridges\demo\loud_family_year12 --learn
```
Only one brain gets the mic. Use hands for the worn one. Wave at each, thumbs up at each.

- Fresh: stiff, answers a wave with the designed hello.
- Worn: fluent, answers a wave with the **happy wiggle**, moves quicker and bigger.
- Worn panel: "LEARNING wave · (time of day) -> happy · worked about 30 of 30" and "moves like: quicker, bigger, busier · L1 100%". The time of day is the real one (morning, afternoon, evening or night).

`--learn` is live on the worn one, so don't say "no" to it unless you mean it. `demo_cartridges.py` resets it.

---

## E · B-roll from the PC (no headset)

- `python scripts\time_skip.py --profile desk_student --years 1`. The "routines it noticed" line.
- `python scripts\dialect_listen.py`, then `00_all_in_a_row.wav` over the B shots. **Listen first**: none of the chirp changes have been heard yet.
- `python tests\test_wear_moments.py`. A screen of PASS lines.
- `python scripts\learn_sim.py`. Learning curves for 30 fake owners.

---

## F · Learning loop, live

```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\fresh --learn --quiet-seconds 20
```
Overlay on. Wave, wait for its answer. Thumbs up **only** when it answers with the happy wiggle. Say "no" to hello or curious. When it answers with the small quiet "listen" move, **do nothing**: that's it keeping quiet after a "no", and reacting to it teaches nothing useful. Leave about 5 seconds between waves.

`--quiet-seconds 20` shortens its quiet spell after a "no" from 2 minutes to 20 seconds, so the take fits. Same honesty as the demo clock: say so in the edit. In the Nov 3 simulation of this exact take, the wiggle won four waves in a row after about 2 minutes (19 to 28 waves). Plan a 3 to 4 minute take and cut it down.

Family chirp drift: run `desk_student_year1 --clock 9:58 --learn`, wave, thumbs up right after the family hello. Panel: "family chirp drifted: +0.x% pitch". One step is tiny on purpose, so it's a panel shot, not an audio one.

---

## Skip

- Rolling (dropped with the wheels).
- The shh gesture (`shh.py` is still your exercise, 5 of 6). Saying "be quiet" works.

---

## Fixed on Nov 3

- **Learning take could never finish.** A "no" to its quiet answer restarted the 2-minute quiet spell, so with a "no" every 5 seconds it stayed quiet forever. Now a "no" to an answer it was already keeping quiet doesn't restart it. New test in `tests\test_learning.py` (14/14).
- **`--quiet-seconds`** added to `run.py` for the learning take.
- **Section A** now runs on a neutral demo clock so no routine fires mid-take.
- **Shot list corrections:** the routine is at 10:13 now (not 10:03), the "oh, got it" chirp plays on the wave, and shot 6 needs 10 s after shot 5.

## Still only you can check

- Hearing the chirps (E).
- Teaching word score on your PC (step 0.2).
- Live gestures and voice in the headset, the head roll sign, and the panel text at real size.
