# Sound design

`scripts/audio_engine.py` synthesizes everything (no samples, nothing to license). It reads `project.json`:

- `audio.mood`: `uplift` (default), `warm`, `tech`, `cinematic`, plus style moods `comic` (cartoon bounce: xylophone hook, ska upstrokes, 132 BPM), `spy` (retro spy-funk: walking bass, brass stabs) and `pop` (60s pop-art twist: Farfisa organ hook, surf guitar, handclaps, tambourine, 150 BPM). Match the mood to the style kit (references/style-library.md); `audio.bpm` optional override; `audio.seed` makes each project sound different (voicing, arp pattern, swing); it is stored back so a re-render is identical. Set `seed` to null for a fresh one.
- **Real samples:** `audio.sfx_pack {type: file | [files]}` replaces the synthesized sound of that cue type with real one-shots (variants play round-robin, missing files fall back to synthesis); a single cue `{t, type:'sample', file, g, pan, wet, d, pre}` plays any file (`pre` = seconds the sample's hit sits after its start, so the transient lands on `t`). Made with `audio_fit.py DIR sfx`.
- **Own music:** `audio.track {file, start, gain, loop}` replaces the synthesized bed (licensed or generated music only; see beats-and-variants.md; `loop: true` repeats a short track with a 0.4 s crossfade). Generate and fit it with `music_brief.py` + `audio_fit.py` (SKILL.md, "Real music and SFX"). Then `beats.py DIR` gives the grid to cut on.
- `scenes[i].energy` 0 to 1: below .35 pads only, .35 kick+hat, .5 arps, .65 full drums with claps. Shape the arc: calm hook, rising middle, strongest at the payoff, resolve on the CTA.
- **Automatic SFX per transition** (`auto_transition_sfx`): riser before, whoosh at the cut, impact on the hit; glitch for `glitchSlices`; ticks for `tiles`; v3.1 hand-offs are lighter: `whip`/`blurSwap` a swish only, `colorFlood` swish + impact, `dipCut`/`punchIn` one impact on the cut.
- **Scene cues** `scenes[i].cues: [{t, type, f, g, pan, wet, d, up}]` with `t` relative to the scene start. Types: `pop` (element appears, f = pitch), `tick` (small UI click), `whoosh`, `impact`, `bell` (positive confirmation), `riser`, `glitch`, `type`, `sparkle`, `swish`. Comic: `boing`, `slide`, `punch`, `buzz`, `zip`, `ding`. Pop art: `whaam` (explosion hit), `bubpop` (speech-bubble pop), `scratch` (record scratch for a panic beat), `flash` (flashbulb charge + shutter), `crash` (cymbal), `stab` (organ chord), `dingding` (two-tone done bell).
- **With a voice-over the music sits under it** (`vo.bed` ~.85, `vo.duck.depth` ~.35 keeps speech clear while the music still carries the energy).

## SFX must fit the subject (choose a palette, never leave it on default blindly)
`audio.palette` changes the timbre of every pop, tick, whoosh, impact, riser, bell and sparkle. Pick it from what the video is ABOUT and say so in the plan.
| Subject | palette | typical mood | extra cue types |
|---|---|---|---|
| tech, AI, websites, apps, SaaS, UI | `tech` | tech / uplift | `glitch`, `type` (only if typing is shown) |
| cars, motorsport, machines, industry | `automotive` (metal clanks, ratchet, pass-by, engine) | tech / cinematic | `rev` for engine moments |
| sports, fitness, events, competitions | `sports` (claps, swish, thump, snare-roll risers, crowd) | tech / uplift | `crowd` for swells |
| luxury, fashion, real estate, hospitality, premium finance | `luxury` (glass taps, silk air, warm sub, chimes) | cinematic / warm | none |
| kids, food, fun retail, social humor | `playful` (bubbles, woodblock, slide-whistle, xylophone) | warm / uplift | none |
| film, institutions, heritage, serious or emotional stories | `cinematic` (low hits, big air, gong, risers) | cinematic | none |
| photography and film-making services | any of the above + `shutter` on photo moments | | `shutter` |
Rules: every sound must be justified by something on screen or by the abstract motion of UI/graphics. No keyboard clicks unless typing is visible, no water, animals, nature or vehicle sounds unless that subject is on screen, no comedic sounds on serious subjects. Abstract motion (cards, wipes, text) uses the palette's pops, ticks and whooshes. Synthesized sounds approximate real-world ones; tell the user which palette you chose so they can ask for another.

## Syncing rules of thumb
1. Every element that appears with a flourish gets a cue within 20 ms of its visual start (pop for cards and pills, tick for small items, sparkle for AI/magic moments, bell for success or the final CTA).
2. Vary pitch across a series (ascending `f` for a list of four) and pan slightly left/right so lists sound like a gesture.
3. Hits on the beat grid: run `beats.py DIR` and `--snap scenes` (and `--snap cues`) instead of guessing; picture timing still wins beyond the tolerance.
4. Keep SFX gains between .3 and .8; the master is normalized and soft-clipped. Target -16 to -12 dBFS RMS on the final file (`qa_check.py` reports it).
5. A short breath of low energy before the final CTA, then the biggest hit on its first frame.
6. If the user wants no sound or only music, set `"sfx": false` or `"music": false`.

## With a voice-over
See `voiceover.md`. Music is ducked under speech, SFX stay lighter; put pops and ticks on emphasis words and whooshes in pauses.

## Sample and track mixing notes
- Generated tracks are normalised to -20 dBFS RMS by `audio_fit.py` so the gain range above (.3 to .8) stays valid. A raw AI track at -9 LUFS buries every SFX.
- Sample cues: put the hit on the cue time, not the sample's start. If a whoosh has 0.3 s of build before its peak, use `pre: 0.3`.
- A riser sample should end exactly on the next cut or impact: `d` trims it, the 12 ms fade-out prevents a click.
- One music bus, one SFX bus: music is ducked under the voice-over, samples are not. Keep sample gains lower than synthesized ones if they are mastered hot (peak-normalised to .9 on load).
- Do not mix a sample and its synthesized twin on the same cue (pack entries replace, they do not layer). To layer, add a second cue.
