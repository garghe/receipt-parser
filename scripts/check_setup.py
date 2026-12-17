#!/usr/bin/env python3
"""Check that this machine can actually read a receipt.

Run this before anything else. It answers the three questions that account for
nearly every failure: are the Python dependencies installed, is LM Studio
running, and is the configured model one it is actually serving?
"""
import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

# Names that signal a vision-capable model. A text-only model loads fine in
# LM Studio and then refuses the image, which is a confusing way to fail.
VISION_HINTS = (
    "vl", "vision", "llava", "gemma", "minicpm", "moondream", "pixtral",
    "internvl", "cogvlm", "phi-3.5-vision", "phi-4-multimodal", "idefics",
    "qwen2-vl", "qwen2.5-vl", "smolvlm", "molmo", "janus", "ovis",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    report: dict = {"ok": False, "problems": [], "warnings": []}

    try:
        from app import extractor  # noqa: PLC0415 - import here so we can report the failure
        from app.config import settings
    except ModuleNotFoundError as exc:
        report["problems"].append(
            f"Python dependencies are missing ({exc.name}). Run ./run.sh, or: "
            f"python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
        )
        return _finish(report, args.json)

    report["interpreter"] = sys.executable
    report["endpoint"] = settings.lmstudio_base_url
    report["configured_model"] = settings.lmstudio_model
    report["database"] = str(settings.database_path)

    try:
        available = extractor.list_models(settings.lmstudio_base_url, settings.lmstudio_api_key)
    except extractor.ExtractionError as exc:
        report["problems"].append(str(exc))
        return _finish(report, args.json)

    report["available_models"] = available

    if not available:
        report["problems"].append(
            "LM Studio is running but serving no models. Load a vision model in it."
        )
        return _finish(report, args.json)

    if settings.lmstudio_model not in available:
        report["problems"].append(
            f"The configured model {settings.lmstudio_model!r} is not being served. "
            f"Set LMSTUDIO_MODEL in .env to one of: {', '.join(available)}"
        )
        return _finish(report, args.json)

    if not _looks_like_vision(settings.lmstudio_model):
        report["warnings"].append(
            f"{settings.lmstudio_model!r} does not look like a vision model. If extraction "
            "fails with a complaint about the image, load a vision model instead."
        )

    report["ok"] = True
    return _finish(report, args.json)


def _looks_like_vision(model: str) -> bool:
    name = model.lower()
    return any(hint in name for hint in VISION_HINTS)


def _finish(report: dict, as_json: bool) -> int:
    if as_json:
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1

    if report.get("endpoint"):
        print(f"LM Studio endpoint : {report['endpoint']}")
        print(f"Configured model   : {report['configured_model']}")
        print(f"Database           : {report['database']}")
    if report.get("available_models"):
        print(f"Models being served: {', '.join(report['available_models'])}")
    print()

    for warning in report["warnings"]:
        print(f"WARNING: {warning}")
    for problem in report["problems"]:
        print(f"PROBLEM: {problem}")

    if report["ok"]:
        print("Ready to read receipts." if not report["warnings"] else "Ready, with the warning above.")
        return 0
    print("\nSee references/lmstudio-setup.md for how to fix this.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
