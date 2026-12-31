# prod/pack-small-models-7gpu.yaml

Inner (model-layer) compose for the small-models machine, the successor of [`pack-small-models`](../pack-small-models/): FLUX.2-klein, GLM-5.3-Flash, the privacy filter, Qwen3.6, Qwen3.8 and its abliterated adapter, Qwen3-VL, embedding, reranker and Whisper.

As of 2026-12-31 it is the inner compose of one CVM, measured harness [`696db829`](../../../../measured/sha256-696db829bee32cb4d8af4625edfefe2c37a880932a848849888997eb12a5f994.md). The signed log ties nine of its services to this file, all registrars. What created the engines and proxies is not shown.

| file_sha256 | verdict | review |
|---|---|---|
| [`3b751cb607d4…`](sha256-3b751cb607d4f35d7165290d0277d3d4bf3af9d38a6f0a8a72aa8aa859a57ccd.md) | QUALIFIED PASS — this file turns image saving off for FLUX: it starts the FLUX service with --output-path "" and --input-save-path "", which by the image page for sglang 10878688 means no generated image is written to a file and an image sent in for editing is held in a per-request temporary directory and removed; both revisions of this path that existed before the deploy pass the two flags, and no image page for another image in this file gives a reason for LEAKS at the flags the file passes (one declared image, … | 2026-12-31 |

A revision not listed here has not been audited — the teemoon app shows no audit link for it (fail-closed by design).
