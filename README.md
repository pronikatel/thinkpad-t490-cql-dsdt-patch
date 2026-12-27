# ThinkPad T490 — ACPI DSDT CQL-off patch (strict-match patch kit)

This is a narrowly targeted, reproducible patch for one exact DSDT image
collected from a Lenovo ThinkPad T490. It is **not a universal ThinkPad patch**.

## What it changes

The patch changes two DYTC calls in ACPI method `_Q3C`:

- `DYTC(0x001F1001)` → `DYTC(0x000F1001)`
- `DYTC(0x001F1001)` → `DYTC(0x000F1001)`

It also increments the ACPI OEM Revision and recalculates the ACPI checksum.
The resulting AML is the same size as the original.

The patcher checks the complete SHA-256 of the input DSDT, its ACPI identity,
the original OEM Revision, and both command byte sequences. It then verifies
the SHA-256 of the output. If any check fails, it refuses to write an output.

## Exact tested DSDT fingerprint

| Property | Value |
|---|---|
| ACPI table | `DSDT` |
| OEM ID | `LENOVO` |
| OEM Table ID | `CFL     ` |
| Original OEM Revision | `0x20170001` |
| Patched OEM Revision | `0x20170002` |
| DSDT size | `163324` bytes |
| Original DSDT SHA-256 | `e8eb20b5b0957089ad8ee76d39398ae1b4e8e17c7926aa9a4a3b4d451fc333c2` |
| Patched DSDT SHA-256 | `e4c3121e01cececb7976bd027abb1cfe72e20f521fb6bb3c2bb9f4bd8281c35d` |

The patcher intentionally accepts **only** the exact original SHA-256 above.
A matching laptop model name is not sufficient. Different BIOS versions or
system-board variants may have different DSDT contents.

## Test environment

- Laptop: Lenovo ThinkPad T490
- OS: Ubuntu Linux
- Tested kernel: `7.0.0-44-generic`
- ACPI override: modified DSDT supplied from an initrd CPIO archive
- Lenovo DSDT identification: `LENOVO CFL`

The kernel log on the tested system confirmed the override was loaded from the
initrd and reported OEM Revision `20170002`.

## Background and investigation

This project originated during an investigation of GPU performance degradation on a Lenovo ThinkPad T490 equipped with an NVIDIA GeForce MX250.

### Initial GPU symptoms

The investigation began after the NVIDIA GeForce MX250 started reporting a GPU Target Temperature of 57°C. GPU clock reductions were observed during operation, resulting in degraded graphics performance.

The reported Target Temperature was later found to depend on the power profile active when the NVIDIA driver was initialized.

Repeated tests established the following relationship:

| Power profile at NVIDIA initialization | Reported Target Temperature |
| --- | --- |
| `power-saver` | `57°C` |
| `balanced` | `57°C` |
| `performance` | `75°C` |

Changing the power profile while the NVIDIA driver was already loaded did not change the reported target temperature. The new value appeared after unloading and reloading the NVIDIA kernel modules.

This behavior was reproduced on the tested system with NVIDIA driver `580.196.07`.

### ACPI investigation

The DSDT defines a Lenovo DYTC method that selects a GPU target temperature through the `SCPF` and `NVST` methods. The selected value is written to the EC variable `GPTL`.

The NVIDIA ACPI interface can retrieve this value through the `PEGP._DSM` method and its `NVPS` handler.

A kernel-level `bpftrace` investigation captured an NVIDIA ACPI request with the following parameters:

- UUID: `a3132d01-8cda-49ba-a52e-bc9d46df6b81`
- Function: `42` (`0x2A`)
- Query subtype: `2`

The corresponding ACPI response contained a 36-byte buffer. The byte at offset `0x08` was `0x4B`, which is decimal `75`.

This directly confirms that, during this captured request, the ACPI interface returned a target temperature value of 75°C to the NVIDIA driver.

### Scope and causal relationship

