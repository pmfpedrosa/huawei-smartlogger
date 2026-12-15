# SmartLogger / Grid meter tabs — validation

Date: 2026-12-15. Release: 0.2.0-beta.1.

Validated implementation: `0f969fffbdcab38293370be5da47cb479912b1bd`.

## Manual audit

Read Huawei SmartLogger ModBus Interface Definitions, Issue 37, section 2.4,
Table 2-5, printed pages 20–22. Independently pinned all 44 addresses, data types,
units, scaling divisors and register counts in a regression test. The gain column
was also reviewed visually because plain PDF text extraction omitted a repeated zero.
The tariff energy counters at 32299–32313 correctly use a gain of **100**.

All 44 records are selectable, including 32282, 32285, 32289 and 32291, whose
names contain Reserved. The original qualification that records 16–25 apply only
to DL/T 645 meters is preserved in the configuration screen.

## Passed checks

- **38 protocol/catalogue/helper/emulator tests**.
- **13 Home Assistant tests** on HA **2026.10.4**, Python **3.14.10**, Linux.
- Actual Home Assistant creates all 44 meter entities through actual TCP reads
  from each of two emulator instances. Tests verify availability and that register
  32341 reports **54321 kWh**, with independent entities and readings per connection.
- The actual admin-only websocket API is tested for initial setup, enabling and
  addressing the meter, saving, editing existing options, preserving the other
  connection, invalid selections, cancellation and rejection of a read-only user.
- **Headless browser regression test** against the shipped web component and a
  TCP-backed simulated fixture: two real tabs, numeric ordering, all 44 records,
  meter address changes, unsupported-address recovery, selection persistence,
  filtering, select/clear visible and saving both tabs.
- Browser screenshots inspected locally; the fixture is labelled as simulated data.
- **Windows executable build and smoke test**: the updated emulator serves all
  **149** default variables, including the four additional meter counters.
- **Hassfest**, **HACS**, Python lint/compilation and JavaScript syntax checks.
- Installation ZIP audited: includes `frontend/configuration.js` and valid manifest.

[Successful test run](https://github.com/pmfpedrosa/huawei-smartlogger/actions/runs/49518303379)
and [HACS validation](https://github.com/pmfpedrosa/huawei-smartlogger/actions/runs/49518303353).

## Behaviour and limits

Home Assistant's standard config-flow dialog does not implement tabs. Its Open website
button therefore opens this integration's local, admin-only configuration panel,
which contains the SmartLogger and Grid meter tabs. The script is bundled with the
integration; it uses Home Assistant authentication and does not contact an external site.

Selections, drafts and entity identifiers remain independent per config entry.
Existing `meter:N` settings are supported. Changes are persisted only when Save both
tabs is selected. Native setup/Configure can still be cancelled without saving drafts.

Tests use the documented interface and emulator; availability on a physical meter
depends on its model, firmware, addressing and supported records. No existing Home
Assistant installation was modified. Temporary preview processes were stopped.
