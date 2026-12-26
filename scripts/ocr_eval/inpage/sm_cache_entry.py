"""SageMaker entry: cache_features.py on a GPU, for one labels file and its row crops.

Channels: `tools` = the UTRNet clone (utrnet/) and weights/ (as launch_prose_pages.py); `rows` = labels.jsonl and
crops.tar (the crops under the paths that labels.jsonl gives, relative to the archive root).
Output: /opt/ml/model/feat_0of1.pt (same format as a local cache shard). launch_cache.py stages this file.
The dropout masks come from np.random, seeded by ocrlib before each chunk, so GPU and CPU reads use the same masks.
"""
import os
import runpy
import sys
import tarfile
from pathlib import Path

tools = Path(os.environ.get("SM_CHANNEL_TOOLS", "/opt/ml/input/data/tools"))
rows = Path(os.environ.get("SM_CHANNEL_ROWS", "/opt/ml/input/data/rows"))
out = os.environ.get("SM_MODEL_DIR", "/opt/ml/model")
work = Path("/tmp/rows")
work.mkdir(parents=True, exist_ok=True)
with tarfile.open(rows / "crops.tar") as t:
    t.extractall(work)
os.chdir(work)
import torch  # noqa: E402
print("cuda:", torch.cuda.is_available(), flush=True)
here = Path(__file__).resolve().parent
script = next(p for p in (here / "cache_features.py", here / "scripts" / "ocr_eval" / "inpage" / "cache_features.py") if p.exists())
sys.argv = ["cache_features.py", "--repo", str(tools / "utrnet"), "--weights", str(tools / "weights" / "large.pth"),
            "--labels", str(rows / "labels.jsonl"), "--out", out]
runpy.run_path(str(script), run_name="__main__")
