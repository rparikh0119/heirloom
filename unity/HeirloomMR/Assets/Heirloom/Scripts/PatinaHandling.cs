using System;
using System.Collections;
using System.Globalization;
using UnityEngine;

namespace Heirloom
{
    /// <summary>
    /// Where Patina stands, and what happens when a hand takes her. Owns the robot's root pose
    /// (ReachyRig keeps the head and antennas).
    ///
    /// PLACING   Press a hand flat on the real table, palm down, and hold still. She hovers over it, then
    ///           drops onto that spot. The hand is the plane detector. Nov 16 test: a flat hand held up in
    ///           the air placed her in midair, so it now needs palm down, a hand resting dead still (a hand on
    ///           a table barely moves, one held in the air drifts) and a spot well below your eyes.
    /// HELD      Reach in with an open hand and close it on her (fist or pinch, inside her outline).
    ///           A relaxed half-closed hand near her does nothing. Kinematic, no physics. Sends the §3.2 events:
    ///             picked_up {"fast":bool}     once she's 3 cm off the table
    ///             held      {"height":m}      once she's been held up and steady for 0.7 s
    ///             put_down  {"same_spot":bool} on release, if she was lifted
    /// SETTLING  On release she drops straight down onto the table and rights herself with a little
    ///           overshoot. Let go off the desk and she goes back to her last good spot.
    ///
    /// Editor keys: R place again, P keep her where she is, G fake a pickup (tests the brain's reactions).
    /// </summary>
    public class PatinaHandling : MonoBehaviour
    {
        public HeirloomLink link;
        public ReachyRig rig;

        [Header("Placing")]
        public bool placeOnStart = true;
        [Tooltip("Start where she was last placed (saved between Play sessions), so retakes don't need placing. PLACE on the palm panel redoes it")]
        public bool rememberPlacement = false;
        [Tooltip("Seconds the flat hand has to rest still")]
        public float holdToPlace = 0.7f;
        [Tooltip("Palm and fingertips within this many metres of each other in height = flat")]
        public float flatTolerance = 0.06f;
        [Tooltip("Over the hold, the palm may wander at most this far (m). Resting on a table it barely moves")]
        public float restingSpread = 0.03f;
        [Tooltip("How squarely the palm must face down (1 = straight down)")]
        public float palmDown = 0.6f;
        [Tooltip("The table must be at least this far below your eyes (m). Stops midair placing")]
        public float belowEyes = 0.15f;
        [Tooltip("How high she hovers over the hand before dropping")]
        public float hover = 0.05f;

        [Tooltip("When measuring where her feet are, ignore any renderer bigger than this in any axis. Beams and overlays are not her body.")]
        public float maxPartSize = 0.8f;

        [Tooltip("If above zero, use this as the distance from her pivot down to her feet instead of measuring it")]
        public float footOverride = 0f;

        [Header("Grabbing")]
        [Tooltip("How close a hand has to be to her outline to take her")]
        public float grabMargin = 0.02f;
        [Tooltip("A grab starts only if the hand was clearly open near her within this many seconds")]
        public float openWindow = 0.8f;
        public float pinchClose = 0.02f, pinchOpen = 0.045f;
        public float fistClose = 0.05f, fistOpen = 0.075f;
        [Tooltip("Clearly open: curl above this and pinch above pinchOpen")]
        public float handOpen = 0.09f;
        [Tooltip("Hand speed at the grab (m/s) above which it counts as sudden")]
        public float fastHand = 0.5f;
        [Tooltip("Lift speed (m/s) above which it counts as sudden")]
        public float fastLift = 0.45f;
        public float liftOff = 0.03f;
        [Tooltip("Put down within this many metres of where she was = same spot")]
        public float sameSpot = 0.08f;
        [Tooltip("Let go further than this from where she was last set down and she goes back, since the table ends somewhere. Generous: it only catches a release across the room")]
        public float deskRadius = 1.2f;

        public enum Phase { Placing, Resting, Held, Settling }
        public Phase State { get; private set; } = Phase.Resting;
        public bool Placed { get; private set; }
        public bool PalmSeen { get; private set; }
        public float PlaceProgress { get; private set; }

        /// <summary>Fires when picked_up is sent. PromptCard ticks "pick her up" off with it.</summary>
        public event Action PickedUp;

