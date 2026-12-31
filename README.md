# teemoon audits

source reviews of the [teemoon](https://teemoon.ai) apps, and of the near.ai servers that run their end-to-end encrypted models.

they ask two questions:

- can the app send your **API keys** anywhere but the provider each one belongs to?
- can the app, or near.ai's enclave, copy your **messages** anywhere you didn't choose?

> [!IMPORTANT]
> these are teemoon's own reviews. the newest are made with Claude Fable 5.2, an AI model by Anthropic. they are not an outside firm's audit, and they are not a guarantee. each one covers only the exact version it names.

## read an audit

- **the apps:** [newest iPhone and Android releases](client/README.md#current-releases), then every earlier one.
- **near.ai's servers:** [software images](images/), [their configuration](manifests/) and [the operating system](os/).
- **incidents:** [security events at a provider](incidents/).

each page opens with its verdict:

| verdict | meaning |
|---|---|
| **PRIVATE** | no path found that copies messages or keys out, except the one you chose |
| **QUALIFIED-PASS** | the same, with open points you should read |
| **LEAKS** | a copy goes somewhere else. the page says exactly where and when |
| **COMPROMISABLE** | closed as reviewed, but someone with access, a setting or content could open it |
| **INCONCLUSIVE** | something could not be traced or identified |

a version with no page has not been audited, and the app shows no audit link for it.

every page has an `.evidence.md` file beside it with the full record.

<a id="scope-rule"></a>

## what is covered

- **the apps:** each public release, by its tag and commit. the source is read, and each page says whether the app was also built and run. [method](client/method.md) · [architecture](client/ARCHITECTURE.md), which still describes iPhone 1.0.4
- **near.ai:** only what can reach your decrypted message, by the fingerprint the hardware attests. that is the software that decrypts it or runs the model, tools with enough privilege to read it, and the operating system. [method](notes/method.md) · [architecture](notes/ARCHITECTURE.md), which describes the servers as of July 2026
- **not covered:** near.ai's gateway, which relays sealed messages it has no key to open, and helper services that never see your text.

## check it yourself

the [client method](client/method.md) and the [server method](notes/method.md) say how to repeat a review. builds that are running but not audited are listed in [`acknowledged.json`](acknowledged.json).

[`index.json`](index.json) is what the app reads: [format and frozen paths](notes/INDEX_FORMAT.md). the scripts are in [`tools/`](tools/README.md). no script writes a verdict.

found a mistake or a security problem? see [`SECURITY.md`](SECURITY.md).

## license

[CC BY 4.0](LICENSE.md). quoted source code keeps its own project's license.
