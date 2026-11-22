# YIYUAN Accord

<p align="center">
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/yiheng8023/YIYUAN-Accord/validate.yml?branch=main&amp;label=CI&amp;logo=github" alt="CI status"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/releases/latest"><img src="https://img.shields.io/github/v/release/yiheng8023/YIYUAN-Accord?color=blue&amp;label=Release" alt="Latest release"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/stargazers"><img src="https://img.shields.io/github/stars/yiheng8023/YIYUAN-Accord?style=flat&amp;logo=github&amp;color=ffaa00" alt="GitHub stars"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/network/members"><img src="https://img.shields.io/github/forks/yiheng8023/YIYUAN-Accord?style=flat&amp;logo=github&amp;color=grey" alt="GitHub forks"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/actions/workflows/validate.yml"><img src="https://img.shields.io/badge/Python_CI-3.13%E2%80%933.15-3776AB?logo=python&amp;logoColor=white" alt="Python 3.13 through 3.15 CI"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/actions/workflows/validate.yml"><img src="https://img.shields.io/badge/CI-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey" alt="CI on Linux, Windows, and macOS"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/yiheng8023/YIYUAN-Accord?color=green" alt="Apache-2.0 license"></a>
</p>

<p align="center">
  <a href="README.md">English</a> | <a href="README.zh-CN.md">简体中文</a>
</p>

**Make tools adapt to people, rather than making people adapt to tools.**

YIYUAN Accord is an open-source human–AI collaboration system. Its goal is to let you describe what you want to achieve while the AI assistant and its host work together to understand the request, choose capabilities, carry out the task and check the result. You should not have to study the host's settings, options, models, tools and workflows before coordinating them yourself.

Accord's general design is independent of any model vendor or host. **The current release provides a ChatGPT/Codex adaptation.** See the [user guide](docs/user-guide.md#current-entries-and-runtime) for desktop Codex, local Work, CLI, IDE and Remote entry conditions. The source also includes a separately buildable Claude Code adapter tested with CLI and Windows Desktop Code. [Claude test results](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r131-adaptation)

## How it works

Here is how the roles fit together when you ask for a quick-start troubleshooting card.

```mermaid
flowchart TD
    U["You ask for a result<br/>A quick-start card"] --> A["The assistant follows<br/>Accord’s guidance<br/>to choose tools"]
    A -- Ready --> H["The assistant drafts<br/>with host tools"]
    H --> V["The assistant checks<br/>Steps and sources"]
    V -- Meets the goal --> R["You get the card<br/>Sources and scope"]
    V -- Needs revision --> A
    A -. As needed .-> Q["You decide<br/>or grant permission"]
    Q -. Decision received .-> A
```

Give your goal to the assistant you already use. It can work with the host's tools alone. Third-party Skills and their managers are optional. If an enabled workflow usually has to be named, 3.3.19 can help the assistant prepare the invocation. The assistant needs a way to send it to the target task and check that the workflow loaded and contributed to the result. You decide on installations and new permissions. After a change or interruption, the assistant checks which requirements and results still apply. [Workflow invocation in 3.3.19](https://github.com/yiheng8023/YIYUAN-Accord/blob/f9eae894ca87f188cf39dff250a0e2b100070f62/plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md#discover-and-prepare) · [User guide](docs/user-guide.md#principles-and-further-reading) · [Architecture for developers](docs/architecture.md#design-to-host)

## What problem it addresses

- **Many tools, but you have to coordinate them.** Let the assistant discover and coordinate host, Accord and third-party capabilities, including necessary settings and dependencies. Ask you only for a decision, authorization or action that actually needs you.
- **Requirements change, but earlier work does not follow.** Incorporate additions and changes, correct affected work, and preserve requirements and results that remain valid.
- **Repeated failures, with the same approach again.** Help the assistant check whether prior experience applies, distinguish useful investigation from repetition without progress, and verify the result after changing approach.
- **An interruption means explaining everything again.** Preserve goals, progress and unfinished work for recovery through supported host workflows.
- **Much activity, but no clear completion.** Check the agreed result, actual effects and cleanup, and explain what remains.

On Codex CLI 0.170, each configuration delivered a usable troubleshooting card in one run without human intervention.

**Time to deliver**

- Host only · `█████████▏` 33.1 s
- Accord 3.3.17 · `████████████` 43.8 s

**Cumulative tokens, including cached input**

- Host only · `███████████▌` 174,296
- Accord 3.3.17 · `████████████` 182,445

The Accord card grouped the installation, enablement, trust and loading checks. In this trial it took 10.7 seconds longer and used 8,149 more tokens. [Results and test conditions](research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)

## Get started

Published versions are available in [Releases](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest). Install through Codex CLI or the ChatGPT desktop app. Use a supported Codex entry or a local Work session that coordinates and executes the task on your computer. The host needs a compatible Node executable. Node 24 is the current tested recommendation. Ordinary use does not require Python. The Python badge covers repository development on 3.13–3.15. CI is configured for seven OS/version combinations, with 3.15 as the validation baseline. See [Contributing](CONTRIBUTING.md).

