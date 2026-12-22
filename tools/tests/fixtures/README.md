# fixtures for test_fleet_drift.py

Cut from answers near.ai's servers gave to anyone who asked on 2026-12-22.
Nothing here is a secret: no token, no password, no private key, no
certificate. What was dropped from each report because the tool reads none of
it: the GPU evidence, the certificate chain, the signing address and public
key, the key-service id, the request nonce and the OHTTP key configuration.
The AMD hardware report inside `dstack_attestation` is kept whole; like every
such report it carries the machine's chip id, the public half of the enclave's
signing key and the nonce of that request in its signed fields.

| file | what it is |
|---|---|
| `amd-sev-snp-kimi.json` | One AMD SEV-SNP machine serving Kimi K3.1 Pro, as the gateway listed it. The measured compose (`97bd7c46…`), `vm_config` and `dstack_attestation` are the recorded bytes, unchanged, so the test checks the real chain from the compose to HOST_DATA of the hardware report. |
| `intel-tdx-glm-log-removed.json` | The Intel TDX machine serving GLM 5.3 Flash, measured compose `d7871cce…` unchanged, with its `compose_manager_attestation` (the signed action log) removed and the Intel quote cut to its first 64 bytes. The tool only asks whether a quote is present. |
| `1214-compose-excerpt.yaml` | Lines of the measured compose `ae58532f…` (DeepSeek V4.1 Flash 1214): the anchors, one proxy, two engines, the router, the GPU exporter, the egress probe. For the role labels. |

The tests derive every other case from these in code (a changed image, a
compose that does not match its hash, an unknown shape). Where a test rewrites
the compose it also rewrites `mr_config` and HOST_DATA, which the hardware
signature would forbid: the tool does not check that signature, and says so on
every run.
