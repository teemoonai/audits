# teemoon for iPhone 1.0.5 (TestFlight build 43)

## verdict: QUALIFIED-PASS

- keys: no new request site, no new host, no new file;
- the one new key-touching surface is a UI-test seeder that reads provider keys from files on the developer's Mac and is compiled out of the Release configuration (DEBUG is set only for Debug, the file's body is wholly inside #if DEBUG, every door also needs the --uitesting launch argument);
- the host-classification bug that let a public hostname wearing a private IPv4 prefix read as the user's own machine is fixed and pinned, and it never moved a key off its own endpoint;
- messages: the backgrounded on-device turn is re-asked through the same send gate to the same provider;
- the developer card's new on-device speed row is two numbers, a backend word and a boolean;
- a finished E2EE turn's card now carries the sealed body it had been dropping;
- the Brave search context gains a fixed citation sentence;
- the three findings of the v1.0.4 page — two LOWs and one INFO — are all still open at 8ab468a;
- at the page's commit 705764b (build 43, second addendum) the log LOW is CLOSED (counts and lengths replace the text in all three statements, pinned and measured), the system-prompt LOW stays open under the user's waiver (relayed, then confirmed by the user directly),
  - and the INFO carries: the commit titled "the 1.0.4 audit's three cheap findings" closes a product review's items, not this audit's;
- the on-device runtime binary is the same pin, not re-checked

- **Keys and messages:** see the verdict above
- **Open issues:** 1 low
- **Minor notes:** 1
- **Fixed:** 1
- **Commit:** 705764b (in full: commit `705764b71ec5a3bda8f721564671068a3f962238`)
- **Build:** 43
- **Not done:** see [Not traced (explicit)](tf-1.0.5-43-705764b.evidence.md#not-traced-explicit)

Details are in the [evidence file](tf-1.0.5-43-705764b.evidence.md).

## Open issues

### Low: The user-edited system prompt is stored in UserDefaults, outside the …

- **Status as recorded:** LOW (deployed: yes — since 1.0, carried)
- [Evidence](tf-1.0.5-43-705764b.evidence.md#low-deployed-yes--since-10-carried--the-user-edited-system-prompt-is-stored-in-userdefaults-outside-the-protected-store-and-inside-backups)

## Other checks

- **Minor note:** A truncated hash of a keyed provider's API key is written to a catalogue …
  - **Status as recorded:** INFO (deployed: yes — since 1.0.4, carried)
  - [Evidence](tf-1.0.5-43-705764b.evidence.md#info-deployed-yes--since-104-carried--a-truncated-hash-of-a-keyed-providers-api-key-is-written-to-a-catalogue-file-and-is-never-removed)

## Fixed

- **Low:** Reply text and model-written tool arguments were interpolated into …
  - **Status as recorded:** LOW (deployed: yes — since 1.0; carried at builds 39–42; **CLOSED at build 43**, `f742cc7`)
  - [Evidence](tf-1.0.5-43-705764b.evidence.md#low-deployed-yes--since-10-carried-at-builds-3942-closed-at-build-43-f742cc7--reply-text-and-model-written-tool-arguments-were-interpolated-into-unfenced-log-statements)

## Addenda

- **2026-10-15:** build 42: `8ab468a` → `719ea1c` (2026-10-15, one blinded reviewer plus the orchestrator)
  - [Evidence](tf-1.0.5-43-705764b.evidence.md#addendum--build-42-8ab468a--719ea1c-2026-10-15-one-blinded-reviewer-plus-the-orchestrator)
- **2026-10-15:** build 43: `719ea1c` → `705764b` (2026-10-15, orchestrator)
  - [Evidence](tf-1.0.5-43-705764b.evidence.md#addendum--build-43-719ea1c--705764b-2026-10-15-orchestrator)

## Evidence and review

- [Full evidence](tf-1.0.5-43-705764b.evidence.md)
- [Not traced (explicit)](tf-1.0.5-43-705764b.evidence.md#not-traced-explicit)
- [Runtime](tf-1.0.5-43-705764b.evidence.md#runtime)
- [Runtime pass (method §4b) — 2026-10-15, build 39](tf-1.0.5-43-705764b.evidence.md#runtime-pass-method-4b--2026-10-15-build-39)
- [Residuals — by design, stated not hidden](tf-1.0.5-43-705764b.evidence.md#residuals--by-design-stated-not-hidden)
- [Controls that would change the verdict](tf-1.0.5-43-705764b.evidence.md#controls-that-would-change-the-verdict)
- [Verdict: QUALIFIED-PASS](tf-1.0.5-43-705764b.evidence.md#verdict-qualified-pass)

- independent AI source review, Claude Fable 5.1 (reviewer A), 2026-10-15 — delta from [`v1.0.4-3abe3e2.md`](v1.0.4-3abe3e2.md) (diff base `tf/1.0.4-38` → `e4df0e2`, code-identical to the page's tree under `teemoon/`); static source read of every hunk of the shipping diff and of every load-bearing line of the base page at its new number; blinded from the second reviewer;
- skeleton page written before the first source read.
- Runtime pass and binary check are the orchestrator's.
- Method: [`/client/method.md`](/client/method.md)
