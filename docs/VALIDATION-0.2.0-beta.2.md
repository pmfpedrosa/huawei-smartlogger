# Configuration dialog hotfix validation

Date: 2026-12-15. Release: 0.2.0-beta.2.
Validated implementation: `e174c5ebef927b866046276f630edc121077cb1a`.

The previous release reused the old variables translation key for a native external
step, triggering missing scan_status placeholders with cached translations. That
step also lacked a reliable link to the local configuration panel. Home Assistant
options external steps do not render their custom descriptions.

Setup, reconfiguration and options now show a normal native form with an explicit
Markdown link to the local SmartLogger / Grid meter panel. A fresh translation key
avoids the obsolete variables description. Submit on that form redisplays the link;
only Save both tabs in the authenticated panel commits the selection. The save
handoff resumes the native form without violating its empty input schema.

Passed checks:

- 38 unit, protocol, catalogue, helper and emulator tests.
- 15 real Home Assistant tests, including setup and options translation loading,
  placeholder formatting, local-link presence, empty-submit draft preservation,
  authenticated panel save, independent connections and all 44 meter records.
- Isolated browser regression tests for both tabs, ordering, values and save.
- hassfest, HACS, Ruff, Python compilation and JavaScript syntax validation.
- Windows portable emulator build and executable smoke tests (emulator unchanged).
- Manual ZIP inspection for version, corrected translations and panel assets.

GitHub validation: [Tests](https://github.com/pmfpedrosa/huawei-smartlogger/actions/runs/49522779382),
[HACS](https://github.com/pmfpedrosa/huawei-smartlogger/actions/runs/49522779385).

The browser suite exercises the integration panel in an isolated fixture; native
Home Assistant dialog translations and flow behavior are covered by backend tests.
No physical SmartLogger or user's running Home Assistant installation was modified.

Upgrade through HACS to 0.2.0-beta.2, restart Home Assistant, then hard-refresh the
browser (Ctrl+F5). Close the old error dialog and reopen Configure. Use Open register
selection, choose entities in the two tabs, and Save both tabs. Existing entries
and selections are retained; deleting and re-adding connections is unnecessary.
