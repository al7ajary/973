#!/usr/bin/env python3
"""Synthesize the soundtrack (music bed + SFX synced to the timeline) from project.json. 100% generated in code; no samples.
  python3 audio_engine.py PROJECT_DIR [--out audio.wav] [--seed N] [--print-cues]
project.json -> "audio": {"mood": "uplift|warm|tech|cinematic", "bpm": 110, "seed": 12345, "music": true, "sfx": true, "volume": 1.0,
                          "auto_transition_sfx": true, "cues": [{"t": 12.3, "type": "pop", "f": 520, "g": .4, "pan": 0, "wet": 0}]}
 scenes[i].cues = [{"t": .8, "type": "pop"}]   (t relative to the scene start)     scenes[i].energy = 0..1 (0 calm, 1 full drums+arp)
Cue types: whoosh (up/down via "up"), impact, tick, pop, bell, riser, glitch, type, sparkle, swish, and comic: boing, slide (up/down), punch, buzz, zip, ding
Real samples (AI-generated or licensed SFX): cue {"type":"sample","file":"assets/sfx/x.wav"} or "audio": {"sfx_pack": {"whoosh": ["assets/sfx/w1.wav","assets/sfx/w2.wav"], "impact": "assets/sfx/hit.wav"}} (a pack entry replaces the synthesized sound of that cue type; missing files fall back to synthesis)
Own music: "audio": {"track": {"file": "assets/music.mp3", "start": 0, "gain": .8}} replaces the synthesized bed (run beats.py to sync the cuts to it)
Moods: uplift, warm, tech, cinematic, comic (cartoon bounce: xylophone hook, ska upstrokes, bouncy bass), spy (retro spy-funk: walking bass, brass stabs, swing)
The seed makes every project sound different (chord voicing, arp pattern, drum swing); it is stored in project.json for repeatable re-renders."""
import json, sys, pathlib, argparse, subprocess, numpy as np, scipy.signal as ss, scipy.io.wavfile as wf

ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--out"); ap.add_argument("--seed", type=int); ap.add_argument("--print-cues", action="store_true"); a = ap.parse_args()
D = pathlib.Path(a.dir); cfg = json.load(open(D/"project.json")); AU = cfg.get("audio", {}); SR = 48000; DUR = cfg["duration"]; N = int(SR*(DUR+.2))
seed = a.seed if a.seed is not None else AU.get("seed"); seed = int(seed) if seed is not None else int(np.random.SeedSequence().entropy % 10**6); AU["seed"] = seed; cfg["audio"] = AU
rng = np.random.default_rng(seed); L = np.zeros(N); R = np.zeros(N); WL = np.zeros(N); WR = np.zeros(N)
ML = np.zeros(N); MR = np.zeros(N); MWL = np.zeros(N); MWR = np.zeros(N)   # music bus (ducked under the voice-over)
CUR = 'sfx'

def add(sig, t, pan=0.0, g=1.0, wet=0.0):
    i = int(t*SR)
    if i >= N or i < 0: return
    n = min(len(sig), N-i); s = sig[:n]*g; ang = (pan+1)*np.pi/4; l, r = np.cos(ang), np.sin(ang)
    if CUR == 'music':
        ML[i:i+n] += s*l; MR[i:i+n] += s*r
        if wet: MWL[i:i+n] += s*l*wet; MWR[i:i+n] += s*r*wet
    else:
        L[i:i+n] += s*l; R[i:i+n] += s*r
        if wet: WL[i:i+n] += s*l*wet; WR[i:i+n] += s*r*wet
tt = lambda d: np.arange(int(d*SR))/SR
def lp(x, fc, o=2): b, aa = ss.butter(o, min(fc, SR*.45)/(SR/2), "low"); return ss.lfilter(b, aa, x)
def hp(x, fc, o=2): b, aa = ss.butter(o, fc/(SR/2), "high"); return ss.lfilter(b, aa, x)
def bp(x, f1, f2, o=2): b, aa = ss.butter(o, [f1/(SR/2), min(f2, SR*.45)/(SR/2)], "band"); return ss.lfilter(b, aa, x)
noise = lambda d: rng.standard_normal(int(d*SR))
def env(n, a_, r, curve=2.0):
    e = np.ones(n); na = max(1, min(n, int(a_*SR))); nr = max(1, min(n, int(r*SR))); e[:na] = np.linspace(0, 1, na)**1.5; e[-nr:] = np.minimum(e[-nr:], np.linspace(1, 0, nr)**curve); return e
def saw(f, d, h=8): t = tt(d); return sum(np.sin(2*np.pi*f*k*t)/k for k in range(1, h+1))*.6
def pluck(f, d=.8):
    n = max(2, int(SR/f)); buf = rng.uniform(-1, 1, n); out = np.zeros(int(d*SR))
    for i in range(len(out)): out[i] = buf[i % n]; buf[i % n] = .5*(buf[i % n]+buf[(i+1) % n])*.996
    return out
def whoosh(d=.6, up=True, lo=300, hi=7000):
    out = np.zeros(int(d*SR)); n = noise(d); K = 8; t = tt(d)
    for k in range(K):
        fc = lo*(hi/lo)**((k/(K-1)) if up else 1-(k/(K-1))); c = (k+.5)/K*d if up else (1-(k+.5)/K)*d; out += bp(n, fc*.7, fc*1.4)*np.exp(-((t-c)/(d*.16))**2)
    return out/(np.abs(out).max()+1e-9)*env(len(out), .02, d*.35)
def impact(d=1.4, f0=110, f1=34):
    t = tt(d); f = f1+(f0-f1)*np.exp(-t*14); return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*3.2)+lp(noise(d), 900)*np.exp(-t*7)*.6
