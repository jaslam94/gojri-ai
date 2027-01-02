"""Build, check and publish the Gojri AI review site to the gh-pages branch.

Run:
  py -3 -X utf8 scripts/review_site/publish_site.py --dry-run
  py -3 -X utf8 scripts/review_site/publish_site.py --push
  py -3 -X utf8 scripts/review_site/publish_site.py --remove <slug>
  py -3 -X utf8 scripts/review_site/publish_site.py --takedown-all [--squash]

--dry-run is the default. It builds local/review-site, runs the checks, and lists
files, total size and tasks, with no git change. --push and --remove use a git
worktree at local/tmp/gh-pages-worktree/ and never touch the main branch.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from review_site import build_site  # noqa: E402
from review_site.config import TASKS  # noqa: E402

SITE = ROOT / "local/review-site"
WORKTREE = ROOT / "local/tmp/gh-pages-worktree"
DOMAIN = "gojriai.com"
TAKEDOWN_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Review is closed, thank you</title>
<style>body{font:18px/1.5 system-ui,sans-serif;max-width:40rem;margin:4rem auto;padding:0 1rem;color:#1c1a14}</style>
</head>
<body>
<h1>Review is closed, thank you</h1>
<p>Thank you to everyone who checked Gojri text.</p>
</body>
</html>
"""


def git(args: list[str], cwd: Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    cp = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)
    if check and cp.returncode != 0:
        raise RuntimeError("git " + " ".join(args) + " failed: " + (cp.stderr.strip() or cp.stdout.strip()))
    return cp


def builder_sources() -> list[Path]:
    files = [ROOT / t["builder"] for t in TASKS]
    files += [
        ROOT / "scripts/review_site/shell.py",
        ROOT / "scripts/review_site/assets.py",
        ROOT / "scripts/review_site/credits.py",
        ROOT / "scripts/review_site/config.py",
        ROOT / "scripts/review_site/build_site.py",
    ]
    return [p for p in files if p.exists()]


def site_is_stale(out: Path) -> bool:
    if not out.exists():
        return True
    site_files = [p for p in out.rglob("*") if p.is_file()]
    if not site_files:
        return True
    newest_site = max(p.stat().st_mtime for p in site_files)
    newest_src = max(p.stat().st_mtime for p in builder_sources())
    return newest_site < newest_src


def scripts_review_site_changes() -> list[str]:
    cp = git(["status", "--porcelain", "--", "scripts/review_site/"], check=False)
    if cp.returncode != 0:
        raise RuntimeError("git status failed: " + cp.stderr.strip())
    return [line for line in cp.stdout.splitlines() if line.strip()]


def section7_failures(checks: list[dict]) -> list[str]:
    return [f"{c['id']} {c['status']}: {c['name']}" for c in checks if c["status"] != "pass"]


def branch_exists(ref: str) -> bool:
    return git(["show-ref", "--verify", "--quiet", ref], check=False).returncode == 0


def remove_worktree() -> None:
    if WORKTREE.exists():
        git(["worktree", "remove", "--force", str(WORKTREE)], check=False)
        if WORKTREE.exists():
            shutil.rmtree(WORKTREE)
    git(["worktree", "prune"], check=False)


def write_pages_files(wt: Path) -> None:
    """Write the files GitHub Pages needs. Without CNAME a publish drops the custom domain."""
    (wt / ".nojekyll").write_text("", encoding="utf-8")
    (wt / "CNAME").write_text(DOMAIN + "\n", encoding="utf-8", newline="\n")


def clear_worktree(wt: Path) -> None:
    for child in wt.iterdir():
        if child.name == ".git":
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def add_existing_branch_worktree() -> Path:
    remove_worktree()
    if branch_exists("refs/heads/gh-pages"):
        git(["worktree", "add", "--force", str(WORKTREE), "gh-pages"])
    elif branch_exists("refs/remotes/origin/gh-pages"):
        git(["worktree", "add", "--force", "-b", "gh-pages", str(WORKTREE), "origin/gh-pages"])
    else:
        raise SystemExit("gh-pages branch does not exist")
    return WORKTREE


def add_or_create_branch_worktree() -> Path:
    remove_worktree()
    if branch_exists("refs/heads/gh-pages"):
        git(["worktree", "add", "--force", str(WORKTREE), "gh-pages"])
    elif branch_exists("refs/remotes/origin/gh-pages"):
        git(["worktree", "add", "--force", "-b", "gh-pages", str(WORKTREE), "origin/gh-pages"])
    else:
        git(["worktree", "add", "--detach", str(WORKTREE)])
        git(["checkout", "--orphan", "gh-pages"], cwd=WORKTREE)
    return WORKTREE


def copy_site_to_worktree(wt: Path, out: Path) -> None:
    clear_worktree(wt)
    for child in out.iterdir():
        dst = wt / child.name
        if child.is_dir():
            shutil.copytree(child, dst)
        else:
            shutil.copy2(child, dst)
    write_pages_files(wt)


def commit_and_push(wt: Path, message: str, force: bool = False) -> bool:
    git(["add", "-A"], cwd=wt)
    if git(["diff", "--cached", "--quiet"], cwd=wt, check=False).returncode == 0:
        print("no changes to commit")
        return False
    git(["commit", "-m", message], cwd=wt)
    push_args = ["push", "-u", "origin", "gh-pages"]
    if force:
        push_args.insert(1, "--force")
    git(push_args, cwd=wt)
    print("pushed:", message)
    return True


