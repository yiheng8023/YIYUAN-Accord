# YIYUAN Accord

<p align="center">
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/yiheng8023/YIYUAN-Accord/validate.yml?branch=main&amp;label=CI&amp;logo=github" alt="CI 状态"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/releases/latest"><img src="https://img.shields.io/github/v/release/yiheng8023/YIYUAN-Accord?color=blue&amp;label=Release" alt="最新发布版本"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/stargazers"><img src="https://img.shields.io/github/stars/yiheng8023/YIYUAN-Accord?style=flat&amp;logo=github&amp;color=ffaa00" alt="GitHub Stars"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/network/members"><img src="https://img.shields.io/github/forks/yiheng8023/YIYUAN-Accord?style=flat&amp;logo=github&amp;color=grey" alt="GitHub Forks"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/actions/workflows/validate.yml"><img src="https://img.shields.io/badge/Python_CI-3.13%E2%80%933.15-3776AB?logo=python&amp;logoColor=white" alt="Python 3.13–3.15 CI 测试版本"></a>
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/actions/workflows/validate.yml"><img src="https://img.shields.io/badge/CI-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey" alt="Linux、Windows、macOS CI 平台"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/yiheng8023/YIYUAN-Accord?color=green" alt="Apache-2.0 许可证"></a>
</p>

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> | <a href="README.md">English</a>
</p>

**让工具适应人，而非人适应工具。**

YIYUAN Accord 是开源的人与 AI agent 协作系统。哪怕只有一个初步想法，也可以先告诉你平时用的 agent。Accord 帮它选用合适的工具、跟进未完成的工作，和你一起核对结果。

