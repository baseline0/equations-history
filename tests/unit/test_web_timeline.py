"""Run the browser-independent timeline and chart tests with Node's built-in runner."""

import shutil
import subprocess

import pytest

from equations_history.constants import REPO_ROOT


def test_web_timeline_and_charts() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the JavaScript unit tests")
    result = subprocess.run(
        [node, "--test", "tests/unit/web_timeline.test.cjs"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
