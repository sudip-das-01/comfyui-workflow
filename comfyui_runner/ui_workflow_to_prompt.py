from __future__ import annotations

import copy
from typing import Any


def _link_map(links: list) -> dict[int, tuple[int, int]]:
    out: dict[int, tuple[int, int]] = {}
    for item in links or []:
        if not isinstance(item, (list, tuple)) or len(item) < 5:
            continue
        link_id, from_node, from_slot = int(item[0]), int(item[1]), int(item[2])
        out[link_id] = (from_node, from_slot)
    return out


def _link_ref(link_by_id: dict[int, tuple[int, int]], link_id: int) -> list[Any]:
    fn, fs = link_by_id[link_id]
    return [str(fn), fs]


def _widgets(node: dict) -> list[Any]:
    wv = node.get("widgets_values")
    if wv is None:
        return []
    return list(wv) if isinstance(wv, list) else [wv]


def _parse_ksampler_widgets(wv: list[Any]) -> tuple[int, int, float, str, str, float]:
    """Map UI KSampler widgets_values to API fields (seed through denoise)."""
    if not wv:
        return 0, 20, 8.0, "euler", "normal", 1.0
    wv = list(wv)
    i = 0
    seed = int(wv[i])
    i += 1
    if i < len(wv) and wv[i] in ("fixed", "randomize"):
        i += 1
    if i >= len(wv):
        return seed, 20, 8.0, "euler", "normal", 1.0
    steps = int(wv[i])
    i += 1
    cfg = float(wv[i])
    i += 1
    sampler_name = str(wv[i])
    i += 1
    scheduler = str(wv[i])
    i += 1
    denoise = float(wv[i])
    return seed, steps, cfg, sampler_name, scheduler, denoise


def _parse_ksampler_core(wv: list[Any]) -> tuple[int, float, str, str, float]:
    """steps, cfg, sampler, scheduler, denoise when seed is supplied via a link."""
    if not wv:
        return 20, 8.0, "euler", "normal", 1.0
    return int(wv[0]), float(wv[1]), str(wv[2]), str(wv[3]), float(wv[4])


def _primitive_ui_node_to_api(node: dict) -> tuple[str, dict[str, Any]] | None:
    """Map UI ``PrimitiveNode`` (generic float/int/string constant) to core primitive API nodes."""
    outs = node.get("outputs") or []
    if not outs or not isinstance(outs[0], dict):
        return None
    out_type = str(outs[0].get("type") or "")
    wv = _widgets(node)
    if not wv:
        return None
    raw = wv[0]
    if out_type == "INT":
        return "PrimitiveInt", {"value": int(raw)}
    if out_type == "FLOAT":
        return "PrimitiveFloat", {"value": float(raw)}
    if out_type == "STRING":
        return "PrimitiveString", {"value": str(raw)}
    if out_type == "BOOLEAN":
        return "PrimitiveBoolean", {"value": bool(raw)}
    return None


