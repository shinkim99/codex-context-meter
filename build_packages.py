"""Assemble two stand-alone Agent Skill ZIP files from the shared meter."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parent
SKILLS = ("codex-context-meter", "claude-context-meter")
SHARED_FILES = ("meter_panel.py", "meter_popup.py", "meter.html", "meter.js")


def write_entry(archive, path, archive_path):
    entry = ZipInfo(archive_path)
    entry.create_system = 3
    entry.compress_type = ZIP_DEFLATED
    entry.external_attr = 0o644 << 16
    archive.writestr(entry, path.read_bytes())


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    files = []
    for name in SKILLS:
        path = output / f"{name}.zip"
        source = ROOT / "skills" / name
        with ZipFile(path, "w") as archive:
            for item in sorted(source.rglob("*")):
                if item.suffix in (".py", ".ps1", ".md", ".yaml"):
                    write_entry(archive, item, f"{name}/{item.relative_to(source).as_posix()}")
            for filename in SHARED_FILES:
                write_entry(archive, ROOT / "shared" / filename, f"{name}/scripts/{filename}")
            write_entry(archive, ROOT / "LICENSE", f"{name}/LICENSE")
        files.append(path)
    checksums = [f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in files]
    (output / "SHA256SUMS.txt").write_text("".join(checksums), encoding="ascii")
    return files


if __name__ == "__main__":
    for package in build(ROOT / "dist"):
        print(package)
