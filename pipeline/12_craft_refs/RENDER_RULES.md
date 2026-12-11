# Render rules (Remotion + three.js) - read at step 4

Short rules borrowed in our own words from the official Remotion skills (`7_remotion_skills`, remotion-markup/3d.md and remotion-captions) and the three.js animation/postprocessing skills (`8_threejs_skills`, MIT). Open those full files only when a problem needs them.

## Remotion + three.js
- 3D lives in `<ThreeCanvas width height>` with real lights. Any `<Sequence>` inside it gets `layout="none"`.
- Nothing animates by itself: no `useFrame()`, no clock-based shader time, no autoplaying model clips. Time = `useCurrentFrame() / fps`. Otherwise frames flicker in chunked renders.
- Seed every random value (fixed seed per shot) so a re-render of one range matches its neighbours.
- Animation mixer / GLB clips: set `mixer.setTime(frame / fps)` every frame, never `mixer.update(delta)`.

## Look
- Depth of field: focus on the speaking character; background blur grows with distance, foreground blur only for framing. Keep subtitles and faces never blurred.
- Ink outline: one consistent outline width per shot size (thicker in close-ups is fine, but never flickers); outline colour is dark tinted, not pure black, in bright scenes.
- Lighting: one key (sun/lamp) + soft fill + rim on characters to separate them from the background. Change the key colour with the mood (warm = safe, cold/blue = danger, red = alarm).
- Post order: render -> DOF -> bloom (small, only on true light sources) -> grade -> vignette -> grain. Bloom never on subtitles.
- Easing: use the curves in `MOTION_CHECKLIST.md`; cameras always eased, never linear.

## Captions
- Keep word timings as a JSON array of `{text, startMs, endMs}` (Remotion `Caption` shape) built from whisper/ElevenLabs timings; captions read from that file, never hand-typed times.
- Show 1-3 words per page, switch on word boundaries, highlight the spoken word.
- Captions sit in the safe zone (above the bottom ~20% Shorts UI, away from faces) and stay inside the same timeline as their scene so trims move both.
