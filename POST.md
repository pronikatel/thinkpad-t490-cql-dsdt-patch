# ThinkPad T490: persistent ACPI DSDT patch to disable CQL / Lap Mode reporting

I tested a persistent ACPI DSDT override on a Lenovo ThinkPad T490 running Ubuntu Linux.

## What this does

On this specific DSDT, two `DYTC(0x001F1001)` calls in ACPI method `_Q3C` enable the CQL function. I changed both calls to `DYTC(0x000F1001)`, which disables that DYTC function, then updated the ACPI OEM Revision and checksum.

This suppresses the Lap Mode indication exposed through the DYTC interface to Linux. It does **not** establish that the physical G-sensor is powered off.

## Tested configuration and exact DSDT identity

- Laptop: Lenovo ThinkPad T490
- OS: Ubuntu Linux
- Tested kernel: `7.0.0-44-generic`
- ACPI DSDT OEM ID: `LENOVO`
- ACPI OEM Table ID: `CFL     `
- Original OEM Revision: `0x20170001`
- Patched OEM Revision: `0x20170002`
- DSDT size: `163324` bytes

Exact original DSDT SHA-256:

`e8eb20b5b0957089ad8ee76d39398ae1b4e8e17c7926aa9a4a3b4d451fc333c2`

Exact patched DSDT SHA-256:

`e4c3121e01cececb7976bd027abb1cfe72e20f521fb6bb3c2bb9f4bd8281c35d`

The included patcher refuses to run unless the complete input SHA-256 and expected ACPI byte patterns match this exact original DSDT. A matching model name alone is not enough.

## Before/after measurements

Before the patch:

| Position | `dytc_lapmode` | `DYTC(0x02)` |
|---|---:|---|
| Desk | `0` | `0x20017d01` |
| Lap | `1` | `0x2003f101` |

After the DSDT override and reboot:

| Position | `dytc_lapmode` | `DYTC(0x02)` |
|---|---:|---|
| Desk | `0` | `0x20017d01` |
| Lap | `0` | `0x20017d01` |

The kernel log confirmed that the modified DSDT was loaded from the initrd.

## Relation to existing reports

The runtime command `DYTC(0x000F1001)` had already been mentioned in a public community discussion, including a report of testing it on a ThinkPad T490 20N2 in January 2024. This post does not claim the command itself is new. It documents a persistent DSDT-override implementation for this exact DSDT fingerprint, with reproducible checks and before/after observations.

## Thermal warning

Lenovo documents CQL as part of its thermal-management strategy. When the system detects lap use and surface temperature approaches or exceeds the relevant limit, CQL can reduce CPU/GPU power and increase fan speed. Disabling it removes this additional lap-oriented response. An external cooling stand does not guarantee safe surface temperatures.

This modification has only been tested on the exact DSDT identified above. Do not apply the prebuilt AML or attempt to adapt the patch to another firmware without independently examining and validating that DSDT. Keep an unmodified boot entry and a recovery path.

The patch kit contains a strict-match patcher and documentation; it does not include a complete system initrd or kernel image.

## Update: NVIDIA GPU Target Temperature investigation (December 2026)

Further investigation revealed that the NVIDIA GeForce MX250 Target Temperature depends on the power profile active when the NVIDIA driver is initialized.

Observed results on the tested ThinkPad T490:

| Power profile | Target Temperature |
| --- | --- |
| `power-saver` | `57°C` |
| `balanced` | `57°C` |
| `performance` | `75°C` |

Changing the power profile while the NVIDIA driver is loaded does not change the reported target. Unloading and reloading the NVIDIA kernel modules causes the driver to query the ACPI interface again and retrieve the current value.

A `bpftrace` investigation captured the NVIDIA ACPI request to `PEGP._DSM` through the `NVPS` handler:

- UUID: `a3132d01-8cda-49ba-a52e-bc9d46df6b81`
- Function: `42` (`0x2A`)
- Query subtype: `2`
- Returned buffer byte at offset `0x08`: `0x4B` (75 decimal)

This confirms that ACPI returned a value of 75 to the NVIDIA driver during the captured request.

**Important clarification:** No direct causal relationship has been established between the CQL DSDT patch described above and the NVIDIA Target Temperature behavior. These are separate findings from the same investigation.

Detailed findings: https://github.com/pronikatel/thinkpad-t490-cql-dsdt-patch/blob/main/README.md
