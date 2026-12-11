# Verification — 0.4.0

Command: `WEBFREEZE_BROWSER_TEST=1 WEBFREEZE_CHROMIUM=/usr/bin/chromium python -m unittest discover -s tests -v`

29 tests collected; 27 passed, 2 skipped because Chromium returned `ERR_BLOCKED_BY_ADMINISTRATOR`. No test failures in the final run. The two skipped tests exercise real local HTTP and direct `file://` opening; they should run normally on an unrestricted local browser and in CI. The policy was not disabled or bypassed.

Verified in Chromium using controlled in-memory HTML fixtures: Home → Projects → Home via linked logo → Back → Project → cross-page fragment → Back/Forward, no HTTP(S) requests, original scripts not executed, nested sandboxed preview, dynamic canvas and styles, visual comparison. Unit tests cover URL restrictions, redirect aliases, unresolved links, archive ZIP and HTTP server token/export contracts. The capture engine against a live website and direct downloaded-file navigation are not verified in this environment. No specific customer site was tested. CI and macOS/Windows launchers have not been independently run.

The archive is read-only and bounded; no promise of full functional equivalence. Report bugs with the public authorized URL, browser and redacted capture report.
