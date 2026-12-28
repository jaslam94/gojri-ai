"""No-harm check of a trained output layer on other books: read the same row images with the old and the new layer.

Only the output layer differs, so the features (cache_features.row_features: Otsu ink, chunks of 11 crop heights, read
right to left, seed reset per chunk) are computed once with the old weights and read with both layers (greedy).
Sets (truth = the speaker's text):
  random:   the 120 random prose rows of Banjara and Dil-Darya (data/reviews/random-ocr-rows/review_marks_20261126.json),
            row crops of the run data/ocr/prose-aws-full2 (<book>/crops/pNNN/Lkk.png).
  kahawat:  the 200 Kahawat-Kosh spacing cards (data/reviews/kahawat-spacing: sample.json, spacing_marks_20261121.json);
            every printed row (yr, 200 DPI) is cut from the page between the column line (xb) and 80% of the width, as
            build_spacing_review.py does; the rows of a card are read one by one and joined with a space.
The re-read with the old layer is the baseline (it differs a little from the book runs, which used word mode, PDF marks
and the گُ fix). Scores: train_head.score (letter error with the v and with the v folded; ڵ and ݩ counts).
Run: py -3 -X utf8 scripts/ocr_eval/inpage/check_other_books.py --repo local/ocr-tools/utrnet
     --old local/ocr-tools/weights/large.pth --new local/ocr-tools/weights/large_gojri_BminN.pth --out local/inpage-test/ft/check_BminN
"""
import argparse
import json
import sys
from pathlib import Path

import fitz
import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ocrlib as O  # noqa: E402
import train_head as TH  # noqa: E402

REPO = Path(__file__).resolve().parents[3]


def features(utr, grab, g):
    ink = g < O.otsu(g)
    if not ink.any():
        return None
    chunks = O.split_chunks(ink, int(11 * g.shape[0]))
    feats = []
    for c0, c1 in sorted(chunks, key=lambda c: -c[0]):
        grab.clear()
        utr.probs(Image.fromarray(g[:, max(0, c0 - 2):c1 + 2]))
        feats.append(grab[0][0])
    return torch.cat(feats, 0)


def random_rows():
    marks = json.loads((REPO / "data/reviews/random-ocr-rows/review_marks_20261126.json").read_text(encoding="utf-8"))
    out = []
    for key, v in marks.items():
        book, page, row = key.split("|")
        crop = REPO / "data/ocr/prose-aws-full2" / book / "crops" / f"p{int(page):03d}" / f"L{int(row):02d}.png"
        out.append({"id": key, "label": v["text"], "crops": [np.asarray(Image.open(crop).convert("L"))]})
    return out


def kahawat_cards():
    sample = json.loads((REPO / "data/reviews/kahawat-spacing/sample.json").read_text(encoding="utf-8"))
    marks = json.loads((REPO / "data/reviews/kahawat-spacing/spacing_marks_20261121.json").read_text(encoding="utf-8"))
    doc = fitz.open(REPO / "pdfs/anjumshanasi/Kahawat-Kosh.pdf")
    pages, out = {}, []
    for k, e in enumerate(sample):
        m = marks.get(str(k))
        if not m or m["m"] == "unsure":
            continue
        n = e["page"]
        if n not in pages:
            pix = doc[n - 1].get_pixmap(dpi=200, colorspace=fitz.csGRAY)
            pages[n] = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
        im = pages[n]
        crops = [im[max(0, y0):y1, max(0, e["xb"] + 2):int(0.80 * im.shape[1])] for y0, y1 in e["yr"]]
        out.append({"id": f"card{k}", "label": m["text"], "crops": crops})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    utr = O.UTRNet(a.repo, a.old)
    grab = []
    utr.net.Prediction.register_forward_hook(lambda m, inp, out: grab.append(inp[0].detach().cpu()))
    W0, b0 = utr.net.Prediction.weight.detach().cpu(), utr.net.Prediction.bias.detach().cpu()
    new = {k.removeprefix("module."): v for k, v in torch.load(a.new, map_location="cpu", weights_only=True).items()}
    W1, b1 = new["Prediction.weight"].float(), new["Prediction.bias"].float()
    side = Path(a.new).with_name(Path(a.new).stem + ".chars.txt")
    chars_new = ["[CTCblank]"] + list(side.read_text(encoding="utf-8"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for name, rows in (("random", random_rows()), ("kahawat", kahawat_cards())):
        old_t, new_t = [], []
        with torch.no_grad():
            for r in rows:
                to, tn = [], []
                for g in r["crops"]:
                    f = features(utr, grab, g)
                    if f is None:
                        continue
                    to.append(TH.greedy(f @ W0.T + b0, utr.chars))
                    tn.append(TH.greedy(f @ W1.T + b1, chars_new))
                old_t.append(" ".join(to))
                new_t.append(" ".join(tn))
        res[name] = {"rows": len(rows), "old": TH.score(rows, old_t), "new": TH.score(rows, new_t)}
        with open(out / f"{name}_reads.jsonl", "w", encoding="utf-8") as fh:
            for r, x, y in zip(rows, old_t, new_t):
                fh.write(json.dumps({"id": r["id"], "label": r["label"], "old": x, "new": y}, ensure_ascii=False) + "\n")
        print(name, json.dumps(res[name], ensure_ascii=False), flush=True)
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
