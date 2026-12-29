# Pebble Studio: local review quickstart

Linux x86-64 prototype, Python 3.12+ and a compatible Linux runtime for the exact qualified helper. No extra Python package, Node, server installation, downloads or Windows support in this kit. Use only a trusted, owner-local quiescent native Pebble repo and the exact canonical base/left/right commit IDs, not branches. The CLI verifies the unique common base and exact supported graph before opening any listener.

From an extracted offline kit:

```sh
python3 studio.py --help
python3 studio.py verify-bundle
python3 studio.py example
```

If working from source rather than an offline kit, select the existing qualified native bundle with `--bundle /absolute/native-bundle`. The local review only needs the exact `pebble-reconcile-preview` helper (SHA-256 `84692ef74e6eeefc82c40c463f60e53b1a23529289fa2fbffd200e24f999ff8a`), not other helper/fixture files. This is a byte pin, not a signed distribution. Python 3.12 was the tested interpreter; other compatible Linux systems still need `check` to establish actual native runtime compatibility.

Use `check` with your absolute canonical repository, exact three commit IDs and the explicit scope acknowledgement. It performs all native read-only startup checks and prints a concise result without listening on a port. Then use the same arguments with `review` to start the local app:

```sh
python3 studio.py check --repo "/absolute/project" --base "pv2:commit:sha256:<BASE64HEX>" --left "pv2:commit:sha256:<LEFT64HEX>" --right "pv2:commit:sha256:<RIGHT64HEX>" --accept-local-review
python3 studio.py review --repo "/absolute/project" --base "pv2:commit:sha256:<BASE64HEX>" --left "pv2:commit:sha256:<LEFT64HEX>" --right "pv2:commit:sha256:<RIGHT64HEX>" --accept-local-review
```

Replace placeholders with exact 64 lowercase hex digits from your Pebble tools. Do not paste the placeholder literally. Review prints a private local browser URL. Open it yourself, keep terminal open, and Ctrl+C stops Studio. Do not share the URL or expose the service. The URL capability is held in browser memory and removed from the fragment; reopen the printed URL after a browser reload. Review only exposes one exact triple, no HEAD browsing/ref updates, remote service, authentication, checkout/merge/approve/publish. Review plans and notes are browser-local downloads. Binary/unsupported or >64 KiB candidate text uses whole-file note or exact local proof fallback. See UX11 source documentation for native and browser constraints (1,024 union paths, canonical portable names, no same-UID malicious writer protection).

If `verify-bundle` fails, use the exact compatible existing binary; the kit never downloads or builds one. If `check` reports `native_refused`, check exact common ancestor and supported quiescent data, not by bypassing verification. For native timeout, narrow review; for `unsafe_fixture`, check absolute canonical path and ownership/mode; do not weaken permissions or use symlinks. If port in use, use default `--port 0` or another local port.

To prepare a self-contained offline kit from trusted source plus your already qualified local bundle:

```sh
# Choose an existing owner-private (0700) directory outside repositories.
python3 studio.py package --bundle /absolute/native-bundle --output /absolute/private-directory/pebble-studio-linux.zip
```

Only that explicitly selected new ZIP is written (no overwrite or automatic directory creation). The ZIP contains fixed runtime sources, quickstart, exactly one pinned Linux helper with executable mode and internal hash manifest, no repo, credentials, personal data, fixture or test artifacts. Extract with a trusted local unzip tool into your own directory; if your extractor strips executable mode, restore `chmod u+x pebble-studio/verified-bundle/pebble-reconcile-preview` and run `verify-bundle`. No automatic extraction or execution. `package` is local file creation, not distribution or publication. A failed creation may leave a private incomplete new file for manual inspection.

## Portable complete review handoff (UX14 candidate, source-only until qualified)

After computing a complete proposal and adding notes, select **Download review handoff** to exchange one deterministic JSON. The local Studio rereads the pinned exact revision triple and all native path facts, then obtains existing native candidate text proofs of the exact plan/tree, including every line-note anchor. No root path, credential, raw source bytes, browser token, or author identity is added to the envelope; the existing canonical note and plan contents (relative paths, digests, user-written note text) are included. Review your note text before sharing. No signature or approval authority. Complete, collision-free supported plans only; at most 64 explicit conflicts and 32 verified native line proof paths, each up to 64 KiB. Even without line notes, the first bounded selected regular/executable candidate must support native text preview or use the standalone exports instead. No implicit downgrade to local proof.

To resume, launch Studio manually on the exact same revision triple with the supported repository and native helper. Select the handoff file in **Inspect a review handoff JSON**. This revalidates it but changes no draft. Only after seeing the exact candidate tree and note count, click **Reopen verified draft** to explicitly replace your browser-memory draft; proofs are re-read at that moment. No merge, checkout, write, upload, or repo selection occurs. Existing separate plan and note artifacts remain compatible. No handoff server route, persistent browser storage, or Windows claim.
