from __future__ import annotations

import json
import os
import shutil
import uuid
import zipfile
from pathlib import Path

from comfyui_runner.schemas import JobPaths, JobStatus

_BUNDLE_README_NAMES = frozenset(
    name.casefold() for name in ("README.txt", "README.text", "README.md", "readme.txt", "readme")
)


def _readme_like_stem(filename: str) -> bool:
    """True if the basename (without extension) is README in any common spelling."""
    stem = Path(filename).stem.strip().casefold().replace(" ", "").replace("_", "")
    return stem == "readme"


def _is_skipped_bundle_readme(filename: str) -> bool:
    """True for bundle doc files we never need for inference.

    The runner does **not** create these; they only appear if someone packaged them in the zip
    or left them next to assets. They are dropped on unzip and when syncing to ``input/``.
    """
    path = Path(filename)
    name = path.name.strip().casefold()
    if name in _BUNDLE_README_NAMES:
        return True
    if _readme_like_stem(filename):
        return True
    if name.startswith("readme") and name.endswith(
        (".txt", ".md", ".text", ".rst", ".html", ".htm")
    ):
        return True
    return False


def create_job_paths(
    jobs_root: Path,
    job_id: str | None = None,
    *,
    workflow_json_name: str = "workflow.json",
    workflow_zip_name: str = "bundle.zip",
) -> JobPaths:
    resolved_job_id = job_id or str(uuid.uuid4())
    root = jobs_root / resolved_job_id
    workflow_dir = root / "workflow"
    return JobPaths(
        root=root,
        input_dir=root / "input",
        output_dir=root / "output",
        workflow_dir=workflow_dir,
        meta_file=root / "meta.json",
        workflow_uploaded=workflow_dir / workflow_json_name,
        zip_uploaded=workflow_dir / workflow_zip_name,
        patched_workflow=workflow_dir / "patched_workflow.json",
    )


def init_job_dirs(paths: JobPaths) -> None:
    paths.input_dir.mkdir(parents=True, exist_ok=False)
    paths.output_dir.mkdir(parents=True, exist_ok=False)
    paths.workflow_dir.mkdir(parents=True, exist_ok=False)


