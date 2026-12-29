# Pebble Studio: UX-02 actual read-only inspection

Experimental local development preview. The native read path was qualified against the combined RET02 + UX02 + PCS01A source candidate, exact native source commit 1af8465ea7c4962957bd6ba9dc2d900c9b51277b (parent d20881522919ba20abfc7f531365270aefd6bc5a; full source tree bbcafbb042ee9f924aa57f704f0dc709cfe45db9; Blood-only default tree 9c59242c1057a5d2325177f4eb9ac9e34c0f11ac, large 3477cbdbe836aaacb39ed7d7d6d2266b30c0aad0). Only the native preview in this folder reads actual Pebble; offline-concept is separately tested synthetic product design for future collaboration.

## What works
Exact typed historical commit metadata and parent IDs; canonical paginated flat tree with path, mode, manifest ID and exact stored length; HEAD/ref/history, native diff and log, actual retained text/binary leaf bytes in a generated synthetic two-revision fixture. Native commit-meta/tree-page verify selected entire closure using strict original read path. No mutable refs accepted as structured revision IDs. No actual review, merge, write, CI, authentication, remote hosting, production security, general worktree or real user-repository browsing. Modes 2/3 represent stored link bytes, never dereferenced. No timing claims.

## Safe local setup
1. Build exact native release from source commit above with pinned Blood 0.0.26/Clang 19, using documented native CI build commands. Install the 11 matching public bundle executables to a private owner-controlled sibling directory experiments/studio/bundle. Do not commit the binaries. All 11 exact SHA-256 hashes must match bundle.sha256 and embedded pins. A different compiled release must be intentionally reviewed and requalified, never automatically trusted. This preview is Linux-local, owner-private, quiescent disposable fixtures only.
2. From this ux02 directory run:
       python3 -B -m unittest -v test_structured.py test_adapter.py
       python3 -B make_fixture.py --execute-native-fixture-only
3. Use the generated 32-hex fixture id:
       python3 -B server.py --fixture-id ID --i-understand-local-fixture-only
   Open only the printed loopback URL. Ctrl-C stops the service. Do not port-forward or deploy behind a proxy. No auth or external listener. This service is not a sandbox against same-UID hostile processes or concurrent filesystem writers.

Actual reproduction gate (creates fresh synthetic fixtures, no real repo):
    python3 -B test_native_broad.py --execute-native-fixture-only
    python3 -B test_native_negative.py --execute-native-fixture-only
    CHROMIUM_PATH=/path/to/chromium python3 -B qualify_actual.py --execute-native-fixture-only --browser

Browser test needs local Playwright installed (NODE_PATH if appropriate). Test harness starts/stops own local service with exact Host/Origin, GET-only routes, strict query/ID/path membership, capped read output/timeout, pinned binaries, CSP and DOM textContent. Native path listing is bounded; leaf raw bytes restricted to synthetic fixture's known paths. Fixture snapshots compare bytes and physical metadata except read access times. No auth credential, private user repo or generated fixture distributed here. Broad test script locates raw canonical corpus under repository root; this is the only harness path relocation from isolated tested candidate, not a behavioral service change.

## Actual evidence
The combined pinned release passed 21 unit groups, 200 native/HTTP/browser checks over desktop 1440px and mobile 390px, no external network requests, console errors or horizontal overflow. Actual broad raw fixture covered 135 canonical entries (64/64/7), empty tree, UTF-8 and 4096-byte path, all four modes, two ordered parents, exact negative seconds, stable pages after ref change, corrupt manifest refusal and unchanged reads. Packed invalid/rejection harness verified malformed revision/page arguments and corrupt pack refusal. See evidence. Screenshots retained separately with recorded hashes, not embedded. This does not qualify arbitrary repos, all maximum-size trees, hostile writers, security/auth, or real collaboration; PCS conditional frontier does not establish physical authority.
