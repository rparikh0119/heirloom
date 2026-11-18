using System;
using System.Collections.Generic;
using System.Text;
using TMPro;
using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// The run sheet, inside the headset. A slim card beside Patina with three things to try. When one
    /// gets done it's struck through for a moment and the next one takes its place, so the card moves
    /// with the person instead of being read once. A suggestion nobody tries in 45 s goes to the back.
    ///
    /// Nobody touches it between people: a new label from the brain (GUEST 3) starts a fresh card.
    ///
    /// How each one is known to be done, from what Unity can see:
    ///   say hi            the brain plays "hello"           good job        the brain plays "happy"
    ///   take a picture    mode goes to shooting            show a memory   mode goes to showing
    ///   something unknown the brain plays its echo         what you know   mode goes to recounting
    ///   pick her up       PatinaHandling sent picked_up
    /// During the recount the card shows the line it is claiming (recount_line), so observers can read it.
    /// The brain's stuck hint (35 s) shows underneath. While placing, the card tells Riya what to do.
    /// </summary>
    public class PromptCard : MonoBehaviour
    {
        public HeirloomLink link;
        public ReachyRig rig;
        public PatinaHandling handling;
        [Tooltip("Where the card sits, relative to the robot's head: right, up, toward you (metres). Negative x = her left, opposite the wear panel")]
        public Vector3 offset = new Vector3(-0.2f, -0.03f, 0f);
        [Tooltip("Text size. 0.15 is about 15 mm tall")]
        public float textSize = 0.15f;
        public int slots = 3;
        [Tooltip("Seconds before an untried suggestion makes way for another")]
        public float rotateAfter = 45f;

        const string Cream = "#E6BE85", Verdigris = "#73CAB1", Dim = "#90774E", Rust = "#C0602E";

        class Prompt
        {
            public string id, text;
            public Func<PromptCard, bool> open;
        }

        // The order they come up in. Gates keep the card honest: a memory only after there's a photo,
        // the recount only once there's something in the cartridge for it to recount.
        static readonly Prompt[] All =
        {
            new Prompt { id = "hi", text = "Say \"hi\"" },
            new Prompt { id = "unknown", text = "Tell her something she doesn't know" },
            new Prompt { id = "heart", text = "Make her a heart, one hand or two" },
            new Prompt { id = "pickup", text = "Pick her up" },
            new Prompt { id = "good", text = "Say \"good job\"", open = c => c._done.Contains("hi") },
            new Prompt { id = "pet", text = "Pet her head", open = c => c._done.Count >= 2 },
            new Prompt { id = "photo", text = "Say \"take a picture\"", open = c => c._done.Count >= 2 },
            new Prompt { id = "memory", text = "Say \"show me a memory\"", open = c => c._done.Contains("photo") },
            new Prompt { id = "shh", text = "Finger to your lips", open = c => c._done.Count >= 3 },
            new Prompt { id = "recount", text = "Ask \"what do you know about me?\"", open = c => c._done.Count >= 4 },
        };

        readonly HashSet<string> _done = new HashSet<string>();
        readonly List<Prompt> _queue = new List<Prompt>();
        Prompt[] _slot;
        float[] _since, _struck;
        string _label, _mode = "", _expression = "", _recount = "";
        float _recountUntil;
        TextMeshPro _text;
        readonly StringBuilder _sb = new StringBuilder();

        void Start()
        {
            _text = new GameObject("PromptCard").AddComponent<TextMeshPro>();
            _text.transform.SetParent(transform, false);
            _text.richText = true;
            _text.textWrappingMode = TextWrappingModes.Normal;
            _text.alignment = TextAlignmentOptions.Right;
            _text.fontSize = textSize;
            _text.rectTransform.sizeDelta = new Vector2(16f * textSize, 6f * textSize);
            _text.rectTransform.pivot = new Vector2(1f, 0.5f);   // the edge nearest her stays put, the card grows away from her

            _slot = new Prompt[slots];
            _since = new float[slots];
            _struck = new float[slots];
            if (link != null) link.SoundPlayed += OnSound;
            if (handling != null) handling.PickedUp += () => Done("pickup");
            Restart();
        }

        void OnDestroy()
        {
            if (link != null) link.SoundPlayed -= OnSound;
        }

        void OnSound(string name)
        {
            if (string.IsNullOrEmpty(name)) return;
            if (name.Contains("hello")) Done("hi");
            else if (name.Contains("happy")) Done("good");
            else if (name == "content") Done("pet");
            else if (name == "echo" || name == "huh" || name == "learned") Done("unknown");   // huh: it heard words but made no echo
        }

        void Restart()
        {
            _done.Clear();
            _queue.Clear();
            _queue.AddRange(All);
            for (int i = 0; i < _slot.Length; i++) { _slot[i] = null; _struck[i] = -1f; }
            Fill();
        }

        void Done(string id)
        {
            if (!_done.Add(id)) return;
            _queue.RemoveAll(p => p.id == id);
            for (int i = 0; i < _slot.Length; i++)
                if (_slot[i] != null && _slot[i].id == id) _struck[i] = Time.time;
        }

        void Fill()
        {
            for (int i = 0; i < _slot.Length; i++)
            {
                if (_slot[i] != null) continue;
                var next = _queue.Find(p => !_done.Contains(p.id) && Array.IndexOf(_slot, p) < 0 && (p.open == null || p.open(this)));
                if (next == null) continue;
                _queue.Remove(next);
                _slot[i] = next;
                _since[i] = Time.time;
                _struck[i] = -1f;
            }
        }

        void Update()
        {
            if (link == null || rig == null || _text == null) return;
            var w = link.BrainWear;

            string label = w != null ? w.label ?? "" : "";
            if (link.Connected && label != _label)
            {
                if (_label != null) Restart();     // a new person: fresh card
                _label = label;
            }

            string mode = link.BrainMode ?? "";
            if (mode != _mode)
            {
                if (mode == "quiet") Done("shh");
                else if (mode == "shooting") Done("photo");
                else if (mode == "showing") Done("memory");
                else if (mode == "recounting") Done("recount");
                _mode = mode;
            }
            // The motion is a steadier signal than the sound: a worn cartridge answers a wave with its
            // own dialect chirp ("m:..."), which never says "hello" (Nov 16 test).
            string expression = link.BrainExpression ?? "";
            if (expression != _expression)
            {
                if (expression == "hello") Done("hi");
                else if (expression == "love") Done("heart");   // petting also plays love, so this can strike early. Harmless.
                _expression = expression;
            }
            if (w != null && !string.IsNullOrEmpty(w.recount_line)) { _recount = w.recount_line; _recountUntil = Time.time + 2.5f; }

            for (int i = 0; i < _slot.Length; i++)
            {
                if (_slot[i] == null) continue;
                if (_struck[i] >= 0f) { if (Time.time - _struck[i] > 1.6f) _slot[i] = null; continue; }
                if (Time.time - _since[i] > rotateAfter && _queue.Exists(p => p.open == null || p.open(this)))
                {
                    _queue.Add(_slot[i]);          // untried: to the back of the line, not gone
                    _slot[i] = null;
                }
            }
            Fill();
        }

        void LateUpdate()
        {
            if (link == null || rig == null || _text == null) return;
            var cam = Camera.main;
            var right = cam != null ? cam.transform.right : rig.transform.right;
            transform.position = rig.HeadRestWorld + right * offset.x + Vector3.up * offset.y
                                 + (cam != null ? (cam.transform.position - rig.HeadRestWorld).normalized * offset.z : Vector3.zero);
            if (cam != null) transform.rotation = Quaternion.LookRotation(transform.position - cam.transform.position);
            _text.text = Build();
        }

        string Build()
        {
            _sb.Clear();
            if (handling != null && handling.State == PatinaHandling.Phase.Placing)
            {
                _sb.Append($"<color={Dim}>PLACE PATINA</color>\n");
                if (!handling.PalmSeen) _sb.Append($"<color={Cream}>Press your hand flat on the table,\npalm down, where she should sit</color>");
                else
                {
                    int full = Mathf.RoundToInt(handling.PlaceProgress * 12f);
                    _sb.Append($"<color={Cream}>Rest it there, keep still</color>\n<color={Verdigris}>{new string('|', full)}</color><color={Dim}>{new string('·', 12 - full)}</color>");
                }
                return _sb.ToString();
            }
            if (!link.Connected) return $"<color={Dim}>waiting for the brain</color>";

            if (_mode == "recounting" || Time.time < _recountUntil)
            {
                _sb.Append($"<color={Dim}>WHAT IT KNOWS ABOUT YOU</color>\n");
                _sb.Append(string.IsNullOrEmpty(_recount) ? "" : $"<size=115%><color={Cream}>{_recount}</color></size>");
                return _sb.ToString();
            }

            _sb.Append($"<color={Dim}>YOU COULD</color>\n");
            int shown = 0;
            for (int i = 0; i < _slot.Length; i++)
            {
                var p = _slot[i];
                if (p == null) continue;
                shown++;
                _sb.Append(_struck[i] >= 0f ? $"<color={Verdigris}><s>{p.text}</s></color>\n" : $"<color={Cream}>{p.text}</color>\n");
            }
            if (shown == 0) _sb.Append($"<color={Cream}>That's the lot.\nAny of them again, if you like.</color>\n");
            _sb.Append($"<size=75%><color={Dim}>or just talk to her</color></size>\n");

            var hint = link.BrainWear != null ? link.BrainWear.hint : "";
            if (!string.IsNullOrEmpty(hint)) _sb.Append($"\n<color={Rust}>{hint}</color>");
            if (DemoView.Debug && handling != null) _sb.Append($"\n<size=55%><color={Dim}>{handling.DebugLine}</color></size>");
            return _sb.ToString();
        }
    }
}
