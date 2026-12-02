"""Write the OpenAPI document that the frontend generates its API types from."""

import json
import sys
from pathlib import Path
from typing import Any

from .app import create_app
from .service import PurifierService
from .vesync import PurifierCloud

OPENAPI_FILE = Path(__file__).parents[2] / "openapi.json"


def document() -> str:
    # The schema only reads the routes, so the service is never started.
    app = create_app(PurifierService(PurifierCloud("UTC"), Path()))
    schema: dict[str, Any] = app.openapi()
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def main() -> None:
    OPENAPI_FILE.write_text(document(), encoding="utf-8", newline="\n")
    sys.stdout.write(f"Wrote {OPENAPI_FILE}\n")


if __name__ == "__main__":
    main()
