"""Le contrat d'API publie pour le front (docs/openapi.json) doit rester a jour."""

import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]


def test_openapi_json_matches_routes():
    result = subprocess.run(
        [sys.executable, str(BACKEND / "scripts" / "export_openapi.py"), "--check"],
        capture_output=True,
        text=True,
        cwd=BACKEND,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
