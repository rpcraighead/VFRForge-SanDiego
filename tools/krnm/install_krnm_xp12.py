#!/usr/bin/env python3
"""
Install KRNM_Ramona_Regional into C:\\X-Plane 12\\Custom Scenery\\ and place it
cleanly ABOVE *GLOBAL_AIRPORTS* and AEP Overlays in scenery_packs.ini.
Apache-2.0 License.
"""
import shutil
from pathlib import Path

SRC = Path(r"C:\Users\rpcra\.gemini\antigravity\scratch\KRNM_Ramona_Airport\scenery\KRNM_Ramona_Regional")
XP_CUSTOM = Path(r"C:\X-Plane 12\Custom Scenery")
DST = XP_CUSTOM / "KRNM_Ramona_Regional"
INI = XP_CUSTOM / "scenery_packs.ini"
INI_BAK = XP_CUSTOM / "scenery_packs.ini.bak_pre_krnm"
ENTRY = "SCENERY_PACK Custom Scenery/KRNM_Ramona_Regional/"


def install_scenery():
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST)
    objs = sorted((DST / "objects").glob("*"))
    dsf = DST / "Earth nav data" / "+30-120" / "+33-117.dsf"
    print(f"[Install] Copied {len(objs)} files into {DST / 'objects'}")
    print(f"[Install] Verified DSF: {dsf} ({dsf.stat().st_size:,} bytes)")


def update_scenery_packs_ini():
    text = INI.read_text(encoding="utf-8")
    if not INI_BAK.exists():
        INI_BAK.write_text(text, encoding="utf-8")
        print(f"[Backup] Saved original scenery_packs.ini -> {INI_BAK}")

    lines = text.splitlines()
    # Remove any prior KRNM_Ramona_Regional line so we don't duplicate
    cleaned = [ln for ln in lines if ln.strip() != ENTRY]

    # Insert right after the first blank line following "SCENERY" (top of custom airports,
    # strictly ABOVE Orbx_A_US_SoCal_Airports, AEP Overlays, and *GLOBAL_AIRPORTS*)
    insert_idx = None
    for i, ln in enumerate(cleaned):
        if ln.strip().startswith("SCENERY_PACK"):
            insert_idx = i
            break
    if insert_idx is None:
        insert_idx = len(cleaned)

    cleaned.insert(insert_idx, ENTRY)
    INI.write_text("\n".join(cleaned) + "\n", encoding="utf-8")
    print(f"[INI] Inserted '{ENTRY}' at line {insert_idx + 1} (ABOVE AEP Overlays & *GLOBAL_AIRPORTS*)")


if __name__ == "__main__":
    install_scenery()
    update_scenery_packs_ini()
