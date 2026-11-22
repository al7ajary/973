#!/usr/bin/env python3
"""Write the AI music + SFX brief for a project. By Ahmed Al Hajari (@al7ajary).

  python3 music_brief.py DIR [--vocals] [--flavor khaleeji] [--tail 2.0] [--lang en|ar]

Reads project.json (audio.mood / palette / bpm, duration, scene energy, cues, voice-over, style kit) and writes
DIR/audio_brief/brief.json and brief.md with:
  1. a bar-accurate structure map built from the scene energies (calm hook -> build -> payoff hit -> resolve),
  2. ready-to-paste music prompts for each provider: Suno via Higgsfield generate_audio (suno_music), ElevenLabs Music,
     ACE-Step (RunComfy). Default is INSTRUMENTAL: a video with a voice-over or on-screen words never wants a sung lyric,
  3. an SFX shopping list for real one-shots (Higgsfield generate_audio, model mirelo_text_to_audio) taken from the cues
     the project already has, with a variant count so repeated sounds do not repeat back to back.
Nothing is generated or paid for here. Generation happens only after the user approves the brief and the credit cost
(SKILL.md, "Real music and SFX"). After the files exist: audio_fit.py DIR music|sfx ...
"""
import argparse, ast, collections, json, pathlib, sys

SK = pathlib.Path(__file__).resolve().parent
NOTE = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]

MOOD_TXT = {
    "uplift": "bright modern uplifting electronic pop, plucky synth arpeggios, punchy kick and claps, optimistic major-leaning feel",
    "warm": "warm friendly acoustic-electronic groove, soft felt piano, fingerpicked guitar, light shaker percussion, human and inviting",
    "tech": "clean modern tech electro, tight sidechained pulse, glassy synth arps, minimal confident bass, crisp hi-hats",
    "cinematic": "cinematic hybrid score, low strings, deep braams and sub hits, slow tension build, restrained emotion, big payoff",
    "comic": "playful cartoon bounce, xylophone hook, ska upstroke guitar, bouncy bass, light claps",
    "spy": "retro spy-funk, walking bass, tight brass stabs, vibraphone, swung drums, cool and sly",
    "pop": "1960s pop-art twist, Farfisa combo organ hook, surf guitar, handclaps, tambourine, driving beat"}
PAL_TXT = {
    "automotive": "gritty industrial percussion, metallic textures, low-end drive, engine-like pulse",
    "sports": "stadium energy, stomps and claps, brass hits, anthemic build",
    "luxury": "slow refined pacing, deep warm sub, glass chimes, wide spacious reverb, lots of air between notes",
    "playful": "bubbly marimba, whistle accents, bouncy light percussion",
    "cinematic": "epic restraint, big air, gong accents",
    "tech": ""}
FLAVOR = {"khaleeji": "subtle Khaleeji flavor: hand-drum percussion pattern (khaleeji groove), a small oud pluck motif, modern production, never folkloric or cliche"}

# real-sound prompts for Mirelo (text-to-SFX). One shot, isolated, no music, no voice.
SFX = {
    "impact": ("Deep cinematic bass impact, short sub boom with a clean tail, isolated one-shot", 1.8, 2),
    "whoosh": ("Fast clean air whoosh sweeping left to right, smooth, no music", 0.9, 3),
    "riser": ("Rising tension riser, filtered noise and tone swelling to a sharp stop, no music", 1.5, 2),
    "swish": ("Light fast fabric swish, short and airy", 0.5, 2),
    "glitch": ("Digital glitch burst, short data stutter, bit-crushed, isolated", 0.4, 2),
    "bell": ("Soft positive notification chime, glassy bell, pleasant, short decay", 1.5, 1),
    "sparkle": ("Magical sparkle shimmer, tiny bright bells rising, short", 1.2, 1),
    "shutter": ("Camera shutter click, mirrorless camera, single clean shot", 0.4, 2),
    "rev": ("Car engine rev, quick throttle blip, high quality close mic, no music", 1.4, 2),
    "crowd": ("Stadium crowd roar swelling and fading, distant cheer, no commentary", 2.5, 1),
    "crash": ("Cymbal crash, bright, medium decay, isolated", 1.8, 1),
    "scratch": ("Vinyl record scratch, one quick DJ scratch, isolated", 0.5, 1),
    "boing": ("Cartoon spring boing, short bouncy, isolated", 0.6, 1),
    "punch": ("Punchy impact hit, comic book thump, short and dry", 0.4, 2),
    "stab": ("Organ chord stab, short bright, retro", 0.4, 1),
}
PAL_SFX = {   # palette flavour appended to the prompt so the sample matches the subject
    "automotive": {"impact": "metallic clank layered with a low engine thud", "whoosh": "car pass-by flavour, tyre air"},
    "sports": {"impact": "stadium thump and a clap", "whoosh": "fast swish like a net or a fast ball"},
    "luxury": {"impact": "soft deep sub boom, velvet", "whoosh": "silk air, slow and elegant", "bell": "crystal glass chime"},
    "playful": {"impact": "bubbly thump", "whoosh": "slide whistle swoop"},
    "cinematic": {"impact": "huge trailer hit with long tail", "whoosh": "big air, slow"},
}
# cue types that are worth real samples (hero sounds). pops/ticks stay synthesized: tiny, pitchable, perfectly in sync.
HERO = ["impact", "whoosh", "riser", "swish", "glitch", "shutter", "rev", "crowd", "crash", "scratch", "boing", "punch", "stab", "bell", "sparkle"]


