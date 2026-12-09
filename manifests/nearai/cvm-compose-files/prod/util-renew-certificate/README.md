# prod/util-renew-certificate.yaml

A maintenance one-shot, not a serving recipe: one `certbot/dns-cloudflare` container
(`restart: "no"`) that runs `certbot renew` once for the certificate named `completions.near.ai`
on the shared certs volume and exits. The signed action log of the gpu03 CVM (measured harness
[`d7871cce`](../../../../measured/sha256-d7871cce53c04f1ceae14ec277e2c33b83d275ce0ee8158bac3362113d67f19b.md)) names it in two `compose_up` entries and two project-wide `compose_down` entries, all on
2026-12-07 between 00:53:43Z and 00:58:19Z.

Identity is **log-pinned**: the file's `file_sha256` against the signed compose-manager action log
(commit + path + file hash), not hardware-measured; the measured layer is each node's harness under
[`../../../../measured/`](../../../../measured/). The image has no page in this repo.

The verdict column is the page's own `## verdict:` line, truncated.

## audited revisions

| file_sha256 | verdict | review |
|---|---|---|
| [`90ddc9b38b06…`](sha256-90ddc9b38b0649d4b0dc015c5e62e4ce3f18cedc33e1ae1ea310f298f3bf704a.md) | QUALIFIED PASS — nothing this file runs can see message plaintext: one container with no docker socket, no dstack socket, no decrypted env file, no model volume, no engine, no proxy and no published port; its one mount is the certs volume … | 2026-12-09 |

A revision not listed here has not been audited — the teemoon app shows no audit link for it (fail-closed by design).