The DSDT patch documented in this repository changes two CQL-related DYTC commands in ACPI method `_Q3C`. Testing confirmed that the observed lap-mode DYTC state change no longer occurred after applying the patch.

However, the investigation has not established that the CQL patch causes the NVIDIA Target Temperature behavior. The power-profile dependency and the ACPI response described above were identified separately.

The patch does not modify NVIDIA GPU temperature limits directly. No claim is made that it fixes GPU frequency reductions or changes the GPU thermal target.

The GPU performance investigation and the ACPI/CQL findings are related parts of the same troubleshooting process, but a direct causal relationship between them has not been demonstrated.

## Observed test results

Before the patch:

| Position | `dytc_lapmode` | `DYTC(0x02)` |
|---|---:|---|
| On a desk | `0` | `0x20017d01` |
| On a lap | `1` | `0x2003f101` |

After the patch and reboot:

| Position | `dytc_lapmode` | `DYTC(0x02)` |
|---|---:|---|
| On a desk | `0` | `0x20017d01` |
| On a lap | `0` | `0x20017d01` |

These are observations from one machine and one firmware image. They do not
prove that the physical G-sensor is powered off. The patch changes the ACPI/DYTC
commands and the lap-mode indication exposed through this interface.

## How to use the patcher

1. Boot the unmodified/original DSDT configuration.

2. Extract the active DSDT to a file, for example:

   ```bash
   sudo cat /sys/firmware/acpi/tables/DSDT > original-dsdt.aml
   ```

   Do not extract from a boot that is already using an overridden DSDT.

3. Check its hash:

   ```bash
   sha256sum original-dsdt.aml
   ```

   It must exactly match the original SHA-256 in the table above.

4. Run the patcher:

   ```bash
   python3 patch_dsdt.py original-dsdt.aml dsdt-cql-off.aml
   ```

5. Verify the output:

   ```bash
   sha256sum dsdt-cql-off.aml
   ```

   It must match the patched SHA-256 in the table above.

The patcher does not install the resulting AML or modify the initrd/GRUB.
The ACPI override installation procedure is distribution- and bootloader-specific.
Keep a working unmodified boot entry and a recovery path before attempting an
override.

## Related prior work

The runtime command `DYTC(0x000F1001)` (disable CQL) had already been mentioned
in a public community discussion, including a report of testing it on a
ThinkPad T490 20N2 in January 2024. This patch kit does not claim that the
disable command itself is new. Its contribution is a persistent DSDT-override
implementation for the exact DSDT fingerprint above, with a strict-match
patcher and documented before/after measurements.

A related Ask Ubuntu discussion describes similar lap-detection/performance
problems on other ThinkPad models. Neither prior report means this DSDT patch
is compatible with those other models.

## Important thermal warning

Lenovo documents Cool Quiet on Lap (CQL) as part of its thermal-management
strategy. It uses G-sensor information to identify lap use and can reduce
CPU/GPU power and increase fan speed when surface temperature approaches or
exceeds the relevant limit.

Disabling CQL can therefore remove this additional lap-oriented thermal
response. An external cooling stand does not by itself prove that skin-contact
temperature limits will remain safe. Use this modification only after
understanding the trade-off and monitoring system temperatures and stability.

This patch does not claim to disable the physical motion sensor, and it should
not be represented as doing so.

## Files

- `patch_dsdt.py` — strict-match binary patcher.
- `README.md` — this document.
- `SHA256SUMS` — checksums for the files in this patch kit.
- POST.md — ready-to-publish forum announcement.
## References

- Lenovo, *ThinkPad Thermal Performance Overview* (Cool Quiet on Lap):
  https://pcsupport.lenovo.com/us/en/solutions/ht512798
- Linux `thinkpad_acpi` source: the DYTC lap-mode interface reads bit 17 of
  the `DYTC(0x02)` response:
  https://code.googlesource.com/linux/torvalds/linux/+/dfc53baae3c6a165a35735b789e3e083786271d6/drivers/platform/x86/thinkpad_acpi.c
