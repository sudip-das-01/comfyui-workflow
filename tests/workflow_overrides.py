from __future__ import annotations

"""Test-only helpers to tweak UI workflow JSON before UI→API conversion."""

import copy
import uuid
from typing import Any


def _is_negative_prompt(text: str) -> bool:
    t = text.lower()
    return "ugly" in t and ("blur" in t or "blurry" in t)


def apply_test_overrides(
    workflow: dict[str, Any],
    *,
    checkpoint_name: str,
    positive_prompt: str | None = None,
    save_prefix: str | None = None,
    shrink_txt2img_latent: bool = True,
) -> dict[str, Any]:
    """
    Mutate a copy of UI workflow JSON for automated tests:
    - Unify checkpoint on all CheckpointLoaderSimple nodes
    - Optionally set positive CLIPTextEncode prompts (keeps typical negative prompts)
    - Optionally set SaveImage prefix
    - Optionally shrink EmptyLatentImage for faster runs
    """
    wf = copy.deepcopy(workflow)
    for node in wf.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        ctype = node.get("type")
        wv = node.get("widgets_values")
        if ctype == "CheckpointLoaderSimple" and isinstance(wv, list) and wv:
            wv[0] = checkpoint_name
        elif ctype == "CLIPTextEncode" and isinstance(wv, list) and wv and positive_prompt is not None:
            if not _is_negative_prompt(str(wv[0])):
                wv[0] = positive_prompt
        elif ctype == "SaveImage" and save_prefix is not None and isinstance(wv, list) and wv:
            wv[0] = save_prefix
        elif shrink_txt2img_latent and ctype == "EmptyLatentImage" and isinstance(wv, list) and len(wv) >= 3:
            wv[0] = min(int(wv[0]), 512)
            wv[1] = min(int(wv[1]), 512)
            wv[2] = min(int(wv[2]), 1)
    return wf


def random_test_prompt() -> str:
    return (
        f"automated test {uuid.uuid4().hex[:10]}, soft sunset over calm water, "
        "cozy atmosphere, detailed, high quality"
    )
