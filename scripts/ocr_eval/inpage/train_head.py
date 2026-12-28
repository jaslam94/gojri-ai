"""Train the UTRNet output layer (net.Prediction) on cached features of the Para 3 InPage pairs.

Plan: plans/PLAN-utrnet-gojri-letters-finetune-20261226.md. Inputs: labels.jsonl (build_labels.py) and the feature
shards (cache_features.py). Two options:
  A (control): the character list stays; labels are folded (ڵ = ل, ݩ = ن; legacy ݨ = ن); the small v must come from the PDF marks.
  B: ڵ and ݩ are added as new classes; their weights start as copies of ل and ن, with the bias 2 lower, so the new
     layer at step 0 reads like the old one.
  Bmin: as B, but only the two new rows learn; the 182 old rows keep their values exactly (B damaged digits and گ on
     other books, see local/inpage-test/README.md).
--extra-labels/--extra-feat add rows of other books (other_rows.py): a share --mix of each batch comes from their train
rows; the step is then kept by the pooled validation letter error of both sets (Para 3 val + other val).
CTC loss, Adam, constant lr, random batches. Validation every --eval-every steps (greedy reading); the step with the lowest
validation letter error (v counted) is kept. --test also scores the kept layer on the test pages: use it once per final
setting (the success rule of the plan is checked on these numbers).
Scores: letter error with the v and with the v folded (score_inp.letters, same letter rules as score_prose_review);
for ڵ and ݩ: right, missed, extra (from an edit alignment of the letters).
Output: <out>/head.pth (weight, bias), <out>/chars.txt (the character list without the blank), <out>/result.json.
Run: py -3 -X utf8 scripts/ocr_eval/inpage/train_head.py --weights local/ocr-tools/weights/large.pth
     --glyphs local/ocr-tools/utrnet/UrduGlyphs.txt --labels local/inpage-test/ft/labels.jsonl --feat local/inpage-test/ft/feat
     --option B --lr 2e-4 --steps 750 --out local/inpage-test/ft/runs/B_lr2e-4
The chosen setting (BminN, 2026-12-26): --option Bmin --lr 2e-3 --steps 1000 --extra-labels
     local/inpage-test/ft/other/labels_other_noafsana.jsonl --extra-feat local/inpage-test/ft/other/feat --test
     --out local/inpage-test/ft/final/BminN_lr2e-3
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_inp as S  # noqa: E402

NEW = ["ڵ", "ݩ"]
FOLD = str.maketrans({"ڵ": "ل", "ݨ": "ن", "ݩ": "ن"})


def align(t, h):
    """Global edit alignment of two strings: list of (truth char or '', hyp char or '')."""
    n, m = len(t), len(h)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        ti, di, dp = t[i - 1], d[i], d[i - 1]
        for j in range(1, m + 1):
            di[j] = min(dp[j - 1] + (ti != h[j - 1]), dp[j] + 1, di[j - 1] + 1)
    i, j, pairs = n, m, []
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (t[i - 1] != h[j - 1]):
            pairs.append((t[i - 1], h[j - 1])); i -= 1; j -= 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            pairs.append((t[i - 1], "")); i -= 1
        else:
            pairs.append(("", h[j - 1])); j -= 1
    return pairs[::-1]


def greedy(logits, chars):
    out, prev = [], 0
    for k in logits.argmax(1).tolist():
        if k and k != prev:
            out.append(chars[k])
        prev = k
    return "".join(out)


def score(rows, texts):
    """Letter error with v, with v folded; ڵ and ݩ counts. Truth letters use the label as it is (v kept)."""
    e_v = e_f = n = 0
    v = {c: {"right": 0, "missed": 0, "extra": 0} for c in ("ڵ", "ݩ")}
    for r, h in zip(rows, texts):
        tl, hl = S.letters(r["label"]), S.letters(h)   # SAME folds legacy ݨ (U+0768) to ݩ (U+0769) on both sides
        pairs = align(tl, hl)
        e_v += sum(a != b for a, b in pairs)
        e_f += sum(a.translate(S.FOLD_V) != b.translate(S.FOLD_V) for a, b in pairs)
        n += len(tl)
        for a, b in pairs:
            for c in v:
                if a == c and b == c:
                    v[c]["right"] += 1
                elif a == c:
                    v[c]["missed"] += 1
                elif b == c:
                    v[c]["extra"] += 1
    return {"letters": n, "err_v": round(100 * e_v / n, 3), "err_folded": round(100 * e_f / n, 3), "v": v}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--glyphs", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--feat", required=True)
    ap.add_argument("--option", choices=["A", "B", "Bmin"], required=True)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--steps", type=int, default=750)
    ap.add_argument("--batch", type=int, default=12)
    ap.add_argument("--eval-every", type=int, default=25)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--extra-labels")
    ap.add_argument("--extra-feat")
    ap.add_argument("--mix", type=float, default=0.5)
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    random.seed(a.seed)
    torch.manual_seed(a.seed)
    glyphs = "".join(s.strip("\n") for s in open(a.glyphs, encoding="utf-8")) + " "
    chars = ["[CTCblank]"] + list(glyphs) + (NEW if a.option != "A" else [])
    idx = {c: i for i, c in enumerate(chars)}
    state = {k.removeprefix("module."): v for k, v in torch.load(a.weights, map_location="cpu", weights_only=True).items()}
    W0 = state["Prediction.weight"].float()
    b0 = state["Prediction.bias"].float()
    W, b = W0.clone(), b0.clone()
    if a.option != "A":
        W = torch.cat([W, W0[idx["ل"]].unsqueeze(0), W0[idx["ن"]].unsqueeze(0)])
        b = torch.cat([b, (b0[idx["ل"]] - 2).view(1), (b0[idx["ن"]] - 2).view(1)])
    n_old = W0.shape[0]
    W, b = W.requires_grad_(), b.requires_grad_()
    feat = {}
    for f in sorted(Path(a.feat).glob("feat_*.pt")):
        feat.update(torch.load(f, weights_only=False)["feat"])
    rows = [json.loads(l) for l in open(a.labels, encoding="utf-8")]
    rows = [r for r in rows if r["id"] in feat]
    extra = []
    if a.extra_labels:
        for f in sorted(Path(a.extra_feat).glob("feat_*.pt")):
            feat.update(torch.load(f, weights_only=False)["feat"])
        extra = [json.loads(l) for l in open(a.extra_labels, encoding="utf-8")]
        extra = [r for r in extra if r["id"] in feat]
    for r in rows + extra:
        lab = r["label"] if a.option != "A" else r["label"].translate(FOLD)
        r["target"] = torch.tensor([idx[c] for c in lab], dtype=torch.long)
    sets = {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test")}
    ex = {s: [r for r in extra if r["split"] == s] for s in ("train", "val")}
    print({s: len(v) for s, v in sets.items()}, {"extra_" + s: len(v) for s, v in ex.items()}, "classes", len(chars))

    def read(rs, Wt, bt):
        with torch.no_grad():
            return [greedy(feat[r["id"]].float() @ Wt.T + bt, chars) for r in rs]

    def base_read(rs):
        with torch.no_grad():
            return [greedy(feat[r["id"]].float() @ W0.T + b0, chars) for r in rs]

    res = {"option": a.option, "lr": a.lr, "steps": a.steps, "batch": a.batch, "seed": a.seed,
           "base_val": score(sets["val"], base_read(sets["val"]))}
    print("base val", res["base_val"])
    if extra:
        res.update(mix=a.mix, base_val_extra=score(ex["val"], base_read(ex["val"])))
        print("base val extra", res["base_val_extra"])
    opt = torch.optim.Adam([W, b], lr=a.lr)
    ctc = torch.nn.CTCLoss(blank=0, zero_infinity=True)
    best, curve, t0 = None, [], time.time()
    tr = sets["train"]
    for step in range(1, a.steps + 1):
        if extra:
            k_ex = round(a.batch * a.mix)
            batch = random.sample(tr, a.batch - k_ex) + random.sample(ex["train"], k_ex)
        else:
            batch = random.sample(tr, min(a.batch, len(tr)))
        T = max(feat[r["id"]].shape[0] for r in batch)
        x = torch.zeros(len(batch), T, W.shape[1])
        lens = []
        for k, r in enumerate(batch):
            f = feat[r["id"]].float()
            x[k, :f.shape[0]] = f
            lens.append(f.shape[0])
        logp = (x @ W.T + b).log_softmax(2).permute(1, 0, 2)
        tgt = torch.cat([r["target"] for r in batch])
        loss = ctc(logp, tgt, torch.tensor(lens), torch.tensor([len(r["target"]) for r in batch]))
        opt.zero_grad()
        loss.backward()
        if a.option == "Bmin":  # only the rows of the new letters learn; the old rows keep their values exactly
            W.grad[:n_old] = 0
            b.grad[:n_old] = 0
        opt.step()
        if step % a.eval_every == 0 or step == a.steps:
            sc = score(sets["val"], read(sets["val"], W, b))
            pt = {"step": step, "loss": round(loss.item(), 4), **{k: sc[k] for k in ("err_v", "err_folded")}}
            key = sc["err_v"]
            if extra:
                sx = score(ex["val"], read(ex["val"], W, b))
                sc = {**sc, "extra": sx}
                key = (sc["err_v"] * sc["letters"] + sx["err_v"] * sx["letters"]) / (sc["letters"] + sx["letters"])
                pt.update(extra_err_v=sx["err_v"], extra_v=sx["v"], pooled=round(key, 3))
            curve.append(pt)
            print(f"step {step} loss {loss.item():.3f} val err_v {sc['err_v']} folded {sc['err_folded']}"
                  + (f" extra {sc['extra']['err_v']} pooled {key:.3f} v {sc['extra']['v']}" if extra else "")
                  + f" {time.time() - t0:.0f}s", flush=True)
            if best is None or key < best[0]:
                best = (key, step, W.detach().clone(), b.detach().clone(), sc)
    res.update(curve=curve, best_step=best[1], best_val=best[4])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.save({"weight": best[2], "bias": best[3]}, out / "head.pth")
    (out / "chars.txt").write_text("".join(chars[1:]), encoding="utf-8")
    if a.test:
        res["base_test"] = score(sets["test"], base_read(sets["test"]))
        texts = read(sets["test"], best[2], best[3])
        res["test"] = score(sets["test"], texts)
        with open(out / "test_reads.jsonl", "w", encoding="utf-8") as fh:
            for r, h in zip(sets["test"], texts):
                fh.write(json.dumps({"id": r["id"], "label": r["label"], "read": h}, ensure_ascii=False) + "\n")
        print("base test", res["base_test"])
        print("test", res["test"])
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("best step", best[1], "val", best[4])


if __name__ == "__main__":
    main()
