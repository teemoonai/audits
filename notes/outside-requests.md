# Can an outside request run code on near.ai's servers?

Read on 2026-12-31 by Claude Fable 5.2, an AI model by Anthropic, and checked by the publisher of this repo. Source reading only: nothing was run against near.ai.

The other pages ask where your message can end up. This one asks what a request can make the servers do. The two are linked: code running next to the model can read every message.

## Result

**No way was found for an outside request to reach an engine's control routes through the proxy.** That is a result of reading the code. It does not prove that no way exists.

In November the proxy had such a hole. Its private-relay route (OHTTP) built an address from text the caller sent. near.ai closed it on 2026-11-08 in [`7924418`](https://github.com/nearai/inference-proxy/commit/7924418).

## What was read

| part | build | result |
|---|---|---|
| proxy | [`da494a7d`](/images/docker.io/nearaidev/vllm-proxy-rs/sha256-da494a7dc83f9e686d1f0d5b3d4fdf493d58e4a9bc8d7a442c74d3635c273a90.md), source `90369069` | It answers a fixed list of paths. Any other path gets a 404 and never reaches an engine. The private-relay route accepts four exact requests, and tests cover the November case. |
| DeepSeek 1214 engine | [`b7e44729`](/images/docker.io/nearaidev/vllm/sha256-b7e44729d177883893fe460c8c203a2f15b72ba679bdd3cfa7d085d286f9083c.md) | No direct path from a chat request to running code found at the deployed settings. |
| Kimi K3.1 Pro engine | [`c9e19381`](/images/docker.io/nearaidev/vllm/sha256-c9e19381540cac92fad8569430fb7769fc401a7c385c8d0ee836e82eecdca3e6.md) | The same. |

## What stays weak

- **The SGLang engines have no key.** They serve Qwen3.8 and some of the models on the small-models machine. The proxy's list of paths and the network layout are all that protects their control routes, so another hole like November's would open them again.
- **The proxy runs as root with full access to its virtual machine.** A flaw in the proxy would expose everything on it.
- **The Kimi engine shares a network with other containers** instead of having one of its own.

## What was not read

- which of SGLang's control routes load unsafe data, and most of the engines' other route handlers
- the native code that decodes images and compiles grammars
- the routers between proxy and engine
- how the web server in front of the proxy and the proxy itself split requests
