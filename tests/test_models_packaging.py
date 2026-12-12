"""The built package: the manifest of the supported models ships in it."""

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from agent_pfc.core.models.packaged import load_packaged_manifest

ROOT = Path(__file__).parent.parent
MANIFEST = "agent_pfc/core/models/manifest.toml"
# Loads the manifest from whatever agent_pfc is first on the path, and says which.
LOAD = """
import agent_pfc
from agent_pfc.core.models.packaged import load_packaged_manifest

print(agent_pfc.__file__)
print(list(load_packaged_manifest()._pins.values()))
"""


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The wheel of this checkout, built with no network.

    Skips when the build cannot run here; a build that runs and fails is a fault.
    """
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("the uv command, which builds the wheel, is not found")
    out = tmp_path_factory.mktemp("wheel")
    command = [uv, "build", "--wheel", "--offline", "--out-dir", str(out), str(ROOT)]
    built = subprocess.run(command, capture_output=True, text=True, timeout=300)
    if built.returncode != 0 and "network was disabled" in built.stderr:
        pytest.skip("uv build needs a build backend that its cache does not hold")
    assert built.returncode == 0, built.stderr
    (only,) = out.glob("*.whl")
    return only


def test_a_built_wheel_holds_manifest_toml_and_the_manifest_loads_from_it(
    wheel: Path, tmp_path: Path
) -> None:
    with zipfile.ZipFile(wheel) as archive:
        assert MANIFEST in archive.namelist(), f"{MANIFEST} is not in the wheel"
        assert archive.read(MANIFEST) == (ROOT / "src" / MANIFEST).read_bytes()
        archive.extractall(tmp_path)
    loaded = subprocess.run(
        [sys.executable, "-c", LOAD],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert loaded.returncode == 0, loaded.stderr
    imported, pins = loaded.stdout.splitlines()
    # The unpacked wheel, not this checkout.
    assert Path(imported).resolve().is_relative_to(tmp_path.resolve())
    assert pins == str(list(load_packaged_manifest()._pins.values()))
