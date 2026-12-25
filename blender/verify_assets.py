#!/usr/bin/env python3
"""Verify Blender-generated .blend/.glb assets and assets-manifest.json contract."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REQUIRED_ASSET_IDS = {
    "farmhouse",
    "pigpen_fence",
    "feed_bin",
    "pig_trough",
    "well",
    "compost_pit",
    "pet_bowl",
    "tree_pastoral",
    "manure_pile",
    "duck_egg",
    "tool_hand",
    "tool_feed_scoop",
    "tool_shovel",
    "tool_water_bucket",
    "tool_hoe",
    "animal_pig",
    "animal_chicken",
    "animal_duck",
    "animal_goose",
    "animal_cow",
    "animal_cat",
    "animal_dog",
    "firewood_stack",
    "sign_pig", "sign_cow", "sign_chicken", "sign_pond", "sign_garden", "sign_market", "farm_paving", "courtyard_shell", "garden_trellis", "grass_tuft",
}

MAX_TRIANGLE_BUDGET = 370_000


def verify(root: Path) -> list[str]:
    errors: list[str] = []
    manifest_path = root / "public" / "models" / "assets-manifest.json"
    if not manifest_path.is_file():
        return [f"Missing manifest: {manifest_path}"]

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"Invalid JSON in manifest: {exc}"]

    assets = manifest.get("assets")
    if not isinstance(assets, list):
        return ["Manifest 'assets' field must be a list"]

    seen_ids: set[str] = set()
    total_triangles = 0

    for entry in assets:
        asset_id = entry.get("id")
        if not asset_id:
            errors.append("Manifest entry missing 'id'")
            continue
        seen_ids.add(asset_id)

        category = entry.get("category")
        pivot = entry.get("pivotConvention")
        tri_count = entry.get("triangleCount")
        glb_rel = entry.get("glbPath")
        blend_rel = entry.get("blendPath")

        if category not in {"architecture", "prop", "tool", "animal"}:
            errors.append(f"{asset_id}: invalid category '{category}'")

        expected_pivot = "handle_origin" if category == "tool" else "bottom_center"
        if pivot != expected_pivot:
            errors.append(f"{asset_id}: expected pivot '{expected_pivot}', got '{pivot}'")

        if not isinstance(tri_count, int) or tri_count <= 0:
            errors.append(f"{asset_id}: invalid triangleCount '{tri_count}'")
        else:
            total_triangles += tri_count

        if not glb_rel:
            errors.append(f"{asset_id}: missing glbPath")
        else:
            glb_file = root / "public" / glb_rel.lstrip("/")
            if not glb_file.is_file() or glb_file.stat().st_size < 12:
                errors.append(f"{asset_id}: missing or empty GLB at {glb_file}")
            else:
                magic = glb_file.read_bytes()[:4]
                if magic != b"glTF":
                    errors.append(f"{asset_id}: invalid GLB magic bytes {magic!r}")

        if not blend_rel:
            errors.append(f"{asset_id}: missing blendPath")
        else:
            blend_file = root / blend_rel
            if not blend_file.is_file() or blend_file.stat().st_size < 12:
                errors.append(f"{asset_id}: missing or empty .blend at {blend_file}")
            else:
                header = blend_file.read_bytes()[:7]
                if header != b"BLENDER" and header[:2] != b"\x1f\x8b":
                    errors.append(f"{asset_id}: invalid .blend header {header!r}")

    missing_ids = sorted(REQUIRED_ASSET_IDS - seen_ids)
    if missing_ids:
        errors.append(f"Missing required assets: {', '.join(missing_ids)}")

    if total_triangles > MAX_TRIANGLE_BUDGET:
        errors.append(
            f"Triangle budget exceeded: {total_triangles} > {MAX_TRIANGLE_BUDGET}"
        )

    if manifest.get("totalTriangles") != total_triangles:
        errors.append(
            f"Manifest totalTriangles mismatch: {manifest.get('totalTriangles')} != {total_triangles}"
        )

    return errors


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    errors = verify(root)
    if errors:
        for err in errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        return 1
    manifest = json.loads((root / "public/models/assets-manifest.json").read_text(encoding="utf-8"))
    print(
        f"[OK] Verified {len(manifest['assets'])} Blender assets "
        f"({manifest['totalTriangles']} triangles <= {MAX_TRIANGLE_BUDGET})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

