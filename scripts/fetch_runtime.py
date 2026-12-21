import hashlib
import io
import shutil
import struct
import sys
import tomllib
import urllib.request
import zipfile
from pathlib import Path

from sigstore.models import Bundle
from sigstore.verify import Verifier
from sigstore.verify.policy import Identity

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / "src" / "nls_runtime_nxc" / "runtime"


def download(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def trim_stdlib(data, keep):
    """
    Copy the kept entries of the stdlib zip byte for byte, compressed data included, in upstream order.
    Record layouts: https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT sections 4.3.7, 4.3.12 and 4.3.16
    """
    count, offset = struct.unpack_from("<H4xL", data, len(data) - 12)
    body, central, found = bytearray(), bytearray(), set()
    for _ in range(count):
        size, name_len, extra_len, comment_len, local = struct.unpack_from("<L4x3H8xL", data, offset + 20)
        record = data[offset:offset + 46 + name_len + extra_len + comment_len]
        offset += len(record)
        if (name := record[46:46 + name_len].decode()) in keep:
            local_name_len, local_extra_len = struct.unpack_from("<2H", data, local + 26)
            central += record[:42] + struct.pack("<L", len(body)) + record[46:]
            body += data[local:local + 30 + local_name_len + local_extra_len + size]
            found.add(name)
    if missing := keep - found:
        sys.exit(f"Stdlib entries missing upstream: {', '.join(sorted(missing))}")
    return bytes(body + central + struct.pack("<4s4H2LH", b"PK\x05\x06", 0, 0, len(found), len(found), len(central), len(body), 0))


def main():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"].partition(".post")[0]
    pins = tomllib.loads((ROOT / "runtime.toml").read_text())
    url = f"https://www.python.org/ftp/python/{version}/python-{version}-embed-amd64.zip"
    print(f"Downloading {url}")
    data = download(url)
    Verifier.production().verify_artifact(data, Bundle.from_json(download(f"{url}.sigstore")), Identity(identity=pins["sigstore-identity"], issuer=pins["sigstore-issuer"]))
    print(f"Sigstore bundle verified for {pins['sigstore-identity']}")

    stdlib_zip = "python{}{}.zip".format(*version.split(".")[:2])
    with zipfile.ZipFile(io.BytesIO(data)) as embed:
        files = {name: trim_stdlib(embed.read(name), set(pins["stdlib"])) if name == stdlib_zip else embed.read(name) for name in pins["files"]}
        license_text = embed.read("LICENSE.txt")
    # Report every new hash at once, the Sigstore check above vouches for them
    checks = [(url.rsplit("/", 1)[1], data, pins["sha256"]), ("LICENSE.txt", license_text, pins["license-sha256"])]
    checks += [(name, content, pins["files"][name]) for name, content in files.items()]
    if wrong := [f"{name}: {sha256(content)}" for name, content, pinned in checks if sha256(content) != pinned]:
        sys.exit("SHA-256 differs from runtime.toml:\n" + "\n".join(wrong))

    shutil.rmtree(RUNTIME_DIR, ignore_errors=True)
    RUNTIME_DIR.mkdir()
    for name, content in files.items():
        (RUNTIME_DIR / name).write_bytes(content)
    (ROOT / "LICENSE-PYTHON.txt").write_bytes(license_text)
    print(f"Wrote {len(files)} files to {RUNTIME_DIR} and LICENSE-PYTHON.txt")


if __name__ == "__main__":
    main()
