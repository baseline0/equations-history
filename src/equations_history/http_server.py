"""HTTP/MCP service for equations-history.

Exposes the fleet Layer-2 shape: liveness/readiness probes, a bearer-protected Streamable HTTP
/mcp endpoint, and two small REST reads for record bundles and crosswalks. All data is snapshot-backed;
this process never fetches from the network.
"""

from __future__ import annotations

import contextlib
import hmac
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated, Any, cast

import typer
import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from mcp.server.transport_security import TransportSecuritySettings

from equations_history.formula_catalog import CatalogError
from equations_history.mcp_server import build_server
from equations_history.record_bundle import build_bundle
from equations_history.settings import Settings

PROBE_PATHS: frozenset[str] = frozenset({"/health", "/healthz", "/ready", "/readyz"})
SERVICE_NAME = "equations-history"


class AuthConfigError(ValueError):
    """An authentication source is configured but cannot be read or understood."""


def _auth_table(source: str, text: str) -> dict[str, dict[str, Any]]:
    """Parse a fleet key table. A malformed source is an error, never silently "no authentication"."""
    try:
        parsed = json.loads(text)
    except ValueError as error:
        raise AuthConfigError(f"{source}: not valid JSON: {error}") from error
    if not isinstance(parsed, dict):
        raise AuthConfigError(f"{source}: expected a JSON object mapping tokens to entries")
    # Only object entries are kept: a malformed entry can never be trusted, and dropping it
    # makes its token unknown (401) instead of crashing the request path.
    return {token: spec for token, spec in parsed.items() if isinstance(spec, dict)}


def load_fleet_auth_table(settings: Settings | None = None) -> dict[str, dict[str, Any]]:
    """The FLEET_API_KEYS table from the environment, or from FLEET_API_KEYS_FILE.

    A source that is set but unreadable or malformed raises AuthConfigError: a broken key
    table must never quietly disable authentication.
    """
    cfg = settings or Settings.from_env()
    if cfg.fleet_api_keys:
        return _auth_table("FLEET_API_KEYS", cfg.fleet_api_keys)
    if cfg.fleet_api_keys_file:
        try:
            text = Path(cfg.fleet_api_keys_file).read_text(encoding="utf-8")
        except OSError as error:
            raise AuthConfigError(f"FLEET_API_KEYS_FILE {cfg.fleet_api_keys_file}: cannot read: {error}") from error
        return _auth_table(f"FLEET_API_KEYS_FILE {cfg.fleet_api_keys_file}", text)
    return {}


def _token_matches(token: str, candidate: str) -> bool:
    """Constant-time token comparison on bytes, so a non-ASCII token is a mismatch, not a TypeError."""
    return hmac.compare_digest(token.encode("utf-8"), candidate.encode("utf-8"))


def check_authorization(auth_header: str) -> tuple[int | None, str]:
    """Check a Bearer token against the fleet key table. Returns (None, "") when authorized."""
    cfg = Settings.from_env()
    fleet_key = cfg.fleet_api_key
    service_key = cfg.service_api_key
    try:
        auth_table = load_fleet_auth_table(cfg)
    except AuthConfigError as error:
        return status.HTTP_503_SERVICE_UNAVAILABLE, f"Service unavailable: authentication is misconfigured ({error})"
    if not fleet_key and not service_key and not auth_table:
        if cfg.require_auth:
            return status.HTTP_503_SERVICE_UNAVAILABLE, "Service unavailable: no authentication is configured"
        return None, ""
    if not auth_header.startswith("Bearer ") or not auth_header[7:].strip():
        return status.HTTP_401_UNAUTHORIZED, "Unauthorized: missing or malformed Bearer token"
    token = auth_header[7:].strip()
    if fleet_key and _token_matches(token, fleet_key):
        return None, ""
    if service_key and _token_matches(token, service_key):
        return None, ""
    for key, spec in auth_table.items():
        if _token_matches(token, key):
            allowed = spec.get("allowed_tools", ["*"])
            if not isinstance(allowed, list) or not all(isinstance(name, str) for name in allowed):
                return status.HTTP_403_FORBIDDEN, "Forbidden: this token's allowed_tools entry is malformed"
            if "*" not in allowed and SERVICE_NAME not in allowed:
                return status.HTTP_403_FORBIDDEN, f"Forbidden: token not authorized for {SERVICE_NAME}"
            return None, ""
    return status.HTTP_401_UNAUTHORIZED, "Unauthorized: invalid Bearer token"


def create_app() -> FastAPI:
    """Build the FastAPI app with probes, protected MCP endpoint and record REST reads."""
    server = build_server()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        session_manager = cast(Any, server._lowlevel_server)._session_manager
        async with session_manager.run():
            yield

    app = FastAPI(
        title=SERVICE_NAME,
        description="Traceable equation narratives, formula records and provenance snapshots",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def enforce_auth(request: Request, call_next: Any) -> Response:
        if request.url.path in PROBE_PATHS:
            return cast(Response, await call_next(request))
        error_code, detail = check_authorization(request.headers.get("authorization", ""))
        if error_code is not None:
            headers = {"WWW-Authenticate": 'Bearer error="invalid_token"'} if error_code == 401 else None
            return JSONResponse(status_code=error_code, content={"detail": detail}, headers=headers)
        return cast(Response, await call_next(request))

    @app.get("/health")
    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "alive", "service": SERVICE_NAME}

    @app.get("/ready")
    @app.get("/readyz")
    def ready(response: Response) -> dict[str, Any]:
        try:
            build_bundle("michaelis-menten")
        except (CatalogError, OSError) as error:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "not_ready", "error": str(error)}
        return {"status": "ready", "service": SERVICE_NAME}

    @app.get("/api/records/{record_id}")
    def api_record(record_id: str) -> dict[str, Any]:
        try:
            return build_bundle(record_id)
        except CatalogError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error

    @app.get("/api/records/{record_id}/crosswalk")
    def api_crosswalk(record_id: str) -> dict[str, Any]:
        try:
            return cast(dict[str, Any], build_bundle(record_id)["identity"])
        except CatalogError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error

    security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    streamable_app = server.streamable_http_app(
        streamable_http_path="/mcp",
        transport_security=security,
        host="0.0.0.0",
    )
    for route in streamable_app.routes:
        app.routes.append(route)
    return app


app = create_app()


def start_server(host: str = "0.0.0.0", port: int = 8080) -> None:
    """Start the Streamable HTTP MCP service on the fleet's standard port."""
    uvicorn.run(create_app(), host=host, port=port, log_level="info")


cli_app = typer.Typer(help="HTTP and MCP server for equations-history", add_completion=False)


@cli_app.command()
def serve(
    host: Annotated[
        str, typer.Option("--host", help="Host interface to bind to")
    ] = "0.0.0.0",  # typer-explicit: allow-optional: standard binding interface
    port: Annotated[
        int, typer.Option("--port", help="Port to listen on")
    ] = 8080,  # typer-explicit: allow-optional: default fleet port for tool services
) -> None:
    """Serve the HTTP and Streamable HTTP MCP server until terminated."""
    start_server(host=host, port=port)


def main() -> None:
    """Console script entry point."""
    cli_app()


if __name__ == "__main__":
    main()
