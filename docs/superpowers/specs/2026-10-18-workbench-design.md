# Project development workbench

## Agreed intent
User wants an OpenHands-style development workbench, not a fixed exercise dashboard. User accepted empty projects by default, opening local projects, and optional later GitHub import. Prior instruction authorizes completing implementation/deployment without repeated routine approval. Preserve original code and credentials; do not treat assistant work as independent user mastery.

## Experience
Three panes: project/conversation list, development conversation, workspace tabs (files, execution output, changes, preview). Create an empty project with a name, then type a development request. No repository or Git setup required. Local-folder import copies permitted project files into an isolated project directory and clearly labels the copy. SDK edits stay in that copy.

## Backend
Keep FastAPI and current SDK/managed-process adapter. ProjectStore stores UUID metadata and workspace under ignored projects/. Development turns use existing task lifecycle, executor, single-active guard and owner lock. Legacy shopping-repair remains at /practice and old API remains compatible. Each project has persisted user requests, public assistant replies and allowlisted tool execution/output events. On each turn create a fresh SDK Conversation seeded with bounded prior public exchanges plus current files; this is application conversation continuity, not native SDK reasoning-state restoration. No raw SDK/LLM config serialization or reasoning capture.

Turn completion means worker completed, not tests passed. Reports distinguish execution status from test evidence; terminal observations show actual commands/results. User controls any requested verification through natural-language requirements. Do not transplant the exercise's fixed 11 tests to arbitrary projects. Capture bounded before/after text snapshots and unified diffs, including added/deleted files.

## Boundaries
All browsing/preview paths resolve inside platform-owned workspace. Reject traversal, symlinks/junction escapes and known credential/hidden/dependency paths. Import only bounded text/project assets; skip .git, environments, dependency/build dirs and secrets. One active SDK task globally, 12 SDK iterations/180 seconds per turn, cancellation/shutdown uses existing process cleanup. Local trusted-use only; no claim of malicious-code isolation.

Preview serves local static HTML/CSS/JS/assets only in an opaque sandboxed iframe, blocks API access through cross-origin policy and restrictive preview CSP. Backend preview processes, interactive terminal, arbitrary server proxy, full editor, GitHub publishing and multi-Agent roles are out of this iteration. The terminal pane displays real SDK commands/output, not a manually controlled shell. UI labels these limits.

## Acceptance
Create project without Git; submit natural-language request asynchronously; real SDK creates a static site; inspect actual files, commands and changes; sandboxed preview shows the result; send follow-up and observe file changes in the same workspace. Offline tests cover import/path rules, task lifecycle, cancellation, history and output redaction; real Edge verifies full workflow. Restart service, preserve prior practice and project histories. Push authorized feature branch and verify CI.
