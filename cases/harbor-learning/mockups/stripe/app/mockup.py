import os
from pathlib import Path
from typing import Any

import yaml

MOCKUP_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = MOCKUP_ROOT / "data_schema"


def load_manifest() -> dict[str, Any]:
    return yaml.safe_load((MOCKUP_ROOT / "mockup.yaml").read_text())


def load_version() -> str:
    version_file = MOCKUP_ROOT / "VERSION"
    return version_file.read_text().splitlines()[0] if version_file.exists() else "unversioned"


def data_dir_from_env() -> Path:
    return Path(os.environ.get("MOCKUP_DATA_DIR", "/data"))
