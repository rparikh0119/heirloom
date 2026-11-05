using System.Collections.Generic;
using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// TESTING AID, not the real wear look. Tints the robot's shell through the six patina stages the more worn in
    /// it is (docs/patina-palette.md): bright copper when new, then cuprite red, brown, dark oxide, the first green,
    /// and verdigris after decades. It also loses shine as it ages. A fresh and a worn droid side by side read as
    /// different at a glance. On the real Patina, hands polish the touched spots back to bright copper. This tint is
    /// one colour for the whole shell, so it can't show that.
    /// Put this on the robot (the object with ReachyRig) and assign its link.
    /// </summary>
    public class WearTint : MonoBehaviour
    {
        public HeirloomLink link;
        [Range(0f, 1f)] public float strength = 1f;
        [Tooltip("Patina stages from new to decades, as multiply colours over the shell")]
        public Color[] stages =
        {
            new Color32(0xE6, 0xBE, 0x85, 0xFF),   // 1 bright copper
            new Color32(0x94, 0x49, 0x20, 0xFF),   // 2 cuprite red
            new Color32(0x9F, 0x74, 0x48, 0xFF),   // 3 brown
            new Color32(0x41, 0x41, 0x41, 0xFF),   // 4 dark oxide
            new Color32(0x90, 0x77, 0x4E, 0xFF),   // 5 turning (green blooms through)
            new Color32(0x73, 0xCA, 0xB1, 0xFF),   // 6 verdigris
        };
        [Tooltip("How much of its shine a fully worn shell keeps")]
        [Range(0f, 1f)] public float wornShine = 0.3f;

        static readonly int BaseColor = Shader.PropertyToID("_BaseColor");   // URP Lit
        static readonly int Smoothness = Shader.PropertyToID("_Smoothness");

        readonly List<Material> _mats = new List<Material>();
        readonly List<Color> _color = new List<Color>();
        readonly List<float> _shine = new List<float>();
        float _shown;

        /// <summary>0 = brand new, 1 = worn for years. Most of it comes from the slow character layer.</summary>
        public float Worn { get; private set; }

        void Start()
        {
            foreach (var r in GetComponentsInChildren<Renderer>(true))
            {
                foreach (var m in r.materials)          // instances, so the shared asset is never changed
                {
                    if (m == null || !m.HasProperty(BaseColor)) continue;
                    _mats.Add(m);
                    _color.Add(m.GetColor(BaseColor));
                    _shine.Add(m.HasProperty(Smoothness) ? m.GetFloat(Smoothness) : -1f);
                }
            }
        }

        void Update()
        {
            Worn = Amount(link != null && link.Connected ? link.BrainWear : null);
            _shown = Mathf.MoveTowards(_shown, Worn, Time.deltaTime * 0.5f);   // eases when you switch droids
            Color tint = Stage(_shown);
            for (int i = 0; i < _mats.Count; i++)
            {
                _mats[i].SetColor(BaseColor, Color.Lerp(_color[i], _color[i] * tint, strength));
                if (_shine[i] >= 0f) _mats[i].SetFloat(Smoothness, Mathf.Lerp(_shine[i], _shine[i] * wornShine, _shown * strength));
            }
        }

        /// <summary>Where along the patina stages t (0..1) falls, blended between the two nearest.</summary>
        Color Stage(float t)
        {
            if (stages == null || stages.Length == 0) return Color.white;
            if (stages.Length == 1) return stages[0];
            float x = Mathf.Clamp01(t) * (stages.Length - 1);
            int a = Mathf.Min(Mathf.FloorToInt(x), stages.Length - 2);
            return Color.Lerp(stages[a], stages[a + 1], x - a);
        }

        static float Amount(HeirloomLink.Wear w)
        {
            if (w == null || !w.learning || w.moves == null || w.moves.Length == 0) return 0f;
            int n = Mathf.Min(3, w.moves.Length);      // the moves it does most (the list comes most used first)
            float settled = 0f, character = 0f;
            for (int i = 0; i < n; i++) { settled += w.moves[i].settled; character += w.moves[i].character; }
            return Mathf.Clamp01(0.3f * settled / n + 0.7f * character / n);
        }
    }
}
