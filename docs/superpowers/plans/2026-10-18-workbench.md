# Development Workbench Implementation Plan

> Execute inline using superpowers:executing-plans. User already authorized completing the deployment workflow and accepted empty/local workspace design.

**Goal:** Turn the local exercise dashboard into a project-oriented development workbench.
**Architecture:** ProjectStore plus development worker integrate with existing single-owner TaskService and FastAPI. Static workbench assets; legacy practice preserved.
**Tech Stack:** Python 3.12, OpenHands SDK/Tools 1.55.1, FastAPI, vanilla HTML/CSS/JS.
**Spec:** docs/superpowers/specs/2026-10-18-workbench-design.md

1. [x] Add failing tests for empty/imported projects, contained file browsing, snapshots/diff, development task submission, conversations and preview isolation. Run RED.
2. [x] Implement projects.py (storage/import/files/diff), development.py (bounded SDK runner/event projection), extend service.py shared scheduler and api.py routes. Keep practice compatibility. Run targeted tests.
3. [x] Build new web index/CSS/JS three-pane workspace with project dialog, chat, actual execution log, files, changes and sandboxed preview. Save old page as practice.html; no Node runtime dependency.
4. [x] Run offline suite/lint/build; deploy existing localhost service; real Edge creates empty project, SDK builds static page, follow-up edits, inspect preview/history; independent read-only review and fix blockers.
5. [ ] Update README/verification/learning breakpoint with actual scope and evidence, push feature branch, confirm Windows/Linux CI; leave local service running.

## Execution ledger

- RED verified: missing ProjectStore, missing development adapter, missing finished-status guard. Targeted tests green after implementation.
- Ruling: reuse isolated feat/sdk-runner feature branch and single-owner deployment instead of relocating the user's active service to a separate worktree; no concurrent implementer edits.
- Ruling: local-folder opening imports a copy; avoids modifying original project, disclosed in UI. Git initialization is not required.
- Ruling: public-context continuation instead of serializing native SDK state/config; last six public turns plus existing files. Costs full internal SDK trajectory continuity, disclosed in README.
- Review resolved: reject non-finished SDK states, refresh preview after turn status changes, avoid auto-opening binary assets, clear deleted file selections. Browser regressions verified with API substitutes; real counter functionality checked separately.
- Preview relative CSS/module JS verified in opaque iframe with preview-only null-origin CORS; API keeps same-origin enforcement and no CORS. Browser scripts are local evidence helpers, not CI model tests.
