from pathlib import Path
from zipfile import ZipFile, ZipInfo

Path("build").mkdir(exist_ok=True)
for file in sorted(Path("src").glob("*.py")):
    with ZipFile(f"build/{file.stem}.zip", "w") as archive:
        entry = ZipInfo(file.name)
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, file.read_bytes().replace(b"\r\n", b"\n"))
