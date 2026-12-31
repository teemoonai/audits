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
| [`e6cdbfaac121…`](sha256-e6cdbfaac1217049f394f1522ecf0f4cc3a6552d73914b87886bfcf037526a55.md) | QUALIFIED PASS at the manifest layer — a delta review on the audited c979593e text (commit 7096ece9), 27 hunks, +700/-15, every hunk read and the predecessor's controls re-read against the new text: the eight engine blocks, their anchor, … | 2026-12-22 |
| [`e1a3d5582ee4…`](sha256-e1a3d5582ee4ffce5f49d40c5b4e9d91c36af4667d0c5ab80ae702da74c60e3f.md) | QUALIFIED PASS at the manifest layer — this is the e6cdbfaa text plus a three-hunk delta (+3/-1), every hunk read: the image under both E2EE proxies becomes vllm-proxy-rs 976f147a (page published in this round, QUALIFIED PASS, signed … | 2026-12-22 |
| [`50855f42f61e…`](sha256-50855f42f61ec2dc1e2ee31d4164bcee80b0e8f0bb2651e237cd208a3ddfd734.md) | QUALIFIED PASS at the manifest layer — this is the e1a3d558 text plus a one-hunk delta (+1/-1), read: the image under both E2EE proxies becomes vllm-proxy-rs da494a7d (page QUALIFIED PASS; one commit on the 976f147a source, adding an opt-in post-quantum key profile; a staging-tagged build); nothing else changes, so every flag, … | 2026-12-31 |
| [`42a549060f9b…`](sha256-42a549060f9b3fce5d77811290e8cbeae465296ce689cdaab5deefa1d3f70e9c.md) | QUALIFIED PASS at the manifest layer — this is the e1a3d558 text plus a five-hunk delta (+209/-82), every hunk read: one line moves the image under both E2EE proxies to vllm-proxy-rs da494a7d (page QUALIFIED PASS; a staging-tagged build), and four hunks rewrite the registrar, a curl container that holds no user content: its … | 2026-12-31 |

A revision not listed here has not been audited — the teemoon app shows no audit
link for it (fail-closed by design). `python3 tools/fleet_drift.py` reports which
revision each host is running now.
