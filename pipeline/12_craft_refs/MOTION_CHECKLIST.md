# Motion checklist (30 fps) - read at step 4, score at 4B

Our own wording of classic animation principles (ideas from LottieFiles motion-design-skill and the Disney 12 principles; nothing copied).

1. THREE LAYERS in every shot: primary (the action the voice talks about), secondary (reaction: hair/cloth/props/other characters, 2-6 frames late), ambient (dust, clouds, water, idle breathing ~1-2% scale, 60-90 frame cycle). A shot with only one layer looks dead.
2. SQUASH/STRETCH: keep volume. Stretch ~1.2 x 0.83, squash ~0.8 x 1.25 (x*y about 1). Only on impacts, jumps, surprise. 3-5 frames, then settle.
3. ANTICIPATION: before a big move, a small move the other way = 10-20% of the action length (a 15-frame jump gets a 2-3 frame dip).
4. FOLLOW-THROUGH: overshoot 5-10% past the target, settle back in 4-8 frames. Parts that hang (hats, tails, arms) stop 2-4 frames after the body.
5. ARCS: heads, hands, thrown things and cameras move on curves, never a straight line between two far points.
6. EASING: no linear easing for spatial moves (position, scale, camera). Use ease-in-out for glides, ease-out for arrivals, ease-in for exits/falls. Linear only for constant things (rotation of a wheel, a ticking clock, scroll of clouds).
7. FOCUS: at most 1/3 of the things on screen move at the same time; the rest hold or idle. The eye must know where to look.
8. TIMING: fast = 4-8 frames (shock, hit), normal = 12-20 frames, slow/heavy = 24-45 frames. Hold a key pose 6-12 frames so it reads.
9. EMOTION -> MOTION:
   - fear/tension: small fast jitters, shrink, slow push-in camera
   - joy/win: bounces with overshoot, stretch up, wide arcs
   - sadness/loss: slow ease-out, droop, low camera, little secondary
   - shock/reveal: freeze 3-6 frames, then a fast snap (squash or zoom)
   - anger: hard stops, no overshoot, shake 2-3 px
   - wonder: slow rise, drift, gentle parallax
10. Every move is driven by `useCurrentFrame()` (never `useFrame()`), so renders are repeatable.

## Score gate check (animation/colour score, step 4B)
The reviewer marks each shot: 3 layers? eased (not linear)? anticipation on big moves? settle after stops? <=1/3 moving? emotion matches the line? Two or more NO in one shot = that shot caps the animation score at 7 and must be fixed in the next round.
