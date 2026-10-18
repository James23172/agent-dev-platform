# Automatic acceptance implementation plan

Execute inline with writing-plans / test-driven-development / executing-plans; final read-only review. Spec: ../specs/2026-10-18-automatic-acceptance.md.

1. Add failing policy, Python verifier, runner integration and removed-route tests. Preserve generic lifecycle coverage when removing preset-only tests.
2. Add Node/Playwright lockfile and browser probe; implement platform acceptance controller, frozen policy and protected prior tests; real pass/fail/unavailable checks.
3. Integrate automatic/manual verification into shared scheduler, API/report whitelist and lifecycle. Remove preset runtime/fixtures/page and rewrite generic SDK/CLI entries.
4. Add acceptance report tab and optional rule editor; do not alter input enablement, new-project flow or unsent drafts.
5. Offline checks/build, real local/browser/SDK verification, independent review and fixes, docs/learning breakpoint, git push and CI. Preserve ignored historical task data.
