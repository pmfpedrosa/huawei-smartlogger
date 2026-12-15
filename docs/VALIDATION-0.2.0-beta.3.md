# Register configuration session lifecycle validation

Date: 2026-12-15. Release: 0.2.0-beta.3.
Validated implementation: `7319e71ff7e8f558d484f4c80f1158182533c340`.

## Problem and resulting behavior

The register screen retained a reference to the native Home Assistant setup/options
flow. Closing or navigating away from that native dialog removed the flow and its
panel reference, so the panel displayed This configuration session has ended.

The panel now owns the draft until Save both tabs, explicit Cancel, 30 minutes of
inactivity, or a Home Assistant restart. Saving uses a fresh managed config flow,
so setup, options and reconfiguration work even after the original flow is removed.
Existing entries retain their identities. Unknown, saved, discarded and expired
sessions reject access; admin-only authorization and per-session read/save exclusion
remain in force. Busy reads do not expire mid-request.

## Passed checks

- 39 unit/protocol/catalogue/helper/emulator tests.
- 19 real Home Assistant tests. The new regressions explicitly abort the original
  setup, options and reconfigure flows, then use the real authenticated WebSocket
  API to read meter registers and save. They verify entry identity, an unaffected
  second connection, rejection after save/cancel and expiration without saving.
- Isolated browser tests exercise the product JavaScript, both tabs, all 44 meter
  records, ordering, selection persistence, read, save and Cancel without changes.
- A synthetic meter-11 regression returns exception 03 for a tariff register while
  preserving voltage and total energy. It verifies the rejected register is retried
  individually with the documented register count and is never represented as zero.
- hassfest, HACS, Ruff, Python compilation and JavaScript syntax validation.
- Windows portable emulator build and executable smoke tests.
- Versioned ZIP inspection confirms the draft lifecycle, save handler and Cancel UI.

[Tests](https://github.com/pmfpedrosa/huawei-smartlogger/actions/runs/49526726878)
and [HACS](https://github.com/pmfpedrosa/huawei-smartlogger/actions/runs/49526726903).

The browser suite uses an isolated fixture; native flow removal, translated links,
authentication and persistence are covered in real Home Assistant backend tests.
No live Home Assistant instance or physical SmartLogger was modified during testing.

## Device register errors

Modbus exception 03 means Illegal data value in a query. It does not by itself prove
a register is unsupported. In manual section 2.4, tariff records 16-25 are limited
to DL/T 645 meters. A meter can reject those records while other registers work.
The read planner already isolates such rejections; this release adds readable
exception descriptions and explicit regression coverage.

The active-energy counters remain 32341 (total), 32349 (negative) and 32357
(positive), in kWh. Verify meter direction/wiring before mapping import/export.

## Upgrade

Install 0.2.0-beta.3, restart Home Assistant, and hard-refresh the browser (Ctrl+F5).
Close old register pages, reopen Configure and follow Open register selection.
Select the working registers and Save both tabs. Existing entries are retained.
