"""Cache the UTRNet features of a labels file (cache_features.py) as one SageMaker GPU job (ml.g5.xlarge, hard time cap).

Packs the row crops that the labels name into crops.tar (repo-relative paths), uploads it with the labels to
s3://$GOJRI_BUCKET/ocr-eval/inpage-ft/<name>/ (private bucket), and starts the job. Tools channel as launch_prose_pages.py
(s3://$GOJRI_BUCKET/ocr-eval/tools/: utrnet/, weights/large.pth). Needs env var SAGEMAKER_ROLE_ARN (never in the repo).
The result model.tar.gz holds feat_0of1.pt; unpack it into the --feat folder that train_head.py reads.
Run: py -3 -X utf8 scripts/ocr_eval/inpage/launch_cache.py --labels local/inpage-test/ft/other/labels_other.jsonl --name other
"""
import argparse
import json
import os
import shutil
import tarfile
import tempfile
from pathlib import Path

import boto3
import sagemaker
from sagemaker.pytorch import PyTorch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUCKET = os.environ.get("GOJRI_BUCKET", "gojri-ai-sagemaker-data")
ROLE = os.environ["SAGEMAKER_ROLE_ARN"]  # IAM execution role ARN; set it in your shell, never commit it

ap = argparse.ArgumentParser()
ap.add_argument("--labels", required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--max-run", type=int, default=3600)
a = ap.parse_args()

(ROOT / "local" / "tmp").mkdir(parents=True, exist_ok=True)  # temp files stay inside the repo (gitignored local/)
tmp = Path(tempfile.mkdtemp(prefix="gojri_cache_", dir=ROOT / "local" / "tmp"))
rows = [json.loads(l) for l in open(a.labels, encoding="utf-8")]
with tarfile.open(tmp / "crops.tar", "w") as t:
    for r in rows:
        t.add(ROOT / r["crop"], arcname=r["crop"])
shutil.copy(a.labels, tmp / "labels.jsonl")
prefix = f"ocr-eval/inpage-ft/{a.name}"
s3 = boto3.client("s3")
for f in ("crops.tar", "labels.jsonl"):
    s3.upload_file(str(tmp / f), BUCKET, f"{prefix}/{f}")
print("uploaded", len(rows), "rows,", round((tmp / "crops.tar").stat().st_size / 1e6, 1), "MB")

stage = tmp / "src"
(stage / "scripts" / "ocr_eval" / "inpage").mkdir(parents=True)
shutil.copy(HERE.parent / "ocrlib.py", stage / "scripts" / "ocr_eval" / "ocrlib.py")
shutil.copy(HERE / "cache_features.py", stage / "scripts" / "ocr_eval" / "inpage" / "cache_features.py")
shutil.copy(HERE / "sm_cache_entry.py", stage / "sm_cache_entry.py")
(stage / "requirements.txt").write_text("pillow\nnumpy\nscipy\n", encoding="utf-8")

est = PyTorch(
    entry_point="sm_cache_entry.py",
    source_dir=str(stage),
    role=ROLE,
    framework_version="2.3",
    py_version="py311",
    instance_count=1,
    instance_type="ml.g5.xlarge",
    max_run=a.max_run,
    code_location=f"s3://{BUCKET}/code",
    output_path=f"s3://{BUCKET}/ocr-eval/output",
    sagemaker_session=sagemaker.Session(default_bucket=BUCKET),
    base_job_name="gojri-ocr-cache",
)
est.fit({"tools": f"s3://{BUCKET}/ocr-eval/tools/", "rows": f"s3://{BUCKET}/{prefix}/"}, wait=False)
print("started:", est.latest_training_job.name)
shutil.rmtree(tmp, ignore_errors=True)
