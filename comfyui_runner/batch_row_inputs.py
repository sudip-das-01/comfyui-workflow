from __future__ import annotations

"""Per-row input files for CSV batch (e.g. image styling: base + mask)."""

from pathlib import Path

from PIL import Image, ImageDraw


def write_default_inpaint_mask_for_dimensions(mask_path: Path, width: int, height: int) -> None:
    """Center rectangle (inpaint region) on black background, matching ``base_image`` size."""
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    mx, my = width // 4, height // 4
    draw.rectangle([mx, my, width - mx, height - my], fill=255)
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    mask.save(mask_path)


def write_default_inpaint_mask_from_base(base_image: Path, mask_path: Path) -> None:
    with Image.open(base_image) as im:
        w, h = im.size
    write_default_inpaint_mask_for_dimensions(mask_path, w, h)