        class Hand
        {
            public bool left, had, closed;
            public Vector3 lastPalm; public float speed; public HandFrame f;
            public float openNearAt = -99f;                      // last time it was open and near her
            public readonly Vector3[] trail = new Vector3[240];   // palm positions, for "is it resting"
            public readonly float[] trailT = new float[240];
            public int trailN;
        }
        readonly Hand[] _hands = { new Hand { left = true }, new Hand { left = false } };

        Vector3 _upLocal, _faceLocal;      // her up and her front, in her own space
        float _foot;                        // root height above the bottom of her base
        Bounds _outline;                    // her shape in her own space, for "is the hand on her"
        Vector3 _spot; Quaternion _spotRot; // last good resting pose
        Vector3 _placedAt;
        float _surfaceY;
        bool _ready, _checkLoaded;

        // held
        Hand _holder;
        Vector3 _offPos; Quaternion _offRot;
        Vector3 _liftedFrom;
        float _grabSpeed, _lastY, _vy, _steady, _lost;
        bool _liftSent, _heldSent;

        // settling
        Vector3 _sFrom, _sTo; Quaternion _sFromRot, _sToRot;
        float _sT, _sVy; bool _landed, _arc;

        void Start()
        {
            if (rig == null && link != null) rig = link.rig;
            if (rig == null) { Debug.LogError("[Heirloom] PatinaHandling needs the ReachyRig."); enabled = false; return; }
            var t = rig.transform;

            // The scene has her standing upright, so her up and front are read off that once.
            _upLocal = t.InverseTransformDirection(Vector3.up).normalized;
            _faceLocal = Vector3.ProjectOnPlane(Vector3.forward, _upLocal).normalized;   // ProjectorBeam also treats +Z as her front

            // Her feet are the lowest point of her BODY. A beam, an overlay or a stale skinned-mesh
            // bounding box would drag this metres down and she would then hover by exactly that much,
            // which is what "she floats two feet over my hand" was.
            float bottom = float.MaxValue;
            bool any = false;
            string lowest = "nothing";
            foreach (var r in rig.GetComponentsInChildren<Renderer>())
            {
                if (!r.enabled || !r.gameObject.activeInHierarchy) continue;
                if (r is LineRenderer || r is TrailRenderer || r is ParticleSystemRenderer)
                {
                    Debug.Log($"[foot] ignoring {r.name} ({r.GetType().Name})");
                    continue;
                }
                var b = r.bounds;
                if (b.size.x > maxPartSize || b.size.y > maxPartSize || b.size.z > maxPartSize)
                {
                    Debug.Log($"[foot] ignoring {r.name}: {b.size.x:0.00} x {b.size.y:0.00} x {b.size.z:0.00} m is too big to be part of her");
                    continue;
                }
                if (b.min.y < bottom) { bottom = b.min.y; lowest = r.name; }
                for (int i = 0; i < 8; i++)
                {
                    var corner = new Vector3((i & 1) == 0 ? b.min.x : b.max.x, (i & 2) == 0 ? b.min.y : b.max.y, (i & 4) == 0 ? b.min.z : b.max.z);
                    var local = t.InverseTransformPoint(corner);
                    if (!any) { _outline = new Bounds(local, Vector3.zero); any = true; }
                    else _outline.Encapsulate(local);
                }
            }
            _foot = any ? Mathf.Max(0f, t.position.y - bottom) : 0f;
            if (footOverride > 0f) { Debug.Log($"[foot] measured {_foot:0.000} m, using the override {footOverride:0.000} m"); _foot = footOverride; }
            Debug.Log($"[foot] pivot at y {t.position.y:0.000}, lowest body part '{lowest}' at y {bottom:0.000}, so her feet are {_foot:0.000} m below her pivot");
            if (_foot > 0.4f) Debug.LogWarning($"[foot] {_foot:0.000} m is tall for a desk robot. She will hover by that much. Set footOverride if this is wrong.");

            _spot = t.position;
            _spotRot = t.rotation;
            _placedAt = _spot;
            _surfaceY = _spot.y - _foot;
            _ready = true;

            if (!rememberPlacement) PlayerPrefs.DeleteKey(Key);   // so an old spot can never come back
            if (rememberPlacement && Load()) { _checkLoaded = true; Debug.Log("[Heirloom] Back where she was last placed. PLACE on the palm panel (or R) to move her"); return; }
            if (placeOnStart) BeginPlacing();
            else { Placed = true; State = Phase.Resting; }
        }

