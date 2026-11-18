using System.Text.RegularExpressions;
using TMPro;
using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// Riya's demo controls, on the back of the left hand. Glance at your left hand like checking a watch
    /// (back of the hand toward you) and it appears just above it. Nov 16: it used to live on the palm,
    /// but palm-toward-face is the Quest's own system-menu gesture, and the hand covered the buttons.
    /// Poke a button with your right index finger and hold it until the bar fills (0.6 s), so a stray
    /// hand never wipes a cartridge.
    ///   NEXT PERSON      {"type":"command","name":"reset"}               a blank droid, GUEST n
    ///   BACK TO GUEST n  {"type":"command","name":"load","which":"guest_n"}  someone earlier, as they left it
    ///   BLANK CARTRIDGE  {"type":"command","name":"blank"}               same body, nobody in it
    ///   PLACE PATINA     put her down on the table again
    ///   DEBUG VIEW       joint dots, mode label and grab numbers on/off (off = clean footage)
    /// The top line shows which droid is loaded, straight from the brain's label.
    /// Editor keys: N next person, L back, B blank, V debug view.
    /// </summary>
    public class DemoPanel : MonoBehaviour
    {
        public HeirloomLink link;
        public PatinaHandling handling;
        public float holdToFire = 0.6f;
        [Tooltip("Text size. 0.09 is about 9 mm tall")]
        public float textSize = 0.09f;
        [Tooltip("How squarely the back of the left hand has to face you to show the panel")]
        public float showFacing = 0.6f;

        const string Cream = "#E6BE85", Verdigris = "#73CAB1", Dim = "#90774E", Rust = "#C0602E";
        static readonly Regex GuestLabel = new Regex(@"^GUEST (\d+)$");

        class Button { public string id; public TextMeshPro text; public float y, held, sent; }

        Transform _root;
        TextMeshPro _header;
        Button[] _buttons;
        float _facingFor;
        bool _shown;
        int _maxGuest;

        void Start()
        {
            _root = new GameObject("DemoPanel").transform;
            _header = MakeText("Header", 0.05f, textSize * 0.85f);
            _buttons = new[] { MakeButton("next", 0.018f), MakeButton("back", -0.014f), MakeButton("blank", -0.046f), MakeButton("place", -0.078f), MakeButton("debug", -0.11f) };
            _root.gameObject.SetActive(false);
        }

        TextMeshPro MakeText(string name, float y, float size)
        {
            var t = new GameObject(name).AddComponent<TextMeshPro>();
            t.transform.SetParent(_root, false);
            t.transform.localPosition = new Vector3(0f, y, 0f);
            t.fontSize = size;
            t.alignment = TextAlignmentOptions.Center;
            t.textWrappingMode = TextWrappingModes.NoWrap;
            t.richText = true;
            t.rectTransform.sizeDelta = new Vector2(0.3f, 0.03f);
            return t;
        }

        Button MakeButton(string id, float y) => new Button { id = id, y = y, text = MakeText(id, y, textSize) };

        void Update()
        {
            TrackGuests();
            if (DevKeys.Down('n')) Fire("next");
            if (DevKeys.Down('l')) Fire("back");
            if (DevKeys.Down('b')) Fire("blank");
            if (DevKeys.Down('v')) Fire("debug");

            var cam = Camera.main;
            bool facing = false;
            HandFrame palm = default;
            if (cam != null && HandJoints.Read(true, out palm))
            {
                var toHead = cam.transform.position - palm.palm;
                facing = toHead.magnitude < 0.7f && Vector3.Dot(-palm.PalmNormal, toHead.normalized) > (_shown ? showFacing - 0.25f : showFacing);
            }
            _facingFor = facing ? _facingFor + Time.deltaTime : 0f;
            bool show = _shown ? facing : _facingFor > 0.25f;   // a glance at your palm doesn't pop it up
            bool appeared = show && !_shown;
            if (show != _shown) { _shown = show; _root.gameObject.SetActive(show); }
            if (!show) return;

            var toFace = (cam.transform.position - palm.palm).normalized;
            var at = palm.palm + toFace * 0.08f + Vector3.up * 0.11f;   // above the hand and toward you, never behind it
            _root.position = appeared ? at : Vector3.Lerp(_root.position, at, 0.5f);
            _root.rotation = Quaternion.LookRotation(_root.position - cam.transform.position, Vector3.up);

            Vector3 tip = Vector3.positiveInfinity;
            if (HandJoints.Read(false, out var right)) tip = _root.InverseTransformPoint(right.indexTip);

            foreach (var b in _buttons)
            {
                bool touching = Mathf.Abs(tip.x) < 0.09f && Mathf.Abs(tip.y - b.y) < 0.015f && Mathf.Abs(tip.z) < 0.05f;
                if (!touching) b.held = 0f;
                else if (b.held >= 0f)
                {
                    b.held += Time.deltaTime;
                    if (b.held >= holdToFire) { Fire(b.id); b.held = -1f; }   // -1: lift the finger before it fires again
                }
                b.sent = Mathf.Max(0f, b.sent - Time.deltaTime);
                b.text.text = Label(b);
            }

            string who = link == null || !link.Connected ? $"<color={Rust}>NO BRAIN</color>" : $"<color={Cream}><b>{Loaded()}</b></color>";
            string placed = handling != null && !handling.Placed ? $"  <color={Rust}>not placed</color>" : "";
            _header.text = $"<color={Dim}>LOADED</color>  {who}{placed}";
        }

        string Label(Button b)
        {
            string name;
            bool off = false;
            switch (b.id)
            {
                case "next": name = "NEXT PERSON"; break;
                case "back": off = PreviousGuest() == 0; name = off ? "BACK (no guests yet)" : $"BACK TO GUEST {PreviousGuest()}"; break;
                case "blank": name = "BLANK CARTRIDGE"; break;
                case "debug": name = DemoView.Debug ? "DEBUG VIEW: ON" : "DEBUG VIEW: OFF"; break;
                default: name = "PLACE PATINA"; break;
            }
            if (b.sent > 0f) return $"<color={Verdigris}><b>SENT</b></color>";
            if (off) return $"<color={Dim}>{name}</color>";
            if (b.held > 0f)
            {
                int full = Mathf.RoundToInt(Mathf.Clamp01(b.held / holdToFire) * 10f);
                return $"<color={Verdigris}><b>{name}</b></color>  <color={Verdigris}>{new string('|', full)}</color><color={Dim}>{new string('·', 10 - full)}</color>";
            }
            return $"<mark=#73CAB126><color={Cream}> {name} </color></mark>";
        }

        void Fire(string id)
        {
            if (id == "debug") { DemoView.Set(!DemoView.Debug); Flash(id); return; }
            if (link == null) return;
            switch (id)
            {
                case "next": link.SendCommand("reset"); break;
                case "back":
                    int g = PreviousGuest();
                    if (g == 0) return;
                    link.SendCommand("load", $"guest_{g}");
                    break;
                case "blank": link.SendCommand("blank"); break;
                case "place": if (handling != null) handling.BeginPlacing(); break;
            }
            Flash(id);
        }

        void Flash(string id)
        {
            if (_buttons != null)
                foreach (var b in _buttons) if (b.id == id) b.sent = 1.2f;
        }

        string Loaded()
        {
            var label = link.BrainWear != null ? link.BrainWear.label : "";
            return string.IsNullOrEmpty(label) ? "?" : label;
        }

        int CurrentGuest()
        {
            var m = GuestLabel.Match(link != null && link.BrainWear != null ? link.BrainWear.label ?? "" : "");
            return m.Success ? int.Parse(m.Groups[1].Value) : 0;
        }

        /// <summary>The guest before the one loaded now, wrapping to the newest. 0 if there's nobody to go back to.</summary>
        int PreviousGuest()
        {
            int cur = CurrentGuest();
            if (_maxGuest == 0) return 0;
            if (cur > 1) return cur - 1;
            return _maxGuest != cur ? _maxGuest : 0;
        }

        void TrackGuests()
        {
            int cur = CurrentGuest();
            if (cur > _maxGuest) _maxGuest = cur;
        }
    }
}
