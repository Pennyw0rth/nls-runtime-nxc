import hashlib
import tarfile
import tomllib
import zipfile
from importlib.metadata import version
from pathlib import Path

from nls_runtime_nxc import PYTHON_VERSION, RUNTIME_DIR

ROOT = Path(__file__).resolve().parents[1]
PINS = tomllib.loads((ROOT / "runtime.toml").read_text())
VERSION = version("nls-runtime-nxc")
RUNTIME = {f"nls_runtime_nxc/runtime/{name}": digest for name, digest in PINS["files"].items()}
CODE = {f"nls_runtime_nxc/{path.name}": path.read_bytes() for path in (ROOT / "src" / "nls_runtime_nxc").glob("*.py")}
DIST_INFO = ("METADATA", "WHEEL", "RECORD", "licenses/LICENSE", "licenses/LICENSE-PYTHON.txt")
SDIST = ("PKG-INFO", "pyproject.toml", "README.md", "LICENSE", "LICENSE-PYTHON.txt", "runtime.toml", "scripts/fetch_runtime.py")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def dist_file(pattern):
    found = list((ROOT / "dist").glob(pattern))
    assert len(found) == 1, f"expected one dist/{pattern}, found {found}"
    return found[0]


def test_version():
    assert VERSION.partition(".post")[0] == PYTHON_VERSION
    assert "python{}{}.dll".format(*PYTHON_VERSION.split(".")[:2]) in PINS["files"]


def test_installed_runtime():
    assert isinstance(RUNTIME_DIR, Path)
    assert not RUNTIME_DIR.is_relative_to(ROOT / "src"), "run the tests against the installed wheel"
    assert {path.name: sha256(path.read_bytes()) for path in RUNTIME_DIR.iterdir()} == PINS["files"]


def test_wheel():
    wheel = dist_file("*.whl")
    assert wheel.name == f"nls_runtime_nxc-{VERSION}-py3-none-any.whl"
    dist_info = f"nls_runtime_nxc-{VERSION}.dist-info"
    with zipfile.ZipFile(wheel) as z:
        assert set(z.namelist()) == {*CODE, *RUNTIME, *(f"{dist_info}/{name}" for name in DIST_INFO)}
        assert {name: sha256(z.read(name)) for name in RUNTIME} == RUNTIME
        assert {name: z.read(name) for name in CODE} == CODE
        assert sha256(z.read(f"{dist_info}/licenses/LICENSE-PYTHON.txt")) == PINS["license-sha256"]


def test_sdist():
    with tarfile.open(dist_file("*.tar.gz")) as tar:
        members = {member.name.split("/", 1)[1]: member for member in tar.getmembers() if member.isfile()}
        assert set(members) == {*SDIST, *(f"src/{name}" for name in (*CODE, *RUNTIME))}
        assert {name: sha256(tar.extractfile(members[f"src/{name}"]).read()) for name in RUNTIME} == RUNTIME
        assert sha256(tar.extractfile(members["LICENSE-PYTHON.txt"]).read()) == PINS["license-sha256"]
