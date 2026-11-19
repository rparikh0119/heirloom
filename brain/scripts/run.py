"""Run Heirloom: presence + reactions + chirps (+ voice). Ctrl+C to stop.

    python scripts/run.py --body unity
    python scripts/run.py --body unity --voice          # talk to it (up close just talk, from afar say "Heirloom" first)
    python scripts/run.py --body unity --voice --mic 3  # pick a microphone (see scripts/voice_test.py --list)
    python scripts/run.py --body unity --voice --voice-model small.en   # bigger Whisper, more accurate, a bit slower
    python scripts/run.py --body unity --voice --voice-engine vosk      # the old phrase-list recogniser
    python scripts/run.py --body unity --voice --need-name              # loud room: from afar, say "Heirloom" first
    python scripts/run.py --body reachy+unity
    python scripts/run.py --body unity --gesture-debug  # print finger states twice a second, for tuning
    python scripts/run.py --body unity --cartridge cartridges/riya   # learn into a cartridge (made if missing)
    python scripts/run.py --body unity --cartridge cartridges/riya --learn-from-keys   # key presses count too
    python scripts/run.py --body unity --voice --cartridge cartridges/sim/desk_student_year1 --clock 9:58
        # demo clock: the droid thinks it's 9:58, so its 10 am moment happens while you film.
        # The overlay says "demo clock" so the footage stays honest. Only the time of day moves, not the date
    python scripts/run.py --body unity --voice --mic 2 --cartridge cartridges/riya --learn
        # add --quiet-seconds 20 for the learning take on camera (the real droid stays quiet 120 s after a "no")
        # learning loop v0: it learns which of its authored moves lands for a wave, a thumbs up, a heart.
        # Thumbs up / heart within 6 s = landed. "no" / "not now" / "shh" = missed. Silence = nothing
        # Also: family chirps drift toward what you warm to, and it picks up how you move (habits),
        # consolidated when you say good night

Two droids side by side (fresh vs worn), each brain in its own terminal, each Unity link on its own port:
    python scripts/run.py --body unity --voice --port 8765 --cartridge cartridges/fresh_test
    python scripts/run.py --body unity --voice --port 8766 --cartridge cartridges/sim/loud_family_year12

Hand gestures arrive from Unity (HandStream on the BrainLink object) and are read in the brain:
    thumbs up = good · palm out = not now · wave = hello · beckon = curious · middle finger = offended
    heart (both hands) = love

In the Unity Editor, number keys (Game view focused) send events:
    1 wave   2 good job   3 not now   4 go to sleep   5 wake up   6 curious
    7 offended   8 scold ("no")   9 sorry   0 heart
"""
import argparse
import shutil
import time
from datetime import date, datetime, timedelta

from heirloom.body import make_body
from heirloom.brain import HeirloomBrain
from heirloom.cartridge import Cartridge
from heirloom.events import Event, as_event
from heirloom.link import LinkServer
from heirloom.perception.gestures import GestureDetector

HZ = 30


def _label_from(folder: str) -> str:
    """cartridges/sim/loud_family_year12 -> LOUD FAMILY  YEAR 12.  cartridges/fresh_test -> FRESH TEST"""
    import re
    from pathlib import Path
    name = Path(folder).name.replace("_", " ")
    name = re.sub(r"(year|month|day)(\d+)", r" \1 \2", name)
    return " ".join(name.upper().split())


