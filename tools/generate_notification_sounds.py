"""Generate TaskTimer notification sounds from scratch (no samples).
SPDX-License-Identifier: GPL-3.0-only
Run: python tools/generate_notification_sounds.py
"""
import math
import struct
import wave
from pathlib import Path

SPECS = {"bell": (22050, 124556), "gong": (44100, 71296), "retro": (22050, 122868)}


def tone(t, start, duration, partials):
    u = t - start
    if not 0 <= u < duration:
        return 0.0
    edge = min(1.0, u / 0.012, (duration - u) / 0.045)
    return edge * sum(a * math.exp(-u / decay) * math.sin(math.tau * f * u)
                      for f, a, decay in partials)


def sample(name, t):
    if name == "bell":
        partials = ((660, .45, .75), (1321, .21, .43), (1792, .13, .24), (2447, .07, .14))
        return sum(tone(t, start, 2.15, partials) for start in (0.0, 1.65, 3.3))
    if name == "gong":
        return tone(t, 0, 1.59, ((165, .38, .7), (238, .22, .45), (377, .16, .33), (591, .10, .2), (930, .05, .14)))
    return sum(tone(t, start, .26, ((f, .55, .25), (f * 3, .10, .13), (f * 5, .04, .10)))
               for offset in (0.0, 1.8, 3.6) for start, f in ((offset, 660), (offset+.32, 880), (offset+.64, 1047)))


def generate(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for name, (rate, frames) in SPECS.items():
        signal = [sample(name, i/rate) for i in range(frames)]
        peak = max(map(abs, signal))
        pcm = bytearray()
        for v in signal:
            value = round(v / peak * 0.58 * 32767)
            pcm.extend(struct.pack("<hh", value, value))
        with wave.open(str(destination / (name + ".wav")), "wb") as out:
            out.setparams((2, 2, rate, frames, "NONE", "not compressed"))
            out.writeframes(pcm)


if __name__ == "__main__":
    generate(Path(__file__).resolve().parents[1] / "assets")
