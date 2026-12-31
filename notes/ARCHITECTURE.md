# where your message goes on near.ai's servers

this page follows one end-to-end encrypted message from teemoon through near.ai. it shows which programs can read it, and what could carry it out. it describes the servers as of 31 december 2026. it rests on [source reviews](method.md), and the audit pages it links to are the record.

## the path

```mermaid
flowchart TB
    PHONE["your phone<br/>checks the machine, seals the message"]
    GW["cloud-api<br/>near.ai's gateway, passes it on sealed"]
    subgraph ENC["model machine, a hardware enclave"]
        NGX["nginx<br/>passes it on sealed"]
        PROXY["vllm-proxy-rs<br/>opens the message, seals the reply"]
        ROUTER["pd-router<br/>splits the work between engines"]
        SPLIT["vllm engines<br/>GLM and DeepSeek"]
        SINGLE["vllm or sglang engine<br/>Kimi and Qwen"]
        LOGS["otelcol-contrib<br/>collects the logs"]
    end
    TEL["near.ai telemetry"]
    PHONE -->|sealed| GW -->|sealed| NGX -->|sealed| PROXY
    PROXY -->|readable| ROUTER -->|readable| SPLIT
    PROXY -->|readable| SINGLE
    PROXY -.->|log lines| LOGS
    ROUTER & SPLIT & SINGLE -.-> LOGS
    LOGS -.-> TEL
    classDef reads fill:#fde68a,stroke:#d97706,color:#000
    classDef sealed fill:#bfdbfe,stroke:#2563eb,color:#000
    class PHONE,PROXY,ROUTER,SPLIT,SINGLE reads
    class GW,NGX sealed
    style ENC fill:none,stroke:#888
```

yellow can read your message. blue only carries it sealed. the reply comes back the same way, sealed to your phone.

a message takes one of the two branches, depending on the model. GLM and DeepSeek use separate engines to read the prompt and to write the reply, and `pd-router` passes the message between them. the other models run in one engine, so they need no router.

## who can read it

| program | what it does with your message | audit |
|---|---|---|
| **`vllm-proxy-rs`**, the E2EE proxy | opens it, passes it to the model, seals the reply | [qualified pass](/images/docker.io/nearaidev/vllm-proxy-rs/sha256-da494a7dc83f9e686d1f0d5b3d4fdf493d58e4a9bc8d7a442c74d3635c273a90.md). some Intel machines may still run the [build before it](/images/docker.io/nearaidev/vllm-proxy-rs/sha256-976f147a195ea17e7632a894767fae18201b5cf0732da5a3a3d89887adf01a7c.md), also a qualified pass |
| **`pd-router`**, the router | picks an engine and holds each request in memory | private: [GLM](/images/docker.io/nearaidev/vllm/sha256-31b7132522d413e3d5f338511193ca0543613e3ce2a8ba1bb2898c854e117722.md), [DeepSeek on AMD](/images/docker.io/nearaidev/vllm/sha256-2021af68fad4accd24b3d64d404eda7eb73b24eac2f82e20fe7f26903d296dde.md) and [on Intel](/images/docker.io/nearaidev/vllm/sha256-8546fff84d0c8acfd3c3f1dbbc8167f68ea51178fd18e2bdb85087abe29d21ea.md), where the logs don't show if that build is the one running |
| **`vllm`**, an engine | runs GLM, DeepSeek and Qwen3-VL | [GLM 5.3 Flash](/images/docker.io/nearaidev/vllm/sha256-02c3e567b3b2a66b430c1b442f1fce2be1fc18db0d2146663672092d2e9b17c8.md), [Qwen3-VL](/images/docker.io/nearaidev/vllm/sha256-2d0f065eff326629b3e8938e36b1b31b1541b8b9b9c0f2ae85da68c12be20f05.md) and DeepSeek V4.1 Flash on [Intel](/images/docker.io/nearaidev/vllm/sha256-50d68ba008bc45ee43a76f8d066554c875f67e0a4d229d4b77d24da5e13f9d19.md) and [AMD](/images/docker.io/nearaidev/vllm/sha256-b7e44729d177883893fe460c8c203a2f15b72ba679bdd3cfa7d085d286f9083c.md): qualified pass |
| **`vllm`**, a newer build | runs Kimi K3.1 Pro | [no verdict](/images/docker.io/nearaidev/vllm/sha256-c9e19381540cac92fad8569430fb7769fc401a7c385c8d0ee836e82eecdca3e6.md): only part of its code was read |
| **`sglang`**, an engine | runs Qwen3.6 and Qwen3.8 | [leaks](/images/docker.io/nearaidev/sglang/sha256-108786883c74227b4ef03bda5964937851d4c60d357156214c0a21cd6a05bec5.md), for image generation only. no path was found that keeps Qwen chat text |
| **dstack**, the operating system | manages the memory of all of them | qualified pass: Intel [older](/os/sha256-91fd5d69ccee3e5ea4f2aeb8c9b632c4358c4ecfc29ba1aa6fb1e402af209829.md) and [newer](/os/sha256-3bb7d262416f47db06855d7b7cf7d380538747206014b3c0adcddfef9b7c4ef2.md) build, and [AMD](/os/sha256-c85866a6d545383b7dfd3d8b87196b441a6db420074e7d63ba67bf1b8025785b.md) |