        /// <summary>Start (or redo) placing. The demo panel's PLACE button calls this.</summary>
        public void BeginPlacing()
        {
            if (!_ready) return;
            State = Phase.Placing;
            PlaceProgress = 0f;
            rig.Suspended = true;
        }

        void Update()
        {
            if (!_ready) return;
            float dt = Mathf.Max(Time.deltaTime, 1e-4f);
            ReadHands(dt);

            if (DevKeys.Down('r')) BeginPlacing();
            if (DevKeys.Down('p')) KeepWhereSheIs();
            if (DevKeys.Down('g')) StartCoroutine(FakePickup());

            CheckLoadedSpot();

            switch (State)
            {
                case Phase.Placing: Placing(dt); break;
                case Phase.Resting: TryGrab(); break;
                case Phase.Held: Holding(dt); break;
                case Phase.Settling: Settling(dt); TryGrab(); break;
            }
        }

        void ReadHands(float dt)
        {
            foreach (var h in _hands)
            {
                if (!HandJoints.Read(h.left, out h.f)) { h.had = false; h.closed = false; continue; }
                float v = h.had ? Vector3.Distance(h.f.palm, h.lastPalm) / dt : 0f;
                h.speed = h.had ? Mathf.Lerp(h.speed, v, 0.35f) : 0f;
                h.lastPalm = h.f.palm;
                h.had = true;
                int i = h.trailN % h.trail.Length;
                h.trail[i] = h.f.palm; h.trailT[i] = Time.time; h.trailN++;
                if (h.f.Curl > handOpen && h.f.Pinch > pinchOpen && h.f.NearestTo(DistanceToHer) < 0.12f) h.openNearAt = Time.time;
            }
        }

        // ---------- placing ----------

        float _placeLog;

        void Placing(float dt)
        {
            var cam = Camera.main;
            Hand flat = null;
            // Nov 17: placing kept silently doing nothing and there was no way to tell which of the
            // four checks was refusing. Twice a second, say so in plain numbers.
            bool say = (_placeLog -= dt) <= 0f;
            if (say) _placeLog = 0.5f;
            foreach (var h in new[] { _hands[1], _hands[0] })   // right hand first
            {
                if (!h.had) continue;
                var f = h.f;
                float hi = Mathf.Max(f.palm.y, Mathf.Max(f.indexTip.y, Mathf.Max(f.middleTip.y, f.ringTip.y)));
                float lo = Mathf.Min(f.palm.y, Mathf.Min(f.indexTip.y, Mathf.Min(f.middleTip.y, f.ringTip.y)));
                bool flatHand = hi - lo < flatTolerance;
                float down = Vector3.Dot(f.PalmNormal, Vector3.down);
                bool facingDown = down > palmDown;
                float drop = cam == null ? 99f : cam.transform.position.y - lo;
                bool low = cam == null || drop > belowEyes;
                if (say)
                    Debug.Log($"[place] {(h.left ? "L" : "R")}  flat {(hi - lo):0.000}<{flatTolerance:0.000} {(flatHand ? "ok" : "NO")}" +
                              $" | palmDown {down:0.00}>{palmDown:0.00} {(facingDown ? "ok" : "NO")}" +
                              $" | belowEyes {drop:0.00}>{belowEyes:0.00} {(low ? "ok" : "NO")}");
                if (flatHand && facingDown && low) { flat = h; break; }
            }
            PalmSeen = flat != null;

            var t = rig.transform;
            float k = 1f - Mathf.Exp(-15f * dt);
            if (flat == null)
            {
                // Hand tracking drops out constantly. Going home on every dropout is the snap back
                // through the table. She simply waits where she is for the hand to come back.
                PlaceProgress = Mathf.Max(0f, PlaceProgress - dt / holdToPlace);
                return;
            }

            var hf = flat.f;
            // The table is where the fingertips stopped. Tip joints sit about 6 mm above the pad.
            float table = Mathf.Min(hf.indexTip.y, Mathf.Min(hf.middleTip.y, hf.ringTip.y)) - 0.006f;
            var target = new Vector3(hf.palm.x, table, hf.palm.z);
            var face = cam != null ? cam.transform.position - target : -t.forward;
            var rot = FaceTo(face);
            t.SetPositionAndRotation(Vector3.Lerp(t.position, target + Vector3.up * (_foot + hover), k), Quaternion.Slerp(t.rotation, rot, k));

            // Resting, not hovering: over the last holdToPlace seconds the palm stayed inside a tiny box.
            float spread = Spread(flat, holdToPlace);
            if (say) Debug.Log($"[place] hand accepted. still {spread:0.000}<{restingSpread:0.000} " +
                               $"{(spread >= 0f && spread <= restingSpread ? "ok" : "NO, hold it steadier")}  progress {PlaceProgress:0.00}");
            if (spread < 0f || spread > restingSpread) { PlaceProgress = Mathf.Max(0f, PlaceProgress - dt / holdToPlace); return; }
            PlaceProgress += dt / holdToPlace;
            if (PlaceProgress < 1f) return;

            PlaceProgress = 0f;
            Placed = true;
            _surfaceY = table;
            _placedAt = new Vector3(target.x, table + _foot, target.z);
            BeginSettle(_placedAt, rot, arc: false);
            Debug.Log($"[Heirloom] Placed on the table at height {table:0.000} m");
        }

