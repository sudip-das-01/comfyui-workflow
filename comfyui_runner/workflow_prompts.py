from __future__ import annotations

import copy
from typing import Any


def _first_ksampler_id(nodes: list[Any]) -> int | None:
    for node in nodes:
        if isinstance(node, dict) and node.get("type") == "KSampler" and node.get("id") is not None:
            return int(node["id"])
    return None


def _clip_encode_ids_for_ksampler(workflow: dict[str, Any], ksampler_id: int) -> tuple[int | None, int | None]:
    """
    From UI-export links, find CLIPTextEncode nodes feeding KSampler positive (input slot 1)
    and negative (slot 2). Slot indices match typical KSampler: 0=model, 1=positive, 2=negative, 3=latent.
    """
    positive_id: int | None = None
    negative_id: int | None = None
    for link in workflow.get("links") or []:
        if not isinstance(link, (list, tuple)) or len(link) < 5:
            continue
        from_node = int(link[1])
        to_node = int(link[3])
        to_slot = int(link[4])
        if to_node != ksampler_id:
            continue
        if to_slot == 1:
            positive_id = from_node
        elif to_slot == 2:
            negative_id = from_node
    return positive_id, negative_id


def _set_clip_text_on_node(nodes: list[Any], node_id: int, text: str) -> None:
    for node in nodes:
        if not isinstance(node, dict) or int(node["id"]) != node_id:
            continue
        if node.get("type") != "CLIPTextEncode":
            continue
        wv = node.get("widgets_values")
        if not isinstance(wv, list) or not wv:
            wv = [text]
            node["widgets_values"] = wv
        else:
            wv[0] = text
        return
    raise ValueError(f"No CLIPTextEncode node with id {node_id}")


def inject_ksampler_prompts(
    workflow: dict[str, Any],
    *,
    positive: str,
    negative: str | None = None,
) -> dict[str, Any]:
    """
    Return a deep copy of the UI workflow with positive (and optionally negative) prompts set on the
    CLIPTextEncode nodes linked to the first KSampler. Does not alter the original dict.
    """
    wf = copy.deepcopy(workflow)
    nodes = wf.get("nodes") or []
    ks_id = _first_ksampler_id(nodes)
    if ks_id is None:
        raise ValueError("No KSampler node found in workflow")
    pos_id, neg_id = _clip_encode_ids_for_ksampler(wf, ks_id)
    if pos_id is None:
        raise ValueError("Could not find positive CLIPTextEncode linked to KSampler (expected link to slot 1)")
    _set_clip_text_on_node(nodes, pos_id, positive)
    if negative is not None and neg_id is not None:
        _set_clip_text_on_node(nodes, neg_id, negative)
    return wf


def inject_save_image_prefix(workflow: dict[str, Any], prefix: str) -> None:
    """Set the filename prefix on the first SaveImage node (mutates ``workflow``)."""
    inject_save_output_prefix(workflow, prefix)


def _has_ace_audio_encoder(workflow: dict[str, Any]) -> bool:
    return any(
        isinstance(n, dict) and n.get("type") == "TextEncodeAceStepAudio1.5" for n in (workflow.get("nodes") or [])
    )


def _inject_ace_lyrics_mutating(workflow: dict[str, Any], lyrics: str) -> None:
    """CSV ``prompt`` populates the Ace Step **lyrics** field (tags stay as in the template)."""
    for node in workflow.get("nodes") or []:
        if not isinstance(node, dict) or node.get("type") != "TextEncodeAceStepAudio1.5":
            continue
        wv = node.get("widgets_values")
        if not isinstance(wv, list) or len(wv) < 2:
            raise ValueError("TextEncodeAceStepAudio1.5 missing widgets_values")
        wv[1] = lyrics
        return
    raise ValueError("No TextEncodeAceStepAudio1.5 node found")


def inject_save_output_prefix(workflow: dict[str, Any], prefix: str) -> None:
    """First SaveImage or SaveAudioMP3: set flat filename prefix (no subdirs) so outputs stay in job output/."""
    for node in workflow.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        t = node.get("type")
        if t == "SaveImage":
            wv = node.get("widgets_values")
            if not isinstance(wv, list) or not wv:
                node["widgets_values"] = [prefix]
            else:
                wv[0] = prefix
            return
        if t == "SaveAudioMP3":
            wv = node.get("widgets_values")
            if not isinstance(wv, list) or len(wv) < 2:
                node["widgets_values"] = [prefix, "V0"]
            else:
                wv[0] = prefix
            return
    raise ValueError("No SaveImage or SaveAudioMP3 node found")


def inject_prompts_for_batch(
    workflow: dict[str, Any],
    *,
    positive: str,
    negative: str | None = None,
) -> dict[str, Any]:
    """Deep copy with prompts applied for SD (CLIP+KSampler) or Ace Step audio workflows."""
    if _has_ace_audio_encoder(workflow):
        wf = copy.deepcopy(workflow)
        _inject_ace_lyrics_mutating(wf, positive)
        return wf
    return inject_ksampler_prompts(workflow, positive=positive, negative=negative)
