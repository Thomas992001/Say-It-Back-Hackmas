"""Rebuild just the Python sources used by the browser. Run check_demo.py afterward."""
import hashlib
import json
from pathlib import Path
import zipfile

base = Path(__file__).resolve().parents[1]
doc = base / "docs"
manifest = doc / "runtime" / "distribution.json"
meta = json.loads(manifest.read_bytes())
with zipfile.ZipFile(doc / "core.zip", "w") as out:
    for file in meta["core"]:
        content = (base / file).read_bytes()
        meta["core"][file] = hashlib.sha256(content).hexdigest()
        out.writestr(zipfile.ZipInfo(file, (2026, 12, 30, 0, 0, 0)), content, compress_type=zipfile.ZIP_DEFLATED)
manifest.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8", newline="\n")
