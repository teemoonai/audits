# otel/opentelemetry-collector-contrib

Management-telemetry sidecar (node harness), management-logs filter. Model-layer recipes also run this image as
their own collector: per the [`e40d61f1`](sha256-e40d61f10c9a617cca1ffd1be4d7e2b3a4b0f0001798ff07e58cabe82e618cea.md)
page (2026-12-09), under the recipe configuration it exports every stdout and stderr line of the labelled
model-layer services, every engine and every E2EE proxy among them, unredacted to telemetry.infra.near.ai.

## audited builds

| digest | verdict | review |
|---|---|---|
| [`sha256:85ac41c2db88...`](sha256-85ac41c2db88d0df9bd6145e608a3cb023f5d8443868adbfbbf66efb51087917.md) | management-logs only by config (harness use, per its page) | 2026-07-15 |
| [`sha256:e40d61f10c9a...`](sha256-e40d61f10c9a617cca1ffd1be4d7e2b3a4b0f0001798ff07e58cabe82e618cea.md) | QUALIFIED PASS — the image holds no message text of its own; under the recipe configuration it runs with on all 12 hosts it exports every stdout and stderr line of the labelled model-layer services, every engine and every E2EE proxy among … | 2026-12-09 |

A build not listed here has not been audited - the teemoon app shows no audit link for it (fail-closed by design).