def tick(f=2200, d=.05): t = tt(d); return np.sin(2*np.pi*f*t)*np.exp(-t*90)
def pop(f=520, d=.18): t = tt(d); ff = f*(1+1.2*np.exp(-t*40)); return np.sin(2*np.pi*np.cumsum(ff)/SR)*np.exp(-t*20)
def bell(f=880, d=1.8): t = tt(d); return sum(a_*np.sin(2*np.pi*f*r*t)*np.exp(-t*dc) for r, a_, dc in [(1, 1, 2.2), (2.76, .5, 3.5), (5.4, .25, 5), (1.5, .3, 2.6)])
def riser(d=1.0, f0=300, f1=6000):
    n = noise(d); t = tt(d); out = np.zeros_like(t); K = 10
    for k in range(K): fc = f0*(f1/f0)**(k/(K-1)); out += bp(n, fc*.8, fc*1.25)*np.exp(-((t-(k+.5)/K*d)/(d*.25))**2)
    sw = np.sin(2*np.pi*np.cumsum(200+1800*(t/d)**2)/SR)*.15; return (out/(np.abs(out).max()+1e-9))*.8*(t/d)**1.3+sw*(t/d)
def glitch(d=.22):
    n = int(d*SR); x = np.zeros(n); i = 0
    while i < n:
        seg = min(int(rng.uniform(.005, .03)*SR), n-i)
        if rng.choice([0, 1, 1, 1]): q = rng.standard_normal(seg); x[i:i+seg] = np.round(q*3)/3*rng.uniform(.4, 1)
        i += seg
    return hp(x, 600)*env(n, .002, .05)
def typeclick(d=.04): t = tt(d); return (hp(noise(d), 1500)*np.exp(-t*140))+tick(3200, d)*.5
def sparkle(d=.7): t = tt(d); return sum(np.sin(2*np.pi*f*t)*np.exp(-t*(6+i*2))*(.6/(i+1)) for i, f in enumerate([2093, 2637, 3136, 4186]))
def swish(d=.3): return whoosh(d, True, 1200, 9000)*.7
def boing(d=.5): t = tt(d); f = 180+120*np.sin(2*np.pi*9*t)*np.exp(-t*6)+60*t/d; return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*5)
def slide(d=.45, up=True): t = tt(d); f = (500+1300*(t/d)) if up else (1800-1300*(t/d)); return (np.sin(2*np.pi*np.cumsum(f)/SR)*(1+.08*np.sin(2*np.pi*6*t)))*np.sin(np.pi*t/d)**.6*.6
def punch(d=.35): t = tt(d); f = 70+160*np.exp(-t*40); return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*12)+bp(noise(d), 800, 5000)*np.exp(-t*60)*.9
def buzz(d=.6): t = tt(d); x = np.sign(np.sin(2*np.pi*150*t))*.5+np.sin(2*np.pi*300*t)*.3; return lp(x, 2500)*(.5+.5*(np.sin(2*np.pi*12*t) > 0))*np.minimum(1, (d-t)/.05)
def zipfx(d=.22): t = tt(d); f = 900+5000*(t/d)**1.5; return bp(noise(d), 1500, 9000)*.5*np.sin(np.pi*t/d)+np.sin(2*np.pi*np.cumsum(f)/SR)*.15*np.sin(np.pi*t/d)
def ding(f=1320, d=1.2): t = tt(d); return (np.sin(2*np.pi*f*t)+.4*np.sin(2*np.pi*f*2.01*t))*np.exp(-t*3)


# ---------------- sound palettes: SFX timbre follows the SUBJECT of the video (never generic by default)
def _noise_bp(d, f1, f2, k=60): t = tt(d); return bp(noise(d), f1, f2)*np.exp(-t*k)
def _metal(f, d, parts=((1, 1, 9), (2.76, .6, 14), (5.4, .35, 22), (8.9, .2, 30))): t = tt(d); return sum(a_*np.sin(2*np.pi*f*r*t)*np.exp(-t*dc) for r, a_, dc in parts)
def _glide(f0, f1, d, k=0): t = tt(d); f = f0+(f1-f0)*(t/d)**(1+k); return np.sin(2*np.pi*np.cumsum(f)/SR)
def _boom(d=1.6, f0=70, f1=30, tail=3.0): t = tt(d); f = f1+(f0-f1)*np.exp(-t*10); return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*tail)+lp(noise(d), 500)*np.exp(-t*6)*.5
def _layer(items, n):                                                          # sum arrays placed at sample offsets into a buffer of length n
    out = np.zeros(n)
    for arr, off in items:
        off = int(off)
        if off >= n: continue
        m = min(len(arr), n-off); out[off:off+m] += arr[:m]
    return out
PALETTES = {}
PALETTES["tech"] = {}                                                           # the default functions above (digital pops, ticks, glitches)
PALETTES["automotive"] = dict(
    pop=lambda f=520, d=.22: _noise_bp(d, 1500, 5000, 55)*1.2+_metal(f*1.6, d, ((1, 1, 30), (2.9, .5, 40)))*.5,
    tick=lambda f=2200, d=.12: np.pad(_noise_bp(.02, 1800, 6000, 160), (0, int(.1*SR))),
    whoosh=lambda d=.7, up=True, lo=300, hi=7000: (lambda t: (bp(noise(d), 400, 3500)*np.sin(np.pi*t/d)**1.5*.8+np.sin(2*np.pi*np.cumsum(220-140*(t/d))/SR)*.15*np.sin(np.pi*t/d)))(tt(d)),
    impact=lambda d=1.4: _boom(d, 80, 30, 3.4)+_metal(330, d, ((1, .5, 5), (2.3, .4, 7), (4.1, .3, 9)))*.4,
    riser=lambda d=1.0: (lambda t: (sum(np.sin(2*np.pi*np.cumsum(60+200*(t/d)**2)*k/SR)/k for k in range(1, 7))*(.2+.8*(t/d))*(.7+.3*np.sin(2*np.pi*(14+30*t/d)*t))+bp(noise(d), 800, 6000)*(t/d)**2*.35)*np.minimum(1, (d-t)/.04+.0))(tt(d)),
    bell=lambda f=880, d=1.2: _metal(f, d, ((1, 1, 6), (2.4, .7, 9), (4.2, .45, 13), (6.7, .3, 20))),
    sparkle=lambda d=.6: sum(_metal(f, d, ((1, 1, 14),))*(.5/(i+1)) for i, f in enumerate([3520, 4699, 5588])))