def node_to_api_inputs(node: dict, class_type: str, link_by_id: dict[int, tuple[int, int]]) -> dict[str, Any]:
    """Build API `inputs` for one node from ComfyUI UI-export JSON."""
    inputs_meta = node.get("inputs") or []
    linked: dict[str, int] = {}
    for slot in inputs_meta:
        if not isinstance(slot, dict):
            continue
        name = slot.get("name")
        lid = slot.get("link")
        if name is not None and lid is not None:
            linked[str(name)] = int(lid)

    wv = _widgets(node)
    api: dict[str, Any] = {}

    if class_type == "CheckpointLoaderSimple":
        api["ckpt_name"] = str(wv[0]) if wv else ""
        return api

    if class_type == "CLIPTextEncode":
        api["text"] = str(wv[0]) if wv else ""
        if "clip" in linked:
            api["clip"] = _link_ref(link_by_id, linked["clip"])
        return api

    if class_type == "EmptyLatentImage":
        api["width"] = int(wv[0]) if len(wv) > 0 else 512
        api["height"] = int(wv[1]) if len(wv) > 1 else 512
        api["batch_size"] = int(wv[2]) if len(wv) > 2 else 1
        return api

    if class_type == "KSampler":
        if "seed" in linked:
            api["seed"] = _link_ref(link_by_id, linked["seed"])
            wv_tail = list(wv)
            if wv_tail and isinstance(wv_tail[0], (int, float)):
                wv_tail.pop(0)
            if wv_tail and wv_tail[0] in ("fixed", "randomize"):
                wv_tail.pop(0)
            steps, cfg, sampler_name, scheduler, denoise = _parse_ksampler_core(wv_tail)
        else:
            _seed, steps, cfg, sampler_name, scheduler, denoise = _parse_ksampler_widgets(wv)
            api["seed"] = _seed
        api["steps"] = steps
        api["cfg"] = cfg
        api["sampler_name"] = sampler_name
        api["scheduler"] = scheduler
        api["denoise"] = denoise
        for key in ("model", "positive", "negative", "latent_image"):
            if key in linked:
                api[key] = _link_ref(link_by_id, linked[key])
        return api

    if class_type == "VAEDecode":
        if "samples" in linked:
            api["samples"] = _link_ref(link_by_id, linked["samples"])
        if "vae" in linked:
            api["vae"] = _link_ref(link_by_id, linked["vae"])
        return api

    if class_type == "VAEEncode":
        if "pixels" in linked:
            api["pixels"] = _link_ref(link_by_id, linked["pixels"])
        if "vae" in linked:
            api["vae"] = _link_ref(link_by_id, linked["vae"])
        return api

    if class_type == "VAEEncodeForInpaint":
        if "pixels" in linked:
            api["pixels"] = _link_ref(link_by_id, linked["pixels"])
        if "vae" in linked:
            api["vae"] = _link_ref(link_by_id, linked["vae"])
        if "mask" in linked:
            api["mask"] = _link_ref(link_by_id, linked["mask"])
        api["grow_mask_by"] = int(wv[0]) if wv else 6
        return api

    if class_type == "LoadImage":
        api["image"] = str(wv[0]) if wv else ""
        return api

    if class_type == "SaveImage":
        if "images" in linked:
            api["images"] = _link_ref(link_by_id, linked["images"])
        api["filename_prefix"] = str(wv[0]) if wv else "ComfyUI"
        return api

    if class_type == "ModelSamplingAuraFlow":
        if "model" in linked:
            api["model"] = _link_ref(link_by_id, linked["model"])
        api["shift"] = float(wv[0]) if wv else 3.0
        return api

    if class_type == "VAEDecodeAudio":
        if "samples" in linked:
            api["samples"] = _link_ref(link_by_id, linked["samples"])
        if "vae" in linked:
            api["vae"] = _link_ref(link_by_id, linked["vae"])
        return api

    if class_type == "EmptyAceStep1.5LatentAudio":
        if "seconds" in linked:
            api["seconds"] = _link_ref(link_by_id, linked["seconds"])
            api["batch_size"] = int(wv[1]) if len(wv) > 1 else 1
        else:
            api["seconds"] = float(wv[0]) if wv else 120.0
            api["batch_size"] = int(wv[1]) if len(wv) > 1 else 1
        return api

    if class_type == "TextEncodeAceStepAudio1.5":
        if "clip" in linked:
            api["clip"] = _link_ref(link_by_id, linked["clip"])
        if len(wv) < 2:
            api["tags"] = ""
            api["lyrics"] = ""
        else:
            api["tags"] = str(wv[0])
            api["lyrics"] = str(wv[1])
        i = 2
        if "seed" in linked:
            api["seed"] = _link_ref(link_by_id, linked["seed"])
            if i < len(wv) and isinstance(wv[i], (int, float)):
                i += 1
            if i < len(wv) and wv[i] in ("fixed", "randomize"):
                i += 1
        else:
            api["seed"] = int(wv[i]) if i < len(wv) else 0
            i += 1
            if i < len(wv) and wv[i] in ("fixed", "randomize"):
                i += 1
        if i >= len(wv):
            return api
        api["bpm"] = int(wv[i])
        i += 1
        if "duration" in linked:
            api["duration"] = _link_ref(link_by_id, linked["duration"])
            if i < len(wv) and isinstance(wv[i], (int, float)):
                i += 1
        else:
            api["duration"] = float(wv[i])
            i += 1
        if i >= len(wv):
            return api
        api["timesignature"] = str(wv[i])
        i += 1
        api["language"] = str(wv[i])
        i += 1
        api["keyscale"] = str(wv[i])
        i += 1
        api["generate_audio_codes"] = bool(wv[i])
        i += 1
        api["cfg_scale"] = float(wv[i])
        i += 1
        api["temperature"] = float(wv[i])
        i += 1
        api["top_p"] = float(wv[i])
        i += 1
        api["top_k"] = int(wv[i])
        i += 1
        api["min_p"] = float(wv[i])
        return api

    if class_type == "ConditioningZeroOut":
        if "conditioning" in linked:
            api["conditioning"] = _link_ref(link_by_id, linked["conditioning"])
        return api

    if class_type == "SaveAudioMP3":
        if "audio" in linked:
            api["audio"] = _link_ref(link_by_id, linked["audio"])
        api["filename_prefix"] = str(wv[0]) if wv else "audio/ComfyUI"
        api["quality"] = str(wv[1]) if len(wv) > 1 else "V0"
        return api

    raise ValueError(f"Unsupported node type for UI conversion: {class_type}")


def ui_workflow_to_api_prompt(workflow: dict[str, Any]) -> dict[str, Any]:
    """
    Convert ComfyUI UI workflow JSON (nodes + links) to API /prompt format.
    Only core node types used in bundled sample workflows are supported.
    """
    wf = copy.deepcopy(workflow)
    links = wf.get("links") or []
    link_by_id = _link_map(links)
    prompt: dict[str, Any] = {}
    for node in wf.get("nodes") or []:
        if not isinstance(node, dict) or "id" not in node or "type" not in node:
            continue
        nid = str(node["id"])
        ctype = str(node["type"])
        if ctype == "PrimitiveNode":
            prim = _primitive_ui_node_to_api(node)
            if prim is None:
                continue
            pclass, pinputs = prim
            prompt[nid] = {"class_type": pclass, "inputs": pinputs}
            continue
        try:
            inputs = node_to_api_inputs(node, ctype, link_by_id)
        except ValueError:
            continue
        prompt[nid] = {"class_type": ctype, "inputs": inputs}
    return prompt
