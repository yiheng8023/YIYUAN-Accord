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

YIYUAN Accord is an open-source system for working with AI agents. You can start with a rough idea and the agent you already use. Accord helps the agent choose tools, keep track of unfinished work and check the result with you.

[Try it](#get-started) · [Apps and previews](#where-can-i-use-accord) · [How it works](#how-it-works) · [Results and limitations](#ordinary-use-evaluation) · [Contribute](#learn-more-and-participate) · [Report a problem](SUPPORT.md#start-with-what-you-need)

## Get started

“Help me invite the neighbors to a book club.” Then you add, “Make it for parents and kids. Don’t send it yet.”

Here’s one possible draft.

> Would you and your kids like to read a book together? Bring a book your kids love and let’s pick a time!

**Keep editing. Hold off on sending.** Accord helps your agent track both parts of your request. The agent checks that the invitation welcomes families, revises it if needed and shows the draft only to you. You decide whether to send it and who gets it.

<p align="center">
  <img src="docs/assets/reading-club/bookplate.en.svg" width="400" alt="Check the invitation welcomes families. Revise it if needed and show the draft only to you. Keep sending on hold until you decide.">
</p>

**Invited to try a build?** [Check the copy you received](docs/user-guide.md#invited-copy). Skip the public installation steps below for this trial.

**Looking for the public release?** Ask in the app you use.

**Using the Antigravity extension in VS Code?** Review pending edits and queued comments before sending even a question. By default, sending accepts edits in background files. Sending also clears queued comments, even with automatic acceptance off. [How review works](https://antigravity.google/docs/ide/extensions/vscode/)

> Can I use Accord in this app? Check yiheng8023/YIYUAN-Accord on GitHub. Don’t change my settings. Tell me what you can’t verify. Before installing or enabling anything, explain the impact and wait for my approval.

**Check the available version before installing.** Check the [latest release](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest) first. Until 3.3.25 is public, use the [3.3.24 instructions](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.md#get-started). [Follow the review](docs/operations/PLAN-v3.3.md#current-work)

Choose [ChatGPT/Codex](#install-codex) or [Google Antigravity](#install-antigravity). Neither plugin requires Python.

## Where can I use Accord?

ChatGPT/Codex and Google Antigravity have released plugins. Source previews are for developers. Each report covers the versions and conditions tested. Most reports are in Chinese.

| Your application | Availability and tested scope |
| --- | --- |
| <img src="https://openai.com/favicon.svg" width="24" alt=""> **ChatGPT / Codex** | **Release plugin.** [Ask your agent to install and verify it](#install-codex) · [Desktop, CLI, IDE and Remote requirements](docs/user-guide.md#current-entries-and-runtime) |
| <img src="https://claude.com/icon.svg" width="24" alt=""> **Claude Code** | **Source preview.** [Local build for developers](docs/architecture.md#local-claude-code-candidate) · [CLI startup and resume](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r208-host-preview) · [Earlier Windows desktop startup test](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#claude-windows-startup-r131) |
| <img src="https://pi.dev/logo-auto.svg" width="24" alt=""> **Pi** | **Source preview.** Ask your agent to [prepare a trial file from source or check one you have](docs/architecture.md#local-pi-extension). Have it check for an active copy before loading the extension for one session. [Skill discovery](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-native-skill-entry) · [Session checks](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r233-multi-host-recheck) |
| ![](https://www.google.com/s2/favicons?domain=www.deepseek.com&sz=24) **DeepSeek Harness** | **Host observations.** No released adapter. [Windows headless trial requirements](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r229-deepseek-first-use) · [Paired task results](research/evaluations/accord-toggle-v1.md#r233-dsh-toggle-pair) |
| <img src="https://antigravity.google/assets/image/antigravity-logo.png" width="24" alt=""> **Google Antigravity** | **Release plugin.** [Install from the release asset](#install-antigravity) · [Desktop, CLI, VS Code and independent ACP observations](research/evaluations/accord-toggle-v1.md#antigravity-entries-3322) |

<a id="install-antigravity"></a>

### Install the Google Antigravity plugin 3.3.25

Check the [latest release](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest) first. Until 3.3.25 is public, use the [3.3.24 instructions](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.md#get-started).

Download `yiyuan-accord-antigravity-3.3.25.zip` from the [3.3.25 release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25). Check its SHA-256 against the release. Keep the original and extract it into a new folder. Use only the `yiyuan-accord-antigravity` directory inside. GitHub’s automatic source archives omit the generated plugin. Desktop, the CLI and editors can share an installation.

The new Hook runs on Node.js before model calls. It reads the event and can return a reminder. Check the requirements and decide whether to allow it.

Review pending changes and queued comments before sending a message in VS Code. By default, a new or queued message accepts pending edits in background files and leaves the active inline diff open. The next message clears queued comments even when automatic acceptance is off. [VS Code extension behavior](https://antigravity.google/docs/ide/extensions/vscode/)

> Confirm that the official 3.3.25 release is public. If you can’t verify it, stop without changing anything. Check the release asset and existing copies. Stop and tell me if installation would create a duplicate, files are locked or permissions are unclear. Explain the Hook and wait for my consent. Back up before replacing a copy. Install only where I asked and keep my personal rules, transition rules and settings. In a fresh session, use the active rule or Skill path to find the plugin root. Check for version `3.3.25` in its `plugin.json`. Leave personal host settings unread. Check separately whether the Hook ran and its reminder arrived on the first turn. If you can’t identify the active copy, tell me what’s missing and pause this practice check. Once you confirm the target version is loaded, review the non-sensitive sample I provide. List issues and leave the draft unchanged.

[Choose a scope, verify or restore](docs/user-guide.md#ag-install-en) · [Rebuild from a specific commit](docs/architecture.md#build-the-antigravity-delivery-package)

<a id="install-codex"></a>

### Install the 3.3.25 release for ChatGPT/Codex

Check the [latest release](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest) first. Until 3.3.25 is public, use the [3.3.24 instructions](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.md#get-started).

When you enable the input Hook, Accord stores your task input on this computer for recovery. It may include sensitive text. [Review what is kept after a session](docs/user-guide.md#input-retention-and-privacy) before you decide.

Select Codex in the [ChatGPT desktop app](https://learn.chatgpt.com/docs/app) or open Codex CLI. If you want to proceed, send this request from the profile where you want to use Accord.

> Confirm that the official 3.3.25 release is public. If you can’t verify it, stop without changing anything. Check this computer and the source, then help me install YIYUAN Accord for Codex from refs/tags/v3.3.25 in yiheng8023/YIYUAN-Accord on GitHub. Preserve my settings. If another version is installed, leave it in place and tell me. Before enabling the plugin or trusting Hooks, explain the effects and show me where to decide. After setup, verify which version loaded, whether the Hooks ran and whether the required tools connected.

If Codex asks you to review Hooks, use the indicator beside the desktop chat input or open **Settings → Hooks → YIYUAN Accord**. Choose **Allow** or **Trust** only for Hooks you accept. In the CLI, review the list with `/hooks`. If you’re unsure about any item, skip **Trust all** and ask the agent which features depend on it. [How Hook review works](docs/user-guide.md#first-installation-and-trust)

If the app asks for a new task, open it in the same Codex entry you used for installation. Once the agent verifies the loaded version and its tools, try asking “I’ll send Lin the quote by Friday. Lin still needs to confirm the acceptance date. Turn those notes into a to-do list.” Check that the list keeps your Friday deadline and marks the acceptance date as pending. Accord and the tools already in your host are enough for this task.

For a task run both ways, compare what each agent delivered and the time and tokens it used. [Ordinary-use evaluation](#ordinary-use-evaluation)

<details>
<summary>Manual installation steps and runtime requirements</summary>

Check the [latest release](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest) first. Until 3.3.25 is public, use the [3.3.24 instructions](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.md#get-started).

For the [released Codex plugin](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25), check the [entry requirements](docs/user-guide.md#current-entries-and-runtime). For 3.3.25, use Codex in the ChatGPT desktop app or Codex CLI. Work Local and the combined Chat and Work experience have yet to be verified. The host needs a compatible Node executable. Node 24 is the current tested recommendation. Ordinary use does not require Python. The Python badge covers repository development on 3.13–3.15. CI is configured for seven OS/version combinations, with 3.15 as the validation baseline. See [Contributing](CONTRIBUTING.md).

1. **Check before changing anything.** If plugins are disallowed or you want Accord to stay off, stop here. In the Codex profile you intend to use, check the `yiyuan-accord` source and any installed version. If either points to another release, follow the [update guide](docs/user-guide.md#troubleshooting-updates-and-exit). If v3.3.25 is registered, go to step 2. Only add a missing source, using that same profile. To roll back, [test recovery on a copy](docs/user-guide.md#troubleshooting-updates-and-exit) before following the [3.3.24 instructions](https://github.com/yiheng8023/YIYUAN-Accord/blob/473ad70bae3ac81a676e9a3e14463796089004c0/README.md#get-started).

   ```sh
   codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.25
   ```

2. **Install only if needed.** If **YIYUAN Accord** is missing, install it from the marketplace in the CLI’s `/plugins` menu or from the desktop plugin catalog. If Accord is already on, leave it on. In the CLI, `Space` toggles the selected plugin. Press it once only if Accord is off and you want it on. On desktop, check both global plugin access and Accord in the scope you use.
3. **Check for pending Hooks.** A Hook lets Codex run part of Accord when an event occurs, such as a task starting. After installation or an update, check **Settings → Hooks → YIYUAN Accord** on desktop or `/hooks` in the CLI. Review pending items and approve only those you accept. Leave disabled Hooks off unless you want to enable them. [Check installation, trust and loading](docs/user-guide.md#first-installation-and-trust)

**Ask the agent to verify what actually ran.** Installation, enablement, Hook trust and execution are separate checks. See the [user guide](docs/user-guide.md#english-user-guide) for full steps and troubleshooting, including the [entry conditions for IDEs, ChatGPT and Remote](docs/user-guide.md#current-entries-and-runtime).

</details>

## How it works

**When the task needs evidence.** Say you want a troubleshooting card for new users. The agent uses the app’s tools to read the instructions and draft the card. Accord helps it check installation, enablement, required trust and loading in the current chat separately. If the version changes, it revisits the affected steps. If a Hook needs your trust, the agent can prepare the other steps and leave that decision to you. [Compare two real attempts](#ordinary-use-evaluation)

**Picking up interrupted work.** Where the host supports it, the agent can check saved goals, inputs and open questions. If a request to send something was already in progress, it checks the original record. A missing receipt alone cannot justify sending it again. Even a confirmed send leaves a separate question. Did the recipient get it? [How the pieces fit together](docs/architecture.md#design-to-host) Each host has its own integration. Accord’s design is independent of any one vendor or model.

**Tracing a change.** In a supported Codex task, ask “Which deliverables need another look after this source changed?” Maintainers can trace a design responsibility to related capabilities, cases and sources. Each query uses evidence specific to its scope. [Relation graph and JSON queries](docs/architecture.md#querying-the-local-views) · [Acceptance criteria](docs/operations/ACCEPTANCE-v3.3.md#checks-3325)

In Codex, you can ask the agent to choose an enabled Skill for the task. This can include a Skill that usually needs to be named when the host and its author permit delegation. The agent checks the original instructions and how they helped with the result. In Antigravity, select a user-only Skill yourself through the host. Other hosts follow their own invocation rules. You decide on installations and new permissions. After a change or interruption, the agent checks which requirements and results still apply. [How Codex finds and uses Skills](plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md#discover-and-prepare) · [Further reading](docs/user-guide.md#principles-and-further-reading)

## What problem it addresses

- **Many tools, but you have to coordinate them.** Let the agent discover and coordinate host, Accord and third-party capabilities, including necessary settings and dependencies. It should involve you only when a decision, authorization or action needs your input.
- **Requirements change, but earlier work does not follow.** Incorporate additions and changes, correct affected work, and preserve requirements and results that remain valid.
- **Repeated failures, with the same approach again.** Help the agent check whether prior experience applies, distinguish useful investigation from repetition without progress, and verify the result after changing approach.
- **An interruption means explaining everything again.** Preserve goals, progress and unfinished work for recovery through supported host workflows.
- **Much activity, but no clear completion.** Check the agreed result, actual effects and cleanup, and explain what remains.

## Ordinary-use evaluation

**Which lists need to change when attendance changes?** In a patchwork class on Antigravity CLI 1.6.4, both runs updated attendance from 20 to 24 and fabric from 67 to 79 pieces. Both kept the group message on hold. The run with Accord read files eight more times during the correction. Two AI reviewers rated the outputs in each of four pairs equally usable. This small comparison cannot establish a general gain. [See the 3.3.23 tasks, results and usage](research/evaluations/accord-toggle-v1.md#release-pairs-3323) for the limits of this comparison.

In one Codex CLI 0.170 comparison, each configuration delivered a usable troubleshooting card without human intervention. The Accord card grouped installation, enablement, trust and loading checks. This run took 10.7 seconds longer and used 8,149 more tokens with Accord enabled.

| Setup | Time | Total tokens |
| --- | ---: | ---: |
| Host only | 33.1 s | 174,296 |
| Accord 3.3.17 | 43.8 s | 182,445 |

Totals include cached input. You can compare both outputs under the same test conditions. [Results and test conditions](research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)

In a separate Windows CLI review of bilingual release notes, the enabled r195 run inherited a flag that called for rechecking earlier workspace input. It timed out at 105.3 seconds without delivering. The next run, with Accord disabled for that process, delivered in 43.5 seconds. [Review outputs and starting conditions](research/evaluations/accord-toggle-v1.md#r195-cli-release-copy)

**We also use Accord to develop Accord.** Before one release, progress updates omitted work for about 13 hours. A user flagged the gap. We found no missing deliverables. In two short comparisons, both setups distinguished a change in priority from a cancellation. Using Accord cost more tokens in both runs. Whether Accord can catch omissions in long tasks before a user intervenes remains open. [What happened and what we tested](research/evaluations/accord-toggle-v1.md#priority-and-limits-3322)

## Before you use it

- Your chosen models, reasoning effort and usage limits remain in force. Accord cannot bypass host permissions or enable features you have disabled, and does not require resetting your environment. Subagents are optional.
- Each host controls the model, context window and long-running tasks. In Codex, an authorized handoff can start a new turn in the receiving conversation.
- With the Codex input Hook enabled, root-task input is retained locally for recovery and may contain sensitive text; ending a session does not necessarily delete it immediately. See [input retention and privacy](docs/user-guide.md#input-retention-and-privacy).
- Coordination may add context, latency and compute overhead. Existing qualification and CI have bounded scopes and do not replace a comparison of ordinary-use benefits. See [versions and evidence](docs/user-guide.md#versions-and-evidence).

## Optional recommendations

Accord works without either of these tools. Try them if you want more workflows or integrations.

- **CC Switch** manages extensions from a desktop app. Use **Skills** to add workflows and **MCP** to add servers that connect the agent to other tools or data. Use **Plugins** to add plugins for hosts that support them. Choose your host and enable the items you want. [CC Switch repository](https://github.com/farion1231/cc-switch)
- **Matt Pocock’s Skills** cover requirements, design, debugging, testing and code review. In CC Switch, add `mattpocock/skills` in the **Skills** repository manager. Open **Discover** to choose and install the workflows you want. You can add other compatible skill repositories the same way. [Matt’s Skills repository](https://github.com/mattpocock/skills) · [CC Switch Skills guide](https://github.com/farion1231/cc-switch/blob/v4.0.38/docs/user-manual/en/3-extensions/3.3-skills.md)

## Learn more and participate

[Contribution guide](CONTRIBUTING.md) · [Repository instructions for agents](AGENTS.md) · [Architecture diagram](docs/architecture.md#design-to-host) · [Host trials and related PRs](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#public-evidence-index)

- **Something got in your way?** Tell us what you tried and what happened. [Reporting guide](SUPPORT.md#start-with-what-you-need) · [Find or open a public issue](https://github.com/yiheng8023/YIYUAN-Accord/issues) · [Report a security issue privately](SECURITY.md#report-a-vulnerability). Keep credentials and private conversations out of public posts.
- **Reproducing a problem?** Compare the version and conditions in the trial records. An observation from one app helps. For example, after an update, an existing chat might show the old version while a new one loads the update. Remove private details before sharing.
- **Improving an integration?** See [what the adapters share and what each host handles](docs/architecture.md#future-host-adaptation-isolation-and-reuse). Observations, documentation fixes and code are welcome.

[User guide](docs/user-guide.md#english-user-guide) · [Current plan](docs/operations/PLAN-v3.3.md#current-work) · [Acceptance criteria](docs/operations/ACCEPTANCE-v3.3.md#checks-3325) · [History](docs/operations/CONTINUATION.md) · [Changelog](CHANGELOG.md)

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

Community support is best-effort. [Ask for help](SUPPORT.md#start-with-what-you-need)
