"""Environment checks for the Harbor 0.25.x + Docker toolchain (skipped when unavailable)."""
import shutil
import subprocess

import pytest


@pytest.mark.harbor
@pytest.mark.skipif(shutil.which("harbor") is None, reason="Harbor CLI not installed")
def test_harbor_cli_is_0_25():
    out = subprocess.run(["harbor", "--version"], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0
    assert "0.25" in (out.stdout + out.stderr)


@pytest.mark.docker
@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker not installed")
def test_docker_daemon_reachable():
    out = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