<a id="5-the-two-things-to-keep-watching"></a>

## what could carry it out

- **logs.** every line these programs print is sent to near.ai's telemetry server, [with nothing removed](/images/docker.io/otel/opentelemetry-collector-contrib/sha256-e40d61f10c9a617cca1ffd1be4d7e2b3a4b0f0001798ff07e58cabe82e618cea.md). your text stays in only if they never print it. request logging is off, but some error and crash paths can print pieces of a request. the engine pages list them.
- **near.ai's operators.** on the Intel machines, someone with the deployment credential can [change what runs](/images/docker.io/nearaidev/compose-manager/sha256-ae4332fdb0bfccf6410bc153a58d0b72a596a989cbb98fd5b6461fe32e079814.md). a signed log records deployments, but not the settings passed in. it keeps seven days, so it often no longer shows what started a program.
- **crashes.** if a program crashes, its memory can be saved to the machine's encrypted disk. that can include your message. it applies to all three operating system builds: Intel [older](/os/sha256-91fd5d69ccee3e5ea4f2aeb8c9b632c4358c4ecfc29ba1aa6fb1e402af209829.md) and [newer](/os/sha256-3bb7d262416f47db06855d7b7cf7d380538747206014b3c0adcddfef9b7c4ef2.md), and [AMD](/os/sha256-c85866a6d545383b7dfd3d8b87196b441a6db420074e7d63ba67bf1b8025785b.md).
- **image generation.** the current setup file tells the FLUX service not to keep images. the signed log [doesn't show](/manifests/nearai/cvm-compose-files/prod/pack-small-models-7gpu/sha256-3b751cb607d4f35d7165290d0277d3d4bf3af9d38a6f0a8a72aa8aa859a57ccd.md) that the running service was started from that file. if it wasn't, images stay on the machine's disk. chat is not affected.
- **conversations near.ai saved.** near.ai used to offer an API that kept conversations in a database outside the enclave. [its docs](https://docs.near.ai/cloud/guides/stateless-responses#retired-apis) now say that is retired, and that older records were not deleted by the change. this has not been audited. teemoon doesn't use that API.
- **web search.** `vllm-proxy-rs` can search Brave itself, but a request can set only the query and the number of results. teemoon never uses it. your phone calls Brave's [LLM Context API](https://api-dashboard.search.brave.com/documentation/services/llm-context) with your own key. that opens all its filters, such as date, location and goggles. teemoon uses date and match strictness today. Brave sees the query either way.

## two kinds of machine

| | Intel TDX | AMD SEV-SNP |
|---|---|---|
| **what the hardware report covers** | the management programs. the model programs are named in a signed log | [the programs too](/manifests/measured/sha256-bb15e303803c9c6b075b26ae49527acd86993d3683d8e71ae58378c13eeb7ec9.md), by exact build |
| **can programs be swapped while it runs?** | yes, with the credential above | there is no deployment service to do it |
| **weak point** | the signed log | the report doesn't show which service released the machine's keys |

the Kimi machines are AMD. their engine [can reach the internet](/manifests/measured/sha256-64d4fba448bf8e93121e49790c04d8644a786567df4758b3926225a8b02cbeca.md), and its usage reports to the vLLM project are not switched off.

## can a request from outside take over a server?

in november 2026 an attacker ran code inside one near.ai inference server, through its engine, and could see requests in progress, encrypted ones included. see [the incident](/incidents/2026-11-06-nearai-sglang.md). near.ai closed that hole.

[a reading of the code](outside-requests.md) on 31 december found no way for an outside request to reach an engine's controls through the proxy. that doesn't prove there is none.

## not covered

- **the gateway.** it has no key to open a sealed message, so it is not audited here. messages sent without end-to-end encryption are readable there.
- **anything newer.** near.ai updates its servers often. a build with no page has not been audited, and teemoon shows no audit link for it.
