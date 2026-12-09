# nvcr.io/nvidia/k8s/dcgm-exporter : 4.5.2-4.8.1-distroless

## verdict: QUALIFIED PASS

telemetry-not-content at audited config; GPU-privileged, and the tag can drift

## Facts

- **image:** `nvcr.io/nvidia/k8s/dcgm-exporter`
- **tag:** `4.5.2-4.8.1-distroless` — **no digest**; the attested manifest pins the tag string only
- **seen in:** node inner compose (GLM-5.1 node; also present in the dsv4 multi-model node's inner compose)
- **source:** NVIDIA — open-source exporter ([NVIDIA/dcgm-exporter](https://github.com/NVIDIA/dcgm-exporter)) wrapping proprietary DCGM/NVML libraries
- **build attestation:** public image (third-party); **tag-pinned by the attested manifest, not digest-pinned** — the registry can serve different bytes under this tag with no trace in the attestation chain
- **review:** reviewed 2026-07-23 (independent AI source review — method: [/notes/method.md](/notes/method.md)); build identity captured from live attestation
- **coverage:** configuration-level only — the deployed service configuration was reviewed; the upstream source was not. and because the identity is a mutable tag, this page covers the *configuration around the tag*, never the bytes …

## Findings

Details are in the [evidence file](tag-4.5.2-4.8.1-distroless.evidence.md).

## Evidence

- [Full evidence](tag-4.5.2-4.8.1-distroless.evidence.md)
