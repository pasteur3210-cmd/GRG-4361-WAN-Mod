# GRG-4361u WAN Setting Tool V1.1.7

Windows 11 / Python 3.11 / GitHub Actions / PyInstaller. A single EXE writes records to the `records` folder next to the EXE. Run-In is handled independently by V3600GS Tool and is **not** an input to, or gate for, this application.

## Two independent launches

1. **WAN Setting:** Create New Batch, enter expected DUT quantity (1–10), scan MAC + GPON SN, assign WAN IP .121–.130, Read & Compare, Apply & Verify (19 target checks). Every successful APPLY registers the DUT as `WAN=OK, Reset=PENDING, Default=PENDING, Final=HOLD`.
2. Close the WAN Tool. Perform Run-In with the separately managed V3600GS Tool. Run-In result and logs remain in that tool; there is no Run-In import/attestation in this application.
3. Perform physical Restore Default on each DUT, wait for reboot.
4. **Default Verification:** Reopen the WAN Tool in the **same EXE folder** and **same active batch**. Scan MAC and GPON SN and select `4. Verify Default Settings`. The confirmation records Reset action; the tool reads the three WAN interfaces and compares 57 fields to the Golden. It records each attempt, including failures, in the same XLSX.
5. **Batch Completion Dashboard:** All expected DUTs must be registered. Each DUT requires WAN OK + Reset YES + Default PASS. An independent QA reviewer records `Batch Completion Check`. The batch completion record is `batch_close.json` (name preserved for backward compatibility); no Run-In checks are involved.

## Audit and safety

- Factory Golden is supplied as a captured reference and requires site engineering approval before use as an official factory-default specification. Automatic verification never itself performs a reset.
- New WAN APPLY for the same DUT invalidates previous Reset and Default status; a new check cycle is required. The previously appended Test History remains retained.
- Missing DUTs, unverified resets and failed Default checks prevent completion. Switching away from an incomplete batch requires QA reviewer and explanation, and retains the old HOLD data.
- The six worksheet workbook is stored at `records/batches/<Batch ID>/GRG4361_WAN_Master_Record.xlsx`. The `Batch Summary` now has WAN, Reset, Default and Final; previous Run-In evidence remains in append-only historical `Test History` when upgrading V1.1.5, but is never part of completion logic.
- After upgrading an old V1.1.5 Excel, the sixth worksheet is migrated/rebuilt without Run-In columns. Keep a backup of `records` before switching versions, and close Excel during use.
- `batch_close.json` and QA reviewer attestation are **not** an overall product release authorization; other checks, including Run-In, are handled by separate processes.

## Validation commands

`python -m compileall -q main.py wan_tool.py unified_store.py batch_manager.py batch_tracker.py default_verify.py router_oqc tests`

`python -m pytest -q`

The GitHub workflow builds Windows 2022 / Python 3.11. Actual Windows Actions result and DUT field validation require a separate run.