PALETTES["sports"] = dict(
    pop=lambda f=520, d=.2: _noise_bp(d, 1200, 3600, 38)*1.3+np.sin(2*np.pi*190*tt(d))*np.exp(-tt(d)*45)*.6,
    tick=lambda f=2200, d=.06: np.sin(2*np.pi*1500*tt(d)*(1+.3*np.exp(-tt(d)*60)))*np.exp(-tt(d)*70),
    whoosh=lambda d=.5, up=True, lo=500, hi=9000: whoosh(d, up, lo, hi)*.9,
    impact=lambda d=1.2: _boom(d, 95, 45, 5)+(lambda t: bp(noise(d), 300, 3000)*np.exp(-((t-.25)/.28)**2)*.55)(tt(d)),
    riser=lambda d=1.0: _layer([(_noise_bp(.07, 900, 4500, 40)*(.4+.6*i/13), tm*SR) for i, tm in enumerate(np.cumsum(np.linspace(.12, .03, 14)))], int(d*SR)),
    bell=lambda f=880, d=1.0: (np.sin(2*np.pi*f*tt(d))+.5*np.sin(2*np.pi*f*2*tt(d)))*np.exp(-tt(d)*5)*.6,
    sparkle=lambda d=.5: _layer([(pop(700*2**(k/6), .1), k*.06*SR) for k in range(5)], int(d*SR)))
PALETTES["luxury"] = dict(
    pop=lambda f=520, d=.35: (np.sin(2*np.pi*1480*tt(d))*.6+np.sin(2*np.pi*2960*tt(d))*.25)*np.exp(-tt(d)*14),
    tick=lambda f=2200, d=.08: lp(noise(d), 4000)*np.exp(-tt(d)*90)*.7,
    whoosh=lambda d=.9, up=True, lo=300, hi=3500: lp(whoosh(d, up, 250, 2800), 3000)*.8,
    impact=lambda d=2.0: _boom(d, 52, 36, 1.8)*.9,
    riser=lambda d=1.2: (lambda t: lp(sum(saw(220*k, d, 6)*.3 for k in (1, 1.5, 2))*np.minimum(1, t/d)**1.5, 400+2400*0+1800)*np.minimum(1, (d-t)/.05+1))(tt(d))*.6,
    bell=lambda f=880, d=2.2: sum(a_*np.sin(2*np.pi*f*r*tt(d))*np.exp(-tt(d)*dc) for r, a_, dc in [(1, 1, 1.6), (2, .45, 2.4), (3, .25, 3.2), (4.2, .12, 4.5)]),
    sparkle=lambda d=1.2: _layer([(bell(1760*2**(k/4), .8)*.5, k*.09*SR) for k in range(6)], int(d*SR)))
PALETTES["playful"] = dict(
    pop=lambda f=520, d=.14: _glide(250, 900, d)*np.exp(-tt(d)*18),
    tick=lambda f=2200, d=.1: np.sin(2*np.pi*(900+400*np.exp(-tt(d)*60))*tt(d))*np.exp(-tt(d)*45),
    whoosh=lambda d=.5, up=True, lo=0, hi=0: (_glide(400, 1800, d) if up else _glide(1800, 400, d))*.5*np.sin(np.pi*tt(d)/d),
    impact=lambda d=1.0: _boom(d, 110, 55, 6)*.9,
    riser=lambda d=1.0: _layer([(_metal(440*2**(k/4), .35, ((1, 1, 9), (3, .3, 14))), k*d/6*SR) for k in range(5)], int(d*SR)),
    bell=lambda f=880, d=.8: _metal(f, d, ((1, 1, 6), (3, .4, 10), (6, .2, 16))),
    sparkle=lambda d=.7: _layer([(_metal(1568*2**(k/5), .25, ((1, 1, 12),)), k*.07*SR) for k in range(6)], int(d*SR)))
PALETTES["cinematic"] = dict(
    pop=lambda f=520, d=.4: _boom(d, 120, 70, 9)*.8,
    tick=lambda f=2200, d=.05: lp(noise(d), 3000)*np.exp(-tt(d)*100)*.6,
    whoosh=lambda d=1.0, up=True, lo=200, hi=5000: whoosh(d*1.3, up, lo, hi),
    impact=lambda d=2.6: _boom(d, 60, 26, 1.5)+_metal(110, d, ((1, .3, 2.5), (2.6, .2, 3.5)))*.4,
    riser=lambda d=1.5: (lambda t: (bp(noise(d), 300, 7000)*(t/d)**2+np.sin(2*np.pi*np.cumsum(90+900*(t/d)**2.5)/SR)*.3*(t/d))*.9)(tt(d)),
    bell=lambda f=440, d=2.5: _metal(f/2, d, ((1, 1, 2.2), (2.1, .6, 3), (3.9, .4, 4.5))),
    sparkle=lambda d=1.2: _layer([(bell(2093*2**(k/3), .9)*.3, k*.12*SR) for k in range(4)], int(d*SR)))
palette = AU.get("palette", "tech"); PAL = PALETTES.get(palette, {})
def shutter(): return _layer([(_noise_bp(.012, 2000, 7000, 200)*1.2, 0), (_noise_bp(.014, 1200, 5000, 150)*.8, .05*SR)], int(.09*SR))
def rev(d=1.2): t = tt(d); f = 55+150*(t/d)**1.4; return sum(np.sin(2*np.pi*np.cumsum(f)*k/SR)/k for k in range(1, 8))*(.4+.6*t/d)*np.minimum(1, (d-t)/.08)*(.8+.2*np.sin(2*np.pi*23*t))
def crowd(d=1.2): t = tt(d); return bp(noise(d), 350, 2800)*np.sin(np.pi*t/d)**2*.7

