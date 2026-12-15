"""Optional original guide score. Edit harmony, instruments and per-shot effects for the subject."""
from array import array
import json
from math import exp, pi, sin, sqrt, tanh
from pathlib import Path
import random
import sys
import wave

root = Path(__file__).resolve().parent
film = json.loads((root / "film.json").read_text(encoding="utf-8"))
out = (root / (film.get("audio") or "score.wav")).resolve()
if root not in out.parents or out.suffix.lower() != ".wav":
    raise ValueError("请指定工程内用于合成的 WAV 路径。")
music = film.get("music", {})
transpose = int(music.get("transpose", 0))
air = float(music.get("air", 0))
if not (-12 <= transpose <= 12 and 0 <= air <= 1):
    raise ValueError("music.transpose 取 -12 到 12 之间的整数，air 取 0 到 1。")
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    raise FileExistsError(f"请先另存现有混音并更改 film.json 中的 audio 字段 {out}")
shots, fps = film["shots"], film["fps"]
rate = 48000
n = round(shots[-1]["end"]*rate/fps)
tau = 2*pi
rng = random.Random(171)
left, right = array("f", [0])*n, array("f", [0])*n
tempo = min(1.2, n/rate/24)


def window(start, duration):
    offset = round(start*rate)
    return offset, range(max(0, -offset), min(n-offset, round(duration*rate)))


def tone(start, midi, duration, level, pan, voice="harp"):
    """Bowed harmonics, plucked strings, felt bass, or a breathy sustained melodic note."""
    offset, indices = window(start, duration)
    omega = tau*440*2**((midi+transpose-69)/12)
    l, r = sqrt(.5-.5*pan)*level, sqrt(.5+.5*pan)*level
    for j in indices:
        t = j/rate
        u, a = t/duration, t*omega
        if voice == "strings":
            amp = sin(pi*u)**.86
            a += .13*sin(33*t)
            x = sin(a)+.58*sin(a*1.003+.78)+.31*sin(2*a)+.12*sin(a*4.01)
        elif voice == "reed":
            amp = sin(pi*u)**.69
            a += .32*u*sin(32*t)+.13*sin(12*t)
            x = .78*sin(a)+.21*sin(2*a)+.11*sin(3.002*a)
        elif voice == "bass":
            amp = min(1, t/.021)*exp(-3.5*u)
            x = sin(a)+.18*sin(2*a)*exp(-7*t)
        else:
            amp = min(1, t/.007)*exp(-4*u)
            x = sin(a)+(.439*sin(2.002*a)+.232*sin(3.004*a)+.125*sin(5.021*a))*exp(-3*t)
        x *= amp*min(1, (duration-t)/.048)
        left[offset+j] += l*x
        right[offset+j] += r*x


def effect(start, duration, voice, amp, pan):
    offset, indices = window(start, duration)
    state = 0
    l, r = amp*sqrt(.5-.5*pan), amp*sqrt(.5+.5*pan)
    for j in indices:
        t = j/rate
        u = t/duration
        state = .87*state+.13*rng.uniform(-1, 1)
        if voice == "drop":
            v = (sin(tau*(522*t+1641*t*t))*.7+state)*min(1, t/.002)*exp(-8*u)
        elif voice == "wings":
            p = tau*(184*t+9*t*t)+1.11*sin(23*t)
            v = (.7*sin(p)+.39*sin(2*p)+.18*sin(3*p))*(.79+.21*sin(50*t))*sin(u*pi)**1.2
        elif voice == "tap":
            v = (2*state+sin(tau*105*t)) * min(1, 480*t)*exp(-13*u)
        elif voice == "rain":
            v = (.31*rng.uniform(-1, 1)+state)*min(1, u*8, (1-u)*8)
        else:
            v = state*(.73+.19*sin(t*24)+.08*sin(t*67))*sin(u*pi)**1.57
        left[offset+j] += l*v
        right[offset+j] += r*v