def _clock_offset(text: str) -> timedelta:
    """'9:58' -> how far to move the computer clock so it reads 9:58 today."""
    try:
        h, m = (int(x) for x in text.split(":"))
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError
    except ValueError:
        raise SystemExit(f"--clock wants a time of day like 9:58 or 15:30, not {text!r}")
    real = datetime.now()
    return real.replace(hour=h, minute=m, second=0, microsecond=0) - real


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--body", default="unity")
    parser.add_argument("--voice", action="store_true", help="listen through the microphone")
    parser.add_argument("--mic", type=int, default=None, help="microphone number")
    parser.add_argument("--voice-engine", choices=["whisper", "vosk"], default="whisper",
                        help="whisper understands ordinary speech (D63). vosk only knows the phrase list")
    parser.add_argument("--voice-model", default="base.en", help="Whisper size: tiny.en, base.en, small.en")
    parser.add_argument("--need-name", action="store_true",
                        help="loud rooms: from further away, say 'Heirloom' first. Off by default, just talk (D64)")
    parser.add_argument("--gesture-debug", action="store_true", help="print what each finger is doing")
    parser.add_argument("--cartridge", default=None, help="folder of the cartridge to learn into")
    parser.add_argument("--port", type=int, default=8765, help="link port. A second droid uses 8766")
    parser.add_argument("--name", default=None, help="label on the overlay (default: from the cartridge folder)")
    parser.add_argument("--learn-from-keys", action="store_true",
                        help="let Unity key presses leave wear (off by default, so testing doesn't change the droid)")
    parser.add_argument("--learn", action="store_true",
                        help="learning loop v0: learn which authored move lands (needs --cartridge)")
    parser.add_argument("--clock", default=None,
                        help="demo clock: pretend it's this time of day (e.g. 9:58), so a moment happens on camera")
    parser.add_argument("--quiet-seconds", type=float, default=None,
                        help='demo: how long it stays quiet after a "no" (default 120). 20 lets the learning take finish on camera')
    args = parser.parse_args()
    offset = _clock_offset(args.clock) if args.clock else None

    cartridge = None
    if args.cartridge:
        from pathlib import Path
        path = Path(args.cartridge)
        cartridge = Cartridge.open(path) if (path / "cartridge.json").exists() else Cartridge.create(path)
        cartridge.seat(args.body)
        print(f"[cartridge] {path}  droid {cartridge.droid.get('id')}  {cartridge.health()[1]}")

    voice = None
    if args.voice and args.voice_engine == "whisper":
        from heirloom.perception.whisper_voice import WhisperListener   # only needs faster-whisper when used
        voice = WhisperListener(mic=args.mic, model=args.voice_model, require_wake_word=args.need_name).start()
    elif args.voice:
        from heirloom.perception.voice import VoiceListener   # only needs vosk when used
        voice = VoiceListener(mic=args.mic, require_wake_word=args.need_name).start()

    meaning = None
    if args.voice and args.voice_engine == "whisper":
        try:
            from heirloom.perception.meaning import Meaning
            t0 = time.perf_counter()
            meaning = Meaning()
            print(f"[meaning] ready in {time.perf_counter() - t0:.1f} s: understands sentences it has no exact words for")
        except ImportError:
            print("[meaning] off (python -m pip install fastembed==0.9.1 to understand any phrasing)")

    link = LinkServer.get(port=args.port)
    with make_body(args.body) as body:
        # Nov 18: with the headset's speaker and mic, Patina heard her own chirps (and played-back
        # memories) and answered them, over and over. While she is making a sound, the mic is ignored.
        if voice is not None and hasattr(voice, "deaf_until"):
            import io
            import wave
            from heirloom.sound import render as _render, to_wav_bytes as _to_wav

            def _deafen(wav: bytes) -> None:
                try:
                    with wave.open(io.BytesIO(wav)) as w:
                        secs = w.getnframes() / float(w.getframerate())
                except Exception:
                    secs = 1.5
                voice.deaf_until = max(voice.deaf_until, time.monotonic() + secs + 0.4)

            _play_sound, _play_clip = body.play_sound, body.play_clip

            def _sound_deaf(name):
                try:
                    _deafen(_to_wav(_render(name)))
                except Exception:
                    voice.deaf_until = max(voice.deaf_until, time.monotonic() + 1.5)
                _play_sound(name)

            def _clip_deaf(wav):
                _deafen(wav)
                _play_clip(wav)

            body.play_sound, body.play_clip = _sound_deaf, _clip_deaf
        print("Waiting for Unity to connect (press Play)...")
        link.wait_for_client()
        ignores = set() if args.learn_from_keys else {"unity"}

        def build(cart, label=None):
            """A brain on this cartridge. Called again to swap one in without restarting.

            Nov 15: on Thursday several people try it one after another, and between them nobody
            is going to walk to a laptop and retype a command. Everything that defines who the
            droid is lives in the cartridge, so a swap is a new brain on the same body, which is
            the same claim the project makes out loud.
            """
            b = HeirloomBrain(play_sound=body.play_sound, show_photo=body.show_photo, play_clip=body.play_clip,
                              take_photo=body.take_photo, meaning=meaning,
                              cartridge=cart, wear_ignores=ignores, learn=args.learn and cart is not None)
            b.label = label or args.name or (_label_from(str(cart.folder)) if cart else "NO CARTRIDGE")
            if offset is not None:
                b.demo_clock = True
                b.now = datetime.now() + offset
            return b

        brain = build(cartridge)
        if args.learn:
            print("[learn] on: learns which move lands, logged to <cartridge>/logs/decisions.jsonl" if cartridge
                  else "[learn] off: --learn needs a --cartridge to keep what it learns")
        if args.quiet_seconds is not None:
            import heirloom.wear.responses as responses
            real = responses.QUIET_S
            responses.QUIET_S = max(0.0, args.quiet_seconds)
            print(f'[learn] demo: quiet for {responses.QUIET_S:.0f} s after a "no" (the real droid waits {real:.0f} s)')
        brain.label = args.name or (_label_from(args.cartridge) if args.cartridge else "NO CARTRIDGE")
        if cartridge:
            print("[dials] " + "  ".join(f"{k} {v:.3f}" for k, v in brain.character.dials.items()))
            print("[wear] learning from hands and voice" + (" and keys" if args.learn_from_keys else " (keys don't count)"))
            ws = brain.wear_state()
            worn = "  ".join(f"{v['name']} {v['settled']:.2f}/{v['character']:.2f}" for v in ws["moves"]) or "none yet"
            print(f"[patina] settled/character: {worn}")
            print(f"[patina] rust {ws['rust']:.2f}, notices you at {ws['notice_m']:.2f} m")
        if offset is not None:
            brain.demo_clock = True
            brain.now = datetime.now() + offset
            print(f"[clock] demo clock: it thinks it's {brain.now:%H:%M} (really {datetime.now():%H:%M})")
        if getattr(brain, "moments", None):
            print("[moments] routines it knows: " + ", ".join(
                f"{m.get('tag') or m['name']}{' (asleep)' if m.get('dormant') else ''}"
                for _, m in sorted(brain.moments.items(), key=lambda kv: kv[1]["at"])))
        problems = [(n, m) for n, ok, m in brain.health() if not ok]
        print(f"[health] {len(brain.health())} modules checked, " + (f"{len(problems)} problem(s):" if problems else "all ok"))
        for name, msg in problems:
            print(f"  ! {name}: {msg}")
        # Count on from the guests already on disk. Nov 16: this started at 0 every launch, and reset
        # deletes the folder it is about to make, so a brain restart mid-demo would have wiped guest_1.
        from pathlib import Path as _P
        _root = _P(args.cartridge).parent if args.cartridge else _P("cartridges/demo_live")
        _seen = [int(p.name[6:]) for p in _root.glob("guest_*") if p.name[6:].isdigit()] if _root.exists() else []
        guests = [max(_seen, default=0)]
        if _seen:
            print(f"[demo] {len(_seen)} guest cartridge(s) already here, next person is guest {guests[0] + 1}")
        swapped = [None]            # a line for the overlay after a swap

        def demo_command(cmd):
            """Unity asks for a cartridge change. Nothing here touches the terminal.

                {"type":"command","name":"reset"}                 the next person, a blank droid
                {"type":"command","name":"load","which":"guest_2"}  back to someone earlier
                {"type":"command","name":"blank"}                  a blank one, to prove the body is not the self
            """
            nonlocal brain
            name = (cmd or {}).get("name")
            root = Path(args.cartridge).parent if args.cartridge else Path("cartridges/demo_live")
            if name == "reset":
                guests[0] += 1
                folder = root / f"guest_{guests[0]}"
                if folder.exists():
                    shutil.rmtree(folder)
                cart = Cartridge.create(folder, on=date.today())
                cart.seat(args.body)
                brain = build(cart, label=f"GUEST {guests[0]}")
                swapped[0] = f"blank droid, guest {guests[0]}"
            elif name == "blank":
                folder = root / "blank_proof"
                if folder.exists():
                    shutil.rmtree(folder)
                cart = Cartridge.create(folder, on=date.today())
                cart.seat(args.body)
                brain = build(cart, label="BLANK")
                swapped[0] = "a blank cartridge in the same body"
            elif name == "load" and cmd.get("which"):
                folder = root / str(cmd["which"]).replace("..", "")
                if not folder.exists():
                    print(f"[demo] no cartridge at {folder}")
                    return
                cart = Cartridge.open(folder)
                cart.seat(args.body)
                brain = build(cart, label=folder.name.upper())
                swapped[0] = f"{folder.name}, as it was left"
            else:
                print(f"[demo] don't know the command {name!r}")
                return
            print(f"[demo] {swapped[0]}  ({brain.label})")

        gestures = GestureDetector(debug=args.gesture_debug)
        last_mode, last, last_moment, last_hands = None, time.perf_counter(), None, None
        wear, next_wear = brain.wear_state(), 0.0
        try:
            while True:
                now = time.perf_counter()
                dt, last = now - last, now

                if offset is not None:
                    brain.now = datetime.now() + offset     # the demo clock keeps ticking at real speed

                # Every sense feeds the same stream. The source is kept so the brain knows how it heard.
                command = link.take("command")
                if command:
                    demo_command(command)
                    wear, next_wear = brain.wear_state(), 0.0
                events = [Event(n, source="unity", data=d) for n, d in link.pop_events()]
                photo = link.take("photo")
                if photo and photo.get("image_b64"):           # the camera answered a "take a picture"
                    import base64
                    events.append(Event("photo_taken", source="camera",
                                        data={"jpeg": base64.b64decode(photo["image_b64"])}))
                events += [as_event(e, "voice") for e in (voice.pop_events() if voice else [])]
                user = link.latest("user", max_age=0.5)
                head = user["head"] if user else None
                hands = link.latest("hands", max_age=0.3)
                events += [as_event(e, "hands") for e in gestures.step(dt, hands, head)]
                if hands is not None and hands is not last_hands:     # habits: each new message once, in memory only
                    brain.sense_body(hands, head, user.get("roll") if user else None)
                    last_hands = hands
                for event in events:
                    print(f"[event] {event}")
                    brain.handle(event)

                pose, info = brain.step(dt, tuple(user["head"]) if user else None)
                if voice:   # up close, no name needed (D61). Your real distance, even while it gives you space or sulks
                    near = user is not None and sum(v * v for v in user["head"]) ** 0.5 < brain.presence.cfg.notice_distance
                    voice.addressed = near
                body.set_target(pose)
                if now >= next_wear:                  # wear changes slowly, so once a second is plenty
                    wear, next_wear = brain.wear_state(), now + 1.0
                link.broadcast({"type": "state", **info, "wear": wear})

                if brain.moment != last_moment:
                    if brain.moment:
                        line = next((w.explain(brain.moment) for w in brain.wear if w.name == "moments"), brain.moment)
                        print(f"[moment] {brain.moment} {line}")
                        wear, next_wear = brain.wear_state(), now + 1.0   # show it on the overlay right away
                    last_moment = brain.moment
                if info["mode"] != last_mode:
                    print(f"[mode] {info['mode']}")
                    last_mode = info["mode"]
                time.sleep(max(0.0, 1.0 / HZ - (time.perf_counter() - now)))
        except KeyboardInterrupt:
            body.rest(1.0)
        finally:
            if voice:
                voice.stop()


if __name__ == "__main__":
    main()
