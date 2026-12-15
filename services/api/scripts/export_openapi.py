r"""Write the OpenAPI schema to openapi.json. The web app generates its types from it.

Usage (from services/api): .venv\Scripts\python -m scripts.export_openapi
"""

import json
from pathlib import Path

from app.main import create_app

OUTPUT = Path(__file__).resolve().parents[1] / "openapi.json"


def main() -> None:
    schema = create_app().openapi()
    OUTPUT.write_text(
        json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Wrote {OUTPUT.name}")


if __name__ == "__main__":
    main()
