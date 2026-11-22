---
name: "9amm-online-motion"
description: "Designs and renders professional motion-graphics videos (promos, ads, teasers, explainers, link-in-bio) entirely in code, with keyframed animation, kinetic typography, designed transitions, synthesized music and SFX, and optional voice-over. Has 341 built-in visual styles (comic, pop art, ink, film looks) with a live gallery to pick or mix up to three, ready style kits with matching music, a storyboard + numbered-lines approval gate before every render, cuts synced to the music beat, and batch versions (languages, aspect ratios, hooks) from one approved project. Reads screenshots, URLs, logos and reference videos, extracts the brand, proposes idea + timeline + copy, then builds 9:16, 16:9, 1:1, 4:5 or 5:4 in Arabic, English, both or no text. Use for any motion graphics or promo video request, reel, ad, animated intro, voice-over video, \"موشن قرافيك\", \"فيديو ترويجي\", \"ريلز\", a style ID like K13 or K14, or when a reference video should be recreated and improved. By Ahmed Al Hajari (@al7ajary)."
license: MIT (see LICENSE). Created by Ahmed Al Hajari (@al7ajary), 9amm.online
author: Ahmed Al Hajari (@al7ajary)
compatibility: Needs code execution with Python 3, ffmpeg, Playwright + headless Chromium, numpy/scipy/Pillow, and Node/npm (only to fetch open fonts and brand icons). Run scripts/preflight.py first.
---

# 9amm.online Motion

