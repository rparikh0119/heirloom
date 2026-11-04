using TMPro;
using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// One small line under the robot when someone seems stuck (Nov 4 intuitiveness pass).
    /// The brain decides when: nothing it understood for 20 s with someone in front of it, or a few seconds
    /// into a sleep or a sulk. It sends the text in state.wear.hint, empty when they're doing fine.
    /// Shows even when the wear panel (W) is hidden, so playtesters see it. Untick Show Hints to turn it off.
    /// Setup: a TextMeshPro (3D) object in the scene, add this component, drag in the BrainLink and the Reachy.
    /// </summary>
    [RequireComponent(typeof(TMP_Text))]
    public class StuckHint : MonoBehaviour
    {
        public HeirloomLink link;
        public ReachyRig rig;
        [Tooltip("Where the hint sits, relative to the robot's head: right, up, toward you (metres)")]
        public Vector3 offset = new Vector3(0f, -0.12f, 0.05f);
        [Tooltip("Text size. 0.15 reads well in the headset")]
        public float textSize = 0.15f;
        public bool showHints = true;

        TMP_Text _label;

        void Awake()
        {
            _label = GetComponent<TMP_Text>();
            _label.alignment = TextAlignmentOptions.Center;
            _label.richText = true;
            _label.fontSize = textSize;
            _label.rectTransform.sizeDelta = new Vector2(12f * textSize, 1.5f * textSize);
        }

        void LateUpdate()
        {
            if (link == null || rig == null) return;
            var w = link.Connected ? link.BrainWear : null;
            string hint = (showHints && w != null) ? w.hint : null;
            _label.enabled = !string.IsNullOrEmpty(hint);
            if (!_label.enabled) return;

            var cam = Camera.main;
            var right = cam != null ? cam.transform.right : rig.transform.right;
            var toward = cam != null ? (cam.transform.position - rig.HeadRestWorld).normalized : Vector3.zero;
            transform.position = rig.HeadRestWorld + right * offset.x + Vector3.up * offset.y + toward * offset.z;
            if (cam != null) transform.rotation = Quaternion.LookRotation(transform.position - cam.transform.position);

            _label.fontSize = textSize;
            _label.text = $"<color=#E9DFC8>{hint}</color>";
        }
    }
}