        void KeepWhereSheIs()
        {
            var t = rig.transform;
            Placed = true;
            _surfaceY = t.position.y - _foot;
            _placedAt = t.position;
            BeginSettle(t.position, Upright(t.rotation), arc: false);
        }

        // ---------- grabbing ----------

        void TryGrab()
        {
            if (!Placed) return;
            foreach (var h in _hands)
            {
                bool wasClosed = h.closed;
                if (!h.had) continue;
                var f = h.f;
                h.closed = wasClosed ? !(f.Pinch > pinchOpen && f.Curl > fistOpen) : (f.Pinch < pinchClose || f.Curl < fistClose);
                if (!h.closed || wasClosed) continue;   // only the moment of closing counts, so a fist sweeping past doesn't take her
                if (Time.time - h.openNearAt > openWindow) continue;   // and only after reaching in open: a relaxed hand never was
                var grabPoint = f.Pinch < pinchClose ? (f.thumbTip + f.indexTip) * 0.5f : f.palm;
                if (DistanceToHer(grabPoint) > grabMargin) continue;
                BeginHold(h);
                return;
            }
        }

        float DistanceToHer(Vector3 world)
        {
            var t = rig.transform;
            return Mathf.Sqrt(_outline.SqrDistance(t.InverseTransformPoint(world))) * t.lossyScale.x;
        }

        void BeginHold(Hand h)
        {
            var t = rig.transform;
            var hr = h.f.Rotation;
            _holder = h;
            _offPos = Quaternion.Inverse(hr) * (t.position - h.f.palm);
            _offRot = Quaternion.Inverse(hr) * t.rotation;
            _grabSpeed = h.speed;
            _liftedFrom = State == Phase.Settling ? _sTo : t.position;
            _lastY = t.position.y;
            _vy = _steady = _lost = 0f;
            _liftSent = _heldSent = false;
            State = Phase.Held;
            rig.Suspended = true;
        }

        void Holding(float dt)
        {
            var h = _holder;
            var t = rig.transform;
            if (!h.had)
            {
                _lost += dt;                               // tracking blinks. Hold on briefly before calling it a drop
                if (_lost > 0.3f) Release();
                return;
            }
            _lost = 0f;
            var f = h.f;
            h.closed = !(f.Pinch > pinchOpen && f.Curl > fistOpen);
            if (!h.closed) { Release(); return; }

            var hr = f.Rotation;
            var pos = f.palm + hr * _offPos;
            var rot = hr * _offRot;
            float k = 1f - Mathf.Exp(-25f * dt);
            pos = Vector3.Lerp(t.position, pos, k);
            if (OverDesk(pos)) pos.y = Mathf.Max(pos.y, _surfaceY + _foot);   // never through the table
            t.SetPositionAndRotation(pos, Quaternion.Slerp(t.rotation, rot, k));

            _vy = Mathf.Lerp(_vy, (pos.y - _lastY) / dt, 0.3f);
            _lastY = pos.y;
            float height = pos.y - _foot - _surfaceY;

            if (!_liftSent && height > liftOff)
            {
                bool fast = _grabSpeed > fastHand || _vy > fastLift;
                Send("picked_up", "{\"fast\":" + (fast ? "true" : "false") + "}");
                _liftSent = true;
                PickedUp?.Invoke();
            }
            if (_liftSent && !_heldSent)
            {
                _steady = height > liftOff && h.speed < 0.3f ? _steady + dt : 0f;
                if (_steady > 0.7f)
                {
                    Send("held", "{\"height\":" + height.ToString("0.00", CultureInfo.InvariantCulture) + "}");
                    _heldSent = true;
                }
            }
        }

