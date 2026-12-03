# GRG4361 WAN Setting Tool V1.1.8

## Safe two-stage workflow

WAN setting: scan MAC + GPON SN; Read & Compare also checks **actual DUT identity** from `status.asp` and `gpon.asp`; Apply re-reads identity immediately before any WAN POST. Device mismatch or read failure always blocks writing. Already-configured devices are not written again. Production mode also blocks repeat setting in the same Batch; Engineering retest requires typing `RETEST` and may not bypass an already-configured device.

After external Run-In and physical Restore Default: relaunch tool in the **same Batch**, rescan MAC + GPON SN and select `Verify Default Settings`. The actual device identity is verified prior to reset attestation and again prior to recording 57-field Golden results.

All records under EXE-side `records`, including batch-specific workbooks. Golden must be independently confirmed against genuine factory defaults. This tool does not perform reset or Run-In.

## Release status

Python tests and static packaging checks are documented in VERIFICATION.md. Windows GitHub Actions EXE build and real DUT validation must be verified on site.
