#!/usr/bin/env python
"""Exporte le contrat d'API (``docs/openapi.json``) pour l'equipe front.

Le front peut ainsi generer son client type sans lancer ce serveur, par exemple :

    npx openapi-typescript ../backend/docs/openapi.json -o src/app/api/schema.d.ts

Executer depuis ``backend/`` :

    python scripts/export_openapi.py          # ecrit le fichier
    python scripts/export_openapi.py --check  # echoue si le fichier est perime

Le test ``tests/regression/test_openapi_export.py`` lance ``--check`` : le contrat
publie ne peut donc pas diverger des routes.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
# Valeurs neutres : le contrat ne doit dependre ni du poste ni d'un secret.
os.environ.setdefault("SECRET_KEY", "export-openapi")
os.environ["FRONTEND_DIST_DIR"] = ""
logging.disable(logging.WARNING)

from server import create_app

TARGET = BACKEND / "docs" / "openapi.json"


def render() -> str:
    """Contrat OpenAPI de l'application, en JSON stable (cles triees)."""
    spec = create_app().openapi()
    return json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> int:
    content = render()
    if "--check" in sys.argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != content:
            print("docs/openapi.json est périmé : relancez scripts/export_openapi.py")
            return 1
        return 0
    TARGET.write_text(content, encoding="utf-8")
    print(f"Écrit : {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
