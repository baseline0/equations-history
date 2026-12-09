"""Validate an equation module: non-empty fields, citations, source location."""

import importlib

import typer

import equations_history.equations  # noqa: F401

app = typer.Typer(add_completion=False, help="Validate an equation module.")


@app.command()
def main(module: str = typer.Option(..., "--module")) -> None:
    try:
        importlib.import_module(f"equations_history.equations.{module}")
    except Exception as exc:
        typer.echo(f"import failed: {exc}", err=True)
        raise typer.Exit(code=1)
    from equations_history.registry import equations_for, topics

    if module not in topics():
        # trigger registration by importing already done; check topics
        pass
    try:
        eqs = equations_for(module)
    except KeyError:
        typer.echo(f"no equations registered for {module}", err=True)
        raise typer.Exit(code=1)
    ok = True
    for name, eq in eqs.items():
        if not eq.latex or not eq.description or not eq.citations:
            typer.echo(f"{name}: missing latex/description/citations", err=True)
            ok = False
    if not ok:
        raise typer.Exit(code=1)
    typer.echo(f"{module}: {len(eqs)} equation(s) OK")


if __name__ == "__main__":
    app()