1. **Register the marketplace source.** The CLI command below adds the published 3.3.19 source. For 3.3.18, use the [verified 3.3.18 instructions](https://github.com/yiheng8023/YIYUAN-Accord/blob/53a0adbd4da924eb438b673125080347f24ff6b2/README.md#get-started).

   ```sh
   codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.19
   ```

2. **Install and enable Accord.** With plugins allowed in your host, open `/plugins` in the CLI, select the marketplace, install **YIYUAN Accord**, and press `Space` on the installed entry to enable it. On desktop, install it from the plugin catalog and enable it in the scope you use.
3. **Manually allow Hooks after installation and updates.** A Hook lets the host call a plugin when an event occurs, such as a task starting. On the tested desktop, review each pending hook after the first installation and after each update. The approval action reads **Allow** or, in some localized interfaces, **Trust**. Open **Settings → Hooks → YIYUAN Accord** or use the hook indicator beside the chat input. In the CLI, review the current definitions with `/hooks`. [Installation and verification](docs/user-guide.md)
4. **Start a new task and describe the goal.** For example: “Help me complete this task. If conditions change, correct the affected work and check the result before delivery.”

**Installation, enablement, Hook trust and actual loading are all necessary.** See the [user guide](docs/user-guide.md#english-user-guide) for complete steps, an installation request template and troubleshooting, including the [specific IDE, Work and Remote routes](docs/user-guide.md#current-entries-and-runtime).

## Before you use it

- Your chosen models, reasoning effort and usage limits remain in force. Accord cannot bypass host permissions or enable features you have disabled, and does not require resetting your environment. Subagents are optional.
- Accord does not train models, enlarge context windows or add conversation turns automatically. Long-running work still uses host capabilities under your choices.
- With the input Hook enabled, root-task input is retained locally for recovery and may contain sensitive text; ending a session does not necessarily delete it immediately. See [input retention and privacy](docs/user-guide.md#input-retention-and-privacy).
- Coordination may add context, latency and compute overhead. Existing qualification and CI have bounded scopes and do not replace a comparison of ordinary-use benefits. See [versions and evidence](docs/user-guide.md#versions-and-evidence).

## Learn more and participate

[User guide](docs/user-guide.md#english-user-guide) · [Design and current plan](docs/operations/PLAN-v3.3.md) · [Acceptance criteria](docs/operations/ACCEPTANCE-v3.3.md) · [Continuation and history](docs/operations/CONTINUATION.md) · [Changelog](CHANGELOG.md)

See [Contributing](CONTRIBUTING.md) for development, evaluation and maintainer checks. For help, start with what you expected and what happened in your own words; see [Support](SUPPORT.md). Do not publish credentials or private raw transcripts. Report security issues under the [security policy](SECURITY.md).

## Vision and collaboration

**Our declaration: Empower every dream.**

The project is open source and not driven by profit. It aims for industrial and commercial production quality, equitable access and user autonomy. Decisions follow user interests, verifiable value and sustainable maintenance; funding and platform relationships do not change vendor independence.

YIYUAN NEXUS will continue exploring human–machine collaboration and related fields. Accord evolves with frontier intelligence, human and machine capabilities, and ways of working together. When its mission is fulfilled, carried forward by better mechanisms or no longer needed, it should be able to conclude responsibly and in an orderly way.

There is currently one author-maintainer, with limited capacity, time and resources. Community collaboration is welcome. More host integrations and other directions will be evaluated without promising future version numbers, dates or compatibility outcomes.

## Community

[Contributing](CONTRIBUTING.md) · [Issues and suggestions](https://github.com/yiheng8023/YIYUAN-Accord/issues)

### Contributors

Thank you to everyone who contributes code, reviews, documentation, issue reports, and evidence.

<p align="center">
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/graphs/contributors">
    <img src="https://contrib.rocks/image?repo=yiheng8023/YIYUAN-Accord" alt="YIYUAN Accord contributors">
  </a>
</p>

### Star history

[![YIYUAN Accord Star History](https://api.star-history.com/svg?repos=yiheng8023/YIYUAN-Accord&type=Date)](https://star-history.com/#yiheng8023/YIYUAN-Accord&Date)

## Voluntary sponsorship and support

Sponsorship is optional.

It does not purchase a support SLA, priority, release authority, safety guarantee, governance exception, feature commitment, or influence over technical decisions.

If Accord is useful, you may support maintenance through the repository owner's [published PayPal page](https://www.paypal.com/ncp/payment/LNTF8KXGJXMZY).

<table>
  <tr>
    <th width="300">WeChat Pay (CNY)</th>
    <th width="300">Alipay (CNY)</th>
  </tr>
  <tr>
    <td align="center" valign="middle" width="300" height="430"><img src="docs/assets/sponsoring/wechat-pay.png" alt="WeChat Pay voluntary sponsorship QR code" width="260"></td>
    <td align="center" valign="middle" width="300" height="430"><img src="docs/assets/sponsoring/alipay.png" alt="Alipay voluntary sponsorship QR code" width="260"></td>
  </tr>
</table>

Verify the recipient before paying. See [`SPONSORING.md`](SPONSORING.md) for the complete terms.

## License and support

An independent community project maintained by [yiheng8023](https://github.com/yiheng8023), licensed under [Apache-2.0](LICENSE) and provided “AS IS”; it is not a host vendor's product or endorsement. See [NOTICE](NOTICE), the [license policy](docs/license-policy.md) and [third-party notices](THIRD_PARTY_NOTICES.md) for names, marks and attribution. Users remain responsible for reviewing outputs and following applicable rules. A release does not establish production safety or fitness for a particular purpose.

Community support is best-effort under [SUPPORT.md](SUPPORT.md).
