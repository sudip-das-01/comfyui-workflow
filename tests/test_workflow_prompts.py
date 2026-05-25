from __future__ import annotations

import json

import pytest

from comfyui_runner.paths import WORKFLOW_01_TEXT2IMG, WORKFLOW_02_TEXT2AUDIO, example_workflow_json
from comfyui_runner.ui_workflow_to_prompt import ui_workflow_to_api_prompt
from comfyui_runner.workflow_prompts import (
    inject_ksampler_prompts,
    inject_prompts_for_batch,
    inject_save_image_prefix,
)


def _load_audio() -> dict:
    p = example_workflow_json(WORKFLOW_02_TEXT2AUDIO)
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def _load_txt2img() -> dict:
    p = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def test_inject_positive_and_negative_round_trip_to_api() -> None:
    wf = _load_txt2img()
    out = inject_ksampler_prompts(
        wf,
        positive="hello positive",
        negative="hello negative",
    )
    prompt = ui_workflow_to_api_prompt(out)
    texts = [n["inputs"]["text"] for n in prompt.values() if n.get("class_type") == "CLIPTextEncode"]
    assert "hello positive" in texts
    assert "hello negative" in texts


def test_inject_positive_only_leaves_negative_unchanged() -> None:
    wf = _load_txt2img()
    orig_neg = next(
        n["widgets_values"][0]
        for n in wf["nodes"]
        if isinstance(n, dict) and n.get("type") == "CLIPTextEncode" and n.get("id") == 3
    )
    out = inject_ksampler_prompts(wf, positive="only pos", negative=None)
    neg_after = next(
        n["widgets_values"][0]
        for n in out["nodes"]
        if isinstance(n, dict) and n.get("type") == "CLIPTextEncode" and n.get("id") == 3
    )
    assert neg_after == orig_neg


def test_inject_does_not_mutate_original() -> None:
    wf = _load_txt2img()
    before = json.dumps(wf)
    inject_ksampler_prompts(wf, positive="x", negative="y")
    assert json.dumps(wf) == before


def test_inject_prompts_for_batch_ace_lyrics() -> None:
    wf = _load_audio()
    out = inject_prompts_for_batch(wf, positive="csv-driven lyrics only", negative=None)
    enc = next(
        n
        for n in out["nodes"]
        if isinstance(n, dict) and n.get("type") == "TextEncodeAceStepAudio1.5"
    )
    assert enc["widgets_values"][1] == "csv-driven lyrics only"


def test_inject_save_image_prefix_mutates_first_save() -> None:
    wf = _load_txt2img()
    inject_save_image_prefix(wf, "row_prefix")
    save_nodes = [n for n in wf["nodes"] if isinstance(n, dict) and n.get("type") == "SaveImage"]
    assert save_nodes and save_nodes[0]["widgets_values"][0] == "row_prefix"


def test_inject_no_ksampler_errors() -> None:
    wf = {"nodes": [{"id": 1, "type": "CLIPTextEncode", "widgets_values": ["a"]}], "links": []}
    with pytest.raises(ValueError, match="No KSampler"):
        inject_ksampler_prompts(wf, positive="p")
