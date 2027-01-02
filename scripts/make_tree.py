import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORE = {".git", "node_modules", "dist", ".jekyll-cache", "_site", ".wrangler", ".trag_modules", ".DS_Store", ".env"}


def line_count(p: Path) -> int:
    try:
        with p.open("rb") as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def walk(dirpath: Path, prefix: str = ""):
    entries = []
    for name in sorted(os.listdir(dirpath)):
        if name in IGNORE or name == ".DS_Store":
            continue
        p = dirpath / name
        entries.append(p)
    lines = []
    for i, p in enumerate(entries):
        last = i == len(entries) - 1
        branch = "`-- " if last else "|-- "
        next_prefix = prefix + ("    " if last else "|   ")
        if p.is_dir():
            lines.append(f"{prefix}{branch}{p.name}/")
            lines.extend(walk(p, next_prefix))
        else:
            lines.append(f"{prefix}{branch}{p.name} ({line_count(p)} lines)")
    return lines


def write_tree_for(target_dir: Path, title: str = "TREE") -> str:
    body = [
        f"# {title}",
        "",
        "Project file tree (clean) with line counts. Generated for fast navigation (AI/tools/humans).",
        "",
        "```text",
        f"{target_dir.name}/",
        *walk(target_dir),
        "```",
        "",
    ]
    out = "\n".join(body)
    (target_dir / "TREE.md").write_text(out, encoding="utf-8")
    return out


def main():
    out = write_tree_for(ROOT)
    site_dir = os.environ.get("SITE_DIR", str(ROOT.parent / "tragscript.ontrag.fyi"))
    site = Path(site_dir)
    if site.exists() and site.is_dir():
        (site / "TREE.md").write_text(out, encoding="utf-8")
        print(f"Wrote TREE.md and {site / 'TREE.md'}")
    else:
        print("Wrote TREE.md")


if __name__ == "__main__":
    main()
