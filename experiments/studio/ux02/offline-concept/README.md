# Pebble Studio — high-level developer product concept

Local static interactive prototype, research, and prioritized implementation proposal.

- `PRODUCT.md`: product positioning, primary documentation, verified/scoped core capability inventory, change capsule/asset review/conflict workbench/workspace concepts, architecture, release gates.
- `PRACTITIONER-RESEARCH.md`: ranked firsthand Git/GitHub/Git LFS pain sample, counterevidence, and specific acceptance tests. Not general population prevalence, nor proof that historical issues remain current.
- `TICKETS.md`: sequenced UX-00…UX-12 implementation tickets, dependencies, acceptance gates, API sketch.
- `index.html`, `styles.css`, `model.js`, `app.js`: dependency-free local browser concept. Open index.html directly; no server/build/account required, no network assets. All data synthetic, no filesystem access, actual Git/Pebble, backend, credentials or publication.
- `test-model.js`: deterministic model contract tests, `node test-model.js`.
- `test-browser.cjs`: intended real Chromium desktop/mobile flow. Needs Playwright and Chromium available; run after approved exclusive timing slot.

## Important demo flows

1. **See the change instead of just the file.** Open initial Change review. Inspect the 16 MiB example mesh (13 matching / 3 new sample chunks). Change receiver inventory from 13 MiB to 0 MiB and observe synthetic payload demand change from 3 MiB to 16 MiB. This is not a benchmark or actual transfer. Try searching for camera, viewing the diff, marking viewed and saving a sample note. Viewed progress remains when the synthetic file pair is unchanged; whole-candidate approval always expires.
2. **Resolve without destroying work.** Open Conflict workbench. Keep both mesh versions at separate paths and choose incoming/target text. Each choice generates a new demo revision. Previous choices remain inspectable, not authorization. Export plan JSON data if desired. A real engine must prove safe collision-free materialization; this demo does not write any files.
3. **Exact publication gates.** After resolving choices, open Checks & queue. Simulate an approval and failing check; queue stays blocked. Simulate a pass, enqueue, then advance target: prior evidence and queue become stale. Refresh the plan, resolve choices, reapprove, recheck, requeue and simulate publish. Nothing is sent or published externally; this is only local state.
4. Explore files, issues, workspaces, activity. Missing asset is visibly distinguished from deletion; independent workspaces are sample cards, not actual worktrees. Demo data and session history vanish on reload/reset (no localStorage/auth claims).

## Test status

Source syntax and 14 model checks passed locally. A real headless Chromium run at 1440×900 and 390×844 passed the interactive review, conflict, checks, queue, simulated publish, plan download, issues, workspaces, activity and reset flow. No horizontal document overflow on key views and no HTTP(S) requests or browser console errors. The narrow-layout test initially found a navigation grid width overflow; the CSS constrains the mobile navigation to its own horizontal scrollport, and the full flow passed after correction. Chromium supplied by the environment at /tmp/chromium was used (the system Chromium wrapper lacked its underlying binary). Run with CHROMIUM_PATH=/path/to/executable node test-browser.cjs; set SCREENSHOTS=1 to capture full-page screenshots. No actual repo operations, authentication, server or deployment are tested. No native code changed. A complete accessibility audit and real-device test are still future work.
