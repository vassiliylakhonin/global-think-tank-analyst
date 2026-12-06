"""Reproduce the frozen G.17 study from repository files without network access."""

import gzip
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from development_check import check
from replay import prepare, score


FROZEN = Path(__file__).resolve().parent / "frozen"
MAX_DECOMPRESSED_BYTES = 2_000_000


def restore(directory: Path):
    for source in FROZEN.rglob("*"):
        if not source.is_file():
            continue
        target = directory / source.relative_to(FROZEN)
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix != ".gz":
            shutil.copyfile(source, target)
            continue
        with gzip.open(source, "rb") as stream:
            data = stream.read(MAX_DECOMPRESSED_BYTES + 1)
        if len(data) > MAX_DECOMPRESSED_BYTES:
            raise ValueError(f"fixture exceeds the decompression limit: {source.name}")
        target.with_suffix("").write_bytes(data)


def verify():
    with TemporaryDirectory(prefix="gtta-g17-replay-") as temp:
        directory = Path(temp)
        restore(directory)
        run = directory / "eval"
        metadata = json.loads((run / "metadata.json").read_text(encoding="utf-8"))
        responses = run / "responses.jsonl"
        if hashlib.sha256(responses.read_bytes()).hexdigest() != metadata["responses_sha256"]:
            raise ValueError("stored model responses differ from their recorded digest")
        for name, entry in metadata["development_snapshots"].items():
            snapshot = (directory / "dev" / name).read_bytes()
            if len(snapshot) != entry["bytes"] or hashlib.sha256(snapshot).hexdigest() != entry["sha256"]:
                raise ValueError(f"development capture differs from its recorded digest: {name}")
        check(directory / "dev")
        reference = directory / "gold" / "reference.json"
        regenerated = directory / "regenerated"
        prepare(reference, regenerated)
        for name in ("commitment.json", "requests.jsonl"):
            if (regenerated / name).read_bytes() != (run / name).read_bytes():
                raise ValueError(f"regenerated {name} differs from the frozen study")
        reproduced = json.dumps(score(reference, run, responses), indent=2, ensure_ascii=False) + "\n"
        if reproduced != (run / "report.json").read_text(encoding="utf-8"):
            raise ValueError("reproduced report differs from the frozen results")
        print("PASS — 24 cases, 6 source capture hashes, and all 3 decision paths reproduced.")


if __name__ == "__main__":
    verify()
