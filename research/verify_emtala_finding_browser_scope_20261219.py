"""Read-only check of the known partial #793 Chromium artifact."""
import hashlib
import pathlib
import struct
import sys
import zipfile

path = pathlib.Path(sys.argv[1])
with path.open("rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
assert digest == "20ddd514b1eb39b88f0e52bbccf8ff03833a6008fa255c9e82a490a7327a5856"
widths = (390, 768, 1024, 1440, 1920, 2560, 3440)
milestones = ("emtala-exact-event", "emtala-unmatched", "emtala-ambiguous",
              "emtala-missing", "hpt-dossier")
with zipfile.ZipFile(path) as artifact:
    names = artifact.namelist()
    assert len(names) == len(set(names)) == 1882
    assert not any(n.endswith("/report.json") or n == "report.json" for n in names)
    files = [(width, suffix) for width in widths for suffix in milestones]
    files += [(width, "emtala-exact-readable-finding") for width in widths[:2]]
    for width, suffix in files:
        name = f"{width}-{suffix}.png"
        contents = artifact.read(name)
        assert contents[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", name
        assert struct.unpack(">I", contents[16:20])[0] == width, name
        print(name, hashlib.sha256(contents).hexdigest())
print(f"Verified {len(files)} candidate milestones; no whole-suite report present.")
