# prod/qwen3.8-27b-sglang-tp1.yaml

Inner (model-layer) compose for **Qwen3.8-27B** and its **abliterated** LoRA twin, one
engine process serving two model ids: one `nearaidev/sglang` TP1 engine with LoRA
enabled on its own internal network, two E2EE proxies, nginx, two registrars, dcgm, two
one-shot downloaders, a one-shot egress probe and an in-file collector. At review the
page places it on one CVM (measured harness [`32e60a84`](../../../../measured/sha256-32e60a8437f1b78d3e1624020dabe28282308e6bdcdc2b4f60da681357db10fc.md)). It is a new path; the page names the
sibling file [`qwen38-27b-abliterated-cc-1gpu`](../qwen38-27b-abliterated-cc-1gpu/) as
its orientation base, with no block byte-identical to it.

Identity for every revision below is **log-pinned**: the file's `file_sha256`
against the signed compose-manager action log (commit + path + file hash), not
hardware-measured; the measured layer is the node harness under
[`../../../../measured/`](../../../../measured/). Per-image behavior is deferred
to the image pages each revision links.

The verdict column is each page's own `## verdict:` line, truncated.

## audited revisions

| file_sha256 | verdict | review |
|---|---|---|
| [`d6fa6c19cee1…`](sha256-d6fa6c19cee16495a8cd155adff9efbe29d81019d3e0213a13fac32e98014dbe.md) | QUALIFIED PASS — a new recipe path, first reviewed here in full, and by the signed action log the one file that created all eleven containers on this CVM in a single whole-file up on 2026-12-08T23:22:28Z, so the attested hash describes … | 2026-12-09 |

A revision not listed here has not been audited — the teemoon app shows no audit
link for it (fail-closed by design). `python3 tools/fleet_drift.py` reports which
revision each host is running now.
