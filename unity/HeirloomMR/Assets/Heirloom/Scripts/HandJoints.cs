using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR.Hands;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace Heirloom
{
    /// <summary>One hand at one moment, in world space. Read through Unity XR Hands, same source as HandStream.</summary>
    public struct HandFrame
    {
        public bool left;
        public Vector3 wrist, palm, thumbTip, indexTip, middleTip, ringTip, littleTip;
        public Vector3 indexKnuckle, middleKnuckle, littleKnuckle;

        public float Pinch => Vector3.Distance(thumbTip, indexTip);

        /// <summary>How closed the hand is: mean distance from index, middle and ring tips to the palm. ~0.11 open, ~0.04 fist.</summary>
        public float Curl => (Vector3.Distance(indexTip, palm) + Vector3.Distance(middleTip, palm) + Vector3.Distance(ringTip, palm)) / 3f;

        /// <summary>Points out of the palm. Worked out from the knuckles, so it doesn't depend on a joint's axis convention.</summary>
        public Vector3 PalmNormal
        {
            get
            {
                var n = Vector3.Cross(indexKnuckle - wrist, littleKnuckle - wrist).normalized;
                return left ? n : -n;
            }
        }

        /// <summary>A frame that turns with the hand, for carrying something in it.</summary>
        public Quaternion Rotation => Quaternion.LookRotation(middleKnuckle - wrist, PalmNormal);

        /// <summary>The fingertips and palm, for "how close is the hand to her".</summary>
        public float NearestTo(Func<Vector3, float> distance) =>
            Mathf.Min(Mathf.Min(distance(palm), distance(indexTip)), Mathf.Min(distance(thumbTip), distance(middleTip)));
    }

    public static class HandJoints
    {
        static readonly List<XRHandSubsystem> Found = new List<XRHandSubsystem>();
        static XRHandSubsystem _hands;

        static XRHandSubsystem Hands
        {
            get
            {
                if (_hands != null && _hands.running) return _hands;
                _hands = null;
                SubsystemManager.GetSubsystems(Found);
                foreach (var s in Found)
                    if (s.running) { _hands = s; break; }
                return _hands;
            }
        }

        /// <summary>False when the hand isn't tracked or a joint is missing.</summary>
        public static bool Read(bool left, out HandFrame f)
        {
            f = new HandFrame { left = left };
            var subsystem = Hands;
            if (subsystem == null) return false;
            var hand = left ? subsystem.leftHand : subsystem.rightHand;
            if (!hand.isTracked) return false;
            var space = Camera.main != null ? Camera.main.transform.parent : null;   // TrackingSpace, as HandStream does

            bool ok = true;
            f.wrist = J(hand, space, XRHandJointID.Wrist, ref ok);
            f.palm = J(hand, space, XRHandJointID.Palm, ref ok);
            f.thumbTip = J(hand, space, XRHandJointID.ThumbTip, ref ok);
            f.indexTip = J(hand, space, XRHandJointID.IndexTip, ref ok);
            f.middleTip = J(hand, space, XRHandJointID.MiddleTip, ref ok);
            f.ringTip = J(hand, space, XRHandJointID.RingTip, ref ok);
            f.littleTip = J(hand, space, XRHandJointID.LittleTip, ref ok);
            f.indexKnuckle = J(hand, space, XRHandJointID.IndexProximal, ref ok);
            f.middleKnuckle = J(hand, space, XRHandJointID.MiddleProximal, ref ok);
            f.littleKnuckle = J(hand, space, XRHandJointID.LittleProximal, ref ok);
            return ok;
        }

        static Vector3 J(XRHand hand, Transform space, XRHandJointID id, ref bool ok)
        {
            Pose p;
            if (!hand.GetJoint(id).TryGetPose(out p)) { ok = false; return Vector3.zero; }
            return space != null ? space.TransformPoint(p.position) : p.position;
        }
    }

    /// <summary>Laptop keys for rehearsing in the Editor. Does nothing in the headset.</summary>
    public static class DevKeys
    {
        public static bool Down(char c)
        {
            var name = char.ToUpperInvariant(c).ToString();
#if ENABLE_INPUT_SYSTEM
            var kb = Keyboard.current;
            return kb != null && Enum.TryParse(name, out Key key) && kb[key].wasPressedThisFrame;
#else
            return Enum.TryParse(name, out KeyCode code) && Input.GetKeyDown(code);
#endif
        }
    }
}
