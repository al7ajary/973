# Beats, variants, comparison (v3.1)

## Contents
1. Cut on the music (`beats.py`) 2. Your own music track 3. Many versions from one project (`variants.py`) 4. Choose by looking (`compare.py`)

## 1. Cut on the music
`python3 scripts/beats.py DIR` writes `DIR/beats.json` and registers it in `project.json` ("beats"). Run it after the timeline exists and again whenever the music, BPM or duration changes.
- Synthesized music: the grid is exact (`audio.bpm`, or the mood's tempo; the bed starts on beat 1 at t=0).
- Own track (`audio.track`): detected from the audio. It prints BPM and a confidence; under 0.15 the music has no steady beat (ambient, free time): do not snap, time the picture by eye.
- `--snap scenes [--grid bar|beat|half] [--tol 0.15]` moves scene starts onto the grid (bar for chapter changes, beat for cuts inside a montage) and recomputes durations so the film length never changes. `--snap cues` moves SFX cues to the nearest half-beat within 90 ms. `--dry` previews. A backup goes to `project.json.bak`. Picture timing wins: anything further than the tolerance stays and is reported.
- After snapping: re-render stills, delete `frames_out`, re-run `audio_engine.py`.
- Inside scenes (absolute time is `MG.now`): `MG.pulse(MG.now, {every:'bar', decay:.2})` for a hit that decays (multiply a scale by `1 + .03 * pulse`, flash a light, kick a pattern), `MG.beat(MG.now).phase`, `MG.onBeat(n)` to place the hero move on beat n, `MG.snap(t)`.
Rules: cut on the beat, change the layout on the bar, the biggest hit on the payoff's first frame. Not every element on every beat: pulses on the world and the camera, never on landed titles (direction.md section 5 item 11).

## 2. Your own music track
`"audio": {"track": {"file": "assets/music.mp3", "start": 12.0, "gain": 0.8}}` replaces the synthesized bed; SFX, ducking under the voice-over and the master stay the same. `start` is where in the song the film begins (choose a strong downbeat or the drop). Only use music the user owns or has licensed for this use (AI-generated music counts only when the provider plan allows commercial use; `audio_fit.py` fits it); ask when unsure, and never take a track from a platform's library outside that platform. Then run `beats.py DIR`.

## 3. Many versions from one project
After the main version is approved (storyboard gate passed), more versions are rows, not new projects:
```json
[{"name": "ar_9x16"},
 {"name": "en_4x5", "aspect": "4:5", "langMode": "en", "primaryLang": "en", "safe": "none"},
 {"name": "hook_b", "vars": {"hook": {"ar": "نظافة بيتك في ساعتين", "en": "Spotless in 2 hours"}}},
 {"name": "summer", "set": {"palette.accent": "#ff7a00", "audio.mood": "uplift"}}]
```
1. In `scenes.js`, every piece of copy that changes between versions is read with `MG.v('hook', {ar:'...', en:'...'})`; colours read from `MG.cfg.palette` (never hard-coded hex in scenes) so `set` can change them. Matching `copy` lines carry `"var": "hook"` so the storyboard table updates too.
2. `python3 scripts/variants.py DIR rows.json` builds `DIR/variants/NAME/` for each row (shared assets via links, its own `project.json`) and one sheet `variants/variants_compare.jpg` with every version at the scene mid-points. LOOK at it: aspect changes break layouts that were not built from `MG.L` and `MG.safeRect()`; long English lines overflow (`MG.titleIn` shrinks and warns, but cut words instead).
3. Send the sheet with the numbered list of versions; wait for approval like the storyboard gate.
4. `python3 scripts/variants.py DIR rows.json --render --bg`, poll `--status`. Files land in `DIR/renders/NAME_aspect.mp4`. Run `qa_check.py` on each before delivery.
Uses: AR/EN pairs, 9:16 + 4:5 + 1:1 sets for a campaign, three hooks for an A/B test of a paid ad, one template for several branches, products or prices. Each row is a full render (minutes each): offer only the versions the user needs.

## 4. Choose by looking
`python3 scripts/compare.py A B [C] --at 1,4.5,9 --labels "K13,K14" --out compare.jpg` puts the same moments of two or more versions side by side (project folders render stills from the real `scenes.js`; MP4 files are decoded; mixed is fine, for example the delivered MP4 against the edited project). Use it to pick between styles, hooks, palettes or two edits of one scene, and to show a client two directions in one image. Without `--at` it uses the scene mid-points.
