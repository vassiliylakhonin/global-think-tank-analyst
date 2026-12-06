"""Reproduce the locked G.17 cell selection experiment without network access."""

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
FROZEN = HERE / "frozen"
BASE_STUDY = HERE.parent / "fed-g17-transfer"
DEVELOPMENT_SOURCES = BASE_STUDY / "frozen/gold/raw"
MAX_BYTES = 2_000_000


def unpack(source: Path, destination: Path):
    destination.mkdir(parents=True, exist_ok=True)
    for path in source.glob("*.htm.gz"):
        with gzip.open(path, "rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError(f"capture exceeds the replay limit: {path.name}")
        (destination / path.with_suffix("").name).write_bytes(data)


def verify():
    metadata = json.loads((FROZEN / "run/metadata.json").read_text(encoding="utf-8"))
    with TemporaryDirectory(prefix="gtta-g17-selection-") as temp:
        root = Path(temp)
        support = root / "support"
        support.mkdir()
        shutil.copyfile(HERE / "selector.py", root / "selector.py")
        shutil.copyfile(BASE_STUDY / "archive.py", support / "archive.py")
        shutil.copyfile(HERE.parent / "public-documents/run-llama.py", support / "run-llama.py")

        for split, folder, captures in (
            ("development", "dev", DEVELOPMENT_SOURCES),
            ("holdout", "gold", FROZEN / "gold/raw"),
        ):
            source_dir = root / folder
            unpack(captures, source_dir / "raw")
            reference = source_dir / "reference.json"
            shutil.copyfile(FROZEN / folder / "reference.json", reference)
            archived = FROZEN / "run" / split
            run = root / "run" / split
            command = (sys.executable, str(root / "selector.py"))
            subprocess.run((*command, "prepare", str(reference), str(run)), check=True, cwd=root)
            for name in ("commitment.json", "requests.jsonl"):
                if (run / name).read_bytes() != (archived / name).read_bytes():
                    raise ValueError(f"{split}: regenerated {name} differs from the archived version")
            responses = (archived / "responses.jsonl").read_bytes()
            if hashlib.sha256(responses).hexdigest() != metadata[f"{split}_responses_sha256"]:
                raise ValueError(f"{split}: model response digest mismatch")
            (run / "responses.jsonl").write_bytes(responses)
            subprocess.run((*command, "score", str(reference), str(run)), check=True, cwd=root)
            if (run / "report.json").read_bytes() != (archived / "report.json").read_bytes():
                raise ValueError(f"{split}: reproduced report differs from the archived version")

    print("PASS — 12 development cases and 12 evaluation cases across three cell selection paths.")


if __name__ == "__main__":
    verify()
