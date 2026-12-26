"""Save the UTRNet features that go into the output layer (net.Prediction), for every labeled row.

Only the output layer is trained (plans/PLAN-utrnet-gojri-letters-finetune-20261226.md), so everything before it gives the
same numbers on every read: ocrlib resets the dropout seed before each chunk. A row is cut into chunks as in
ocr_prose_pages.read_segment (split_chunks at 11 crop heights, 2 px extra on each side, read right to left); the ink mask
is the crop below its Otsu threshold (the crop already has the ink of other lines painted white). The features of the
chunks are joined in reading order: [frames, 512]. One file per shard: {id: float16 tensor}.
Run (three shards in parallel): py -3 -X utf8 scripts/ocr_eval/inpage/cache_features.py --repo local/ocr-tools/utrnet
    --weights local/ocr-tools/weights/large.pth --labels local/inpage-test/ft/labels.jsonl --out local/inpage-test/ft/feat --shard 0 --of 3
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ocrlib as O  # noqa: E402


def row_features(utr, crop_path, grab):
    g = np.asarray(Image.open(crop_path).convert("L"))
    ink = g < O.otsu(g)
    h = g.shape[0]
    chunks = O.split_chunks(ink, int(11 * h))
    feats = []
    for c0, c1 in sorted(chunks, key=lambda c: -c[0]):
        grab.clear()
        utr.probs(Image.fromarray(g[:, max(0, c0 - 2):c1 + 2]))
        feats.append(grab[0][0])
    return torch.cat(feats, 0), len(chunks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--of", type=int, default=1)
    a = ap.parse_args()
    utr = O.UTRNet(a.repo, a.weights)
    grab = []
    utr.net.Prediction.register_forward_hook(lambda m, inp, out: grab.append(inp[0].detach().cpu()))
    rows = [json.loads(l) for l in open(a.labels, encoding="utf-8")]
    rows = rows[a.shard::a.of]
    out, info, t0 = {}, {}, time.time()
    for k, r in enumerate(rows):
        f, n = row_features(utr, r["crop"], grab)
        out[r["id"]] = f.to(torch.float16)
        info[r["id"]] = n
        if k % 50 == 0:
            print(f"shard {a.shard}: {k}/{len(rows)} {time.time() - t0:.0f}s", flush=True)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    torch.save({"feat": out, "chunks": info}, Path(a.out) / f"feat_{a.shard}of{a.of}.pt")
    print(f"shard {a.shard}: done, {len(rows)} rows, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
