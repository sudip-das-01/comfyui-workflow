from __future__ import annotations

import uuid
import zipfile
from pathlib import Path


def parse_input_file_args(items: list[str]) -> dict[str, Path]:
    parsed: dict[str, Path] = {}
    for item in items:
        target_name, sep, source_path = item.partition("=")
        if not sep or not target_name.strip() or not source_path.strip():
            raise ValueError(
                "Each --input-file must use the form expected_name=/absolute/or/relative/path"
            )
        name = target_name.strip()
        if "/" in name or "\\" in name or Path(name).name != name:
            raise ValueError(
                f"Invalid input target name {name!r}; use only the bare filename expected by the workflow"
            )
        src = Path(source_path.strip()).expanduser().resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Input file not found: {src}")
        parsed[name] = src
    return parsed


def build_cli_override_zip(
    base_zip_path: Path,
    input_files: dict[str, Path],
    *,
    out_dir: Path,
) -> Path:
    if not base_zip_path.is_file():
        raise FileNotFoundError(f"Workflow zip not found: {base_zip_path}")

    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{base_zip_path.stem}.cli-inputs.{uuid.uuid4().hex[:10]}.zip"

    skip_names = set()
    for name in input_files:
        skip_names.add(name)
        skip_names.add(f"input/{name}")

    with zipfile.ZipFile(base_zip_path, "r") as src_zip, zipfile.ZipFile(
        out_path, "w", zipfile.ZIP_DEFLATED
    ) as out_zip:
        for member in src_zip.infolist():
            if member.is_dir() or member.filename in skip_names:
                continue
            out_zip.writestr(member, src_zip.read(member.filename))

        for name, src_path in sorted(input_files.items()):
            out_zip.write(src_path, arcname=f"input/{name}")

    return out_path
