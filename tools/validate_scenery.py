#!/usr/bin/env python3
"""
VFRForge Clean-Room & X-Plane 12 Scenery Validator (CI + local pre-commit check).

Verifies:
  1. Apache-2.0 LICENSE and NOTICE files exist.
  2. Every XP12 OBJ8 file in scenery_pack/**/objects/*.obj references existing textures
     (albedo, TEXTURE_NORMAL, TEXTURE_LIT) and stays within sensible real-time triangle budgets.
  3. Zero third-party trademark / proprietary payware derivative references in tracked text files.
  4. No raw LiDAR caches (.laz, .las, .npz) or oversized files (> 50 MB) committed to Git.

Licensed under the Apache License, Version 2.0 (see LICENSE).
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCENERY_ROOT = os.path.join(ROOT, "scenery_pack")

FORBIDDEN_TERMS = [
    "blackshark",
    "openshark",
]

MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB soft cap (well below GitHub's 100 MB limit)
MAX_HERO_TRIS = 60_000
MAX_CHUNK_TRIS = 80_000
SKIP_DIRS = {".git", ".venv", "data", "__pycache__", "node_modules"}
TEXT_EXTS = {".py", ".md", ".txt", ".yml", ".yaml", ".json", ".ini", ".bat", ".sh", ".obj"}
RAW_DATA_EXTS = {".laz", ".las", ".npz", ".tif", ".tiff"}


def main() -> int:
    errors = []
    warnings = []

    # 1. License & legal docs
    for req in ("LICENSE", "NOTICE", "README.md", "CONTRIBUTING.md"):
        if not os.path.isfile(os.path.join(ROOT, req)):
            errors.append(f"Missing required root file: {req}")

    # 2. Walk scenery packs and validate OBJ8 files + texture references
    obj_count = 0
    total_tris = 0
    if os.path.isdir(SCENERY_ROOT):
        for pack in sorted(os.listdir(SCENERY_ROOT)):
            pack_dir = os.path.join(SCENERY_ROOT, pack)
            obj_dir = os.path.join(pack_dir, "objects")
            if not os.path.isdir(obj_dir):
                continue
            for fn in sorted(os.listdir(obj_dir)):
                if not fn.lower().endswith(".obj"):
                    continue
                obj_count += 1
                obj_path = os.path.join(obj_dir, fn)
                has_header = False
                tris = 0
                with open(obj_path, "r", encoding="utf-8", errors="replace") as f:
                    for i, line in enumerate(f):
                        st = line.strip()
                        if i < 4 and st == "OBJ":
                            has_header = True
                        if st.startswith(("TEXTURE ", "TEXTURE_NORMAL ", "TEXTURE_LIT ")):
                            parts = st.split()
                            if len(parts) >= 2:
                                rel_tex = parts[-1]
                                resolved = os.path.normpath(os.path.join(obj_dir, rel_tex))
                                if not os.path.isfile(resolved):
                                    errors.append(f"Missing texture in {pack}/objects/{fn}: {rel_tex}")
                        elif st.startswith("TRIS "):
                            parts = st.split()
                            if len(parts) >= 3:
                                tris += int(parts[2]) // 3
                if not has_header:
                    errors.append(f"Invalid XP12 OBJ8 header in {pack}/objects/{fn}")
                budget = MAX_CHUNK_TRIS if fn.startswith("VFRForge_") else MAX_HERO_TRIS
                if tris > budget:
                    warnings.append(f"High triangle count in {fn}: {tris:,} > {budget:,}")
                total_tris += tris

    if obj_count == 0:
        errors.append("No X-Plane 12 OBJ8 files found under scenery_pack/*/objects/")

    # 3. Walk repo for forbidden trademarks, raw data leaks, and oversized binaries
    self_path = os.path.abspath(__file__)
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, ROOT)
            ext = os.path.splitext(fn)[1].lower()
            size = os.path.getsize(fp)
            if size > MAX_FILE_BYTES:
                errors.append(f"Oversized file ({size / (1024*1024):.1f} MB > 50 MB): {rel}")
            if ext in RAW_DATA_EXTS:
                errors.append(f"Raw intermediate data file should not be committed: {rel}")
            if ext in TEXT_EXTS and os.path.abspath(fp) != self_path:
                try:
                    with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                        text = f.read().lower()
                    for term in FORBIDDEN_TERMS:
                        if re.search(rf"\b{re.escape(term)}\b", text):
                            errors.append(f"Forbidden trademark term '{term}' found in {rel}")
                except OSError:
                    pass

    print(f"VFRForge Scenery Validator: checked {obj_count} XP12 OBJ8 files ({total_tris:,} total tris).")
    for w in warnings:
        print(f"  [WARN] {w}")
    for e in errors:
        print(f"  [ERROR] {e}")

    if errors:
        print(f"FAILED with {len(errors)} error(s).")
        return 1
    print("PASSED: 0 missing textures, 0 trademark hits, clean-room checks OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
