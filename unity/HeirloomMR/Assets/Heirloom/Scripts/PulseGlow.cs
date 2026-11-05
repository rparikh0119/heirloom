using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// Patina's heartbeat glow (Nov 5). Draws the brain's light channel as a warm glow at the robot's eye,
    /// so you can see its pulse: slow and calm at rest, quicker when something happens, dim and slow asleep.
    /// Setup: add this to the robot (the object with ReachyRig). It makes its own glow sphere and point light
    /// on the head when you press Play. Move it with Eye Offset (in the head's local space) if it sits wrong.
    /// No other script changes needed: the brain already sends "light" in every pose.
    /// </summary>
    public class PulseGlow : MonoBehaviour
    {
        public ReachyRig rig;
        [Tooltip("Where the glow sits relative to the head, in metres, in the head's own axes")]
        public Vector3 eyeOffset = new Vector3(0f, 0.01f, 0.05f);
        [Tooltip("Glow sphere diameter in metres")]
        public float eyeSize = 0.025f;
        public Color glow = new Color32(0xE6, 0xBE, 0x85, 0xFF);   // bright copper (docs/patina-palette.md)
        [Tooltip("Point light brightness on a full beat. 0 for no light spill on the desk")]
        public float maxLightIntensity = 0.6f;
        public float lightRange = 0.25f;

        static readonly int BaseColor = Shader.PropertyToID("_BaseColor");   // URP Unlit
        static readonly int ColorId = Shader.PropertyToID("_Color");         // built-in Unlit/Color fallback

        Transform _eye;
        Material _mat;
        Light _light;

        void Start()
        {
            if (rig == null) rig = GetComponent<ReachyRig>();
            if (rig == null || rig.head == null)
            {
                Debug.LogWarning("[PulseGlow] needs a ReachyRig with its head assigned");
                enabled = false;
                return;
            }

            var sphere = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            sphere.name = "PulseGlow";
            var col = sphere.GetComponent<Collider>();
            if (col != null) Destroy(col);
            _eye = sphere.transform;
            _eye.SetParent(rig.head, false);

            var shader = Shader.Find("Universal Render Pipeline/Unlit");
            if (shader == null) shader = Shader.Find("Unlit/Color");
            _mat = new Material(shader);
            sphere.GetComponent<Renderer>().material = _mat;

            var lightObj = new GameObject("PulseLight");
            lightObj.transform.SetParent(_eye, false);
            _light = lightObj.AddComponent<Light>();
            _light.type = LightType.Point;
            _light.shadows = LightShadows.None;
        }

        void LateUpdate()
        {
            if (_mat == null) return;
            _eye.localPosition = eyeOffset;
            _eye.localScale = Vector3.one * eyeSize;

            float l = Mathf.Clamp01(rig.Current != null ? rig.Current.light : 0.5f);
            Color c = Color.Lerp(Color.black, glow, Mathf.Lerp(0.12f, 1f, l));
            if (_mat.HasProperty(BaseColor)) _mat.SetColor(BaseColor, c);
            else _mat.SetColor(ColorId, c);

            _light.color = glow;
            _light.range = lightRange;
            _light.intensity = maxLightIntensity * l * l;     // squared so the beat reads clearly
        }
    }
}
