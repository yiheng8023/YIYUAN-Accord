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

YIYUAN Accord is an open-source system for collaboration between people and AI agents. Describe the result you need. The agent works with the tools in your application to plan the work, carry it out and check what changed.

Accord works through a separate adapter for each host. Its design is independent of any one vendor or model. You can review the result and its evidence in plain language. Where the host supports it, agents can also read structured goals, inputs and unfinished work to pick up a task.

Version 3.3.20 adds a relation graph for people and agents. In a Codex task, it traces protected inputs to the outputs that need review after a change. During maintenance, it links design responsibilities to host capabilities and evidence. [Graph queries and sources](docs/architecture.md#querying-the-local-views)

## Where can I use Accord?

| Icon | Your application | Availability and tested capabilities |
| :---: | --- | --- |
| <img src="https://openai.com/favicon.svg" width="24" alt=""> | **ChatGPT / Codex** | **Released plugin · 3.3.20.** Install from the ChatGPT desktop app or Codex CLI. Specific builds of the Codex extension for VS Code have been tested. Ask the agent to check your build. With Remote, the plugin runs on the connected computer. [Release scope and entry requirements](docs/user-guide.md#current-entries-and-runtime) |
| <img src="https://claude.com/icon.svg" width="24" alt=""> | **Claude Code** | **Source preview.** With adapter `3.3.19-claude-dev.5`, CLI 2.1.332 sent the full guidance on startup and resume to a local fixture. The Windows Desktop Code startup trial used an earlier build. [Build](docs/architecture.md#local-claude-code-candidate) · [CLI trial](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r208-host-preview) · [Desktop trial](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r131-adaptation) |
| <img src="https://pi.dev/logo-auto.svg" width="24" alt=""> | **Pi** | **Source preview.** For a one-time trial, ask your local agent to check whether Accord is already active and help you try the file without changing your settings. Pi 1.8.0 listed Skills from trusted project roots. With a local mock server, `/skill:name` sent the original instructions in the request. [Try or build](docs/architecture.md#local-pi-extension) · [Skill discovery and use](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-native-skill-entry) · [Session checks](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r233-multi-host-recheck) |
| ![](https://www.google.com/s2/favicons?domain=www.deepseek.com&sz=24) | **DeepSeek Harness** | **Host observations.** In one task with a live model, the bundled headless runtime 0.2.2-rc.5 read two shared Skills without being asked to use them. Both groups passed all eight task checks. [Paired task](research/evaluations/accord-toggle-v1.md#r233-dsh-toggle-pair) · [First-use guide](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r229-deepseek-first-use) |
| <img src="https://antigravity.google/assets/image/antigravity-logo.png" width="24" alt=""> | **Google Antigravity** | **Source preview.** CLI 1.5.24 validated one rule and five Skills. ACP 1.5.19 honored write approvals and denials. In a project-scoped test, Desktop 2.36.0 remembered a pause after interruption and stopped on a denied write. [Build](docs/architecture.md#local-antigravity-preview) · [Version recheck](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r233-multi-host-recheck) · [ACP and Desktop results](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r224-antigravity-acp-and-acl) |

## Get started

You can start with just an idea. “I'd love to start a neighborhood book club. Where do I begin?” The agent can draft a short message to see who’s interested. You can say “Make it more casual” or “I had a parent–child book club in mind.” You decide when to send it and who gets it.

To try Accord, you can ask the agent in the app you already use.

> Check what I can use here from yiheng8023/YIYUAN-Accord on GitHub. Keep my settings. If anything needs installing or enabling, tell me what would change and ask me first.

The [host table](#where-can-i-use-accord) gives the agent setup instructions and shows which options are released, in preview or still being evaluated.

### Install the 3.3.20 release for ChatGPT/Codex

Select Codex in the [ChatGPT desktop app](https://learn.chatgpt.com/docs/app) or open Codex CLI. Send this request from the profile where you want to use Accord.

> Please install and enable the released YIYUAN Accord plugin for Codex from the GitHub repository yiheng8023/YIYUAN-Accord. Keep my existing setup and check whether this computer has what it needs. Tell me where to click if I need to approve something, then verify which version actually loads in a new task.

After installation or an update, click the hook indicator beside the desktop chat input or open **Settings → Hooks → YIYUAN Accord**. Review each pending hook. For each one you approve, click **Allow** or **Trust**, whichever label you see. In the CLI, enter `/hooks` to review them. Hooks let the host load Accord when a task starts.

If the app asks for a new task, open it in the same Codex entry you used for installation. Once the agent verifies the loaded version and its tools, try asking “I’ll send Lin the quote by Friday. Lin still needs to confirm the acceptance date. Turn those notes into a to-do list.” Check that the list keeps your Friday deadline and marks the acceptance date as pending. Accord and the tools already in your host are enough for this task.

For a task run both ways, compare what each agent delivered and the time and tokens it used. [Ordinary-use evaluation](#ordinary-use-evaluation)

<details>
<summary>Manual installation steps and runtime requirements</summary>

For the [released Codex plugin](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.20), check the [entry requirements](docs/user-guide.md#current-entries-and-runtime). The combined Chat and Work experience still needs testing with Accord. You can use Codex without a Work tab. The host needs a compatible Node executable. Node 24 is the current tested recommendation. Ordinary use does not require Python. The Python badge covers repository development on 3.13–3.15. CI is configured for seven OS/version combinations, with 3.15 as the validation baseline. See [Contributing](CONTRIBUTING.md).

1. **Check before changing anything.** If plugins are disallowed or you want Accord to stay off, stop here. In the Codex profile you intend to use, check the `yiyuan-accord` source and any installed version. If either points to another release, follow the [update guide](docs/user-guide.md#troubleshooting-updates-and-exit). If v3.3.20 is registered, go to step 2. Only add a missing source, using that same profile. For the previous release, see the [3.3.19 instructions](https://github.com/yiheng8023/YIYUAN-Accord/blob/f9eae894ca87f188cf39dff250a0e2b100070f62/README.md#get-started).

   ```sh
   codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.20
   ```

2. **Install only if needed.** If **YIYUAN Accord** is missing, install it from the marketplace in the CLI’s `/plugins` menu or from the desktop plugin catalog. If Accord is already on, leave it on. In the CLI, `Space` toggles the selected plugin. Press it once only if Accord is off and you want it on. On desktop, check both global plugin access and Accord in the scope you use.
3. **Manually allow Hooks after installation and updates.** A Hook lets the host call a plugin when an event occurs, such as a task starting. On the tested desktop, review each pending hook after the first installation and after each update. The approval action reads **Allow** or, in some localized interfaces, **Trust**. Open **Settings → Hooks → YIYUAN Accord** or use the hook indicator beside the chat input. In the CLI, review the current definitions with `/hooks`. [Installation and verification](docs/user-guide.md)

**Installation, enablement, Hook trust and actual loading are all necessary.** See the [user guide](docs/user-guide.md#english-user-guide) for complete steps, an installation request template and troubleshooting, including the [entry conditions for IDEs, ChatGPT and Remote](docs/user-guide.md#current-entries-and-runtime).

</details>

## Optional recommendations

Choose either of these when you want to add a workflow or connect another tool.

- **CC Switch** manages extensions from a desktop app. Use **Skills** to add workflows and **MCP** to add servers that connect the agent to other tools or data. Use **Plugins** to add plugins for hosts that support them. Choose your host and enable the items you want. [CC Switch repository](https://github.com/farion1231/cc-switch)
- **Matt Pocock’s Skills** cover requirements, design, debugging, testing and code review. In CC Switch, add `mattpocock/skills` in the **Skills** repository manager. Open **Discover** to choose and install the workflows you want. You can add other compatible skill repositories the same way. [Matt’s Skills repository](https://github.com/mattpocock/skills) · [CC Switch Skills guide](https://github.com/farion1231/cc-switch/blob/v4.0.38/docs/user-manual/en/3-extensions/3.3-skills.md)

## How it works

Here is how the roles fit together when you ask for a quick-start troubleshooting card.

```mermaid
flowchart TD
    U["You ask for a result<br/>A quick-start card"] --> A["The agent follows<br/>Accord’s guidance<br/>to choose tools"]
    A -- Ready --> H["The agent drafts<br/>with host tools"]
    H --> V["The agent checks<br/>Steps and sources"]
    V -- Meets the goal --> R["You get the card<br/>Sources and scope"]
    V -- Needs revision --> A
    A -. As needed .-> Q["You decide<br/>or grant permission"]
    Q -. Decision received .-> A
```

Accord helps the agent decide when another tool would help, how to combine it with what the app already does and how to check the result. The agent can use its own tools directly. If a new connection needs your permission, the agent should explain what it would let the app do. [How the pieces fit together](docs/architecture.md#design-to-host)

You can delegate the choice of an enabled Skill, including one that usually needs to be named. On a supported host and with the author's permission, the agent can find the workflow from your request, load the original instructions into the task, and check how they contributed to the result. You decide on installations and new permissions. After a change or interruption, the agent checks which requirements and results still apply. [How Codex finds and uses Skills](plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md#discover-and-prepare) · [User guide](docs/user-guide.md#principles-and-further-reading) · [Architecture for developers](docs/architecture.md#design-to-host)

## What problem it addresses

- **Many tools, but you have to coordinate them.** Let the agent discover and coordinate host, Accord and third-party capabilities, including necessary settings and dependencies. It should involve you only when a decision, authorization or action needs your input.
- **Requirements change, but earlier work does not follow.** Incorporate additions and changes, correct affected work, and preserve requirements and results that remain valid.
- **Repeated failures, with the same approach again.** Help the agent check whether prior experience applies, distinguish useful investigation from repetition without progress, and verify the result after changing approach.
- **An interruption means explaining everything again.** Preserve goals, progress and unfinished work for recovery through supported host workflows.
- **Much activity, but no clear completion.** Check the agreed result, actual effects and cleanup, and explain what remains.

## Ordinary-use evaluation

In one Codex CLI 0.170 comparison, each configuration delivered a usable troubleshooting card without human intervention. The Accord card grouped installation, enablement, trust and loading checks. This run took 10.7 seconds longer and used 8,149 more tokens with Accord enabled.

| Configuration | Delivery time | Cumulative tokens, including cached input |
| --- | ---: | ---: |
| Host only | 33.1 s | 174,296 |
| Accord 3.3.17 | 43.8 s | 182,445 |

The evaluation keeps the two outputs and the conditions of this run together. [Results and test conditions](research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)

In a separate Windows CLI review of bilingual release notes, the enabled r195 run inherited a flag that called for rechecking earlier workspace input. It timed out at 105.3 seconds without delivering. The next run, with Accord disabled for that process, delivered in 43.5 seconds. [Review outputs and starting conditions](research/evaluations/accord-toggle-v1.md#r195-cli-release-copy)

## Before you use it

- Your chosen models, reasoning effort and usage limits remain in force. Accord cannot bypass host permissions or enable features you have disabled, and does not require resetting your environment. Subagents are optional.
- Each host controls the model, context window and long-running tasks. In Codex, an authorized handoff can start a new turn in the receiving conversation.
- With the Codex input Hook enabled, root-task input is retained locally for recovery and may contain sensitive text; ending a session does not necessarily delete it immediately. See [input retention and privacy](docs/user-guide.md#input-retention-and-privacy).
- Coordination may add context, latency and compute overhead. Existing qualification and CI have bounded scopes and do not replace a comparison of ordinary-use benefits. See [versions and evidence](docs/user-guide.md#versions-and-evidence).

## Learn more and participate

[User guide](docs/user-guide.md#english-user-guide) · [Design and current plan](docs/operations/PLAN-v3.3.md#current-work) · [Acceptance criteria](docs/operations/ACCEPTANCE-v3.3.md) · [Continuation and history](docs/operations/CONTINUATION.md) · [Public host evidence & PRs](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#public-evidence-index) · [Changelog](CHANGELOG.md)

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
