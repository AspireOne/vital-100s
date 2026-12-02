"""FastAPI application."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from .api import levoit_error_handler, router
from .errors import LevoitError
from .service import PurifierService

API_PREFIX = "/api"
TITLE = "Levoit"


def create_app(service: PurifierService) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        await service.start()
        yield
        await service.stop()

    app = FastAPI(
        title=TITLE,
        version=version("levoit"),
        lifespan=lifespan,
        # Function names make readable operation IDs in the generated client.
        generate_unique_id_function=lambda route: route.name,
    )
    app.state.service = service
    app.include_router(router, prefix=API_PREFIX)
    app.add_exception_handler(LevoitError, levoit_error_handler)

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            schema = get_openapi(
                title=app.title,
                version=app.version,
                routes=app.routes,
            )
            _drop_generated_titles(schema)
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = openapi
    return app


def _drop_generated_titles(schema: dict[str, Any]) -> None:
    """Remove titles derived from Python names, which repeat schema and field names."""
    for component in schema.get("components", {}).get("schemas", {}).values():
        component.pop("title", None)
        for field in component.get("properties", {}).values():
            field.pop("title", None)
    for path in schema.get("paths", {}).values():
        for operation in path.values():
            for parameter in operation.get("parameters", []):
                parameter.get("schema", {}).pop("title", None)