# Low to high. The opening motif is heard again over the wide view.
harmony = {
    "touch": (38, 57, 62, 64, 66), "place": (38, 54, 57, 62, 64),
    "build": (35, 54, 57, 62, 66), "turn": (31, 50, 57, 59, 62),
    "return": (31, 50, 55, 59, 62), "inside": (33, 52, 57, 61, 64),
    "finish": (35, 54, 57, 62, 66), "payoff": (31, 50, 55, 59, 62),
    "wide": (38, 54, 57, 62, 64)
}
for s in shots:
    key = s.get("beat")
    if key == "title" or s.get("kind") == "title":
        continue
    if key not in harmony:
        key = "place"
    a, b = s["start"]/fps, s["end"]/fps
    hit = s.get("hit", (s["start"]+s["end"]-1)//2)/fps
    fx = s.get("effect")
    duration = b-a
    chord = harmony[key]
    if fx == "rain":
        effect(a-.105, duration+.21, "rain", .044, -.26)
        effect(a, duration, "rain", .037, .59)
        for offset in (0, .29, .58):
            effect(hit+offset, .14, "drop", .055 if offset == 0 else .024, offset)
    elif fx == "tap":
        effect(hit, .19, "tap", .112, 0)
    elif fx == "wings":
        effect(a, duration*.73, "wings", .037, .32)
    if key == "turn":
        if not fx:
            tone(hit, 64, 1.86*tempo, .058, .19)
        continue
    gain = {"touch": .36, "inside": .72, "finish": 1.07, "wide": 1.15}.get(key, .79)
    for k in range(4):
        tone(a-.32*tempo, chord[k], duration+.81*tempo, .056*gain*(1.27 if k == 0 else 1),
             (-.04, -.48, .27, .54)[k], "strings")
    if key not in ("payoff", "touch"):
        tone(a+.023, chord[0], 1.73*tempo, .099*gain, .02, "bass")
    if key in ("build", "return", "finish") or film.get("arc") == "event":
        steps = 10 if key == "finish" else 6
        for j in range(steps):
            t = a+(hit-a)*j/steps
            if hit-t < .21*tempo:
                continue
            pitch = chord[(1, 2, 3, 2, 4, 3)[j % 6]]+(12 if j >= 6 else 0)
            tone(t, pitch, 1.28*tempo, .068, .46*sin(j*1.8))
            if j % 2 == 0:
                effect(t, .16, "tap", .039, -.17)
    if key == "touch":
        if fx == "leaf":
            effect(a, .64*tempo, "leaf", .097, -.35)
        tone(hit, 74, 1.89*tempo, .135, -.11)
    elif key == "inside":
        for j, pitch in enumerate((69, 71, 73, 76)):
            tone(a+duration*(.012+.215*j), pitch, .32*duration, .079, -.21, "reed")
        if fx == "leaf":
            effect(hit-.36*tempo, .81*tempo, "leaf", .064, .46)
    elif key == "payoff":
        tone(hit, 74, 1.34*tempo, .089, .35)
    elif key == "wide":
        for j, pitch in enumerate((62, 69, 74, 76, 78)):
            tone(a+j*.103*duration, pitch, 2.34*tempo, .094, .16*j-.32)
        tone(hit-.1, 74, 2.18*tempo, .082, .17, "reed")
    else:
        pitch = {"place": 69, "build": 71, "return": 74, "finish": 78}[key]
        tone(hit, pitch, 1.96*tempo, .122, -.15)
        tone(hit+.21*tempo, chord[4]+(0 if key == "finish" else 12), 1.45*tempo, .054, .31)
        if fx == "leaf":
            effect(hit-.27*tempo, .48*tempo, "leaf", .063, .29)

# Wind under the edit, light cross-channel room reflections, soft peak control and a tail.
air_l = air_r = 0
echo_l, echo_r = round(.159*rate), round(.223*rate)
for i in range(n):
    air_l = .984*air_l + .016*rng.uniform(-1, 1)
    air_r = .982*air_r + .018*rng.uniform(-1, 1)
    wind = air*(.093+.034*sin(i/rate*2.65)+.012*sin(i/rate*6.25))
    left[i] += air_l*wind + (right[i-echo_l]*.18 if i >= echo_l else 0)
    right[i] += air_r*wind + (left[i-echo_r]*.17 if i >= echo_r else 0)
    fade = min(1, i/(.085*rate), (n-i-1)/(min(.99, n/rate*.16)*rate))
    left[i] = tanh(1.69*left[i])*fade
    right[i] = tanh(1.69*right[i])*fade
peak = max(max(map(abs, left)), max(map(abs, right)), .001)
gain = 20950/peak
pcm = array("h", (round(x*gain) for pair in zip(left, right) for x in pair))
if sys.byteorder == "big":
    pcm.byteswap()
with wave.open(str(out), "wb") as stream:
    stream.setparams((2, 2, rate, 0, "NONE", "NONE"))
    stream.writeframes(pcm.tobytes())
print(f"{out.name} · stereo · {rate} Hz · {n} samples")
