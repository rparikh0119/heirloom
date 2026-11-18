using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// Adds the Thursday pieces to whatever scene has a HeirloomLink, so the scene file never needs editing:
    /// PatinaHandling (placing + grabbing), DemoPanel (left palm), PromptCard (beside her).
    /// Any of them already in the scene is left alone and used, so you can drag one in to tune it.
    /// </summary>
    static class DemoBootstrap
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Setup()
        {
            var link = Object.FindFirstObjectByType<HeirloomLink>();
            if (link == null || link.rig == null) return;
            var host = link.gameObject;

            var handling = Object.FindFirstObjectByType<PatinaHandling>();
            if (handling == null) handling = host.AddComponent<PatinaHandling>();
            if (handling.link == null) handling.link = link;
            if (handling.rig == null) handling.rig = link.rig;

            var panel = Object.FindFirstObjectByType<DemoPanel>();
            if (panel == null) panel = host.AddComponent<DemoPanel>();
            if (panel.link == null) panel.link = link;
            if (panel.handling == null) panel.handling = handling;

            var card = Object.FindFirstObjectByType<PromptCard>();
            if (card == null) card = new GameObject("PromptCard").AddComponent<PromptCard>();
            if (card.link == null) card.link = link;
            if (card.rig == null) card.rig = link.rig;
            if (card.handling == null) card.handling = handling;

            DemoView.Set(false);   // clean footage unless DEBUG VIEW is turned on
            Debug.Log("[Heirloom] Demo kit ready: place her with a flat hand, panel on your left palm, prompts beside her.");
        }
    }
}