def whaamfx(): t = tt(.9); f = 60+140*np.exp(-t*25); return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*7)+bp(noise(.9), 500, 6000)*np.exp(-t*14)*.8+lp(noise(.9), 900)*np.exp(-t*5)*.4
def bubpop(f=520): t = tt(.12); ff = f*(.6+2.2*(t/.12)**.7); return np.sin(2*np.pi*np.cumsum(ff)/SR)*np.sin(np.pi*t/.12)**.5*np.exp(-t*12)
def scratch(d=.42): t = tt(d); ph = np.cumsum(1+2.6*np.sin(2*np.pi*3.2*t))/SR; return bp(np.sin(2*np.pi*ph*420*(1+noise(d)*.02))*.4+noise(d)*.6, 600, 5000)*np.abs(np.sin(2*np.pi*3.2*t))**.6*np.minimum(1, (d-t)/.03)
def flash(): t = tt(.5); w = np.sin(2*np.pi*np.cumsum(2500+5000*(t/.5)**2)/SR)*.12*(t/.5)*(t < .38); return w+_layer([(shutter()*1.3, .38*SR)], len(t))
def crash(d=1.6): t = tt(d); return hp(noise(d), 4000)*np.exp(-t*2.6)*.8+bp(noise(d), 2500, 8000)*np.exp(-t*7)*.5
def stab(f=587): t = tt(.25); x = sum(np.sign(np.sin(2*np.pi*f*m*t))*.3+np.sin(2*np.pi*f*m*2*t)*.2 for m in (1, 1.26, 1.5)); return lp(x, 3500)*np.minimum(1, t/.004)*np.exp(-t*12)
def dingding(): return _layer([(ding(1568, .7)*.8, 0), (ding(2093, 1.0), .14*SR)], int(1.2*SR))
# ---------------- music
MOODS = {  # root MIDI, chord intervals per bar
 "uplift": ([(45, [0, 3, 7]), (41, [0, 4, 7]), (48, [0, 4, 7]), (43, [0, 4, 7])], 110),
 "warm": ([(48, [0, 4, 7]), (45, [0, 3, 7]), (41, [0, 4, 7]), (43, [0, 4, 7])], 100),
 "tech": ([(50, [0, 3, 7]), (46, [0, 4, 7]), (41, [0, 4, 7]), (48, [0, 4, 7])], 122),
 "cinematic": ([(48, [0, 3, 7]), (44, [0, 4, 7]), (51, [0, 4, 7]), (46, [0, 4, 7])], 84),
 "spy": ([(40, [0, 3, 7, 10]), (45, [0, 4, 7, 10]), (48, [0, 4, 7, 11]), (47, [0, 4, 7, 10])], 124),   # retro spy-funk: walking bass, brass stabs, swing
 "comic": ([(48, [0, 4, 7]), (45, [0, 3, 7]), (50, [0, 3, 7]), (43, [0, 4, 7])], 132),   # cartoon bounce: I-vi-ii-V, xylophone hook, ska upstrokes
 "pop": ([(50, [0, 4, 7]), (47, [0, 3, 7]), (43, [0, 4, 7]), (45, [0, 4, 7])], 150)}     # 60s pop-art twist: Farfisa organ hook, surf guitar, handclaps, tambourine   # cartoon bounce: I-vi-ii-V, xylophone hook, ska upstrokes