def build_and_check(out: Path) -> tuple[list[dict], dict]:
    built = build_site.build(out)
    checks, stats = build_site.run_checks(built)
    return checks, stats


def cmd_dry_run(out: Path) -> int:
    checks, stats = build_and_check(out)
    failed = section7_failures(checks)
    print("tasks:")
    for t in TASKS:
        print(f"  {t['slug']}: {t['total']} cards")
    print("checks:")
    for c in checks:
        print(f"  {c['id']} {c['status']} {c['name']}")
    files = sorted(p for p in out.rglob("*") if p.is_file())
    total = sum(p.stat().st_size for p in files)
    print(f"files: {len(files)}")
    for p in files:
        print(f"  {p.relative_to(out).as_posix()}\t{p.stat().st_size}")
    print(f"total: {total} bytes ({total / 1e6:.2f} MB)")
    print("dry run: no git changes made")
    return 0 if not failed else 1


def cmd_push(out: Path) -> int:
    reasons = []
    if site_is_stale(out):
        reasons.append("local/review-site is missing or older than the newest builder source file")
    dirty = scripts_review_site_changes()
    if dirty:
        reasons.append("unstaged changes in scripts/review_site/: " + ", ".join(x.strip() for x in dirty[:6]))
    if not reasons:
        checks, _stats = build_site.run_checks(out)
        failed = section7_failures(checks)
        if failed:
            reasons.append("failed checks: " + "; ".join(failed[:8]))
    if reasons:
        print("Refused --push:", file=sys.stderr)
        for reason in reasons:
            print("  " + reason, file=sys.stderr)
        return 1
    wt = add_or_create_branch_worktree()
    copy_site_to_worktree(wt, out)
    tasks = ", ".join(t["slug"] for t in TASKS)
    commit_and_push(wt, "Review site: " + tasks)
    return 0


def cmd_remove(out: Path, slug: str) -> int:
    if not re.fullmatch(r"[a-z0-9-]+", slug or ""):
        raise SystemExit("invalid task slug: " + repr(slug))
    wt = add_existing_branch_worktree()
    folder = wt / slug
    index = wt / "index.html"
    if not folder.exists() and not index.exists():
        raise SystemExit("gh-pages worktree has no site files")
    if folder.exists():
        shutil.rmtree(folder)
    if index.exists():
        text = index.read_text(encoding="utf-8")
        pattern = re.compile(
            r'\s*<article class="task-card" data-slug="' + re.escape(slug) + r'"[^>]*>.*?</article>',
            flags=re.S,
        )
        text, count = pattern.subn("", text)
        if count == 0:
            print("warning: task card not found in index.html for " + slug, file=sys.stderr)
        index.write_text(text, encoding="utf-8")
    commit_and_push(wt, "Review site: remove " + slug)
    return 0


def cmd_takedown_all(squash: bool) -> int:
    if squash:
        remove_worktree()
        git(["worktree", "add", "--detach", str(WORKTREE)])
        git(["checkout", "--orphan", "gh-pages-squash-tmp"], cwd=WORKTREE)
        wt = WORKTREE
        clear_worktree(wt)
        (wt / "index.html").write_text(TAKEDOWN_HTML, encoding="utf-8")
        write_pages_files(wt)
        git(["add", "-A"], cwd=wt)
        git(["commit", "-m", "Review site closed, thank you"], cwd=wt)
        git(["push", "--force", "origin", "HEAD:gh-pages"], cwd=wt)
        git(["branch", "-f", "gh-pages", "HEAD"], cwd=wt, check=False)
        print("pushed: Review site closed, thank you (history replaced)")
        return 0
    wt = add_or_create_branch_worktree()
    clear_worktree(wt)
    (wt / "index.html").write_text(TAKEDOWN_HTML, encoding="utf-8")
    write_pages_files(wt)
    commit_and_push(wt, "Review site closed, thank you")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="build, check and list files (default)")
    ap.add_argument("--push", action="store_true", help="publish local/review-site to gh-pages")
    ap.add_argument("--remove", metavar="SLUG", help="remove one task from gh-pages")
    ap.add_argument("--takedown-all", action="store_true", help="replace gh-pages with a closed page")
    ap.add_argument("--squash", action="store_true", help="with --takedown-all, replace history too")
    ap.add_argument("--out", default=str(SITE), help=argparse.SUPPRESS)
    a = ap.parse_args()
    modes = sum(bool(x) for x in (a.dry_run, a.push, a.remove, a.takedown_all))
    if modes > 1:
        ap.error("choose only one of --dry-run, --push, --remove, --takedown-all")
    if a.squash and not a.takedown_all:
        ap.error("--squash is only for --takedown-all")
    if a.push:
        return cmd_push(Path(a.out).resolve())
    if a.remove:
        return cmd_remove(Path(a.out).resolve(), a.remove)
    if a.takedown_all:
        return cmd_takedown_all(a.squash)
    return cmd_dry_run(Path(a.out).resolve())


if __name__ == "__main__":
    raise SystemExit(main())
