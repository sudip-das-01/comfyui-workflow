from __future__ import annotations

import json

from comfyui_runner.model_assets import ModelAsset, collect_model_assets_from_ui_workflow
from comfyui_runner.paths import WORKFLOW_02_TEXT2AUDIO, example_workflow_json


def test_collect_from_properties_models_metadata() -> None:
    wf = json.loads(example_workflow_json(WORKFLOW_02_TEXT2AUDIO).read_text(encoding="utf-8"))
    assets = collect_model_assets_from_ui_workflow(wf)
    names = {(a.directory, a.filename) for a in assets}
    assert ("checkpoints", "ace_step_1.5_turbo_aio.safetensors") in names
    assert any("huggingface.co" in a.url for a in assets)


def test_collect_known_checkpoint_without_properties_models() -> None:
    wf = {
        "nodes": [
            {
                "id": 1,
                "type": "CheckpointLoaderSimple",
                "widgets_values": ["v1-5-pruned-emaonly-fp16.safetensors"],
            }
        ]
    }
    assets = collect_model_assets_from_ui_workflow(wf)
    assert len(assets) == 1
    assert assets[0].filename == "v1-5-pruned-emaonly-fp16.safetensors"
    assert assets[0].directory == "checkpoints"
    assert "huggingface.co" in assets[0].url


def test_dedupe_same_checkpoint() -> None:
    wf = {
        "nodes": [
            {
                "type": "CheckpointLoaderSimple",
                "widgets_values": ["v1-5-pruned-emaonly-fp16.safetensors"],
            },
            {
                "type": "CheckpointLoaderSimple",
                "widgets_values": ["v1-5-pruned-emaonly-fp16.safetensors"],
            },
        ]
    }
    assets = collect_model_assets_from_ui_workflow(wf)
    assert len(assets) == 1


def test_model_asset_frozen() -> None:
    a = ModelAsset("x.safetensors", "checkpoints", "https://example.com/x")
    assert a.filename == "x.safetensors"
