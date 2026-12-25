#!/usr/bin/env python3
"""Apply the ThinkPad T490 CQL-off DSDT patch to one exact known DSDT image.

The script deliberately refuses any input that does not match the SHA-256
fingerprint and ACPI byte patterns from the tested machine.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

SOURCE_SHA256 = "e8eb20b5b0957089ad8ee76d39398ae1b4e8e17c7926aa9a4a3b4d451fc333c2"
PATCHED_SHA256 = "e4c3121e01cececb7976bd027abb1cfe72e20f521fb6bb3c2bb9f4bd8281c35d"

EXPECTED_SIZE = 163324
OEM_ID = b"LENOVO"
OEM_TABLE_ID = b"CFL     "
ORIGINAL_OEM_REVISION = 0x20170001
PATCHED_OEM_REVISION = 0x20170002

# Exact AML byte patterns observed at the two _Q3C call sites.
OLD_DYTC_CALL = b"DYTC\x0c\x01\x10\x1f\x00"
NEW_DYTC_CALL = b"DYTC\x0c\x01\x10\x0f\x00"
DYTC_CALL_OFFSETS = (0x23A04, 0x23A96)
CHECKSUM_OFFSET = 0x09
OEM_REVISION_OFFSET = 0x18


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fail(message: str) -> "NoReturn":
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Patch the exact tested ThinkPad T490 DSDT to disable CQL."
    )
    parser.add_argument("input_aml", type=Path, help="original DSDT AML file")
    parser.add_argument("output_aml", type=Path, help="path for patched DSDT AML")
    args = parser.parse_args()

    if not args.input_aml.is_file():
        fail(f"input file not found: {args.input_aml}")
    if args.output_aml.exists():
        fail(f"output already exists; refusing to overwrite: {args.output_aml}")

    original = args.input_aml.read_bytes()

    actual_hash = sha256(original)
    if actual_hash != SOURCE_SHA256:
        fail(
            "input SHA-256 does not match the tested original DSDT. "
            "No changes were made. Do not bypass this check or use this patch "
            "on a different BIOS/DSDT."
        )

    if len(original) != EXPECTED_SIZE:
        fail(f"unexpected DSDT size: {len(original)} bytes")

    if original[0:4] != b"DSDT":
        fail("ACPI table signature is not DSDT")
    if original[10:16] != OEM_ID:
        fail("unexpected OEM ID")
    if original[16:24] != OEM_TABLE_ID:
        fail("unexpected OEM Table ID")
    revision = int.from_bytes(
        original[OEM_REVISION_OFFSET:OEM_REVISION_OFFSET + 4], "little"
    )
    if revision != ORIGINAL_OEM_REVISION:
        fail(f"unexpected OEM Revision: 0x{revision:08X}")

    patched = bytearray(original)

    for offset in DYTC_CALL_OFFSETS:
        actual = bytes(patched[offset:offset + len(OLD_DYTC_CALL)])
        if actual != OLD_DYTC_CALL:
            fail(f"expected DYTC command bytes not found at offset 0x{offset:X}")
        patched[offset:offset + len(OLD_DYTC_CALL)] = NEW_DYTC_CALL

    patched[OEM_REVISION_OFFSET:OEM_REVISION_OFFSET + 4] = (
        PATCHED_OEM_REVISION.to_bytes(4, "little")
    )

    # Recalculate the ACPI table checksum (header byte 9).
    patched[CHECKSUM_OFFSET] = 0
    patched[CHECKSUM_OFFSET] = (-sum(patched)) & 0xFF

    if sum(patched) & 0xFF:
        fail("internal error: resulting ACPI checksum is invalid")

    result_hash = sha256(bytes(patched))
    if result_hash != PATCHED_SHA256:
        fail(
            "generated output hash differs from the known tested patch. "
            "No output file was written."
        )

    args.output_aml.parent.mkdir(parents=True, exist_ok=True)
    args.output_aml.write_bytes(patched)

    print("Patch applied successfully.")
    print(f"Input SHA-256 : {actual_hash}")
    print(f"Output SHA-256: {result_hash}")
    print(f"Output file   : {args.output_aml}")
    print("ACPI checksum : valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