mood = AU.get("mood", "uplift"); prog, dbpm = MOODS.get(mood, MOODS["uplift"]); BPM = AU.get("bpm") or dbpm; beat = 60/BPM; bar = beat*4
rot = int(rng.integers(0, 4)); prog = prog[rot:]+prog[:rot]                  # per-project variation
transpose = int(rng.integers(-2, 3)); midi = lambda m: 440*2**((m+transpose-69)/12)
swing = float(rng.uniform(0, .05)); arp_pat = [list(p) for p in [[0, 1, 2, 1], [0, 2, 1, 2], [2, 1, 0, 1], [0, 1, 2, 0]]][int(rng.integers(0, 4))]
chord_at = lambda t: prog[int(t//bar) % 4]
scenes = cfg["scenes"]; starts = [s["start"] for s in scenes]; ends = starts[1:]+[DUR]
def energy_at(t):
    for s, e, sc in zip(starts, ends, scenes):
        if s <= t < e: return sc.get("energy", .6)
    return .6
music_on = AU.get("music", True); sfx_on = AU.get("sfx", True)
def brass(f, d, bright=1.0):                                         # short detuned brass stab
    tn = tt(d); x = sum(saw(f*m, d, 10) for m in (1, 1.006, .994)); x = bp(x, 400, 2200+1800*bright)
    return x*np.minimum(1, tn/.012)*np.exp(-tn*(5 if d > .3 else 9))
def comic_music():
    swing8 = beat*.58                                                 # swung 8ths
    t = 0.0; k = 0
    while t < DUR - .1:                                               # walking bass: root, 5th, octave, chromatic approach
        root, iv = chord_at(t); nxt, _ = chord_at(t+beat); walk = [0, 7, 12, 10][k % 4] if k % 4 < 3 else (nxt - root) - 1
        f = midi(root-12+walk); d = beat*.8; tn = tt(d); x = (np.sin(2*np.pi*f*tn)+.35*np.sin(2*np.pi*2*f*tn)+.12*np.sin(2*np.pi*3*f*tn))*np.minimum(1, tn/.006)*np.exp(-tn*3.2)
        add(lp(x, 1400), t, 0, .5*(.6+.4*energy_at(t))); t += beat; k += 1
    t = 0.0; k = 0
    while t < DUR - .1:                                               # drums: kick 1 & 3, snare 2 & 4, swung tambourine
        e = energy_at(t); tn = tt(.35)
        if k % 2 == 0: f = 50+80*np.exp(-tn*32); add(np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tn*10), t, 0, .6)
        else: d = .2; tq = tt(d); add(bp(noise(d), 900, 6000)*np.exp(-tq*22)+.4*np.sin(2*np.pi*190*tq)*np.exp(-tq*30), t, .05, .34)
        for off in (0, swing8): d = .07; tq = tt(d); add(hp(noise(d), 6500)*np.exp(-tq*55)*(1+.5*np.sin(2*np.pi*35*tq)), t+off, -.3, .12*(.6+.6*e))
        t += beat; k += 1
    t = 0.0; b = 0
    while t < DUR - .1:                                               # brass stabs on the 'and' of 2 and on 4, a fall on every 4th bar
        root, iv = chord_at(t); e = energy_at(t)
        for when, ln in ((beat*1 + swing8, .16), (beat*3, .14)):
            for off in iv[1:4]: add(brass(midi(root+12+off), ln, e), t+when, (off-5)/12, .07*(.5+.7*e), .25)
        if b % 4 == 3: tn = tt(.5); f = midi(root+24)*(1-.12*(tn/.5)**2); add(bp(sum(np.sin(2*np.pi*np.cumsum(f*m)/SR)/m for m in range(1, 6)), 500, 3000)*np.exp(-tn*4), t+beat*3.5, .2, .07)
        t += bar; b += 1
    t = 0.0                                                           # organ bed, very low, keeps the chords present under the voice
    while t < DUR:
        root, iv = chord_at(t); d = min(bar, DUR-t)+.3; tn = tt(d); x = sum(np.sin(2*np.pi*midi(root+12+o)*h*tn)/h for o in iv[:3] for h in (1, 2, 4))
        add(lp(x, 1800)*env(len(tn), .05, .3)*(1+.15*np.sin(2*np.pi*6*tn)), t, 0, .035, .3); t += bar
def xylo(f, d=.35): tn = tt(d); return (np.sin(2*np.pi*f*tn)+.35*np.sin(2*np.pi*f*3.98*tn)*np.exp(-tn*30)+.15*np.sin(2*np.pi*f*9.2*tn)*np.exp(-tn*60))*np.exp(-tn*9)*np.minimum(1, tn/.002)
def comic_bounce():
    PROG = [(48, [0, 4, 7]), (45, [0, 3, 7]), (50, [0, 3, 7]), (43, [0, 4, 7])]            # C Am Dm G (fixed order: the hook follows it)
    # hook: 8 eighth-notes per bar as MIDI offsets from C4 (60); None = rest
    MEL = [[7, 12, 16, 14, 12, None, 7, None], [9, 12, 16, 14, 12, None, 9, None], [5, 9, 14, 12, 9, None, 5, 7], [11, 14, 19, 17, 14, None, 11, None]]
    ANS = [[16, None, 14, 12, 14, 16, 19, None], [16, None, 14, 12, 9, 12, None, None], [17, None, 14, 12, 14, 17, 21, None], [19, 17, 14, 11, 14, None, 7, None]]
    e8 = beat/2; sw = e8*.12
    chord = lambda t: PROG[int(t//bar) % 4]
    t = 0.0; k = 0
    while t < DUR - .1:                                               # bouncy bass: root on 1 & 3, fifth on 2 & 4, pickup on the last 8th
        root, iv = chord(t); f = midi(root-12+(0 if k % 2 == 0 else 7)); d = beat*.55; tn = tt(d)
        x = (np.sin(2*np.pi*f*tn)+.5*np.sin(2*np.pi*2*f*tn))*np.minimum(1, tn/.004)*np.exp(-tn*7); add(lp(x, 1200), t, 0, .5)
        if k % 4 == 3: f2 = midi(chord(t+beat)[0]-13); tq = tt(.12); add(np.sin(2*np.pi*f2*tq)*np.exp(-tq*20), t+beat*.5+sw, 0, .3)
        t += beat; k += 1
    t = 0.0; k = 0
    while t < DUR - .1:                                               # drums: kick 1 & 3, snare+clap 2 & 4, swung shaker 8ths, open hat on the last 8th of the bar
        e = energy_at(t)
        if k % 2 == 0: tn = tt(.3); f = 55+95*np.exp(-tn*40); add(np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tn*12), t, 0, .62)
        else:
            d = .18; tq = tt(d); add(bp(noise(d), 1200, 7000)*np.exp(-tq*26)+.35*np.sin(2*np.pi*210*tq)*np.exp(-tq*35), t, .05, .3)
            if e >= .55: add(bp(noise(.15), 1000, 4000)*np.exp(-tt(.15)*30), t+.008, -.1, .22, .2)
        for j in range(2): add(hp(noise(.05), 7000)*np.exp(-tt(.05)*70), t+j*e8+(sw if j else 0), .3, .1*(.6+.6*e))
        if k % 4 == 3: add(hp(noise(.22), 6500)*np.exp(-tt(.22)*14), t+e8+sw, .3, .09)
        t += beat; k += 1
    t = 0.0
    while t < DUR - .1:                                               # ska upstrokes: bright short chords on every off-beat
        root, iv = chord(t); e = energy_at(t)
        for j in range(4):
            tu = t+j*beat+e8+sw; d = .09; tq = tt(d); x = sum(saw(midi(root+12+o), d, 7) for o in iv)+sum(saw(midi(root+24+o), d, 5)*.5 for o in iv)
            add(bp(x, 700, 4500)*np.exp(-tq*30)*np.minimum(1, tq/.002), tu, .2*(1 if j % 2 else -1), .055*(.6+.6*e), .15)
        t += bar
    t = 0.0; b = 0
    while t < DUR - .1:                                               # xylophone hook (call bars, then answer bars), the melody people remember
        e = energy_at(t); line = MEL if (b // 4) % 2 == 0 else ANS; notes = line[b % 4]
        for j, n in enumerate(notes):
            if n is None: continue
            tn0 = t+j*e8+(sw if j % 2 else 0); add(xylo(midi(60+n+12)), tn0, np.sin(b+j)*.3, .2*(.75+.35*e), .3)
            if e >= .7: add(xylo(midi(60+n)), tn0, -np.sin(b+j)*.3, .08, .3)       # octave double when the energy is up
        t += bar; b += 1
def farf(f, d, vib=1.0):                                           # Farfisa-style combo organ: square + octave, fast vibrato
    tn = tt(d); fv = f*(1+.006*vib*np.sin(2*np.pi*6.5*tn)); ph = np.cumsum(fv)/SR
    x = np.sign(np.sin(2*np.pi*ph))*.45+np.sign(np.sin(2*np.pi*ph*2))*.2+np.sin(2*np.pi*ph*4)*.12
    return lp(x, 4200)*np.minimum(1, tn/.006)*np.minimum(1, (d-tn)/.02)
def pop_twist():
    PROG = [(50, [0, 4, 7]), (47, [0, 3, 7]), (43, [0, 4, 7]), (45, [0, 4, 7])]        # D Bm G A (doo-wop I-vi-IV-V)
    HOOK = [[9, None, 9, 7, 9, 12, None, 14], [11, None, 9, 7, 6, None, 2, None], [7, None, 7, 9, 11, 14, None, 12], [9, 11, 13, None, 16, None, 14, None]]   # 8ths from D4
    ANS = [[14, 12, 9, None, 14, 12, 9, None], [11, 9, 6, None, 11, 9, 6, None], [7, 11, 14, None, 19, None, 18, 16], [16, None, 13, None, 9, 11, 13, None]]
    e8 = beat/2; chord = lambda t: PROG[int(t//bar) % 4]
    t = 0.0; k = 0
    while t < DUR - .1:                                               # driving twist bass: root-root-5th-6th 8ths
        root, iv = chord(t); e = energy_at(t)
        for j, o in enumerate([0, 0, 7, 9, 12, 9, 7, 4]):
            f = midi(root-12+o); d = e8*.8; tn = tt(d); x = (np.sin(2*np.pi*f*tn)+.45*np.sin(2*np.pi*2*f*tn)+.2*np.sign(np.sin(2*np.pi*f*tn))*.3)*np.minimum(1, tn/.004)*np.exp(-tn*6)
            add(lp(x, 1300), t+j*e8, 0, .42*(.75+.3*e))
        t += bar; k += 1
    t = 0.0; k = 0
    while t < DUR - .1:                                               # drums: four-on-floor-ish twist kick, snare + handclaps 2 & 4, tambourine 8ths
        e = energy_at(t)
        if k % 2 == 0 or e >= .8: tn = tt(.25); f = 60+90*np.exp(-tn*45); add(np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tn*14), t, 0, .55)
        if k % 2 == 1:
            d = .2; tq = tt(d); add(bp(noise(d), 1500, 7000)*np.exp(-tq*24)+.3*np.sin(2*np.pi*200*tq)*np.exp(-tq*40), t, 0, .3, .25)
            for off, pn in ((0, -.35), (.011, .35), (.02, 0)): add(bp(noise(.12), 900, 3200)*np.exp(-tt(.12)*38), t+off, pn, .18, .3)
        for j in range(2): tq = tt(.09); add(bp(noise(.09), 6000, 12000)*np.exp(-tq*(30 if j else 45))*(1+.6*np.sin(2*np.pi*48*tq)), t+j*e8, .35, .1*(.6+.6*e))
        t += beat; k += 1
    t = 0.0; b = 0
    while t < DUR - .1:                                               # surf guitar: tremolo-picked chord on the 'and' of 4, spring-reverb wet
        root, iv = chord(t); d = beat*1.4; tn = tt(d); x = sum(pluck(midi(root+12+o), d)[:len(tn)] for o in iv)*(.6+.4*np.abs(np.sin(2*np.pi*9*tn)))
        add(bp(x, 300, 5000), t+beat*3.5, -.35, .09, .55); b += 1; t += bar
    t = 0.0; b = 0
    while t < DUR - .1:                                               # Farfisa hook: call 4 bars, answer 4 bars
        e = energy_at(t); line = HOOK if (b // 4) % 2 == 0 else ANS
        for j, n in enumerate(line[b % 4]):
            if n is None: continue
            ln = e8*(1.7 if j + 1 < 8 and line[b % 4][j+1] is None else .85); add(farf(midi(62+n), ln), t+j*e8, .25, .075*(.75+.4*e), .25)
        root, iv = chord(t)                                           # organ comp: short chord stabs on 2 and 4
        for j in (1, 3): add(sum(farf(midi(root+12+o), e8*.6, .4) for o in iv), t+j*beat, -.2, .028*(.6+.5*e), .2)
        t += bar; b += 1
TRACK = AU.get("track")                                              # your own licensed music file instead of the synthesized bed
if isinstance(TRACK, str): TRACK = {"file": TRACK}
if TRACK and TRACK.get("file") and not pathlib.Path(TRACK["file"]).is_absolute(): TRACK["file"] = str(D/TRACK["file"])
if music_on and TRACK and pathlib.Path(TRACK.get("file", "")).exists():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(TRACK.get("start", 0)), "-i", TRACK["file"], "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    m = np.frombuffer(raw, dtype=np.float32).astype(np.float64).reshape(-1, 2); n = min(len(m), N); g = TRACK.get("gain", .8)
    if TRACK.get("loop") and len(m) < N and len(m) > SR*2:                       # loop a short track with a 0.4 s equal-power crossfade at the seam
        xf = int(.4*SR); seg = m; out_ = seg.copy()
        while len(out_) < N:
            a_, b_ = out_[-xf:], seg[:xf]; w = np.linspace(0, 1, xf)[:, None]; out_ = np.concatenate([out_[:-xf], a_*np.cos(w*np.pi/2)+b_*np.sin(w*np.pi/2), seg[xf:]])
        m = out_[:N]; n = len(m)
    ML[:n] += m[:n, 0]*g; MR[:n] += m[:n, 1]*g
    if len(m) < N - SR*.5: print(f"WARNING: track is {len(m)/SR:.1f}s, video needs {DUR:.1f}s (silence after the track ends)")
    print(f"music: own track {TRACK['file']} from {TRACK.get('start', 0)}s (synthesized bed skipped)")
elif music_on and TRACK:
    print(f"WARNING: audio.track file not found: {TRACK.get('file')} -> using the synthesized bed")
if music_on and TRACK and pathlib.Path(TRACK.get("file", "")).exists(): pass
elif music_on and mood == "pop":
    CUR = 'music'; pop_twist()
elif music_on and mood == "comic":
    CUR = 'music'; comic_bounce()
elif music_on and mood == "spy":
    CUR = 'music'; comic_music()
elif music_on:
    CUR = 'music'
    t = 0.0
    while t < DUR:                                                   # pads
        root, iv = chord_at(t); d = min(bar, DUR-t)+1.0; s = np.zeros(int(d*SR))
        for off in iv:
            for det in (-.004, 0, .004): s += saw(midi(root+12+off)*(1+det), d, 6)
        s = lp(s, 1500+900*np.sin(t*.5), 2)*env(len(s), .5, .8); add(s, t, 0, .07*(.5+.5*energy_at(t)), .35); t += bar
    t = 0.0; step = beat/2
    while t < DUR - .2:                                              # sub bass 8ths where energy is up
        if energy_at(t) >= .45:
            root, _ = chord_at(t); f = midi(root-12); d = step*.95; tn = tt(d); add(np.sin(2*np.pi*f*tn)*env(len(tn), .005, d*.4)+.25*np.sin(2*np.pi*f*2*tn)*env(len(tn), .005, d*.3), t, 0, .32)
        t += step
    def kick(t, g=1):
        d = .4; tn = tt(d); f = 45+90*np.exp(-tn*35); add(np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tn*9)+.3*lp(noise(d), 200)*np.exp(-tn*40), t, 0, .75*g)
    def hat(t, g=1, op=False): d = .25 if op else .06; add(hp(noise(d), 7000)*np.exp(-tt(d)*(18 if op else 70)), t, .25, .16*g)
    def clap(t, g=1): d = .22; tn = tt(d); add(bp(noise(d), 1100, 3500)*(np.exp(-tn*28)+.5*np.exp(-np.clip(tn-.012, 0, 9)*45)*(tn > .012)), t, 0, .38*g, .2)
    t = 0.0; k = 0
    while t < DUR - .2:                                              # drums
        e = energy_at(t)
        if e >= .35: kick(t, .5 if e < .6 else 1)
        if e >= .35: hat(t+beat/2+swing, .6, True)
        if e >= .65: hat(t+beat/4, .5); hat(t+beat*.75+swing, .5)
        if e >= .65 and k % 2 == 1: clap(t)
        t += beat; k += 1
    t = 0.0; i = 0; rate = beat/2                                    # arps
    while t < DUR - .2:
        e = energy_at(t)
        if e >= .5:
            root, iv = chord_at(t); f = midi(root+24+iv[arp_pat[i % 4]]); s = lp(pluck(f, .6), 5000)*env(int(.6*SR), .002, .5); add(s, t, np.sin(t*1.3)*.5, .2*e, .45)
        t += rate; i += 1

CUR = 'sfx'
# ---------------- real samples (AI-generated or licensed one-shots) mixed through the same bus/pan/reverb as synthesized SFX
_SAMPLES = {}; PACK = AU.get("sfx_pack") or {}; _pick = {}
def _resolve(f): f = pathlib.Path(f); return f if f.is_absolute() else D/f
def load_sample(path, maxd=None, fade=.012):
    key = (str(path), maxd)
    if key not in _SAMPLES:
        cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR)] + (["-t", str(maxd)] if maxd else []) + ["-f", "f32le", "-"]
        x = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32).astype(np.float64)
        if len(x):
            x = x/(np.abs(x).max()+1e-9)*.9; nf = min(len(x)//2, int(fade*SR)); x[-nf:] *= np.linspace(1, 0, nf) if nf else 1   # peak-normalise, de-click the tail
        _SAMPLES[key] = x
    return _SAMPLES[key]
def pack_file(ty):
    v = PACK.get(ty)
    if not v: return None
    lst = [v] if isinstance(v, str) else list(v); lst = [f for f in lst if _resolve(f).exists()]
    if not lst: return None
    _pick[ty] = _pick.get(ty, -1)+1; return _resolve(lst[_pick[ty] % len(lst)])        # round-robin: a list of variants never repeats back to back
# ---------------- SFX cues
cues = []
if sfx_on:
    for i, sc in enumerate(scenes):
        s0 = sc["start"]
        if i > 0 and AU.get("auto_transition_sfx", True) and sc.get("transition"):
            tr = sc["transition"]; ty = tr.get("type", "flashZoom"); d = tr.get("dur", .6)
            if ty in ("dipCut", "punchIn"): cues += [{"t": s0+d*(.7 if ty == "dipCut" else 0), "type": "impact", "d": 1.0, "g": .7}]; continue_tr = False
            elif ty in ("whip", "colorFlood", "blurSwap", "stretch", "barsWipe"):
                cues += [{"t": s0+d*.3, "type": "swish", "d": max(.2, d*.8), "g": .5 if ty != "blurSwap" else .3, "wet": .2}]
                if ty in ("colorFlood", "barsWipe"): cues += [{"t": s0+d*.6, "type": "impact", "d": 1.0, "g": .55}]
                continue_tr = False
            else: continue_tr = True
            if not continue_tr: pass
            else:
             cues += [{"t": s0-.5, "type": "riser", "d": .5, "g": .45}]
             if ty in ("glitchSlices", "pixelate"): cues += [{"t": s0, "type": "glitch", "g": .5}]
             else: cues += [{"t": s0+.02, "type": "whoosh", "d": d, "up": ty not in ("iris", "zoomThrough", "inkBlob", "zoomButton", "zoomBlur", "shapeReveal"), "g": .6, "wet": .3}]
             if ty in ("tiles", "radialWipe"): cues += [{"t": s0+.05*j, "type": "tick", "f": 1800+j*70, "g": .22} for j in range(int(d/.05))]
             cues += [{"t": s0+d*.45, "type": "impact", "d": 1.3, "g": .8}]
        for c in sc.get("cues", []): c = dict(c); c["t"] = s0+c["t"]; cues.append(c)
    cues += AU.get("cues", [])
if a.print_cues: print(json.dumps(sorted(cues, key=lambda c: c["t"]), indent=1))
for c in cues:
    ty = c["type"]; kw = dict(pan=c.get("pan", 0), g=c.get("g", 1.0), wet=c.get("wet", 0.0)); tm = c["t"]
    P_ = lambda name, default: PAL.get(name, default)
    smp = None
    if ty == "sample" and c.get("file") and _resolve(c["file"]).exists(): smp = _resolve(c["file"])
    elif ty != "sample": smp = pack_file(ty)
    if smp is not None:
        x = load_sample(smp, c.get("d"))
        if len(x): add(x, tm - c.get("pre", 0.0), **kw); continue
    elif ty == "sample": print(f"WARNING: sample cue file not found: {c.get('file')}"); continue
    if ty == "whoosh": add(P_("whoosh", whoosh)(c.get("d", .6), c.get("up", True), c.get("lo", 300), c.get("hi", 7000)), tm, **kw)
    elif ty == "impact": add(P_("impact", impact)(c.get("d", 1.4)), tm, **kw)
    elif ty == "tick": add(P_("tick", tick)(c.get("f", 2200)), tm, **kw)
    elif ty == "pop": add(P_("pop", pop)(c.get("f", 520)), tm, **kw)
    elif ty == "bell": add(P_("bell", bell)(c.get("f", 880), c.get("d", 1.6)), tm, pan=kw["pan"], g=kw["g"]*.3, wet=c.get("wet", .5))
    elif ty == "riser": add(P_("riser", riser)(c.get("d", 1.0)), tm, **kw)
    elif ty == "glitch": add(glitch(c.get("d", .22)), tm, **kw)
    elif ty == "type": add(typeclick(), tm, **kw)                             # keyboard click: ONLY when typing is visible on screen
    elif ty == "sparkle": add(P_("sparkle", sparkle)(), tm, pan=kw["pan"], g=kw["g"]*.4, wet=.4)
    elif ty == "swish": add(swish(), tm, **kw)
    elif ty == "boing": add(boing(c.get("d", .5)), tm, **kw)
    elif ty == "slide": add(slide(c.get("d", .45), c.get("up", True)), tm, **kw)
    elif ty == "punch": add(punch(), tm, **kw)
    elif ty == "buzz": add(buzz(c.get("d", .6)), tm, **kw)
    elif ty == "zip": add(zipfx(), tm, **kw)
    elif ty == "ding": add(ding(c.get("f", 1320)), tm, **kw)
    elif ty == "whaam": add(whaamfx(), tm, **kw)                              # pop-art explosion hit
    elif ty == "bubpop": add(bubpop(c.get("f", 520)), tm, **kw)                # speech-bubble pop
    elif ty == "scratch": add(scratch(c.get("d", .42)), tm, **kw)              # record scratch (panic beat)
    elif ty == "flash": add(flash(), tm, **kw)                                 # flashbulb charge + shutter
    elif ty == "crash": add(crash(c.get("d", 1.6)), tm, **kw)                  # cymbal crash
    elif ty == "stab": add(stab(c.get("f", 587)), tm, **kw)                    # organ chord stab
    elif ty == "dingding": add(dingding(), tm, **kw)                           # two-tone 'done' bell
    elif ty == "shutter": add(shutter(), tm, **kw)                            # camera shutter: photography/film subjects
    elif ty == "rev": add(rev(c.get("d", 1.2)), tm, **kw)                     # engine rev: automotive subjects
    elif ty == "crowd": add(crowd(c.get("d", 1.2)), tm, **kw)                 # crowd swell: sports/events
# ---------------- reverb + master (+ voice-over with ducking)
irt = tt(2.2)
def irv(): x = rng.standard_normal(len(irt))*np.exp(-irt*2.6); x = lp(x, 6000); return x/np.sqrt((x**2).sum())
SL = L + ss.fftconvolve(WL, irv())[:N]*.55; SR_ = R + ss.fftconvolve(WR, irv())[:N]*.55
mL = ML + ss.fftconvolve(MWL, irv())[:N]*.55; mR = MR + ss.fftconvolve(MWR, irv())[:N]*.55
VO = AU.get("vo") or cfg.get("vo"); vo = None; duck = np.ones(N)
if VO and VO.get("file") and pathlib.Path(VO["file"]).exists():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", VO["file"], "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    v = np.frombuffer(raw, dtype=np.float32).astype(np.float64); vo = np.zeros(N); n = min(len(v), N); vo[:n] = v[:n]
    envv = ss.lfilter(*ss.butter(2, 8/(SR/2)), np.abs(vo)); envv = envv/(np.percentile(envv, 97)+1e-9); act = np.clip(envv/.35, 0, 1)
    atk = (VO.get("duck") or {}).get("attack", .06); rel = (VO.get("duck") or {}).get("release", .35); depth = (VO.get("duck") or {}).get("depth", .62)
    sm = np.copy(act); a_c = np.exp(-1/(atk*SR)); r_c = np.exp(-1/(rel*SR))
    for i in range(1, N): sm[i] = a_c*sm[i-1]+(1-a_c)*act[i] if act[i] > sm[i-1] else r_c*sm[i-1]+(1-r_c)*act[i]
    duck = 1-depth*np.clip(sm, 0, 1)
    print(f"voice-over: {VO['file']} | music ducked by up to {depth:.0%} while speaking")
fade = np.ones(N); fi = int(.25*SR); fade[:fi] = np.linspace(0, 1, fi); fade[-int(.7*SR):] = np.linspace(1, 0, int(.7*SR))**1.5
def bus(x, y): return hp(x, 28)*fade, hp(y, 28)*fade
mL, mR = bus(mL, mR); SL, SR_ = bus(SL, SR_)
if vo is not None:
    mL, mR = mL*duck, mR*duck; sd = 1-.25*(1-duck)/max((1-duck).max(), 1e-6); SL, SR_ = SL*sd, SR_*sd
bL, bR = mL+SL, mR+SR_; pk = max(np.abs(bL).max(), np.abs(bR).max(), 1e-9); bL, bR = bL/pk, bR/pk
bedgain = (VO or {}).get("bed", .5) if vo is not None else 1.0
bL = np.tanh(bL*1.8)/np.tanh(1.8)*.89*AU.get("volume", 1)*bedgain; bR = np.tanh(bR*1.8)/np.tanh(1.8)*.89*AU.get("volume", 1)*bedgain
if vo is not None:
    vg = (VO.get("gain", 1.0))*.8; bL = bL+vo*vg; bR = bR+vo*vg; pk2 = max(np.abs(bL).max(), np.abs(bR).max()); 
    if pk2 > .97: bL, bR = bL*.97/pk2, bR*.97/pk2
L, R = bL, bR
out = pathlib.Path(a.out) if a.out else D/"audio.wav"; wf.write(out, SR, (np.stack([L, R], 1)*32767).astype(np.int16)); json.dump(cfg, open(D/"project.json", "w"), indent=2, ensure_ascii=False)
print(f"wrote {out} | palette {palette} mood {mood} bpm {BPM} seed {seed} | {len(cues)} sfx cues | rms {20*np.log10(np.sqrt(((L**2+R**2)/2).mean())+1e-9):.1f} dBFS")