def _place_bundle_zip_in_job(src: Path, dest: Path) -> None:
    """Put the bundle zip under the job without duplicating multi-GB files when possible.

    By default creates a **symlink** to the resolved ``src`` path (saves disk). Set environment
    variable ``COMFY_JOB_COPY_BUNDLE_ZIP=1`` to force a full ``shutil.copy2`` (self-contained job
    folder if you later delete the original zip). Symlink creation falls back to copy on failure
    (e.g. platform or permissions).
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    force_copy = os.environ.get("COMFY_JOB_COPY_BUNDLE_ZIP", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    if force_copy:
        shutil.copy2(src, dest)
        return
    try:
        if dest.exists() or dest.is_symlink():
            dest.unlink()
        dest.symlink_to(src.resolve())
    except OSError:
        shutil.copy2(src, dest)


def _validate_upload_size(path: Path, max_upload_mb: int) -> None:
    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > max_upload_mb:
        size_gb = size_mb / 1024
        limit_gb = max_upload_mb / 1024
        raise ValueError(
            f"{path.name} is {size_mb:.2f}MB ({size_gb:.2f}GB), exceeds MAX_UPLOAD_MB limit of "
            f"{max_upload_mb}MB ({limit_gb:.2f}GB)"
        )


def ingest_uploads(
    workflow_json_path: Path,
    workflow_zip_path: Path,
    job_paths: JobPaths,
    max_upload_mb: int,
) -> dict:
    if workflow_json_path.suffix.lower() != ".json":
        raise ValueError("workflow_json file must have .json extension")
    if workflow_zip_path.suffix.lower() != ".zip":
        raise ValueError("workflow_zip file must have .zip extension")

    _validate_upload_size(workflow_json_path, max_upload_mb)
    _validate_upload_size(workflow_zip_path, max_upload_mb)

    job_paths.workflow_uploaded.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(workflow_json_path, job_paths.workflow_uploaded)
    _place_bundle_zip_in_job(workflow_zip_path, job_paths.zip_uploaded)

    with job_paths.workflow_uploaded.open("r", encoding="utf-8") as f:
        workflow = json.load(f)
    if not isinstance(workflow, dict):
        raise ValueError("workflow.json must be a JSON object")

    secure_unzip(job_paths.zip_uploaded, job_paths.workflow_dir)
    return workflow


def copy_work_files_to_input(
    workflow_dir: Path,
    input_dir: Path,
    *,
    skip_names: frozenset[str] | None = None,
) -> None:
    """Copy bundle-provided input assets into job input/ without pulling in models/.

    If the bundle has ``work/input/``, files are copied **preserving paths** under that tree
    (e.g. ``input/3d/mesh.glb`` → ``job/input/3d/mesh.glb``). Root-level bundle files (not under
    ``input/``) are still copied flat into ``input/`` when there is no ``input/`` directory — except
    ``models/`` and names in ``skip_names`` (uploaded JSON/ZIP/CSV), which are never copied.
    """
    input_dir.mkdir(parents=True, exist_ok=True)
    if not workflow_dir.is_dir():
        return
    skip = skip_names or frozenset()
    bundle_input_dir = workflow_dir / "input"
    if bundle_input_dir.is_dir():
        for p in bundle_input_dir.rglob("*"):
            if p.is_file():
                if _is_skipped_bundle_readme(p.name):
                    continue
                rel = p.relative_to(bundle_input_dir)
                dest = input_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
        return

    for p in workflow_dir.iterdir():
        if p.name == "models":
            continue
        if p.is_file():
            if p.name in skip:
                continue
            if _is_skipped_bundle_readme(p.name):
                continue
            dest = input_dir / p.name
            shutil.copy2(p, dest)


def cleanup_empty_dirs_under(root: Path) -> None:
    """Remove empty directories under ``root`` (deepest first). ``root`` itself is never removed.

    Repeats until stable so nested empty trees (e.g. ComfyUI's ``output/3d/``) are removed even
    when a single pass sees stale directory listings.
    """
    if not root.is_dir():
        return
    root_res = root.resolve()
    changed = True
    while changed:
        changed = False
        dirs = [p for p in root.rglob("*") if p.is_dir()]
        for path in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
            if path.resolve() == root_res:
                continue
            try:
                if next(path.iterdir(), None) is None:
                    path.rmdir()
                    changed = True
            except OSError:
                pass


def resolve_job_models_dir(workflow_dir: Path) -> Path:
    models_dir = (workflow_dir / "models").resolve()
    if not models_dir.is_dir():
        raise FileNotFoundError(
            "Workflow bundle must contain a models/ directory under the extracted job workflow area: "
            f"{models_dir}"
        )
    return models_dir


def _zip_corrupt_message(zip_path: Path, member_name: str | None, exc: BaseException) -> ValueError:
    hint = (
        f" ({member_name!r})" if member_name else ""
    )
    return ValueError(
        f"Workflow bundle zip is unreadable or failed CRC during extract{hint} from {zip_path}: {exc}. "
        "Re-copy the zip, or rebuild with comfyui_runner/scripts/build_local_workflow_bundles.py "
        "if the archive was truncated or corrupted."
    )


def secure_unzip(zip_path: Path, dest_dir: Path) -> None:
    try:
        zip_ref = zipfile.ZipFile(zip_path, "r")
    except zipfile.BadZipFile as exc:
        raise _zip_corrupt_message(zip_path, None, exc) from exc
    try:
        with zip_ref:
            for member in zip_ref.infolist():
                target = (dest_dir / member.filename).resolve()
                if not str(target).startswith(str(dest_dir.resolve())):
                    raise ValueError(f"Blocked zip-slip path: {member.filename}")
                rel_name = member.filename.rstrip("/").split("/")[-1] if member.filename else ""
                if member.is_dir():
                    if _is_skipped_bundle_readme(rel_name):
                        continue
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    if _is_skipped_bundle_readme(Path(member.filename).name):
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        with zip_ref.open(member, "r") as source, target.open("wb") as out:
                            shutil.copyfileobj(source, out)
                    except zipfile.BadZipFile as exc:
                        raise _zip_corrupt_message(zip_path, member.filename, exc) from exc
    except zipfile.BadZipFile as exc:
        raise _zip_corrupt_message(zip_path, None, exc) from exc
    cleanup_empty_dirs_under(dest_dir)


def write_meta(meta_path: Path, status: JobStatus) -> None:
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    with meta_path.open("w", encoding="utf-8") as f:
        json.dump(status.to_dict(), f, indent=2)


def read_meta(meta_path: Path) -> dict:
    if not meta_path.exists():
        raise FileNotFoundError(f"meta.json not found: {meta_path}")
    with meta_path.open("r", encoding="utf-8") as f:
        return json.load(f)
