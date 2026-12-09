# pytorch/pytorch : 2.5.1-cuda12.4-cudnn9-runtime

## verdict: QUALIFIED PASS

at configuration and inline-source level — the measured file embeds the privacy filter's entire application source, and that source logs, stores, and transmits no message content; but the build stands on a mutable base tag plus unpinned pip installs, so nothing binds this review to the bytes actually running

## Facts

- **image:** `pytorch/pytorch` (docker.io) — build base for `privacy-filter-hf`, an in-enclave `dockerfile_inline` build with no registry identity of its own
- **tag:** `2.5.1-cuda12.4-cudnn9-runtime` — **no digest anywhere in the attestation chain**; the measured compose pins the tag string only (identity class UNRESOLVED, rung 5 — `resolve_identity.py` refuses this ref because it requires …
- **seen in:** [`nearai/cvm-compose-files` @ `6a284da3`, `prod/small-models.yaml` line 247](https://github.com/nearai/cvm-compose-files/blob/6a284da32cbd385192d3d9de96f48af2d5794cbc/prod/small-models.yaml#L247) — the measured inner compose of the small-models nodes, live on 9 hosts (flux2-klein, gemma-4-31b, gpt-oss-120b, privacy-filter, qwen3-6-35b …
- **file identity:** `file_sha256 = a385f19a51054767b8be49a64ebc3111e0e62f721a861e54c78984b186904599` — re-verified locally (`shasum -a 256` of the file fetched at commit `6a284da3` ✓); matches the `file_sha256` in the signed `compose_up` action log …
- **source:** base: PyTorch official Docker Hub image (closed build pipeline, no attestation). Application: **inline in the measured file** — `server.py`, lines 254-412, pinned by `file_sha256`
- **build attestation:** none for the base. Docker Hub resolves this tag **today (2026-08-07)** to `sha256:c8268a92a69bd500f8be0e665b2630ee006dadaf7bfbc24249141b15ff622755` (verified against `registry-1.docker.io` during this review) — that is today's …
- **review:** reviewed 2026-08-07 (independent AI source review, Fable — method: [/notes/method.md](/notes/method.md))
- **coverage:** configuration-level plus inline-source. The reviewed artifacts are the hash-pinned compose configuration around the tag and the complete embedded application source (`server.py`, 159 lines) — the base image bytes, and the …

## Findings

Finding headings in the evidence file: 2 HIGH, 2 LOW, 1 INFO.

<a id="high-deployed-armed--mutable-base-tag-a-registry-re-push-silently-replaces-every-layer-under-the-plaintext-process-with-no-attestation-trace-egress-capable-code"></a>

### HIGH · ARMED · mutable base tag: a registry re-push silently replaces every layer under the …

[Evidence](tag-2.5.1-cuda12.4-cudnn9-runtime.evidence.md#high-deployed-armed--mutable-base-tag-a-registry-re-push-silently-replaces-every-layer-under-the-plaintext-process-with-no-attestation-trace-egress-capable-code)

<a id="high-deployed-armed--unpinned-pip-install-resolves-pypi-latest-into-the-plaintext-process-at-every-build-egress-capable-code"></a>

### HIGH · ARMED · unpinned pip install resolves PyPI-latest into the plaintext process at every …

[Evidence](tag-2.5.1-cuda12.4-cudnn9-runtime.evidence.md#high-deployed-armed--unpinned-pip-install-resolves-pypi-latest-into-the-plaintext-process-at-every-build-egress-capable-code)

<a id="low-deployed-on-metadata-only-at-reviewed-source--container-stdoutstderr-ships-unredacted-to-two-off-node-telemetry-backends-telemetry"></a>

### LOW · ON · container stdout/stderr ships unredacted to two off-node telemetry backends …

Deployed ON: the pipe itself runs today. `model-privacy-filter`'s stdout is tailed by otelcol-contrib and exported to `https://telemetry.infra.near.ai` (lines 1257, 1464, 2058, 2073-2076), and by the measured harness's datadog-agent to `us3.datadoghq.com`, with no redaction stage anywhere.

[Evidence](tag-2.5.1-cuda12.4-cudnn9-runtime.evidence.md#low-deployed-on-metadata-only-at-reviewed-source--container-stdoutstderr-ships-unredacted-to-two-off-node-telemetry-backends-telemetry)

<a id="low-deployed-on-inert-at-pinned-revision--model-and-tokenizer-fetched-from-huggingfaceco-at-startup-with-trustremotecode-enabled-egress"></a>

### LOW · ON · model and tokenizer fetched from huggingface.co at startup with …

Lines 309-323: runtime network fetch from huggingface.co (`HF_HUB_OFFLINE` defaults to 0, line 419 — a default, not a pin), with `trust_remote_code=True` at both call sites.

[Evidence](tag-2.5.1-cuda12.4-cudnn9-runtime.evidence.md#low-deployed-on-inert-at-pinned-revision--model-and-tokenizer-fetched-from-huggingfaceco-at-startup-with-trust_remote_code-enabled-egress)

### INFO (1)

- <a id="info-deployed-on--unauthenticated-classify-endpoint-and-host-ipc-namespace-lateral-plaintext-exposure-inside-the-enclave-no-external-sink"></a>[unauthenticated classify endpoint and host IPC namespace: lateral plaintext …](tag-2.5.1-cuda12.4-cudnn9-runtime.evidence.md#info-deployed-on--unauthenticated-classify-endpoint-and-host-ipc-namespace-lateral-plaintext-exposure-inside-the-enclave-no-external-sink) · ON

## Evidence

- [Full evidence](tag-2.5.1-cuda12.4-cudnn9-runtime.evidence.md)
