"""Write a full UTRNet weight file with a trained output layer (train_head.py) and its character list next to it.

Takes the original weights, replaces Prediction.weight and Prediction.bias with head.pth, and writes <out>.pth plus
<out stem>.chars.txt (copied from the run's chars.txt). ocrlib.UTRNet reads the .chars.txt when it exists, so every
existing script runs with --weights <out>.pth unchanged. The weights stay non-commercial like UTRNet (CC BY-NC 4.0 in its
LICENSE file, CC BY-NC-SA 4.0 in its README) and private (trained on a book whose files show no license).
Run: py -3 -X utf8 scripts/ocr_eval/inpage/make_weights.py --weights local/ocr-tools/weights/large.pth
     --run local/inpage-test/ft/final/BminN_lr2e-3 --out local/ocr-tools/weights/large_gojri_BminN.pth
"""
import argparse
import shutil
from pathlib import Path

import torch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    state = {k.removeprefix("module."): v for k, v in torch.load(a.weights, map_location="cpu", weights_only=True).items()}
    head = torch.load(Path(a.run) / "head.pth", map_location="cpu", weights_only=True)
    dtype = state["Prediction.weight"].dtype
    state["Prediction.weight"] = head["weight"].to(dtype)
    state["Prediction.bias"] = head["bias"].to(dtype)
    out = Path(a.out)
    torch.save(state, out)
    shutil.copy(Path(a.run) / "chars.txt", out.with_name(out.stem + ".chars.txt"))
    print(out, "classes", head["weight"].shape[0])


if __name__ == "__main__":
    main()
