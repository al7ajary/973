#!/usr/bin/env python3
"""Fit generated or licensed audio into a project. By Ahmed Al Hajari (@al7ajary).

  python3 audio_fit.py DIR music FILE [--start auto|SEC] [--fit-tempo] [--tail 0.7] [--gain 0.8] [--rms -20]
  python3 audio_fit.py DIR sfx --type whoosh FILE [FILE...] [--max 2.5]
  python3 audio_fit.py FILE report                      # BPM, confidence, loudness, peak, leading/trailing silence (read-only)

music: AI tracks arrive loud (about -9 LUFS), 44.1/48 kHz, with a slow intro and a long tail. This script
  1. finds the beat grid (same tracker as beats.py) and, with --start auto, the first strong downbeat after the intro;
  2. optionally time-stretches by at most +-8 % (--fit-tempo) so the bar length matches audio.bpm; otherwise audio.bpm is
     set to the detected tempo so the picture is cut to the real music;
  3. cuts to the film length + tail (loops with a crossfade if the track is shorter),
  4. RMS-normalises to --rms dBFS (default -20) so the SFX gain rules in sound.md (.3 to .8) stay valid,
  5. writes assets/music_fit.wav, registers audio.track in project.json (backup project.json.bak) and rebuilds beats.json.
sfx: trims leading/trailing silence, peak-normalises, writes assets/sfx/TYPE_N.wav (mono 48 kHz) and appends it to
  audio.sfx_pack[TYPE]; audio_engine.py then plays those samples instead of the synthesized sound (round-robin over variants).
Never ships anything it cannot decode; says plainly when the beat confidence is low (do not snap the edit to it then).
"""
import argparse, importlib.util, json, pathlib, subprocess, sys
import numpy as np

SK = pathlib.Path(__file__).resolve().parent; SR = 48000


def dec(path, ch=2, sr=SR, ss=None, t=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(ss)] if ss else []) + ["-i", str(path)] + (["-t", str(t)] if t else []) + ["-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32).astype(np.float64)
    if not len(x): sys.exit(f"could not decode audio from {path}")
    return x.reshape(-1, ch) if ch > 1 else x


def write(path, x, sr=SR):
    import scipy.io.wavfile as wf
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True); wf.write(path, sr, (np.clip(x, -1, 1)*32767).astype(np.int16))


def rms_db(x): return 20*np.log10(np.sqrt(np.mean(x**2))+1e-12)


def beats_mod():
    sp = importlib.util.spec_from_file_location("beats", SK/"beats.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def edge_silence(x, thr_db=-45):
    m = np.abs(x if x.ndim == 1 else x.max(1)); idx = np.where(m > 10**(thr_db/20))[0]
    return (0, 0) if not len(idx) else (idx[0]/SR, (len(m)-1-idx[-1])/SR)


def report(path):
    x = dec(path); mono = x.mean(1); b = beats_mod().analyse(path)
    lead, trail = edge_silence(x)
    print(json.dumps(dict(file=str(path), seconds=round(len(x)/SR, 2), bpm=b["bpm"], beat_confidence=b["confidence"], first_downbeat=(b["downbeats"] or [None])[0],
                          rms_db=round(rms_db(mono), 1), peak_db=round(20*np.log10(np.abs(x).max()+1e-12), 1), leading_silence=round(lead, 2), trailing_silence=round(trail, 2)), indent=1))


def stretch(path, factor, out):
    f = factor; filt = []
    while f > 2: filt.append("atempo=2.0"); f /= 2
    while f < .5: filt.append("atempo=0.5"); f /= .5
    filt.append(f"atempo={f:.5f}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-af", ",".join(filt), str(out)], check=True)


