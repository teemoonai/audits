# prod/util-empty-volume.yaml

A maintenance one-shot, not a serving recipe: one `alpine` container (`restart: "no"`, no network)
that deletes everything inside one caller-named docker volume and exits. The signed action log of
the gpu04 CVM (measured harness [`e3902667`](../../../../measured/sha256-e3902667a26282dd8b4015a901848c521b20243a155a457148f88acf48a45959.md)) names it in one `compose_up`, at 2026-11-24T21:40:53Z.

Identity is **log-pinned**: the file's `file_sha256` against the signed compose-manager action log
(commit + path + file hash), not hardware-measured; the measured layer is each node's harness under
[`../../../../measured/`](../../../../measured/). The image has no page in this repo.

The verdict column is the page's own `## verdict:` line, truncated.

## audited revisions

| file_sha256 | verdict | review |
|---|---|---|
| [`b07ef648048f…`](sha256-b07ef648048f9f7a83ebd689c4c85c7407ec41b13748c9c61ffee15087b7e15a.md) | QUALIFIED PASS — nothing this file runs can move message plaintext anywhere: one container, network_mode none, no docker socket, no dstack socket, no decrypted env file, no engine, no proxy, no port, all capabilities dropped but two … | 2026-12-09 |

A revision not listed here has not been audited — the teemoon app shows no audit link for it (fail-closed by design).
