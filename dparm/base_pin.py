"""Pin the base model by content, once.

    python -m dparm.base_pin --base-snapshot <dir of revision 607a30d7...>

Writes configs/base_snapshot.json (tracked): the hashes of the files that loading reads
(weights, configuration, tokenizer). The trainer and the evaluation of `B` refuse a snapshot
with another fingerprint. A revision that only appears in a path is not evidence of the
weights. The pin is trust on first use: compare the printed model.safetensors hash once with
an independent record of the GPT-2 weights.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from dparm.common import BASE_SNAPSHOT_REVISION, STUDY_ID, base_fingerprint, base_pin_path, write_json


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-snapshot", required=True, type=Path)
    args = ap.parse_args()
    if BASE_SNAPSHOT_REVISION not in str(args.base_snapshot):
        ap.error(f"base snapshot must be revision {BASE_SNAPSHOT_REVISION}")
    out = base_pin_path()
    if out.exists():
        raise SystemExit(f"Refusing to overwrite {out}")
    fingerprint = base_fingerprint(args.base_snapshot)
    pin = {"study_id": STUDY_ID, "revision": BASE_SNAPSHOT_REVISION, "sha256": fingerprint["sha256"],
           "files": fingerprint["files"]}
    write_json(pin, out)
    print(json.dumps(pin, indent=1))


if __name__ == "__main__":
    main()