def music(D, a):
    P = json.load(open(D/"project.json")); AU = P.setdefault("audio", {}); src = pathlib.Path(a.file).resolve(); dur = float(P["duration"])
    B = beats_mod(); g = B.analyse(src, AU.get("bpm")); bpm0 = g["bpm"]; conf = g["confidence"]
    print(f"input: {src.name} | detected {bpm0} BPM, confidence {conf}")
    work = src
    if a.fit_tempo and AU.get("bpm") and conf >= .15:
        f = AU["bpm"]/bpm0
        if abs(f-1) <= .08:
            work = D/"assets"/"_stretched.wav"; work.parent.mkdir(exist_ok=True); stretch(src, f, work); g = B.analyse(work, AU.get("bpm")); bpm0 = g["bpm"]
            print(f"time-stretched x{f:.4f} to match {AU['bpm']} BPM (now {bpm0})")
        else: print(f"tempo gap {abs(f-1):.0%} is over 8 %: not stretching; the project BPM follows the track instead")
    if a.start == "auto":
        x = dec(work, 1, 22050); oe, fps = B.onset_env(x, 22050); thr = .25*np.percentile(oe, 95)
        db = [d for d in g["downbeats"] if d >= 0]; start = next((d for d in db if oe[int(d*fps):int(d*fps)+int(.5*fps)].max(initial=0) > thr), db[0] if db else 0.0)
        lead, _ = edge_silence(dec(work)); start = max(start, 0.0) if lead < .05 else max(start, lead)
    else: start = float(a.start)
    need = dur+a.tail; full = dec(work, 2, SR, ss=start); n = int(need*SR); loop = False
    if len(full) < n-int(.5*SR): loop = True; print(f"WARNING: only {len(full)/SR:.1f}s after the start point, film needs {need:.1f}s: audio.track.loop = true (crossfaded)")
    seg = full[:n]
    gain = 10**((a.rms-rms_db(seg.mean(1)))/20); seg = seg*gain; pk = np.abs(seg).max()
    if pk > .95: seg *= .95/pk
    outp = D/"assets"/"music_fit.wav"; write(outp, seg)
    shutil_bak = (D/"project.json.bak"); shutil_bak.write_text((D/"project.json").read_text())
    AU["track"] = dict(file="assets/music_fit.wav", start=0, gain=a.gain, **({"loop": True} if loop else {}))
    if conf >= .15 and not (a.fit_tempo and AU.get("bpm")): AU["bpm"] = round(bpm0, 2)
    json.dump(P, open(D/"project.json", "w"), indent=2, ensure_ascii=False)
    subprocess.run([sys.executable, str(SK/"beats.py"), str(D)])
    print(f"wrote {outp} | starts at {start:.2f}s of the source | {rms_db(seg.mean(1)):.1f} dBFS RMS | audio.track registered (backup project.json.bak)")
    if conf < .15: print("WARNING: weak beat: do not snap the edit to this track; time the picture by eye. Consider regenerating with a steadier groove.")
    print("Next: python3 scripts/beats.py DIR --snap scenes --grid bar --dry, then render stills again and python3 scripts/audio_engine.py DIR")


def sfx(D, a):
    P = json.load(open(D/"project.json")); AU = P.setdefault("audio", {}); pack = AU.setdefault("sfx_pack", {}); lst = pack.get(a.type, []); lst = [lst] if isinstance(lst, str) else list(lst)
    for f in a.files:
        x = dec(f, 1); m = np.abs(x); idx = np.where(m > 10**(-45/20))[0]
        if not len(idx): print(f"skip {f}: silent"); continue
        x = x[max(0, idx[0]-int(.003*SR)):idx[-1]+1]
        if a.max and len(x) > a.max*SR: x = x[:int(a.max*SR)]; nf = int(.04*SR); x[-nf:] *= np.linspace(1, 0, nf)
        x = x/(np.abs(x).max()+1e-9)*.9; k = len([q for q in (D/"assets"/"sfx").glob(f"{a.type}_*.wav")]) if (D/"assets"/"sfx").exists() else 0
        name = f"assets/sfx/{a.type}_{k+1}.wav"; write(D/name, x); lst.append(name); print(f"{f} -> {name} ({len(x)/SR:.2f}s)")
    pack[a.type] = lst; (D/"project.json.bak").write_text((D/"project.json").read_text()); json.dump(P, open(D/"project.json", "w"), indent=2, ensure_ascii=False)
    print(f"audio.sfx_pack.{a.type} = {lst}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("target"); ap.add_argument("mode", choices=["music", "sfx", "report"]); ap.add_argument("files", nargs="*")
    ap.add_argument("--start", default="auto"); ap.add_argument("--fit-tempo", action="store_true"); ap.add_argument("--tail", type=float, default=.7)
    ap.add_argument("--gain", type=float, default=.8); ap.add_argument("--rms", type=float, default=-20); ap.add_argument("--type"); ap.add_argument("--max", type=float, default=0)
    a = ap.parse_args()
    if a.mode == "report": report(pathlib.Path(a.target).resolve()); sys.exit()
    D = pathlib.Path(a.target).resolve()
    if a.mode == "music":
        if len(a.files) != 1: sys.exit("music: exactly one FILE")
        a.file = a.files[0]; music(D, a)
    else:
        if not a.type or not a.files: sys.exit("sfx: --type TYPE and one or more FILEs")
        sfx(D, a)
