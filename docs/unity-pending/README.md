# Unity changes waiting for you (Nov 4)

Not in Assets on purpose: they haven't been compiled, and a compile error would stop Play mode. Add them after Thursday's footage.

## 1. One line in HeirloomLink.cs

In the `Wear` class, after the `habits_line` field:

Old:
```
            public string habits_line;    // "quicker, bigger · L1 40%": how it has picked up its keepers' way of moving
```
New:
```
            public string habits_line;    // "quicker, bigger · L1 40%": how it has picked up its keepers' way of moving
            public string hint;           // a short line when someone seems stuck, empty when they're fine (StuckHint.cs)
```

## 2. StuckHint.cs

Copy `StuckHint.cs` into `Assets/Heirloom/Scripts/`. In the scene: GameObject > 3D Object > Text - TextMeshPro, add the StuckHint component, drag in the BrainLink object and the Reachy (ReachyRig). Press Play: after 20 s of nothing it understands, a line appears under the robot.

## 3. WearTint.cs (patina stages)

Replace `Assets/Heirloom/Scripts/WearTint.cs` with this folder's `WearTint.cs`. The robot then tints through the six patina stages as it wears in: bright copper when fresh, verdigris for the oldest droids. The six colours are editable in the Inspector. Strength 0 shows the original white Reachy. The old version multiplied toward "aged ivory".

## 4. ReachyRig: untick Can Roll

The wheels are gone, so beckoning shouldn't slide it across the desk.