        void Release()
        {
            var t = rig.transform;
            _holder = null;
            bool onDesk = OverDesk(t.position);
            var land = onDesk ? new Vector3(t.position.x, _surfaceY + _foot, t.position.z) : _spot;
            if (_liftSent)
            {
                var a = new Vector2(land.x - _liftedFrom.x, land.z - _liftedFrom.z);
                Send("put_down", "{\"same_spot\":" + (a.magnitude < sameSpot ? "true" : "false") + "}");
            }
            if (onDesk) _placedAt = land;   // set down is set down: this is where she lives now
            BeginSettle(land, onDesk ? Upright(t.rotation) : _spotRot, arc: !onDesk);
        }

        /// <summary>Is this a place she can be set down?

        /// Nov 17: this used to measure from where she was FIRST placed and never update, so moving
        /// her twice across a table put her out of range and she arced back through the air to her
        /// original spot. A thing you can pick up and not put down is not an object, it is a puppet
        /// on a string, and the whole point of the droid is that it is an object. So the radius is
        /// now generous enough for a real desk and only catches a release that is across the room
        /// or below the floor, and landing moves her home to where she landed.</summary>
        bool OverDesk(Vector3 p)
        {
            var d = new Vector2(p.x - _placedAt.x, p.z - _placedAt.z);
            return d.magnitude < deskRadius && p.y > _surfaceY - 0.2f;
        }

        // ---------- settling ----------

        void BeginSettle(Vector3 to, Quaternion toRot, bool arc)
        {
            var t = rig.transform;
            _sFrom = t.position; _sFromRot = t.rotation;
            _sTo = to; _sToRot = toRot;
            _sT = 0f; _sVy = 0f; _landed = false; _arc = arc;
            State = Phase.Settling;
            rig.Suspended = true;
        }

        void Settling(float dt)
        {
            var t = rig.transform;
            _sT += dt;
            float f = 1f - Mathf.Exp(-7f * _sT) * Mathf.Cos(12f * _sT);   // overshoots ~15% and comes back

            Vector3 p;
            if (_arc)
            {
                p = Vector3.LerpUnclamped(_sFrom, _sTo, f);
                p.y = Mathf.Max(p.y, _sTo.y);
                _landed = _sT > 0.5f;
            }
            else
            {
                p = Vector3.LerpUnclamped(_sFrom, _sTo, Mathf.Clamp01(f));
                p.y = t.position.y;
                if (!_landed)                               // falls, bounces once if it hit hard, never below the table
                {
                    _sVy -= 9.81f * dt;
                    p.y += _sVy * dt;
                    if (p.y <= _sTo.y)
                    {
                        p.y = _sTo.y;
                        if (_sVy < -0.35f) _sVy = Mathf.Min(-_sVy * 0.3f, 0.6f);
                        else { _sVy = 0f; _landed = true; }
                    }
                }
                else p.y = _sTo.y;
            }
            t.SetPositionAndRotation(p, Quaternion.SlerpUnclamped(_sFromRot, _sToRot, f));

            if (!_landed || _sT < 0.8f) return;
            _spot = _sTo; _spotRot = _sToRot;
            rig.SetHome(_sTo, _sToRot);
            Save();
            rig.Suspended = false;
            State = Phase.Resting;
        }

        float Spread(Hand h, float seconds)
        {
            int n = Mathf.Min(h.trailN, h.trail.Length);
            if (n < 2) return -1f;
            float since = Time.time - seconds, covered = Time.time;
            var min = h.f.palm; var max = h.f.palm;
            for (int k = 0; k < n; k++)
            {
                if (h.trailT[k] < since) continue;
                min = Vector3.Min(min, h.trail[k]); max = Vector3.Max(max, h.trail[k]);
                covered = Mathf.Min(covered, h.trailT[k]);
            }
            if (covered > since + 0.1f) return -1f;              // not enough history yet
            return (max - min).magnitude;
        }

