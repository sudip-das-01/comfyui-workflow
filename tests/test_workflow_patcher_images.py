from __future__ import annotations

from pathlib import Path

from comfyui_runner.workflow_patcher import patch_workflow_paths


def test_patcher_resolves_image_field_to_input_dir(
    tmp_path: Path,
    screenshot_1210: Path,
) -> None:
    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"
    input_dir.mkdir()
    output_dir.mkdir()

    # API-style prompt fragment: explicit "image" key (basename only, as after copy to input)
    workflow = {
        "1": {
            "class_type": "LoadImage",
            "inputs": {"image": screenshot_1210.name},
        }
    }

    patched = patch_workflow_paths(workflow, input_dir=input_dir, output_dir=output_dir)
    resolved = patched["1"]["inputs"]["image"]
    assert resolved == str((input_dir / screenshot_1210.name).resolve())


def test_patcher_two_load_image_nodes(
    tmp_path: Path,
    both_screenshots: tuple[Path, Path],
) -> None:
    img_a, img_b = both_screenshots
    input_dir = tmp_path / "in"
    output_dir = tmp_path / "out"
    input_dir.mkdir()
    output_dir.mkdir()

    workflow = {
        "10": {"class_type": "LoadImage", "inputs": {"image": img_a.name}},
        "11": {"class_type": "LoadImage", "inputs": {"image": img_b.name}},
    }
    patched = patch_workflow_paths(workflow, input_dir=input_dir, output_dir=output_dir)
    assert patched["10"]["inputs"]["image"] == str((input_dir / img_a.name).resolve())
    assert patched["11"]["inputs"]["image"] == str((input_dir / img_b.name).resolve())