def moods():
    src = (SK/"audio_engine.py").read_text().splitlines(); i = next(k for k, l in enumerate(src) if l.startswith("MOODS = {"))
    buf, depth = [], 0
    for l in src[i:]:
        code = l.split("#")[0]; buf.append(code); depth += code.count("{")-code.count("}")
        if depth <= 0: break
    return ast.literal_eval("\n".join(buf).split("=", 1)[1].strip())


def mmss(t): return f"{int(t//60)}:{t%60:04.1f}"


def section(e, first, last, payoff):
    if payoff: return "PAYOFF", "everything in, biggest moment, big hit on the first beat"
    if last: return "RESOLVE", "pull back to the main hook, space for the CTA, clean ending"
    if e < .35: return "SPARSE", "pads / pluck only, no drums" if first else "breakdown, pads and light pulse"
    if e < .5: return "GROOVE", "kick and hats enter, bass starts"
    if e < .65: return "BUILD", "arps and extra percussion enter, rising energy"
    return "FULL", "full drums, claps, lead active"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--vocals", action="store_true", help="allow a vocal (default: instrumental)")
    ap.add_argument("--flavor", choices=list(FLAVOR)); ap.add_argument("--tail", type=float, default=1.0); a = ap.parse_args()
    D = pathlib.Path(a.dir).resolve(); P = json.load(open(D/"project.json")); AU = P.get("audio", {}) or {}
    M = moods(); mood = AU.get("mood", "uplift"); prog, dbpm = M.get(mood, M["uplift"]); bpm = float(AU.get("bpm") or dbpm)
    root, iv = prog[0]; key = f"{NOTE[root % 12]} {'minor' if iv[1] == 3 else 'major'}"
    palette = AU.get("palette", "tech"); dur = float(P["duration"]); gen_dur = int(min(360, max(15, round(dur+a.tail))))
    bar = 240/bpm; has_vo = bool((AU.get("vo") or P.get("vo") or {}) and (AU.get("vo") or P.get("vo")).get("file", True))
    S = P.get("scenes", []); top = max([s.get("energy", .5) for s in S] or [.5]); pay = max((i for i, s in enumerate(S) if s.get("energy", .5) >= top-1e-6), default=0)

    # ---- structure map from scene energy, in bars
    rows = []
    for i, s in enumerate(S):
        name, how = section(s.get("energy", .5), i == 0, i == len(S)-1, i == pay and len(S) > 2)
        rows.append(dict(scene=s["id"], t0=round(s["start"], 2), t1=round(s["start"]+s["dur"], 2), bar=round(s["start"]/bar+1, 1), energy=s.get("energy", .5), section=name, music=how))

    style = ", ".join(x for x in [MOOD_TXT.get(mood, MOOD_TXT["uplift"]), PAL_TXT.get(palette, "")] if x)
    if a.flavor: style += ", " + FLAVOR[a.flavor]
    voice_note = "Leave the vocal mid-range (about 300 Hz to 3 kHz) uncluttered: no lead melody competing with a voice-over, supportive bed only." if has_vo else ""
    arc = "; ".join(f"{mmss(r['t0'])} {r['section'].lower()}" for r in rows)
    brief = (f"{style}. {bpm:g} BPM, steady four-on-the-floor grid, 4/4, key of {key}. "
             f"Arc over {dur:g} seconds: {arc}. The track must end cleanly on a final downbeat with a short decay at about {dur:g} seconds, no long silence at the start. "
             f"{voice_note} No vocals, no spoken words, no sung lyrics, no sudden genre changes, no abrupt mid-track stops.").replace("  ", " ")
    brief_short = f"{style}, {bpm:g} BPM, {key}, builds to a big payoff at {mmss(S[pay]['start']) if S else '0:00'}, ends cleanly on a downbeat, instrumental".replace("  ", " ")

    # ElevenLabs/ACE-style section markers with bar counts
    marks = []
    for r in rows:
        marks.append(f"[{r['section'].title()} - {r['music']}] ({max(1, round((r['t1']-r['t0'])/bar))} bars)")
    prompts = {
        "suno_via_higgsfield": {"tool": "generate_audio", "model": "suno_music", "duration": gen_dur,
            "instrumental": not a.vocals, "style": brief_short[:480], "description": brief if a.vocals else None,
            "note": "Instrumental style mode: pass instrumental:true + style (do not combine description with lyrics/style). Quote first with estimate_audio_cost. Generate 2 takes, pick by structure."},
        "elevenlabs_music": {"cli": "runcomfy run elevenlabs/elevenlabs/music-generation --input '<JSON>' --output-dir ./out",
            "input": {"prompt": brief + " " + " ".join(marks), "music_length_ms": gen_dur*1000, "force_instrumental": not a.vocals},
            "note": "Premium 44.1 kHz. Best for hero ads. Needs a RunComfy account/token."},
        "acestep_runcomfy": {"cli": "runcomfy run acestep-ai/ace-step/text-to-audio --input '<JSON>' --output-dir ./out",
            "input": {"tags": brief_short, "lyrics": "[inst]" if not a.vocals else "[verse]\n...", "duration": gen_dur},
            "note": "Cheapest (about $0.0002/s): use for drafts and for 50+ language vocals. Fix a weak section with audio-inpaint, extend with audio-outpaint."},
    }

    # ---- SFX list from the project's real cues (explicit + automatic transition sfx)
    use = collections.Counter(); first_t = {}
    for s in S:
        for c in s.get("cues", []): use[c.get("type")] += 1
        tr = s.get("transition") or {}; ty = tr.get("type") if isinstance(tr, dict) else tr
        if ty and ty not in ("cut", "none"): use["whoosh"] += 1; use["impact"] += 1
        if ty in ("glitchSlices", "pixelate"): use["glitch"] += 1
    for c in AU.get("cues", []): use[c.get("type")] += 1
    sfx = []
    for ty in HERO:
        if ty in SFX and use.get(ty):
            p, d, var = SFX[ty]; fl = PAL_SFX.get(palette, {}).get(ty); n = use[ty]
            sfx.append(dict(type=ty, uses=n, variants=min(var, max(1, n)), duration=d, model="mirelo_text_to_audio",
                            prompt=(p + (f", {fl}" if fl else "")) + ". No music, no voice, no reverb tail beyond the natural decay."))
    sfx_total = sum(x["variants"] for x in sfx)

    out = dict(project=P.get("name"), duration=dur, generate_seconds=gen_dur, bpm=bpm, key=key, mood=mood, palette=palette, voice_over=has_vo,
               structure=rows, music_prompts=prompts, music_prompt_long=brief, sfx_list=sfx, sfx_total_generations=sfx_total,
               keep_synthesized=[t for t in ("pop", "tick", "type", "dingding", "ding", "slide", "zip", "buzz", "bubpop", "flash", "whaam") if use.get(t)])
    od = D/"audio_brief"; od.mkdir(exist_ok=True); json.dump(out, open(od/"brief.json", "w"), indent=2, ensure_ascii=False)

    md = [f"# Audio brief: {P.get('name')}", "", f"{dur:g} s film, generate **{gen_dur} s**, {bpm:g} BPM, {key}, mood `{mood}`, palette `{palette}`, voice-over: {'yes' if has_vo else 'no'}", "",
          "## Structure (what the music must do)", "", "| scene | time | bar | energy | section | music |", "|---|---|---|---|---|---|"]
    md += [f"| {r['scene']} | {mmss(r['t0'])}-{mmss(r['t1'])} | {r['bar']} | {r['energy']} | {r['section']} | {r['music']} |" for r in rows]
    md += ["", "## Music prompt (paste as is)", "", "```", brief, "```", "", "Short style line (Suno style / ACE tags):", "", "```", brief_short, "```", "",
           "## Providers", ""]
    for k, v in prompts.items(): md += [f"### {k}", "", "```json", json.dumps(v, indent=2, ensure_ascii=False), "```", ""]
    md += ["## SFX one-shots (Mirelo via Higgsfield generate_audio, `duration` in seconds)", "", "| type | used | variants | s | prompt |", "|---|---|---|---|---|"]
    md += [f"| {x['type']} | {x['uses']} | {x['variants']} | {x['duration']} | {x['prompt']} |" for x in sfx]
    md += ["", f"Total SFX generations: **{sfx_total}**. Kept synthesized (tiny, pitchable, perfectly in sync): {', '.join(out['keep_synthesized']) or 'none'}.", "",
           "## After generating", "", f"`python3 scripts/audio_fit.py {a.dir} music FILE` then `python3 scripts/audio_fit.py {a.dir} sfx --type whoosh FILE...` then `python3 scripts/beats.py {a.dir} --snap scenes` and `python3 scripts/audio_engine.py {a.dir}`."]
    (od/"brief.md").write_text("\n".join(md), encoding="utf-8")
    print(f"wrote {od/'brief.md'} and brief.json | generate {gen_dur}s @ {bpm:g} BPM {key} | {len(sfx)} SFX types, {sfx_total} generations | payoff scene: {S[pay]['id'] if S else '-'}")


if __name__ == "__main__":
    main()
