# nls-runtime-nxc

The Windows x64 embeddable Python runtime that [NetExec](https://github.com/Pennyw0rth/NetExec) uploads to a target for the `nlsdump` method of `--sam` and `--lsa`. It is maintained by Pennyw0rth for NetExec. It is not a general-purpose Python distribution.

The package holds no code to run on the host. It installs the same way on Linux, macOS and Windows, and only gives the path of the runtime files.

## Install

```bash
pip install nls-runtime-nxc
```

Python 3.11 or later.

## Usage

```python
from nls_runtime_nxc import PYTHON_VERSION, RUNTIME_DIR

for path in RUNTIME_DIR.iterdir():
    print(path.name, path.stat().st_size)
```

| Name | Description |
|---|---|
| `RUNTIME_DIR` | The directory that holds the runtime files, from `importlib.resources.files()`. It is a `pathlib.Path` for an installed wheel. |
| `PYTHON_VERSION` | The embedded Python version, for example `"3.12.8"`. |

PyInstaller does not collect these files on its own. Add `"nls_runtime_nxc"` to `hiddenimports` when the package is imported from a file that PyInstaller does not analyze. Add the files explicitly to `datas` with `(str(nls_runtime_nxc.RUNTIME_DIR), "nls_runtime_nxc/runtime")`. Do not use `collect_data_files("nls_runtime_nxc")`: on a Windows build host it leaves out `_ctypes.pyd`, because PyInstaller skips the host's extension suffixes.

## Contents

`RUNTIME_DIR` holds 8 files from the official `python-3.12.8-embed-amd64.zip`:

| File | Size |
|---|---|
| `python.exe` | 104,952 |
| `python3.dll` | 70,512 |
| `python312.dll` | 6,921,072 |
| `python312.zip` | 550,892 |
| `python312._pth` | 80 |
| `_ctypes.pyd` | 127,208 |
| `libffi-8.dll` | 39,696 |
| `vcruntime140.dll` | 120,400 |

Seven files are byte-identical to the upstream ones. `python312.zip` keeps 181 of the 599 entries of the upstream standard library zip, the `stdlib` list in `runtime.toml`. Their records, compressed data included, are copied byte for byte and in upstream order. The other files of the embeddable zip, such as `pythonw.exe`, `libcrypto-3.dll` and the other `.pyd` modules, are left out.

## Provenance

The runtime files are not in git. `scripts/fetch_runtime.py` writes them, and the CI build job runs it before `uv build`. `publish.yml` publishes that job's artifact once the tests pass on Linux, Windows and macOS. The script:

1. downloads `python-<version>-embed-amd64.zip` and its Sigstore bundle from `https://www.python.org/ftp/python/<version>/`;
2. verifies the bundle against the release manager identity in `runtime.toml`, as described on [python.org](https://www.python.org/downloads/metadata/sigstore/);
3. checks the zip, every runtime file and `LICENSE.txt` against the SHA-256 values in `runtime.toml`;
4. writes the files to `src/nls_runtime_nxc/runtime/` and the upstream `LICENSE.txt` to `LICENSE-PYTHON.txt`.

The executables and DLLs keep their upstream Authenticode signatures: Python Software Foundation for the Python files, Microsoft for `vcruntime140.dll`. The build backend is pinned with hashes in `build-constraints.txt`. The build uses the commit time as `SOURCE_DATE_EPOCH`, so rebuilding a release commit gives the same wheel and sdist. Releases are uploaded with PyPI Trusted Publishing, so the PyPI provenance names this repository and the `publish.yml` workflow.

## Versions

The package version is the embedded Python version, for example `3.12.8`. Changing the Python version means a new release. A fix to the packaging alone gets a post release, for example `3.12.8.post1`.

Python 3.12.10 is the last 3.12 release with Windows binaries. Later 3.12 releases are source-only.

## Changing the Python version

1. Set the new version in `pyproject.toml` (`version`) and `src/nls_runtime_nxc/embed.py` (`PYTHON_VERSION`), then run `uv lock`.
2. For another minor version:
   - rename the versioned files in `runtime.toml` (`python3XY.dll`, `python3XY.zip`, `python3XY._pth`);
   - set `sigstore-identity` and `sigstore-issuer` from the python.org Sigstore page;
   - rebuild the `stdlib` list from what the NetExec payload imports on that version. The script only reports entries that no longer exist upstream. For example, `ctypes` imports `sysconfig` from 3.13 on.
3. Run `uv run --only-group fetch python scripts/fetch_runtime.py`. It checks the Sigstore bundle first, then lists every SHA-256 that differs from `runtime.toml`. Copy these values into `runtime.toml` and run the script again.
4. Update the version and the table under Contents in this README.
5. Build and test as below. Then test the NetExec `nlsdump` method with the new runtime before you publish a release.

## Development

```bash
uv run --only-group fetch python scripts/fetch_runtime.py
uv build --clear --build-constraints build-constraints.txt --require-hashes
uv run --with dist/*.whl pytest
uv run ruff check .
```

The project is not installed in its own environment (`package = false`): the tests run against the built wheel. They check that the wheel and the sdist hold exactly the expected files with the SHA-256 values of `runtime.toml`, and that the installed package finds them.

## License

- The package code (`__init__.py`, `embed.py`, the scripts and the tests) is under BSD-2-Clause, see the `LICENSE` file.
- The Python runtime files come from the CPython project and are under the Python Software Foundation License Version 2. Some include third-party code under other licenses, for example libffi (MIT).
- `vcruntime140.dll` is Microsoft's Visual C++ runtime, unchanged from the official embeddable zip. Microsoft Distributable Code is also linked into every `.exe`, `.dll` and `.pyd`. Its redistribution conditions are in the section "Additional Conditions for this Windows binary build" of `LICENSE-PYTHON.txt`.
- `LICENSE-PYTHON.txt` is the upstream `LICENSE.txt` of the embeddable zip. It ships in the sdist and in the wheel's `.dist-info/licenses/`.
- The license expression of the package is `BSD-2-Clause AND PSF-2.0 AND MIT AND LicenseRef-Microsoft-Distributable-Code`.
