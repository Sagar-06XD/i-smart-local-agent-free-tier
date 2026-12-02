"""
Optional AI dependency split checks.

Run from the repository root:
    python3 backend/tests/test_optional_ai_dependencies.py

The test has two parts:

1. Static checks: the default install (requirements.txt + Dockerfile) must not
   pull the sentence-transformers / PyTorch / CUDA stack, and the Render example
   must use a single worker.
2. Behavioural checks: ``app.modules.ai.local_nlp`` and the LocalAI router must
   import and work when ``sentence_transformers`` is unavailable. The import is
   blocked with a meta-path finder so the check also holds on a machine that has
   the optional package installed.

No network request, database connection, server start or backend/.env read is
performed. ``APP_ENV=production`` is set only while importing app modules so the
development-only ``.env`` default writer stays a no-op; production validation
still runs at real startup, not at import.
"""

import asyncio
import importlib
import importlib.abc
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
RESULTS = []

HEAVY_PACKAGES = (
    "sentence-transformers",
    "sentence_transformers",
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "scikit-learn",
    "scipy",
    "numpy",
)


def check(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append(bool(condition))
    label = "[PASS] " if condition else "[FAIL] "
    print(label + name + ("" if condition else " — " + detail))


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def requirement_lines(text: str):
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            yield stripped


def test_core_requirements_exclude_heavy_ai() -> None:
    text = read("backend/requirements.txt")
    lines = list(requirement_lines(text))
    lowered = "\n".join(lines).lower()
    pulled = [package for package in HEAVY_PACKAGES if package in lowered]
    check(
        "core requirements.txt installs no heavy AI package",
        not pulled,
        "found: " + ", ".join(pulled),
    )
    check(
        "core requirements.txt points to the optional AI file",
        "requirements-ai.txt" in text,
    )


def test_optional_ai_file_is_complete() -> None:
    path = ROOT / "backend" / "requirements-ai.txt"
    check("optional requirements-ai.txt exists", path.is_file())
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    lines = list(requirement_lines(text))
    check(
        "optional file installs sentence-transformers",
        any(line.startswith("sentence-transformers") for line in lines),
        str(lines),
    )
    check(
        "optional file also installs the core runtime",
        any(line == "-r requirements.txt" for line in lines),
        str(lines),
    )
    check(
        "optional file documents the transitive torch stack",
        "torch" in text.lower() and "cuda" in text.lower(),
    )


def test_default_docker_build_excludes_optional_ai() -> None:
    dockerfile = read("Dockerfile")
    instructions = "\n".join(
        line for line in dockerfile.splitlines() if not line.strip().startswith("#")
    )
    check(
        "Dockerfile installs core requirements with constraints",
        "-r requirements.txt -c constraints-python3.11.txt" in dockerfile,
    )
    check(
        "Dockerfile never installs or copies the optional AI requirements file",
        "requirements-ai.txt" not in instructions,
        "Dockerfile must not install the PyTorch stack",
    )
    check(
        "Dockerfile install command does not name a heavy AI package",
        not any(package in instructions.lower() for package in HEAVY_PACKAGES),
    )


def test_render_worker_count_example() -> None:
    text = read("deploy/staging.env.example")
    values = {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key, value = stripped.split("=", 1)
            values[key.strip()] = value.strip().strip('"\'')
    check(
        "staging example uses one uvicorn worker on Render Free",
        values.get("WEB_CONCURRENCY") == "1",
        "WEB_CONCURRENCY=" + repr(values.get("WEB_CONCURRENCY")),
    )


class _BlockSentenceTransformers(importlib.abc.MetaPathFinder):
    """Make ``sentence_transformers`` look absent even if it is installed."""

    def find_spec(self, fullname, path=None, target=None):
        if fullname == "sentence_transformers" or fullname.startswith(
            "sentence_transformers."
        ):
            raise ModuleNotFoundError("blocked by test_optional_ai_dependencies")
        return None


def _purge_sentence_transformers() -> None:
    for name in list(sys.modules):
        if name == "sentence_transformers" or name.startswith("sentence_transformers."):
            del sys.modules[name]


def test_local_nlp_without_sentence_transformers() -> None:
    blocker = _BlockSentenceTransformers()
    previous_env = {key: os.environ.get(key) for key in ("APP_ENV", "SQL_DATABASE_URL", "SEED_DEMO_DATA")}
    temp_dir = tempfile.mkdtemp(prefix="smartagent-optional-ai-")
    added_path = str(BACKEND)
    inserted_path = added_path not in sys.path

    try:
        # Production avoids the development-only backend/.env default writer.
        os.environ["APP_ENV"] = "production"
        os.environ["SQL_DATABASE_URL"] = "sqlite+aiosqlite:///" + str(
            Path(temp_dir) / "test.db"
        )
        os.environ["SEED_DEMO_DATA"] = "false"
        if inserted_path:
            sys.path.insert(0, added_path)

        _purge_sentence_transformers()
        sys.meta_path.insert(0, blocker)
        for name in ("app.modules.ai.local_nlp", "app.modules.ai.router"):
            if name in sys.modules:
                del sys.modules[name]

        local_nlp = importlib.import_module("app.modules.ai.local_nlp")
        check(
            "local_nlp reports sentence-transformers unavailable",
            local_nlp.sentence_transformers_available() is False,
        )
        check(
            "sentence_transformers was not imported",
            "sentence_transformers" not in sys.modules,
        )

        classified = local_nlp.classify("There is a big pothole on the main road.")
        check(
            "local NLP classifies an English civic report",
            classified.get("category") == "potholes"
            and classified.get("source") == "local_nlp",
            str(classified),
        )

        hindi = local_nlp.classify("मुख्य सड़क पर बड़ा गड्ढा है")
        check(
            "local NLP classifies a Hindi civic report",
            hindi.get("category") == "potholes",
            str(hindi),
        )

        reply = local_nlp.generate_reply("garbage is piling up near the market", "en")
        check(
            "local NLP generates a fallback reply",
            bool(reply.get("reply")) and reply.get("category") == "garbage",
            str(reply)[:200],
        )

        matches = local_nlp.find_duplicates(
            "Pothole on main road",
            "There is a big pothole on the main road",
            23.2599,
            77.4126,
            [
                {
                    "title": "Pothole on main road",
                    "description": "Big pothole near the main road",
                    "lat": 23.2599,
                    "lng": 77.4126,
                    "category": "potholes",
                }
            ],
            radius_m=500,
        )
        check(
            "local NLP duplicate scoring works without embeddings",
            isinstance(matches, list) and len(matches) == 1,
            repr(matches)[:200],
        )

        router = importlib.import_module("app.modules.ai.router")
        status = asyncio.run(router.ai_status())
        check(
            "LocalAI status reports local fallback and no embeddings",
            status.local_nlp is True and status.sentence_transformers is False,
            repr(status),
        )
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)
        if inserted_path and added_path in sys.path:
            sys.path.remove(added_path)
        for name in ("app.modules.ai.local_nlp", "app.modules.ai.router"):
            sys.modules.pop(name, None)
        _purge_sentence_transformers()
        for key, value in previous_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(temp_dir, ignore_errors=True)


def main() -> int:
    print("== Optional AI dependency split ==")
    test_core_requirements_exclude_heavy_ai()
    test_optional_ai_file_is_complete()
    test_default_docker_build_excludes_optional_ai()
    test_render_worker_count_example()
    test_local_nlp_without_sentence_transformers()

    passed = sum(RESULTS)
    print("\n{}/{} checks passed".format(passed, len(RESULTS)))
    return 0 if RESULTS and all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
