# prod/deepseek-v4.1-flash-1017-vllm-pd4.yaml

Inner (model-layer) compose for **DeepSeek-V4.1-Flash-1017 on vLLM with prefill/decode
disaggregation**: eighteen services. Eight `vllm serve` ranks, four prefill and four
decode, each role a four-rank data-parallel group, each rank also serving the `wo_b`
LoRA as the abliterated name; one prefill/decode router; a sidecar that owns the
engines' network namespace; two E2EE proxies, both pointed at the router; nginx, the
registrar, a one-shot downloader, a one-shot egress probe, a dcgm exporter and the
recipe's collector.

Its predecessor on these CVMs is the
[`deepseek-v4.1-flash-1017-vllm-dep4x2`](../deepseek-v4.1-flash-1017-vllm-dep4x2/) file.
At review the pages place it on three CVMs that answer for `deepseek-v4-1-flash` and
`deepseek-v4-1-flash-abliterated` (measured harnesses [`edabf803`](../../../../measured/sha256-edabf8039210336d90fe966dfc4e48216551dfd8b05d54e96d3f3f0e0da850d4.md), [`b18b8dbe`](../../../../measured/sha256-b18b8dbec2fa098184d765e756b9a6d3773e992694ac476dce3610ba4005121e.md) and [`e3902667`](../../../../measured/sha256-e3902667a26282dd8b4015a901848c521b20243a155a457148f88acf48a45959.md)).

Identity for every revision below is **log-pinned**: the file's `file_sha256`
against the signed compose-manager action log (commit + path + file hash), not
hardware-measured; the measured layer is the node harness under
[`../../../../measured/`](../../../../measured/). Per-image behavior is deferred
to the image pages each revision links.

Revisions are listed oldest first; later ones are usually **delta reviews**
against the previous audited revision and say so in their coverage note. The
verdict column is each page's own `## verdict:` line, truncated.

## audited revisions

| file_sha256 | verdict | review |
|---|---|---|
| [`64034656a0c5…`](sha256-64034656a0c59a1787478a1810607debaf64b51a8caa1887f75fb13a8bc8c659.md) | QUALIFIED PASS at the manifest layer — for the fifteen containers this revision last created on each of three CVMs (eight vLLM engines, the prefill/decode router, the network-namespace sidecar, the collector, dcgm, the registrar and the … | 2026-12-09 |
| [`c979593ea19c…`](sha256-c979593ea19c2cde8e70421233f91aeeb5c31eb71e6a5e23d694205c4184a95b.md) | QUALIFIED PASS at the manifest layer — this is the 64034656 text plus a five-line delta, every line read: the image under both E2EE proxies becomes vllm-proxy-rs 9d2128e9 (reviewed, QUALIFIED PASS, signed provenance) and nginx adds a fixed … | 2026-12-09 |

A revision not listed here has not been audited — the teemoon app shows no audit
link for it (fail-closed by design). `python3 tools/fleet_drift.py` reports which
revision each host is running now.
