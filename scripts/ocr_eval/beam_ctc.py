"""CTC prefix beam search for UTRNet with a character n-gram language model (idea from Qalam, HassanNizami/qalam-urdu-ocr).

UTRNet reads greedily: for each frame it takes the best character. The print has no clear gap between many Gojri words,
so the network is often unsure between "letter" and "space", and greedy always picks the letter. Beam search keeps
many readings alive and adds the score of a character model that was trained on word-spaced Gojri text:

    score(prefix) = log P_network(prefix) + alpha * log P_lm(prefix) + beta * (letters and spaces) + space_bonus * (spaces)

The language model is spacing_lm.CharLM (interpolated Witten-Bell, folded letters, no marks). Only letters and spaces
are scored by it. A mark, a digit, a Latin letter or punctuation is neutral: it does not change the model history.
A space at the start of a chunk and a second space in a row are not allowed.

  dec = BeamDecoder(lms, ws, alpha=0.5, beta=0.5, space_bonus=0.0)
  text = dec.decode(probs, utr.chars)         # probs: [frames, classes] softmax, class 0 is the CTC blank

`ModeUTRNet` wraps ocrlib.UTRNet: it caches the network output of every chunk (so one pass over the CNN serves any number
of decoder settings) and reads with mode "greedy" (same text as ocrlib.UTRNet.read) or "beam".
"""
import hashlib
import math
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ocrlib as O  # noqa: E402
import spacing_lm as L  # noqa: E402

NEG = -1e30


def lse(a, b):
    if a < b:
        a, b = b, a
    if b <= NEG:
        return a
    return a + math.log1p(math.exp(b - a))


class BeamDecoder:
    def __init__(self, lms, ws, alpha=0.5, beta=0.5, space_bonus=0.0, beam=16, prune=1e-3, order=None):
        self.lms, self.ws = lms, ws
        self.alpha, self.beta, self.space_bonus = alpha, beta, space_bonus
        self.beam, self.prune = beam, prune
        self.order = order or max(lm.order for lm in lms)
        self.cls = {}  # character -> 'space' / 'letter' / 'other', and its folded form

    def klass(self, c):
        v = self.cls.get(c)
        if v is None:
            k = L.letter_class(c)
            v = ("space", " ") if k == "space" else (("letter", c.translate(L.FOLD)) if k == "letter" else ("other", c))
            self.cls[c] = v
        return v

    def lm_step(self, hist, c):
        """(score added by character c, new history). hist: last (order-1) folded letters and spaces, BOS padded."""
        kind, f = self.klass(c)
        if kind == "other":
            return 0.0, hist
        add = self.alpha * L.mix_logp(self.lms, self.ws, hist, f) + self.beta
        if kind == "space":
            add += self.space_bonus
        return add, (hist + f)[-(self.order - 1):]

    def decode(self, probs, chars):
        """probs: numpy [T, C] softmax (class 0 = CTC blank); chars: class -> character. Returns the text."""
        T, C = probs.shape
        logp = np.log(np.maximum(probs.astype("float64"), 1e-12))
        start_hist = L.BOS * (self.order - 1)
        # prefix (string) -> [log p_blank_end, log p_nonblank_end, lm score, lm history]
        beams = {"": [0.0, NEG, 0.0, start_hist]}
        for t in range(T):
            row = probs[t]
            cand = [int(i) for i in np.nonzero(row >= self.prune)[0]]
            if 0 not in cand:
                cand.append(0)
            new = {}

            def get(pref, lm, hist):
                v = new.get(pref)
                if v is None:
                    v = new[pref] = [NEG, NEG, lm, hist]
                return v

            for pref, (pb, pnb, lm, hist) in beams.items():
                tot = lse(pb, pnb)
                last = pref[-1] if pref else None
                for k in cand:
                    lp = logp[t, k]
                    if k == 0:
                        v = get(pref, lm, hist)
                        v[0] = lse(v[0], tot + lp)
                        continue
                    c = chars[k]
                    if c == last:
                        v = get(pref, lm, hist)  # repeat without blank in between: same prefix
                        v[1] = lse(v[1], pnb + lp)
                        ext = pb + lp  # repeat after a blank: a new character
                    else:
                        ext = tot + lp
                    if ext <= NEG:
                        continue
                    kind = self.klass(c)[0]
                    if kind == "space" and (last is None or self.klass(last)[0] == "space"):
                        continue  # no space first, no double space
                    add, h2 = self.lm_step(hist, c)
                    v = get(pref + c, lm + add, h2)
                    v[1] = lse(v[1], ext)
            beams = dict(sorted(new.items(), key=lambda kv: -(lse(kv[1][0], kv[1][1]) + kv[1][2]))[:self.beam])
        best = max(beams.items(), key=lambda kv: lse(kv[1][0], kv[1][1]) + kv[1][2])
        return best[0]


def greedy(probs, chars):
    am = probs.argmax(1).tolist()
    out, prev = [], 0
    for k in am:
        if k != 0 and k != prev:
            out.append(chars[k])
        prev = k
    return "".join(out)


class ModeUTRNet(O.UTRNet):
    """UTRNet with a cache of the network output per chunk and a switch between greedy and beam reading."""

    def __init__(self, repo, weights, seed=0, cache=None):
        super().__init__(repo, weights, seed)
        self.mode = "greedy"
        self.decoder = None
        self.cache = {}
        self.cache_path = Path(cache) if cache else None
        if self.cache_path and self.cache_path.exists():
            self.cache = pickle.loads(self.cache_path.read_bytes())
        self.hits = self.misses = 0

    def probs(self, img):
        g = img.convert("L")
        key = hashlib.sha1(g.tobytes() + str(g.size).encode()).hexdigest()
        v = self.cache.get(key)
        if v is None:
            self.misses += 1
            v = super().probs(img).cpu().numpy().astype("float16")
            self.cache[key] = v
        else:
            self.hits += 1
        return v.astype("float32")

    def read(self, img):
        p = self.probs(img)
        if self.mode == "beam":
            return self.decoder.decode(p, self.chars)
        return greedy(p, self.chars)

    def save_cache(self):
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_bytes(pickle.dumps(self.cache, protocol=4))
