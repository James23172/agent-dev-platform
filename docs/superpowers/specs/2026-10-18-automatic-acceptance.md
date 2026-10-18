# Automatic project acceptance and exercise retirement

User explicitly requests automatic acceptance and deletion of the shopping exercise, and explicitly excludes the input issue. Keep textarea/creation behavior unchanged. Existing authorization covers inline implementation/deployment/GitHub delivery; no new approval prompts. Use the existing isolated feature branch and shared single-owner scheduler.

## Behavior
After each SDK turn completes, persist changes, enter verifying and run acceptance in a separately managed process. Reports contain status, coverage, individual checks, durations/counts and sanitized errors. Task is succeeded only if acceptance passes; failed for failed checks; needs_review for missing runtime, no tests or unsupported project. Cancellation/timeouts retain their distinct states. Historical tasks are not retrospectively labelled passed.

Auto mode uses browser when index.html exists, otherwise Python unittest when Python files exist; unsupported projects need manual review. Browser smoke is labelled basic-only; it does not imply every natural-language feature is correct. Saved browser rules add ordered exact-text checks, named-button clicks and labelled/placeholder input fills. Rules are stored outside workspace, editable only while idle, snapshotted before SDK execution, and passed to verifier from platform memory. Existing Python tests are hashed before SDK; alteration/removal fails acceptance; newly written tests are reported as project tests, not independent human requirements.

Browser uses pinned Playwright library/Node, system Edge on Windows or installed Chromium elsewhere. Private temporary HTTP harness applies the same opaque iframe CSP as preview; only allowed project resources served, no external network or platform API. Browser performs real operations, counts actual checks and records runtime/resource errors. Browser unavailable must never pass. Timeout and cancel clean the verifier process tree. Python unittest subprocess rejects zero/skipped/error tests and records actual counts. Neither is a security sandbox.

UI adds acceptance tab with latest report and simple browser rule editor, mode selection and manual re-run. Basic-only success is labelled separately from configured functional checks. Automatic execution is mandatory for new turns. Manual re-run creates a verification task and uses the same busy/cancel/lock lifecycle without calling a model.

Remove exercise route, POST preset-task endpoint, fixture, preset runner/CLI/worker logic and dedicated tests; keep generic SDK adapter/process/state/event code. Hide obsolete exercise records from active APIs but preserve old ignored run files and historical learning notes. Update current docs and package entries. Input-related pending test is not present in current tree and must not be reintroduced.

## Acceptance evidence
Offline pass/fail/no-tests/missing-browser/cancellation, fixed-test tampering and policy protection tests; real browser counter functional pass, deliberately wrong expected value failure, JavaScript-error failure; existing project manual check through UI; real SDK turn followed by platform verification; /practice and preset submission unavailable; input remains disabled until a project is selected; clean GitHub delivery and current Windows/Linux CI.
