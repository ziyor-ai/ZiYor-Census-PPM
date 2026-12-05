"""Assemble the scored decoder ZIP for ZiYor Census PPM v1.0.0."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
VENDOR = "https://mattmahoney.net/dc/durilca4_decoder.zip"


def build(vendor_data):
    output = io.BytesIO()
    with ZipFile(output, "w") as dest:
        def add(name, data):
            entry = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            dest.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)

        with ZipFile(io.BytesIO(vendor_data)) as vendor:
            for name in ("UnDur.exe", "EnWiki.dur"):
                add(name, vendor.read(name))
        for name in ("codec.cpp", "columns.py", "decode.py", "header_predict.py",
                     "header_split.py", "native_comments.cpp"):
            add(name, (ROOT / name).read_bytes())
        with ZipFile(ROOT / "neif2-source.zip") as neif:
            for name in neif.namelist():
                add(name, neif.read(name))
        for name in ("prepare.py", "restore.py", "revision.py", "wiki.py"):
            add(name, (ROOT / name).read_bytes())
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path, help="local copy of durilca4_decoder.zip")
    parser.add_argument("--output", type=Path, default=ROOT / "decoder.zip")
    args = parser.parse_args()
    if args.vendor:
        vendor_data = args.vendor.read_bytes()
    else:
        with urlopen(VENDOR, timeout=60) as response:
            vendor_data = response.read()
    data = build(vendor_data)
    digest = hashlib.sha256(data).hexdigest()
    score = json.loads((ROOT / "score.json").read_text())
    if len(data) != score["decoder"] or digest != score["decoder_sha256"]:
        raise ValueError(f"Decoder ZIP differs from reference: {len(data)} bytes, SHA-256 {digest}")
    args.output.write_bytes(data)
    print(f"{args.output}: {len(data)} bytes, SHA-256 {digest}")


if __name__ == "__main__":
    main()