> Created by **Ahmed Al Hajari** · Instagram & Threads [@al7ajary](https://www.instagram.com/al7ajary) · built for [9amm.online](https://9amm.online) (صمم اونلاين)
> صمّمه أحمد الحجري · @al7ajary

Turn a brief (plus screenshots, links, files, logos, reference videos) into a polished motion-graphics video. Everything is drawn by code on a canvas, rendered frame by frame with headless Chromium, and encoded with ffmpeg. Music and SFX are synthesized. Quality comes from design decisions, so spend your effort on the brief, the analysis, and the motion language, not on plumbing.

## The workflow (never skip the gates)

1. **Preflight.** `python3 scripts/preflight.py --install`. If it fails, tell the user exactly what is missing (see `references/environments.md`) instead of improvising a worse pipeline.
2. **Intake.** Ask what the user wants to make and which points are important. Use the structured question tool if the platform has one, otherwise a short numbered list. If a **voice-over** file is attached, also ask the voice-over questions in `references/voiceover.md` (use as is or enhance, edit around the voice or distribute it over the existing edit, script text). Required answers are listed in `references/intake.md`: purpose and audience, **aspect ratio** (9:16 / 16:9 / 1:1 / 4:5 / 5:4), **text language** (Arabic / English / both / no text), digits (default Western 0-9, ask only if the language is Arabic and the user did not say), duration, CTA and contact details, assets, references. Ask only what is missing; never re-ask what the user already said or attached.
2b. **Choose the style (every motion request).** Settle the visual style in one of three ways, and say which one you used:
   - **Gallery (default when the user has not given a style):** send the user the style library page, the artifact "مكتبة ستايلات الموشن" (https://claude.ai/artifact/2QDAosYGFoFW9uBHEgHAU4; if it is unreachable, find it with the artifact list tool by that title). 341 styles with live thumbnails; the user picks one or mixes up to three (main look / motion / layout) and the text language, then pastes a brief like `K13 · American Comic Halftone ← main look · text: Arabic`. Wait for it.
   - **Reference:** the user attaches a video, image or link as the style. Analyze it (`analyze_media.py`, look at the sheet), name the devices that make it work, then match the nearest gallery IDs as a vocabulary and build an original piece in that spirit (Hard rules on references apply).
   - **Description:** the user describes the look in words. Translate it into 2 or 3 gallery IDs with one line each, pick the closest when the user already said "execute".
   The 341-style library is **built into this skill** (`styles/`: all prompts packed in `styles/prompts.json`, 193 reference stills in sprite sheets `styles/sheets/`, bilingual index `styles/index.json`; `styles.py show ID` prints the prompt and extracts the still to a path you can view). Find and read with `scripts/styles.py search|show|mix|list` (searches Arabic, English and Chinese). For a mix, `styles.py mix K13 M5 H2` prints one brief with a role per ID (main look / motion / layout): never stack every constraint of every style. Carry the style's palette, shapes, motion rules and typography into `scenes.js`; the brand's own colours and fonts win where they conflict, and Arabic stays joined. Before drawing, check `references/style-library.md` for ready kits (code + matching music mood + SFX set) — K13 comic and K14 pop art already exist. Styles flagged `empty` in the index have no prompt (M14–M17, M26, M35, M39, M40): say so and propose the nearest real ID. The look comes from the style; the craft rules of this skill (direction.md, gates, storyboard) still apply.
3. **Analyze everything provided** (`references/analysis.md`): screenshots, URLs, HTML files, logos, reference videos. **If any file has speech, transcribe it** (section "Hearing the audio") and show the user the draft table before planning. Extract brand (palette, fonts, logo, voice, socials), content, and style. Verify names and spellings against the sources (page text, official site, social bios); when sources disagree, ask.
4. **Find the idea, then present the plan briefly and cleverly** (`references/direction.md`): brand inventory, the cover-the-logo test, **three storylines** for films over ~15 s that tell something (each with its exact first 2 seconds, beats, look and sound in one line; mark the recommended one; direction.md section 2), then the **idea** (one sentence + why it is theirs), the **timeline** (table: time, scene, what it **buys** the viewer, on-screen text, motion, hand-off, sound), and the **copy** (every word that will appear, in the chosen language mode). Mention technique choices in one line each (transition words, device mockups, patterns). Keep it short enough to read in a minute.
5. **Resolve gaps.** List what is missing (logo file, phone number, URL, permission to show a client, font) and what is unclear; ask, and wait. Do not guess contact details, names, prices or claims.
6. **Get approval.** Do not render, create project files, or run scripts beyond analysis until the user clearly says to go ahead. If the user already said "execute" in the same message as the brief and nothing is unclear, you may proceed to building stills, but the storyboard gate (7b) still applies before the full render.
7. **Build** (`references/runtime-api.md`, `references/motion-language.md`, `references/sound.md`). Write `SPEC.md` first (direction.md 2b: adjectives as numbers, banned defaults). Grade real footage before it goes in (`grade.py`, `references/footage-looks.md`). Create the project, prep assets, write `project.json` (including `copy`: every on-screen word with its time, and `buys` per scene) and `scenes.js` (copy that may change per version through `MG.v`), run `beats.py DIR` (and `--snap scenes` when the cuts should ride the music, `references/beats-and-variants.md`), render stills first and inspect them, run `lint_project.py DIR` and fix or justify every warning, then scan once for gaps and offer them in one question with the storyboard (direction.md section 9).
7b. **Storyboard approval gate (ALWAYS, even if the user said "execute" earlier).** Before the full render run `python3 scripts/storyboard.py DIR`, then send the user: (1) the clean storyboard image `storyboard/storyboard.jpg` (one numbered panel per beat, time range, scene, what it buys), and (2) if the video has any words (voice-over, on-screen text, captions, CTA), the numbered table from `storyboard/lines.md` **as a text message**, in exactly this shape:

   | # | ثانية | الكلام |
   |---|---|---|
   | 1.1 | 0.2–1.9 | Want to know what I actually do? |
   | 2.1 | 2.4–3.3 | Pick a service. |

   Lines are numbered `<panel>.<order>` (`3.2` = the second line of panel 3), so a whole number always means a panel and a decimal always means one line. Then STOP and wait. The user answers by number ("غير 3" = change panel 3, "غير 3.2 إلى ..." = change that line, "احذف 4.1", "ضيف في 6 ...", "لوحة 3 أبطأ"); if a number could be read both ways, take the reading that fits the request and say which one you took: apply exactly those changes (re-generate the voice with `tts.py` for changed voice lines, then `voiceover.py plan|place`, and update `copy`/captions), re-run `storyboard.py`, and send the updated board and table again with the same numbering scheme (renumber after deletions and say so). Render the full video, synthesize audio and encode only after a clear approval ("اعتمد", "تمام", "رندر", "go"). Never skip this gate to save time.
8. **QA** (`references/qa-and-delivery.md`, `references/direction.md` section 7): `qa_check.py --gates --project DIR` (G0/G2/G3 computed; a FAIL is fixed, never argued), describe every sheet frame in one sentence, judge G1/G4/G5 by eye, check every name/number/URL on screen, QR decode if any, audio level, duration and specs.
9. **Deliver** the MP4 plus a short list of what was done and an offer for tweaks. Other aspect ratios, languages or hooks after approval are versions, not new projects: `variants.py` (stills sheet first, then `--render --bg`). To choose between two directions, show `compare.py` side by side. Revisions re-render only what changed (frames are deterministic) and bump the version in the file name.

## Hard rules

- **Never put words in a brand's mouth.** Use only text from the user or from the brand's own materials; label anything you invented as a draft for approval.
- **Never reuse assets from a reference video** (footage, music, characters, logos). Learn the technique (timing, easing, layout, typography energy) and build something original, similar in spirit and stronger in execution.
- **Brand fidelity beats creativity.** Logos are used exactly as supplied (only recolored to white/black when contrast demands, and say so). Names are spelled as the brand spells them. Colors come from the brand, not from the skill's defaults.
- **Arabic text is joined text.** Never split Arabic into letters or animate letters individually; animate whole lines or words (`MG.TR`, `MG.wordsIn`). Set `<meta charset="utf-8">`. Do not mix Arabic and Latin inside one string when it can be avoided; use two lines. Digits follow the project policy (`MG.num`).
- **Everything visible must be legible and uncropped on the chosen aspect ratio.** Keep text, captions, logos and CTAs inside `MG.safeRect()` (platform UI covers the top and the bottom 35% of a 9:16 Reel); verify with `qa_check.py --safe reels`.
- **Credit and watermark:** the skill adds no watermark, intro or outro of its own. Do not add any unless the user asks.
- **Long jobs run in the background.** Tool calls are cut at about 300 seconds. Use `render_frames.py --bg` and `encode.py --bg`, poll with `--status`, and `sleep` in chunks of at most 4 minutes.
- **Never claim a check you did not do.** If you could not verify a name, a URL, a QR or a number, say so.
- **Never ship** anything on the list in `references/direction.md` section 5 (corner labels, counters, deck layouts, generic UI cards, invented stats, slogan copy, a transition between every beat, a frozen footer ending). Delete it; do not justify it.
- **Voice licence before voice quality.** Before generating any voice for a client or commercial video, check the engine's model licence. Non-commercial models (for example OmniVoice, CC-BY-NC) are never used for client work, even if they sound better; say so and use a commercially licensed engine.

## Project layout and commands

```
python3 scripts/new_project.py DIR --name NAME --aspect 9:16 --lang both --duration 30 [--digits en|ar] [--primary ar|en] [--safe reels] [--palette tech|automotive|sports|luxury|playful|cinematic] [--google 'Family:400,700'] [--user-font file.otf]
python3 scripts/cutout_video.py VIDEO DIR KEY                            # person matte for the behind-text layout (inspect the preview)
python3 scripts/prep_logo.py LOGO.png DIR NAME [--split] [--whiten]     # trims, white version, flying-pieces split, visibility warnings
python3 scripts/capture_site.py SOURCE DIR KEY [--device phone|desktop] [--frames 96] [--toggle-selector '#theme' --toggle-frame 60]
python3 scripts/capture_site.py SOURCE --brand                           # brand.json: colors, fonts, socials, logo candidates, headings
python3 scripts/make_qr.py URL DIR/assets/qr_NAME.json                   # QR matrix, decode-verified
python3 scripts/analyze_media.py FILES... --out analysis                 # references: cuts, palette, BPM, contact sheet
python3 scripts/render_frames.py DIR --stills 1.0 4.5 9.0                # preview stills -> DIR/stills
python3 scripts/styles.py search كوميك | show K14 | mix K13 M5 H2 | list --series K   # built-in 341-style library
python3 scripts/beats.py DIR [--snap scenes|cues|all --grid bar|beat|half]   # beat grid (synth exact / own track detected) -> beats.json, snap the edit to it
python3 scripts/icons.py search سيارة | preview car engine                # 5,200 line icons for MG.ticon
python3 scripts/grade.py CLIP --compare | CLIP OUT --look NAME           # grade real footage before use (looks by intent, footage-looks.md)
python3 scripts/lint_project.py DIR                                      # weak spots: unread lines, words per line, same entrances, off-beat cuts, SPEC
python3 scripts/storyboard.py DIR [--per-scene 2]                       # approval board + numbered line table (gate before the full render)
python3 scripts/render_frames.py DIR --bg   |   --status                 # full render in background (only after storyboard approval)
python3 scripts/voiceover.py analyze|enhance|align|plan|place|mux ...    # voice-over: clean, split by phrases, fit to the edit (references/voiceover.md)
python3 scripts/tts.py say --script script.txt --out DIR/vo --lang en [--voice am_michael] [--engine auto|kokoro|piper|edge]   # no recording: generate the VO (exact phrase times)
python3 scripts/audio_engine.py DIR                                       # music + SFX (+ ducked under project.vo) from project.json
python3 scripts/music_brief.py DIR [--vocals] [--flavor khaleeji]        # AI music + SFX brief: bar-accurate structure from scene energy, provider prompts, SFX shopping list
python3 scripts/audio_fit.py DIR music FILE [--fit-tempo]                 # fit a generated/licensed track: downbeat start, tempo, length, loudness, beat grid
python3 scripts/audio_fit.py DIR sfx --type whoosh FILE...                # register real one-shot SFX (trim, normalise) in audio.sfx_pack
python3 scripts/audio_fit.py FILE report                                  # BPM, beat confidence, loudness, silence of any audio file
python3 scripts/encode.py DIR --bg                                        # MP4 (H.264/AAC, yuv420p, faststart)
python3 scripts/variants.py DIR rows.json [--render --bg | --status]   # versions (language, aspect, hooks, colours) from one approved project
python3 scripts/compare.py A B [C] --at 1,4.5,9 --labels a,b            # same moments of two+ projects/videos side by side
python3 scripts/qa_check.py VIDEO --sheet 1,5,9 [--qr URL --qr-from 20 --qr-to 23] [--gates --project DIR]   # + G0/G2/G3 gates
```

`project.json` is the single source of truth: aspect, language mode, digits, palette, fonts, asset registry, scene timeline (start, dur, transition, energy, cues) and audio settings. `scenes.js` draws each scene with the runtime library (`runtime/motion.js`). SFX and transitions are derived from `project.json`, so the picture and the sound cannot drift apart.

## Design standard (what "strong" means here)

Read `references/motion-language.md` before designing. In short:

- **Every element has its own keyframes** (entrance, exit or hand-off) with different delays and easings; nothing just appears. Use `MG.kf`, `MG.spring`, staggers, parallax layers. Idle life lives in the world (background, light, camera); a landed title or UI element is dead still until it leaves.
- **Kinetic typography carries the story**: giant words behind or across the design, masked rises, word-by-word reveals, colored highlight bars. Words travel between scenes through transitions.
- **Each scene has its own layout and its own background pattern**; scenes feel related (shared grid, type, palette logic) but never repeat a composition. Colors can shift per scene while logos and names stay exact.
- **Shots hand off; transitions are spent**: the default joint between scenes is a hand-off (a carried object, a camera move from A into B, the product's own gesture) or a cut on motion. Caused hand-offs (`whip`, `dipCut`, `punchIn`, `blurSwap`, `objectWorld`, `zoomButton`) need their cause on screen. A designed transition from `MG.transitions` (sweepWord, iris, tiles, doors, wipeDiag, glitchSlices, inkBlob, zoomThrough, slideUp, pushLeft, flashZoom, colorFlood, flashWhite) is used at most twice per film, where the story earns it; never the same type twice; 3 to 5 kinds of seam per film.
- **Real icons** (5,200 Tabler line icons through `MG.ticon` with draw-on animation, search them with `icons.py` in Arabic or English; official brand icons from simple-icons), never emoji or AI-drawn glyphs. Ready elements (buttons that get pressed, chats, notifications, checklists, progress, price tags, lower thirds, arrows, bursts) and keyframe presets (`MG.anim`) are in `references/runtime-api.md`.
- **Sound is designed with the picture**: a bed that builds with scene energy, a distinct SFX for each movement, silence only where intentional.
- **The edit rides the music**: `beats.py` gives the grid; cut on the beat, change the layout on the bar, the biggest hit on the payoff.
- **Every line gets its reading time** (0.5 s + 0.3 s a word, the last line 2 s; `lint_project.py` checks it). The hook lands inside the first second; frame 0 may stay empty because the cover is the user's choice.
- **Timing is measured, not guessed** (`motion-language.md` section 11): median move about 10 frames at 30 fps, entries put most travel in the first 4 to 8 frames then a long tail, exits accelerate, arrivals come from oversize, words land 2 to 12 frames apart at speech rhythm.
- **Pacing:** 15 to 35 seconds for social reels; one idea per scene; hold important information (logo, URL, QR, phone) long enough to read twice, while one thing keeps living (the picture never freezes more than 1.4 s at the end). If the user asks for slower, lengthen holds, not transitions.
- **For website and link-page promos**, start from the recipe "the page is the film" (`direction.md` section 6).

## Hearing the audio (transcription)
Claude cannot hear, but it can transcribe. Do this for every video or voice file with speech, before planning.

1. **Model (once per session).** Hugging Face is usually blocked in the cloud sandbox; GitHub release downloads work. Use the MIT ggml copies of whisper.cpp in `RomanShtyk/shepit-models` (tag `models-v1`) and verify the checksum:
```
mkdir -p ~/models && cd ~/models
curl -sL -O https://github.com/RomanShtyk/shepit-models/releases/download/models-v1/ggml-large-v3-turbo-q5_0.bin   # 574 MB, best for Arabic
# fast fallback: ggml-small-q5_1.bin (190 MB, weak on Gulf Arabic)
echo "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2  ggml-large-v3-turbo-q5_0.bin" | sha256sum -c -
pip install --break-system-packages -q pywhispercpp
```
   If the session is linked to Ahmed's PC and VoiceStudio is running, its Whisper (`POST /v1/audio/transcriptions`) is an alternative.
2. **Audio:** `ffmpeg -i IN -map 0:a:0 -ac 1 -ar 16000 audio.wav`
3. **One pass over the whole file** (never one call per short segment: whisper pads each call to 30 s and it becomes very slow):
```python
from pywhispercpp.model import Model
m = Model('~/models/ggml-large-v3-turbo-q5_0.bin', n_threads=8, print_progress=False, print_realtime=False)
for s in m.transcribe('audio.wav', language='ar', initial_prompt='EXPECTED WORDS, NAMES'):
    print(f"{s.t0/100:.2f}-{s.t1/100:.2f} {s.text}")
```
   Put brand names, people's names and any words the user told you into `initial_prompt`; it fixes spelling a lot.
4. **Timing:** whisper's segment times are rough. Get exact phrase positions from `voiceover.py analyze audio.wav` (pause analysis) and match the text to those segments by order.
5. **Report as a draft table** (# | ثانية | الكلام) and ask the user to correct it. Drop known hallucinations at the end of clips ("شكراً للمشاهدة", "اشتركوا في القناة", "Thanks for watching"). Children's speech, mispronunciations and jokes based on wrong pronunciation are not transcribed reliably: ask the user for the intended words and the way they were said, and use their spelling on screen.

## Captions, safe areas, presenters
Caption words come from the user's script, an SRT/VTT exported from any auto-caption app, or the transcription above; always confirm spelling with the user. Captions and titles support word effects via markup (`{h:}` highlight, `{o:}` outline, `{x:}` shatter, `{s:}` stamp, `{b:}` big, `{g:}` glow, `{u:}` underline, `{k:}` box, `{c:}` color); propose emphasized words in the plan. Captions are animated with keyframes, and kept inside the platform safe area (`project.json safe`; default Meta Reels guidance). For a talking-head clip you can cut the person out and place giant animated words behind them with captions in front. Read `references/captions-and-cutout.md`; check the matte preview before using it.

## Sound fits the subject
Choose `audio.palette` from the video's subject (tech, automotive, sports, luxury, playful, cinematic) and state it in the plan; never use sounds the picture does not justify (see `references/sound.md`).

## Real music and SFX (optional upgrade, only with approval)
The synthesized bed and SFX are the default: free, licence-clean, perfectly in sync. They sound like a good demo, not like a record. When the film is a hero piece (paid ad, brand launch, client reel) or the user asks for "better music / real sound effects", offer the upgrade in the plan, in one line, with the cost:

1. **Brief.** `python3 scripts/music_brief.py DIR` writes `audio_brief/brief.md`: structure per scene (bars), one music prompt per provider, and an SFX list taken from the project's own cues. Default is instrumental (a film with a voice-over or words on screen never wants a sung lyric); `--vocals` only on request.
2. **Cost gate.** Show the user the plan: provider, number of takes, seconds, SFX count. With Higgsfield connected, quote with `estimate_audio_cost` before `generate_audio`; use `use_unlim` only with the user's answer. Never generate before the user says yes; a transport timeout means the outcome is unknown, so never resubmit blindly.
3. **Generate.** Music: Higgsfield `generate_audio` model `suno_music` (instrumental style mode, integer `duration` 15 to 360), or ElevenLabs Music / ACE-Step through RunComfy when the user has them (see the `ai-music` skill, `skills.sh/gencraft-labs/skills/ai-music`: ElevenLabs for premium hero tracks, ACE-Step for cheap drafts and loops, inpaint to fix one weak section). Make **2 takes** and choose by structure (calm start, build, a clear ending), not by taste alone. SFX: `mirelo_text_to_audio` with the prompts in the brief, 2 variants for whoosh and impact so repeats do not sound identical. Draft cheap first, premium only for the approved direction.
4. **Get the files.** Result URLs from Higgsfield are often not downloadable from the sandbox: ask the user to download and attach them (same as the voice rule). Never claim a track exists you did not receive.
5. **Fit.** `audio_fit.py DIR music FILE` (starts on a real downbeat, RMS -20 dBFS so SFX gains stay valid, registers `audio.track`, rebuilds `beats.json`), `audio_fit.py DIR sfx --type whoosh a.wav b.wav`. Then `beats.py DIR --snap scenes --grid bar` (if beat confidence is under .15, do not snap), re-render stills, delete `frames_out`, run `audio_engine.py`.
6. **Verify (you cannot hear).** Report only what you measured: BPM and confidence, start point, duration, RMS and peak, whether the payoff scene lands on a downbeat, silence at the start and end. Say tone, taste and any odd artefact are unverified and ask the user to listen to the muxed preview before the final.

Rules: tiny sounds (pop, tick, type, ding) stay synthesized, only hero sounds become samples. A generated track is never reused across clients. **Music licence before music quality:** before using generated music in client or commercial work, check the provider's plan terms (commercial-use rights, attribution, exclusivity); free-tier or non-commercial output is for drafts only, say so. Lyrics, artist-style prompts and sound-alike requests ("like song X", a named artist) are refused: describe genre, instruments, tempo and mood instead. Do not take music from a platform's library, and do not use a reference video's audio.

## Fonts
Default fonts are the bundled Thmanyah Sans / Serif Display, with Cairo as a fallback; any Google Font can be added (`new_project.py --google "Tajawal:400,700,900"`), or the user's own font file (`--user-font`).

## Voice-over
When the user supplies a voice-over, read `references/voiceover.md`. You cannot hear it: pause analysis finds phrase positions, the user's script supplies the words. Run `analyze` (read-only) before planning to report pauses and noise; the original file is never modified. Offer to use it as is or enhance it (denoise, EQ, level, shorten pauses); run `enhance` only after the user chose it and approved the plan (the pause cap appears in the plan). and either build the edit around the phrases or distribute the voice over an existing edit or finished video. Confirm the phrase table with the user before building. The music is ducked under the voice automatically.

**No recording?** Offer a generated voice-over (`references/voiceover.md`, "Generated voice-over"): free local voices by default (English Kokoro, Arabic Piper/sherpa, Gulf Arabic Edge after asking); Higgsfield ElevenLabs (Archie voice) only when the user asks for it ("Higgsfield voice" section). Write the script from the brand's own copy (short lines, ~2.5 words/s, one line per scene), then `tts.py say`, which writes `vo/vo_tts.wav` plus `vo/vo_phrases.json` with exact times, so skip `analyze/enhance/align` and go straight to `plan` or `place`. English: Kokoro (open source, offline, default male `am_michael`, female `af_heart`). Arabic: Kokoro has none; default to Piper `ar_JO-kareem` (offline, open source, MSA), and offer Edge `ar-BH-AliNeural` / `ar-BH-LailaNeural` (Bahraini, online, Microsoft, not open source) only when the user agrees. Say which engine and voice you used, and ask the user to listen before the final mix: you cannot hear it.

### Local VoiceStudio on Ahmed's PC (127.0.0.1:3900)
When the session is linked to Ahmed's computer and VoiceStudio is running, it is the preferred voice source. Rules learned on the iActive reels (November 2026):

- **Licence first.** The default engine OmniVoice (k2-fsa/OmniVoice) is **CC-BY-NC, non-commercial**, and since v0.5.7 it refuses to generate until the licence is accepted (HTTP 403 `model_licence_required`). Never accept it for the user and never use it for client work. Use **VoxCPM2** (`openbmb/VoxCPM2`, Apache-2.0, voice design via `description`, cloning via saved profiles; install with `POST /engines/sidecar/voxcpm2/install`) or KittenTTS (Apache-2.0, low quality, preset names may silently fall back to one voice). State the engine and its licence in the plan. Synthetic Gulf/Bahraini Arabic from any engine has been rejected by Ahmed: for Arabic use a real recording.
- **Saved English voice cast** (VoxCPM2 clone profiles in VoiceStudio, list them with `GET /profiles`): **Mia** (warm upbeat young woman, American), **Chloe** (bright cheerful young woman, light British), **Noah** (warm smooth young man, American; his natural pace matched a 120 BPM word-by-word edit without speeding), **Jake** (energetic commercial man in his thirties). Generate with `POST /v1/audio/speech {"model":"voxcpm2","voice":"<profile id>","input":...,"seed":3}`.
- **One voice for the whole script.** Never generate line by line with voice design or a fresh seed per line: each call is a new speaker and the voice changes between lines. Clone from one saved profile (or generate the full script in a single call).
- **One take per on-screen phrase, never cut a long take at word timestamps.** Cutting a long take at ASR word times clips or repeats sounds at the joins ("this-s"), and keeps breaths and hesitations. Generate each cue phrase separately with the same profile (2 to 3 seeds), trim with `silenceremove`, and place it at its cue time.
- **Fit the edit by scene, not by word.** Anchor each scene's first phrase at the scene start, chain the scene's other phrases at their cues or after the previous one (0.12 s gap), and if the scene runs long use one tempo for the whole scene, at most 1.12. Never let phrases overlap; if a voice is still too slow, regenerate with a faster delivery instead of squeezing it.
- **Hearing proxy (Claude cannot listen).** Transcribe every take with VoiceStudio Whisper (`POST /v1/audio/transcriptions`, `verbose_json` with word timestamps when needed) and accept only an exact match of the script with no extra, missing or repeated words; check duration against the cue window, trailing silence, and loudness (voice around -15 LUFS, music lowered and ducked with `sidechaincompress`). Then deliver a preview muxed on the video and ask the user to listen. Report what was verified (text, timing, level) and what was not (tone, warmth, naturalness).
- **Long jobs on the PC** run detached (`Start-Process ... -RedirectStandardOutput log.txt`) and are polled every ~55 s; device calls time out at about 60 s, and a dropped connection kills attached jobs. Write scripts so they can resume from their report file.

## Reference videos

When the user attaches a reference, run `analyze_media.py`, look at the sheets, and write down what makes it work (structure, rhythm, type treatment, layout devices, sound). Then design an original piece that uses the same kind of devices with the user's brand and improves on weak spots (clarity, hierarchy, polish). Say what you borrowed in spirit and what you changed. See `references/analysis.md`.

## When something fails

Fonts look wrong or squares appear: `<meta charset>` and `fonts/fonts.css` paths (see `references/qa-and-delivery.md`). Blank frames: read the `PAGE ERROR` lines in `render.log`. Slow render: lower `fps` to 30 or the duration, never skip stills inspection. No network: pass `--user-font` and skip icons you cannot fetch, drawing the glyph with the built-in set. Brightness flicker between frames: do not use `ctx.filter` for grading (blur/brightness filters flicker in headless Chromium); grade the frames with ffmpeg and use canvas composite modes instead. A re-render keeps existing frames: delete the affected `frames_out` frames first.