# Shoot · Proof of concept progress

*One robot, one clip per feature. Every clip should make sense with the sound off: you explain the nuance live, the footage shows it happening. Replaces the Nov 3 version (the second, aged Reachy and the fresh vs worn shot are gone).*

Every terminal:
```
cd /d E:\HEIRLOOM\brain
.venv\Scripts\activate
```

---

## 0. Setup (10 min)

1. `python scripts\demo_cartridges.py` rebuilds the demo droids. Run it again if a take leaves wear you don't want.
2. **Unity scene**
   - Delete the second (aged) Reachy. One robot only.
   - On the Reachy, **untick Can Roll** (ReachyRig).
   - On the Reachy, **Add Component > Pulse Glow**. Press Play: a copper glow appears on the head. If it sits in the wrong spot, nudge **Eye Offset** until it's at the eye, and copy the values before you stop Play.
3. **Recording test, 15 s:** capture on the Quest, check passthrough, robot, glow and chirps on the PC.
4. **W** toggles the wear panel. Off for the basics, on for routines, passed down and learning.

## How to make every clip read

- Robot and your hands both in frame, robot near the centre.
- One action per take. Hold still 2 s before and after, so you have room to cut.
- Make gestures slower and bigger than feels natural.
- Say lines clearly, facing the robot.
- 10 to 20 s per clip is plenty.

---

## The clips

Most clips use this run (1 pm demo clock, so no routine fires by accident):
```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_year1 --clock 13:00
```

| # | Clip | Do / say | What it shows |
|---|---|---|---|
| 1 | **Heartbeat** | Sit still in front of it for 5 s. Wave. Wait 10 s. Pet its head a few times. | A slow copper glow pulsing at rest. The wave makes it quicken, then it settles back. Petting makes each beat swell deeper. |
| 2 | **It notices you** | Start across the room. Walk in, sit, lean left and right. | Notice chirp, its head follows you. Its heartbeat jumps when you sit down. |
| 3 | **Hands** | Wave. Thumbs up. Beckon. Palm out. Heart. High five. | A different reaction for each one. |
| 4 | **Petting** | Reach out slowly and rest your hand on its head, then stroke it. | It leans into your hand and purrs. |
| 5 | **Voice** | "hello". "you're such a good little robot". "what's the weather like". | Exact words work, other phrasings work, and it tilts its head and asks "huh?" when it doesn't know. |
| 6 | **Teach it a word** | Wait 10 s after a "huh". Say your word, it asks "huh?", wave within 6 s, then say the word again. | The "got it" chirp plays on the wave, and the second time it answers with hello. |
| 7 | **Sulk** | Middle finger. Thumbs up. "I'm sorry" (or pet it). | It turns away, ignores the praise, forgives you. Its glow goes faster and shallower while it sulks. |
| 8 | **Sleep** | "good night". Thumbs up. Thumbs up again. | It falls asleep with a slow dim pulse, stirs at the first thumbs up, wakes at the second. |
| 9 | **Voice memory** | "remember this", one sentence, then "let me hear it". | Antennas up while it listens, then your own voice played back through a tape filter. |
| 10 | **Photo** | Two-hand frame. "show me a memory". "not now". | Three ticks and a shutter, the photo projected on your desk, retired for good on "not now". |
| 11 | **Meeting it** | "what's your name". Then lean in close. | It shows off with a happy wiggle, then gets bashful when you lean in. |

## Routines (panel on, W)

**12a. Just hello**
```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_year1 --clock 14:00
```
Wave. Normal hello, nothing lit on the panel.

**12b. Its usual time**
```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_year1 --clock 9:58
```
Same wave. The panel lights **NOW wave around 10:13** and plays the family chirp. Cut 12a and 12b together. The panel says "demo clock", so mention that the time is set for filming.

## Passed down (panel on)

**13.**
```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\desk_student_passed_on --clock 9:58
```
Wave. The panel shows "family chirp, passed down" and "passed down from keeper L1". Same robot, new keeper, and the habit came with it.

## Learning, live (panel on)

**14.**
```
python scripts\run.py --body unity --voice --mic 2 --cartridge cartridges\demo\fresh --learn --quiet-seconds 20
```
Wave, wait for its answer. Thumbs up (or pet it) **only** for the happy wiggle, "no" to anything else, and **do nothing** when it answers with the small quiet "listen" move. About 5 s between waves. The wiggle usually wins within 2 to 3 minutes: film it all and cut it to the moment the panel's LEARNING line flips. `--quiet-seconds 20` shortens its quiet spell after a "no" from 2 minutes. Mention that in class.

---

## Skip

- The second Reachy and fresh vs worn.
- Rolling.
- The shh gesture (still your exercise). "be quiet" works.

## New since Nov 3

- **Heartbeat** (`heirloom/pulse.py`, `PulseGlow.cs`): its own resting rhythm, quicker on events, a bigger lift after time alone, deeper with care, uneven if neglected, slow asleep. 11 tests.
- **Intuitiveness pass:** petting, high five, stirring while asleep, lean-in, answers to "what's your name", plus answers to "sorry" and "wake up" when it isn't sulking or asleep.
