import json
from pathlib import Path

from local_rag_core.schemas import PackManifest


def load_manifest(manifest_path: Path) -> PackManifest:
    """Loads and validates a PackManifest from a JSON file path."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest file not found at: {manifest_path}")
    
    with open(manifest_path, encoding="utf-8") as f:
        data = json.load(f)
    
    return PackManifest.model_validate(data)