[试一试](#开始使用) · [应用与预览](#我的-agent-能用-accord-吗) · [如何配合](#如何工作) · [实测与不足](#普通任务的对照结果) · [参与共建](#进一步了解与参与) · [反馈问题](SUPPORT.md#先说明你需要什么)

## 开始使用

你说“我想在小区办个读书会，帮我写条邀请。”又补了一句“改成亲子场，先别发。”

你拿到的草稿可以是这样。

> 有没有邻居想和孩子一起读本书？欢迎带上孩子最喜欢的那本，咱们一起挑个时间吧！

**改稿继续，发送暂停。** Accord 帮 agent 跟上你的更正，核对邀请是否适合亲子参加，不合适就再改。草稿只交给你看。发不发、发给谁，由你决定。

<p align="center">
  <img src="docs/assets/reading-club/bookplate.zh-CN.svg" width="400" alt="读书会改成亲子场。核对邀请，不合适就再改，合适只把草稿交给你。发送暂停，等你另行确认。">
</p>

**收到试用邀请？** 请先看[随邀请收到的副本](docs/user-guide.md#invited-copy-zh)。试用期间跳过下方的公开安装步骤。

**想用公开版？** 可以在常用的应用里问。

**用的是 VS Code 里的 Antigravity 扩展？** 即使只发一句提问，也请先检查待审修改和排队批注。发送消息默认会接受后台文件的修改。即使关闭自动接受，发送后也会清空排队批注。[查看扩展说明](https://antigravity.google/docs/ide/extensions/vscode/)

> 我用的这个应用能用 Accord 吗？帮我查查 GitHub 上的 yiheng8023/YIYUAN-Accord，不要改动现有设置。查不到的地方请告诉我。要安装或启用什么，先说清楚有何影响，等我同意。

**先确认已公开发布的版本。** 先看[最新发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)。若 3.3.25 尚未公开发布，请继续用 [3.3.24 安装说明](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.zh-CN.md#开始使用)。 [查看验收进展](docs/operations/PLAN-v3.3.md#current-work)

按你使用的应用选择 [ChatGPT/Codex](#install-codex) 或 [Google Antigravity](#install-antigravity)。使用这两个插件都无需安装 Python。

## 我的 agent 能用 Accord 吗？

ChatGPT/Codex 和 Google Antigravity 提供正式插件。源码预览供开发者试用。每份实测记录都注明了当时的版本和条件。

| 你使用的应用 | 可用方式与实测范围 |
| --- | --- |
| <img src="https://openai.com/favicon.svg" width="24" alt=""> **ChatGPT / Codex** | **发行插件**。[请 agent 安装并核验](#install-codex) · [桌面端、CLI、IDE 和 Remote 的使用条件](docs/user-guide.md#当前入口与运行条件) |
| <img src="https://claude.com/icon.svg" width="24" alt=""> **Claude Code** | **源码预览**。[开发者本地构建（英文）](docs/architecture.md#local-claude-code-candidate) · [CLI 启动与恢复](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r208-host-preview) · [早期 Windows 桌面启动记录](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#claude-windows-startup-r131) |
| <img src="https://pi.dev/logo-auto.svg" width="24" alt=""> **Pi** | **源码预览**。请 agent [从源码生成试用文件，或核对已有文件](docs/architecture.md#local-pi-extension)（英文说明）。先查有无已加载的副本，再按需试用一个会话。[Skill 发现与调用](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-native-skill-entry) · [会话复验](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r233-multi-host-recheck) |
| ![](https://www.google.com/s2/favicons?domain=www.deepseek.com&sz=24) **DeepSeek Harness** | **宿主观察**。暂无正式适配包。[Windows 无头模式试用条件](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r229-deepseek-first-use) · [同一任务的两组结果](research/evaluations/accord-toggle-v1.md#r233-dsh-toggle-pair) |
| <img src="https://antigravity.google/assets/image/antigravity-logo.png" width="24" alt=""> **Google Antigravity** | **发行插件**。[从发行附件安装](#install-antigravity) · [桌面、CLI、VS Code 与独立 ACP 实测范围](research/evaluations/accord-toggle-v1.md#antigravity-entries-3322) |

<a id="install-antigravity"></a>

### 安装 Google Antigravity 插件 3.3.25

先看[最新发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)。若 3.3.25 尚未公开发布，请继续用 [3.3.24 安装说明](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.zh-CN.md#开始使用)。

在 [3.3.25 发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25)下载 `yiyuan-accord-antigravity-3.3.25.zip`，核对发行页的 SHA-256，保留原包，解压到新目录。只用其中的 `yiyuan-accord-antigravity` 文件夹。GitHub 自动生成的源码压缩包不含插件。桌面、CLI 与编辑器可能共用一份安装。

新版本在模型调用前通过 Node.js 运行 Hook，读取本次事件并按需提醒。请先核对运行条件，自行决定是否允许。

在 VS Code 中，请先审阅待处理的修改和排队批注。默认情况下，发送新消息或排队消息会接受后台文件的待审修改，当前文件的行内差异仍保留。即使关闭自动接受，发出下一条消息仍会清空排队批注。[官方扩展说明](https://antigravity.google/docs/ide/extensions/vscode/)

> 请先确认官方已公开发布 3.3.25。查不到就停下，保留现状。请先核对发行附件和现有副本。如果换装会造成重名、文件被占用或权限不明，先停下告诉我。请先说明 Hook 的影响，等我同意再继续。替换前先备份，只装在我指定的范围，保留个人规则、过渡规则和设置。在新会话中，从生效的规则或技能路径找到插件根目录，核对 `plugin.json` 中的版本号 `3.3.25`。不读宿主个人配置。另查首轮的 Hook 是否执行、提醒是否到达。若无法确认加载的是哪一份，请说明还缺什么，先不做这次验证练习。确认已加载目标版本后，再审阅我提供的不含敏感信息的练习稿。只列问题，保留原文。

[选择项目或用户安装、验证与恢复](docs/user-guide.md#ag-install-zh) · [从指定提交重建（英文）](docs/architecture.md#build-the-antigravity-delivery-package)

<a id="install-codex"></a>

### 安装 ChatGPT/Codex 正式版插件 3.3.25

先看[最新发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)。若 3.3.25 尚未公开发布，请继续用 [3.3.24 安装说明](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.zh-CN.md#开始使用)。

启用输入 Hook 后，Accord 会在这台电脑上保留任务输入，方便恢复工作，其中可能包含敏感文字。请先了解[会话结束后会保留什么](docs/user-guide.md#输入保存与隐私)。

在 [ChatGPT 桌面应用](https://learn.chatgpt.com/docs/app)中选择 Codex，或打开 Codex CLI。决定安装后，用你平时的配置把下面这段话发给 agent。

> 请先确认官方已公开发布 3.3.25。查不到就停下，保留现状。确认后检查电脑和来源，再从 GitHub 仓库 yiheng8023/YIYUAN-Accord 的标签 refs/tags/v3.3.25 帮我安装 YIYUAN Accord 的 Codex 正式版插件。保留已有配置。若有其他版本，先保留原安装并告诉我。启用插件和信任 Hook 前，请解释影响，告诉我在哪里自己决定。按这个入口的要求完成设置后，帮我核实实际加载的版本、Hook 是否执行、需要的工具能否连接。

如果 Codex 提示审阅钩子（Hook），点击桌面对话输入框旁的提示，或打开「设置 → 钩子 → YIYUAN Accord」。只对你认可的项点「允许」或「信任」。在 CLI 中输入 `/hooks` 查看列表。有拿不准的项就先别选「全部信任」，让 agent 说明会影响哪些功能。[了解 Hook 审阅](docs/user-guide.md#首次安装与信任)

如果界面提示新建任务，就在刚才安装 Accord 的 Codex 入口新建。agent 核实实际加载的版本和可用工具后，可以试一句“周五前我把报价发给小林，验收日期还等小林确认。请整理成待办。”看看结果是否保留了报价的截止时间，并把验收日期列为待确认。这件事用宿主原有工具和 Accord 就能完成。

想看同一项任务在启用和停用时分别交付了什么、花了多少时间和 token，可以看本页的[普通任务的对照结果](#普通任务的对照结果)。

<details>
<summary>查看手动安装步骤和运行环境</summary>

先看[最新发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)。若 3.3.25 尚未公开发布，请继续用 [3.3.24 安装说明](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/README.zh-CN.md#开始使用)。

安装 [Codex 正式版插件](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25)前请核对[入口条件](docs/user-guide.md#当前入口与运行条件)。安装 3.3.25 请用 ChatGPT 桌面应用中的 Codex 或 Codex CLI。Work Local 和 Chat 与 Work 合并后的入口仍待验证。请确保宿主能运行兼容 Node（当前受测推荐为 Node 24）。普通使用不需要 Python。Python 徽章标明仓库开发支持 3.13–3.15。CI 按操作系统配置了七种版本组合，以 3.15 为验证基准。参见[贡献指南](CONTRIBUTING.md)。

1. **先核对，再操作。** 如果宿主或组织不允许使用插件，或你想保持停用，到此即可。在要使用的 Codex 配置中核对 `yiyuan-accord` 来源和已安装版本。任一版本不符，先看[更新步骤](docs/user-guide.md#排查更新与退出)。已登记 v3.3.25 就直接看第 2 步。仅在缺少来源时，才用同一配置执行下方命令。如需回退，请[先检查旧版能否接续](docs/user-guide.md#排查更新与退出)，再看 [3.3.24 安装说明](https://github.com/yiheng8023/YIYUAN-Accord/blob/473ad70bae3ac81a676e9a3e14463796089004c0/README.zh-CN.md#开始使用)。

   ```sh
   codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.25
   ```

2. **按需安装。** 若未安装 **YIYUAN Accord**，在 CLI 的 `/plugins` 中选择来源安装，或从桌面端插件目录安装。已启用时无需切换。在 CLI 中，`Space` 会切换所选插件的状态。仅在 Accord 已停用且想启用时按一次。在桌面端，分别核对全局插件开关和目标范围内的 Accord 开关。
3. **查看有无待审的 Hook。** Hook 让 Codex 能在任务开始等时机调用 Accord。安装或更新后，打开桌面端的「设置 → 钩子 → YIYUAN Accord」，或在 CLI 中输入 `/hooks`。逐项审阅待确认的 Hook，只允许你认可的项。已停用的项可以保持停用。[核对安装、信任与加载](docs/user-guide.md#首次安装与信任)

**让 agent 核实哪些功能实际运行了。** 安装、启用、Hook 信任和实际执行需要分别核对。完整步骤和排查方法见[用户指南](docs/user-guide.md#中文使用指南)，IDE、ChatGPT 与 Remote 的使用范围见[具体入口条件](docs/user-guide.md#当前入口与运行条件)。

</details>

## 如何工作

**换到需要查证的任务。** 比如你要一张给新用户的排障卡。agent 用应用里的工具读说明、写卡片。Accord 帮它区分插件是否安装、启用、获得必要信任，以及当前会话是否真的加载。若版本变了，就复核受影响的步骤。需要你信任某个 Hook 时，agent 可以先整理其他步骤，把决定留给你。[看两组卡片的实测结果](#普通任务的对照结果)

**继续上次的工作。** 在支持的宿主中，agent 能核对已保存的目标、输入和未完事项。若中断前已经请求发送，却查不到结果，先查原来的发送记录。仅凭没有回执，不能再发一次。即使找到了发送记录，也要单独核实对方是否收到。[各方如何配合](docs/architecture.md#design-to-host) 各宿主用自己的方式接入，Accord 的协作原则不依赖某一家厂商或某个模型。

**查一处变化的影响。** 在支持的 Codex 任务中，可以问“原文变了，哪些交付要重查？”维护者也能从同一项设计职责查到受影响的能力、案例和来源。两种查询各用自己的依据。[关系图与 JSON 查询](docs/architecture.md#querying-the-local-views) · [验收标准](docs/operations/ACCEPTANCE-v3.3.md#checks-3325)

在 Codex 中，你可以让 agent 为任务选择已启用的 Skill。通常需要点名的 Skill，只有宿主和作者都允许代选时才包含在内。agent 会核对原文及其对交付的实际帮助。在 Antigravity 中，限用户调用的 Skill 需要你通过宿主亲自选择。其他宿主按各自的调用规则处理。安装扩展或需要新授权时由你决定。需求变化或工作中断后，agent 还要核对哪些要求和成果依然有效。[Codex 如何发现和使用 Skill](plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md#discover-and-prepare) · [进阶阅读](docs/user-guide.md#原理与进阶阅读)

## 它要解决什么问题

- **工具很多，却需要你自己调度。** 让 agent 按任务发现和协调宿主、Accord 及第三方能力，处理必要设置与依赖；只有确需你决定、授权或本人操作时才打扰你。
- **需求改了，旧成果没有跟上。** 跟进补充和调整，修正受影响的工作，保留仍然有效的要求与成果。
- **重复碰壁，仍沿原路重试。** 让 agent 核对以往经验是否适用，识别哪些尝试没有进展，并在改变方法后核验结果。
- **中断后，要重新交代一遍。** 在宿主支持的流程中保留目标、进度和未完事项，为继续工作提供恢复依据。
- **做了很多，却难以判断是否完成。** 按约定核对成果、实际影响和收尾情况，说明剩余问题。

## 普通任务的对照结果

**改了人数，哪些单子应该跟着改？** 在 Antigravity CLI 1.6.4 的拼布课任务里，两边都把人数从 20 改到 24，备料从 67 改到 79 块，也都保留了暂缓的群消息。启用侧在更正时多读了八次文件。两位 AI 评审都认为四对任务中每一对的成品同样可用。这批结果不足以证明普遍提效。[查看 3.3.23 的原题、计算和用量](research/evaluations/accord-toggle-v1.md#release-pairs-3323)

在 Codex CLI 0.170 的一次对照中，两组都交付了可用的排障卡，无需人工补救。启用 Accord 的卡把安装、启用、信任和加载四项检查放在了一起。这次启用组多用 10.7 秒和 8,149 个 token。

| 配置 | 交付耗时 | 累计 token（含缓存输入） |
| --- | ---: | ---: |
| 仅用宿主 | 33.1 秒 | 174,296 |
| 启用 Accord 3.3.17 | 43.8 秒 | 182,445 |

对照记录保留了两份成品和这次运行的条件。[查看两组结果和受测条件](research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)

另一次 Windows CLI 双语发版文案审阅中，启用 r195 的会话继承了要求重核早先工作区输入的标记，105.3 秒后超时，未能交稿。随后在进程内停用 Accord 的一组用 43.5 秒交稿。[两组交付与起始条件](research/evaluations/accord-toggle-v1.md#r195-cli-release-copy)

**我们也用 Accord 开发 Accord。** 一次发版前，进度表有约 13 小时没列全在做的事。用户提醒后，我们核对了交付物，没发现必交项缺失。后来用两组短任务对照，启用和停用都能分清“先做别的”和“取消这项”，启用时用量更高。长任务中能否在用户提醒前发现遗漏，仍待验证。[现场记录和对照](research/evaluations/accord-toggle-v1.md#priority-and-limits-3322)

## 使用前需要知道

- 你的模型、推理强度和使用限制继续有效；Accord 不能越过宿主权限、替你启用已关闭的功能，也不要求先重置现有环境。你可以自行决定是否启用 subagent。
- 模型、上下文窗口和长任务的运行方式由宿主控制。在 Codex 中，经授权的交接可以让接收方在另一条对话中继续执行。
- 启用 Codex 输入 Hook 后，根任务输入会保留在本机用于恢复，可能包含敏感文字；退出会话不一定立即删除。见[隐私与保存](docs/user-guide.md#输入保存与隐私)。
- 额外协调可能增加上下文、耗时和计算开销。已有验收和 CI 各有适用范围，不能替代普通使用中的收益对照。见[版本与证据](docs/user-guide.md#版本与证据)。

## 可选推荐

使用 Accord 无需安装以下工具。想给 agent 增加工作流或集成时，可以按需选用。

- **CC Switch** 把扩展管理集中在一个桌面应用里。「Skills」可以添加技能，「MCP」可以添加让 agent 连接其他工具或数据的服务。从「插件」页可为支持的宿主添加插件。选定你使用的宿主，再启用需要的项目。[CC Switch 仓库](https://github.com/farion1231/cc-switch)
- **Matt Pocock 的 Skills** 提供需求梳理、设计、故障诊断、测试和代码审查等工作流。使用 CC Switch 时，在「Skills」的仓库管理中添加 `mattpocock/skills`，再到「发现」中挑选并安装所需技能。其他兼容的技能仓库也可以用同一方法添加。[Matt 的 Skills 仓库](https://github.com/mattpocock/skills) · [CC Switch 技能管理指南](https://github.com/farion1231/cc-switch/blob/v4.0.38/docs/user-manual/zh/3-extensions/3.3-skills.md)

## 进一步了解与参与

[贡献指南](CONTRIBUTING.md) · [仓库协作规范（AGENTS.md）](AGENTS.md) · [架构图](docs/architecture.md#design-to-host) · [试用与复现记录](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#public-evidence-index)

- **使用时遇到困难**，说说你想做什么、实际发生了什么。[怎样反馈](SUPPORT.md#先说明你需要什么) · [查找或提交公开 Issue](https://github.com/yiheng8023/YIYUAN-Accord/issues) · [私下报告安全问题](SECURITY.md#report-a-vulnerability)。请勿公开凭据或私密对话。
- **想复现一个问题**，请对照实测记录中的版本和条件。只用过一个应用也能帮忙。比如，更新后原对话仍显示旧版本，新对话却已生效。分享时请隐去私人信息。
- **想改进适配**，先看[哪些职责共用，哪些由宿主实现](docs/architecture.md#future-host-adaptation-isolation-and-reuse)。欢迎提交观察、文档修订或代码。

[用户指南](docs/user-guide.md#中文使用指南) · [当前计划](docs/operations/PLAN-v3.3.md#current-work) · [验收依据](docs/operations/ACCEPTANCE-v3.3.md#checks-3325) · [历史记录](docs/operations/CONTINUATION.md) · [更新日志](CHANGELOG.md)

## 愿景与共创

**宣言：助力每一个梦想。**

项目开源，不以盈利为目标，以工业/商业生产级质量为建设方向，追求平权、普惠和用户自主。项目决策以用户权益、可验证价值和可持续维护为依据；商业资助和平台关系不改变供应商中立原则。

易元联创（YIYUAN NEXUS）将持续探索人机协作及相关领域。Accord 会随前沿智能、人与机器能力及协作方式演进；当使命完成、被更好的机制承接或不再需要时，也应能负责任地有序谢幕。

目前仅有一名作者兼维护者，能力、精力和资源有限。欢迎社区联合创作、协同前行；更多宿主适配等方向会持续评估，不预设未来版本号、日期或兼容性承诺。

## 社区

[贡献指南](CONTRIBUTING.md) · [问题与建议](https://github.com/yiheng8023/YIYUAN-Accord/issues)

### 贡献者

诚挚感谢所有贡献代码、评审、文档、问题报告与证据的参与者。

<p align="center">
  <a href="https://github.com/yiheng8023/YIYUAN-Accord/graphs/contributors">
    <img src="https://contrib.rocks/image?repo=yiheng8023/YIYUAN-Accord" alt="YIYUAN Accord 贡献者">
  </a>
</p>

### Star 增长趋势

[![YIYUAN Accord Star History](https://api.star-history.com/svg?repos=yiheng8023/YIYUAN-Accord&type=Date)](https://star-history.com/#yiheng8023/YIYUAN-Accord&Date)

## 自愿赞助与支持

赞助完全自愿。

赞助不购买支持 SLA、处理优先级、发布权限、安全保证、治理例外、功能承诺或对技术决策的影响力。

如果 Accord 对你有所帮助，可以通过仓库所有者的[公开 PayPal 页面](https://www.paypal.com/ncp/payment/LNTF8KXGJXMZY)支持维护。

<table>
  <tr>
    <th width="300">微信支付（人民币）</th>
    <th width="300">支付宝（人民币）</th>
  </tr>
  <tr>
    <td align="center" valign="middle" width="300" height="430"><img src="docs/assets/sponsoring/wechat-pay.png" alt="微信支付自愿赞助收款码" width="260"></td>
    <td align="center" valign="middle" width="300" height="430"><img src="docs/assets/sponsoring/alipay.png" alt="支付宝自愿赞助收款码" width="260"></td>
  </tr>
</table>

付款前请核对收款方。完整条款见 [`SPONSORING.zh-CN.md`](SPONSORING.zh-CN.md)。

## 许可与支持

由 [yiheng8023](https://github.com/yiheng8023) 维护的独立社区项目，采用 [Apache-2.0](LICENSE)，按“原样”提供；不是宿主厂商的产品或官方背书。名称、商标及第三方声明见 [NOTICE](NOTICE)、[许可政策](docs/license-policy.md)与[第三方声明](THIRD_PARTY_NOTICES.md)。用户仍需审查输出并遵守适用规则，正式发布不保证特定用途的适用性或生产安全。

社区会尽力提供帮助。[如何求助](SUPPORT.md#先说明你需要什么)
