using TMPro;
using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// Clean footage by default. DEBUG VIEW (palm panel, or V in the Editor) brings back the tuning aids:
    /// the hand joint dots, the mode label over her head, and live grab numbers on the prompt card.
    /// </summary>
    public static class DemoView
    {
        public static bool Debug { get; private set; }

        public static void Set(bool on)
        {
            Debug = on;
            var hands = Object.FindFirstObjectByType<HandStream>();
            if (hands != null) hands.showJoints = on;
            var state = Object.FindFirstObjectByType<StateOverlay>();
            if (state != null)
            {
                var text = state.GetComponent<TMP_Text>();
                if (text != null) text.enabled = on;
            }
        }
    }
}
