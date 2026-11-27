#!/usr/bin/env python3
"""Safely extract a Ren'Py ZIP and prepare a minimal project directory."""

from __future__ import annotations

import argparse
import json
import shutil
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath

GAME_SUFFIXES = {".rpy", ".rpyc", ".rpa", ".rpyb"}


def safe_extract(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()

    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            raw_name = info.filename.replace("\\", "/")
            rel = PurePosixPath(raw_name)

            if rel.is_absolute() or any(part in ("..", "") for part in rel.parts):
                raise ValueError(f"Unsafe path in ZIP: {info.filename}")

            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise ValueError(f"Symlink entry is not allowed: {info.filename}")

            target = (destination / Path(*rel.parts)).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"ZIP path escapes extraction folder: {info.filename}")

            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)


def score_game_dir(game_dir: Path, extraction_root: Path) -> tuple[int, dict]:
    base = game_dir.parent
    files = [p for p in game_dir.rglob("*") if p.is_file()]
    relevant = [p for p in files if p.suffix.lower() in GAME_SUFFIXES]

    if not relevant:
        return -1, {}

    score = len(relevant)
    suffix_counts = {}
    for suffix in GAME_SUFFIXES:
        count = sum(1 for p in relevant if p.suffix.lower() == suffix)
        suffix_counts[suffix] = count
        if count:
            score += {".rpy": 4, ".rpyc": 5, ".rpa": 6, ".rpyb": 3}[suffix]

    if (game_dir / "options.rpy").exists():
        score += 5
    if (base / "renpy").is_dir():
        score += 6
    if (base / "lib").is_dir():
        score += 2
    if any(p.is_file() and p.suffix.lower() == ".exe" for p in base.iterdir()):
        score += 5

    # Avoid mistaking the SDK's own engine/tutorial game for the target.
    relative_parts = {p.lower() for p in game_dir.relative_to(extraction_root).parts[:-1]}
    if relative_parts.intersection({"renpy", "tutorial", "launcher"}):
        score -= 1000

    return score, {
        "game_dir": str(game_dir),
        "base_dir": str(base),
        "files": len(files),
        "relevant_files": len(relevant),
        "suffix_counts": suffix_counts,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--extract-to", required=True, type=Path)
    args = parser.parse_args()

    archive = args.archive.resolve()
    output = args.output.resolve()
    extraction_root = args.extract_to.resolve()

    if not archive.is_file() or archive.suffix.lower() != ".zip":
        raise SystemExit(f"Input ZIP not found: {archive}")

    if output.exists():
        shutil.rmtree(output)
    if extraction_root.exists():
        shutil.rmtree(extraction_root)

    print(f"Extracting: {archive.name}")
    safe_extract(archive, extraction_root)

    candidates = []
    for game_dir in extraction_root.rglob("*"):
        if game_dir.is_dir() and game_dir.name.lower() == "game":
            score, details = score_game_dir(game_dir, extraction_root)
            if score >= 0:
                candidates.append((score, game_dir, details))

    if not candidates:
        raise SystemExit(
            "Could not find a usable game/ directory containing .rpy, .rpyc, "
            ".rpa, or .rpyb files. The ZIP may only contain a launcher, or it "
            "may need a different extraction strategy."
        )

    candidates.sort(key=lambda item: item[0], reverse=True)
    best_score = candidates[0][0]
    best = [item for item in candidates if item[0] == best_score]

    if len(best) != 1:
        choices = "\n".join(f"- {item[2]['game_dir']} (score {item[0]})" for item in best)
        raise SystemExit(
            "Multiple equally likely Ren'Py game folders were found. "
            "Please keep only the target game ZIP in the source folder or ask "
            "for a manual path selection:\n" + choices
        )

    _, game_dir, details = best[0]
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(game_dir, output / "game")

    # Carry over project-level web/build configuration when present.
    for name in ("renpy.cfg", "progressive_download.txt", "web-icon.png", "icon.png"):
        source = game_dir.parent / name
        if source.is_file():
            shutil.copy2(source, output / name)

    manifest = {
        "archive": archive.name,
        "selected_game_directory": str(game_dir),
        "project_directory": str(output),
        "game_file_count": details["files"],
        "renpy_data_file_count": details["relevant_files"],
        "suffix_counts": details["suffix_counts"],
    }
    (output / "archive-inspection.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))
    print(f"RENpy_PROJECT_DIR={output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        print(f"Archive preparation failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
