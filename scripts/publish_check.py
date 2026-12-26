"""Verify that pages/ is ready to publish before pushing.

Read-only check: confirms BUILD.json exists and is a deployable (non-preview) build,
every listed record has its rendered index.html, and pages/ has no uncommitted git changes.

Usage:
    uv run python scripts/publish_check.py --pages-dir pages
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import typer

app = typer.Typer(add_completion=False, help="Check that pages/ is a committed, deployable build ready to publish.")


@app.command()
def check(
    pages_dir: Path = typer.Option(..., "--pages-dir", help="Path to the built formula pages directory."),
) -> None:
    """Verify BUILD.json, record pages, and clean git status for pages_dir."""
    build_file = pages_dir / "BUILD.json"
    if not build_file.is_file():
        typer.echo(f"FAIL {build_file} is missing; run just pages-build", err=True)
        raise typer.Exit(code=1)

    build = json.loads(build_file.read_text(encoding="utf-8"))
    if build["preview"] is not False:
        typer.echo(f"FAIL {pages_dir}/ is a preview build, not deployable", err=True)
        raise typer.Exit(code=1)

    records: list[str] = build["records"]
    missing = [record for record in records if not (pages_dir / record / "index.html").is_file()]
    if missing:
        typer.echo(f"FAIL no page for {missing}", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"OK deployable build with {len(records)} record(s): {', '.join(records)}")

    status = subprocess.run(
        ["git", "status", "--porcelain", "--", str(pages_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    if status.stdout.strip():
        typer.echo(f"FAIL {pages_dir}/ has uncommitted changes; commit them before pushing", err=True)
        raise typer.Exit(code=1)

    typer.echo(
        f"OK {pages_dir}/ is committed. Next: push, set Pages source to GitHub Actions, then start the workflow."
    )


if __name__ == "__main__":
    app()
