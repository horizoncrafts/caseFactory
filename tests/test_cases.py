import os
import shutil
from pathlib import Path

import yaml

from scripts.check_references import check_references
from scripts.case_factory import check_layout

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "cases/_template"


def test_cases():
    if target := os.environ.get("CASE_DIR"):
        check_layout(Path(target))
        return
    for case in TEMPLATE.parent.iterdir():
        if case.is_dir() and case != TEMPLATE and not case.name.startswith("."):
            check_layout(case)


def test_populate_template(tmp_path):
    case = tmp_path / "replace-me"
    shutil.copytree(TEMPLATE, case)
    compose = yaml.safe_load((case / "compose.yaml").read_text())
    assert compose["services"] == {}
    check_references(case)
    example = ROOT / "library/_template"
    shutil.copytree(example, case / "mockups/example",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".venv"))
    shutil.copytree(example / "templates", case / "data/example")
    compose["services"]["example"] = {
        "build": "./mockups/example",
        "ports": ["127.0.0.1:8100:8000"],
        "volumes": ["./data/example:/data:ro"],
    }
    (case / "compose.yaml").write_text(yaml.safe_dump(compose))
    check_layout(case)