        /// <summary>A spot saved in another session can be wrong (different room, sitting vs standing).
        /// Once the headset is tracking, if she'd be above your eyes or across the room, place again.</summary>
        void CheckLoadedSpot()
        {
            if (!_checkLoaded || State != Phase.Resting) return;
            var cam = Camera.main;
            if (cam == null || cam.transform.position.sqrMagnitude < 0.01f) return;   // not tracking yet
            _checkLoaded = false;
            var head = cam.transform.position;
            var flat = new Vector2(_spot.x - head.x, _spot.z - head.z);
            if (_spot.y - _foot > head.y - belowEyes || flat.magnitude > 1.5f)
            {
                Debug.Log("[Heirloom] Her saved spot doesn't fit where you are now. Place her again");
                BeginPlacing();
            }
        }

        // ---------- remembering ----------

        const string Key = "heirloom.patina.spot.v2";   // v2: the Nov 16 save was a midair spot

        void Save()
        {
            if (!rememberPlacement) return;
            var p = _spot; var q = _spotRot; var d = _placedAt;
            float[] v = { p.x, p.y, p.z, q.x, q.y, q.z, q.w, d.x, d.y, d.z, _surfaceY };
            PlayerPrefs.SetString(Key, string.Join(",", Array.ConvertAll(v, x => x.ToString("R", CultureInfo.InvariantCulture))));
            PlayerPrefs.Save();
        }

        bool Load()
        {
            var raw = PlayerPrefs.GetString(Key, "");
            var parts = raw.Split(',');
            if (parts.Length != 11) return false;
            var v = new float[11];
            for (int i = 0; i < 11; i++)
                if (!float.TryParse(parts[i], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i])) return false;
            _spot = new Vector3(v[0], v[1], v[2]);
            _spotRot = new Quaternion(v[3], v[4], v[5], v[6]);
            _placedAt = new Vector3(v[7], v[8], v[9]);
            _surfaceY = v[10];
            rig.SetHome(_spot, _spotRot);
            rig.Suspended = false;
            Placed = true;
            State = Phase.Resting;
            return true;
        }

        /// <summary>Live grab numbers for tuning, shown on the card in DEBUG VIEW.</summary>
        public string DebugLine
        {
            get
            {
                var sb = new System.Text.StringBuilder();
                foreach (var h in _hands)
                {
                    sb.Append(h.left ? "L " : "  R ");
                    if (!h.had) { sb.Append("--"); continue; }
                    sb.Append($"pinch {h.f.Pinch:0.000} curl {h.f.Curl:0.000} near {h.f.NearestTo(DistanceToHer):0.00}{(h.closed ? " CLOSED" : "")}");
                }
                sb.Append($"\n{State}  table {_surfaceY:0.000}");
                return sb.ToString();
            }
        }

        // ---------- helpers ----------

        /// <summary>Her rotation with her front along this direction and her up straight up.</summary>
        Quaternion FaceTo(Vector3 worldFace)
        {
            worldFace = Vector3.ProjectOnPlane(worldFace, Vector3.up);
            if (worldFace.sqrMagnitude < 1e-4f) worldFace = Vector3.forward;
            return Quaternion.LookRotation(worldFace, Vector3.up) * Quaternion.Inverse(Quaternion.LookRotation(_faceLocal, _upLocal));
        }

        /// <summary>Stood back up, keeping whichever way she was facing. If she was facing straight up or down, face the viewer.</summary>
        Quaternion Upright(Quaternion r)
        {
            var face = Vector3.ProjectOnPlane(r * _faceLocal, Vector3.up);
            if (face.sqrMagnitude < 0.04f && Camera.main != null) face = Camera.main.transform.position - rig.transform.position;
            return FaceTo(face);
        }

        void Send(string name, string data)
        {
            if (link != null) link.SendEvent(name, data);
        }

        IEnumerator FakePickup()
        {
            Send("picked_up", "{\"fast\":true}");
            PickedUp?.Invoke();
            yield return new WaitForSeconds(1.2f);
            Send("held", "{\"height\":0.30}");
            yield return new WaitForSeconds(1.5f);
            Send("put_down", "{\"same_spot\":false}");
        }
    }
}
