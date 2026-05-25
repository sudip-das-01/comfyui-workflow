from __future__ import annotations

import json

import pytest

from comfyui_runner.paths import (
    EXAMPLE_WORKFLOW_SLUGS,
    WORKFLOW_02_TEXT2AUDIO,
    WORKFLOW_03_IMAGESTYLING,
    example_workflow_json,
)
from comfyui_runner.ui_workflow_to_prompt import ui_workflow_to_api_prompt
from tests.workflow_overrides import apply_test_overrides, random_test_prompt


def _load(slug: str) -> dict:
    p = example_workflow_json(slug)
    assert p.is_file(), f"missing {p}"
    with p.open(encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("slug", EXAMPLE_WORKFLOW_SLUGS)
def test_ui_workflow_converts_to_nonempty_api_prompt(slug: str) -> None:
    wf = _load(slug)
    prompt = ui_workflow_to_api_prompt(wf)
    assert prompt, f"empty prompt for {slug}"
    assert any(n.get("class_type") == "KSampler" for n in prompt.values())
    assert any(
        n.get("class_type") in ("SaveImage", "SaveAudioMP3") for n in prompt.values()
    )


@pytest.mark.parametrize("slug", EXAMPLE_WORKFLOW_SLUGS)
def test_prepare_overrides_and_convert_roundtrip(slug: str) -> None:
    wf = apply_test_overrides(
        _load(slug),
        checkpoint_name="v1-5-pruned-emaonly-fp16.safetensors",
        positive_prompt=random_test_prompt(),
        save_prefix=f"pytest_{slug}",
        shrink_txt2img_latent=True,
    )
    prompt = ui_workflow_to_api_prompt(wf)
    for node in prompt.values():
        ins = node.get("inputs") or {}
        if node.get("class_type") == "CheckpointLoaderSimple":
            assert ins.get("ckpt_name") == "v1-5-pruned-emaonly-fp16.safetensors"
        if node.get("class_type") == "KSampler":
            assert "seed" in ins and "steps" in ins
            assert isinstance(ins["steps"], int)


def test_text2audio_prompt_includes_primitive_nodes_for_linked_seed_duration() -> None:
    """UI Ace Step workflow uses PrimitiveNode for shared seed/duration; API must include them."""
    wf = _load(WORKFLOW_02_TEXT2AUDIO)
    prompt = ui_workflow_to_api_prompt(wf)
    assert "99" in prompt and prompt["99"]["class_type"] == "PrimitiveFloat"
    assert isinstance(prompt["99"]["inputs"]["value"], float)
    assert "102" in prompt and prompt["102"]["class_type"] == "PrimitiveInt"
    assert isinstance(prompt["102"]["inputs"]["value"], int)
    te = prompt.get("94")
    assert te and te["class_type"] == "TextEncodeAceStepAudio1.5"
    assert te["inputs"]["seed"] == ["102", 0]
    assert te["inputs"]["duration"] == ["99", 0]


def test_imagestyling_load_image_filename_can_be_rewritten() -> None:
    wf = _load(WORKFLOW_03_IMAGESTYLING)
    for node in wf.get("nodes") or []:
        if node.get("type") == "LoadImage" and node.get("id") == 10:
            node["widgets_values"][0] = "job_input.png"
    prompt = ui_workflow_to_api_prompt(wf)
    for node in prompt.values():
        if node.get("class_type") == "LoadImage":
            if node["inputs"].get("image") == "job_input.png":
                return
    raise AssertionError("expected rewritten LoadImage")
