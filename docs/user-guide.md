# User guide / 用户指南

[中文](#中文使用指南) · [English](#english-user-guide) · [README](../README.md)

## 中文使用指南

本页承接 README 的安装、使用、隐私与原理细节。它说明当前发行的条件，不把通用设计、源码接口或历史验证当作所有宿主都已支持的承诺。

### 当前入口与运行条件

Accord 的通用设计与模型厂商、宿主适配分离。请先核实 [3.3.25 发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25)。3.3.25 有两个插件。ChatGPT/Codex 适配涵盖下列 Codex 本地入口、限定的 SDK 职责，以及手机通过 Remote 与获准电脑收发同一任务的消息和结果。Google Antigravity 从[发行附件安装](#ag-install-zh)。仓库另提供 Claude Code 的适配器候选构建、Pi 会话扩展和 DeepSeek Harness 的项目级 Skill 装配指引。[其他宿主版本与实测](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r233-multi-host-recheck)

ChatGPT/Codex 从指定标签安装，Antigravity 使用发行页的 ZIP。若该版本尚未发布，请用[已发布版本](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)随附的安装说明。

**Antigravity 的入口差异。** 桌面与 CLI 可共用全局插件目录。切换到 CLI 或编辑器后，先在[实际使用的入口](../research/evaluations/accord-toggle-v1.md#antigravity-entries-3322)确认插件可用。仅限用户调用的 Skill 需由你亲自选。[官方 VS Code 扩展](https://antigravity.google/docs/ide/extensions/vscode/)默认会在发出新消息或排队消息时接受后台文件的待审修改。当前文件的行内差异仍保留。即使关闭自动接受，下一条聊天消息仍会清空待发的代码批注。请先审阅修改和批注，再决定是否发送。Windows 上若要替换正在使用的全局插件，请先保存工作并正常退出桌面应用，以免文件被占用。

**找不到 Work 标签页？** [Chat 和 Work 正在分批合并](https://help.openai.com/en/articles/20001733-bringing-chat-and-work-together-in-chatgpt)。界面合并后，直接在对话里提需求即可。旧本地对话请回原电脑查找。桌面 Codex 有独立的入口和记录。使用 Accord 3.3.25 时，打开桌面 Codex 或使用 Codex CLI。合并后的对话能否加载 Accord 仍待实测。

以下入口条件最初于 **2026-11-14** 结合[官方插件文档](https://learn.chatgpt.com/docs/plugins#use-plugins-from-a-supported-surface)、[共享配置说明](https://learn.chatgpt.com/docs/developer-settings)与[仓库实际入口记录](../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-14-chatgptcodex命名与ide入口纠正)核对。共同配置和后端机制按适用条件复用；安装执行者须核对实际版本、有效设置及入口差异。

| 入口 | 当前使用说明 |
|---|---|
| Codex CLI、ChatGPT 桌面中的 Codex | 使用实际支持插件、Hook 与 MCP 的版本和作用域，完成启用与 Hook 信任后核验加载。 |
| VS Code 中的 Codex 扩展 | 在桌面和扩展打开同一项目，即可从任一端打开并继续当前 Codex 对话。VS Code、Cursor 和 Devin Desktop（原 Windsurf）等兼容编辑器使用官方 Codex 扩展时，适用同一规则。[产品更名公告](https://devin.ai/blog/windsurf-is-now-devin-desktop) |
| 桌面本地任务（Work Local） | 3.3.25 暂未纳入正式支持。编排和执行均在本机的 Work 任务仍可使用原有 Hook。由 agent 核实当前任务实际加载了哪些插件。[OpenAI Hook 支持](https://learn.chatgpt.com/docs/hooks) |
| 云端编排（含 Synced Work） | 即使工具能在所连电脑上执行，云端编排也不会加载 Accord 插件自带的 Hook。只有符合条件的工作区可使用管理员配置的全局 MCP Hook。[云端 Hook 兼容范围](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration) |
| 手机 Remote 与所连电脑 | 在 iOS 打开 Codex（仍显示 Remote 时用原入口），选择所连的 Mac 或 Windows 电脑及同一项目和任务。Android 以实际显示的远程连接入口为准。手机可补充要求、审批、核对结果。电脑运行 Accord，保留权限与恢复状态。重连后对回同一任务。 |
| SDK、普通 Chat、网页 Chat、其它 IDE | SDK 的版本绑定后端验证不产生通用安装界面；普通 Chat 独立用途、网页 Chat、JetBrains 与 Xcode 未纳入当前适配承诺。按具体路线的证据判断。 |

2026-11-22 再次核对时，官方插件页仍指导用户从 ChatGPT 桌面端或 Codex CLI 安装，并将 IDE 扩展列为不支持插件。仓库保留了特定 VS Code 扩展构建中的管理界面、原生指导送达、MCP 应答和输入恢复记录。首次安装请从桌面或 CLI 开始。已配置的项目可以在兼容 IDE 与桌面之间继续对话。[对话同步说明](https://learn.chatgpt.com/docs/developer-settings#ide-extension-sync) · [官方入口说明](https://learn.chatgpt.com/docs/plugins#use-plugins-from-a-supported-surface) · [已测扩展构建](../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-14-chatgptcodex命名与ide入口纠正)

桌面端能否选择执行环境，取决于实际版本、账号与工作区。Work Cloud 可在云端协调并连接获准的本机工具和文件。云端编排限管理员配置的全局 MCP Hook，本地插件的命令 Hook 不会随连接生效。使用 Accord 的命令 Hook 或状态 MCP 时，请核对该任务的本地编排、执行和实际加载。Work 的执行环境无法确认时，可在桌面 Codex 中选择已验证的本机项目。启用 Work Cloud 的本机访问后，旧任务仍按原模式核验。[跨设备接续](https://learn.chatgpt.com/docs/use-chatgpt-for-work#continue-a-chat-across-devices) · [Hook 支持](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration)

[手机上的 Codex](https://learn.chatgpt.com/docs/mobile) 也可以选 [Cloud](https://learn.chatgpt.com/docs/cloud)。要继续本机的 Accord 任务，请先核对所选电脑与项目。[跨主机移交](https://learn.chatgpt.com/docs/remote-connections#hand-off-a-chat-between-hosts)会一起转移现有聊天与 Git 状态。由聊天请求移交时，须在另一条聊天里指明目标。另起接班任务还要核对原件、暂停事项和谁能继续写入。

当前 Hook 和状态 MCP 通过独立的 `node` 命令运行。安装执行者应确认**实际宿主进程**能找到兼容 Node；另一个终端能运行，或宿主内部自带 Node，都不能替代该核验。

- 当前受测推荐为维护中的 Node 24。CI 使用 Node 24，本地有限检查覆盖 24.19.0、24.21.0；最低兼容版本、其它主版本及全部 24.x 补丁未获统一验证。见[运行时评估](../research/reviews/2026-10-09-node-runtime-compatibility.md)。
- 优先复用合适的已有运行时；缺少依赖时，由执行者说明并在必要授权内准备。普通入口不需要 Python、第三方 npm 包、额外模型部署、评估模型账号或第三方 Skill/MCP 服务；具体任务可能另需工具或访问条件。
- 有限范围转移与可选 SDK 记录器需要 Node 内建的 `node:sqlite.DatabaseSync`；入口加载、状态读取和 Skill 库存不打开该记录器。共用解释器的其它组件须同时满足双方要求。

<a id="invited-copy-zh"></a>

### 受邀试用的版本还没发布，怎么核对？

你可以直接说自己想做的事，由协助者处理下面的文件和命令。只用你同意的独立测试环境。安装、启用和信任由你决定，可以拒绝或随时退出。如果材料不全、已有同名来源或插件，或可能影响日常设置，先停下，保留原状。

**在哪里继续？** 如果试用的是单独打开的 Codex 命令行窗口，在浏览器登录后请回到刚才的试用窗口。查看插件和做任务都在这里。日常 ChatGPT 的插件列表不会显示这份临时安装。找不到原窗口时先停下，不必重新安装。

**给协助者。** 先用单独确认的提交号和校验值核对说明及随附文件。解释要登记的来源、会保存的输入、运行的程序与还原办法，获准后只走约定的入口。

- **Google Antigravity 桌面端。** 保留原 ZIP。[核对整包与 ZIP 注释中的 `build.json`](architecture.md#build-the-antigravity-delivery-package)，在空目录解压。只把唯一的 `yiyuan-accord-antigravity` 文件夹放到新项目的 [`.agents/plugins/yiyuan-accord-antigravity`](https://antigravity.google/docs/plugins/)，打开就应能看到 `plugin.json`。模型调用前会用 Node.js 运行 [`PreInvocation`](https://antigravity.google/docs/hooks/)。核对实际来源、文件和首轮提醒是否到达。
- **ChatGPT/Codex 命令行。** [本地市场根目录](https://developers.openai.com/plugins/build/plugins)要同时包含 `.agents/plugins/marketplace.json` 和它引用的 `plugins/yiyuan-accord-codex/`。先隔离试用者的用户目录。若使用现有系统账户，给试用进程单独设置 `CODEX_HOME` 和 `YIYUAN_ACCORD_TASK_STATE_DIR`，各指向不同的专用空目录。只改前者时，任务输入仍可能写入日常用户目录。安装前核对进程实际使用的路径。用 `codex plugin marketplace list` 排查同名来源。用 `codex plugin marketplace add` 加上已核过的市场根目录绝对路径来登记，再查一次列表。只有路径相符且获准安装时，才运行 `codex plugin add yiyuan-accord-codex@yiyuan-accord`。

  仍在这个试用环境中打开 Codex CLI。在 [`/plugins`](https://learn.chatgpt.com/docs/plugins) 核对来源和启用状态。由试用者决定是否启用，再由本人在 [`/hooks`](https://learn.chatgpt.com/docs/hooks#plugin-bundled-hooks) 审阅 Accord 的待审项。拒绝、暂缓或无法单独确认同意项时，保留原设置，跳过需要这些 Hook 的步骤。

在新对话核对加载路径和版本。Codex 请核对生效副本的 `.codex-plugin/plugin.json`。获准后用一条不含隐私的请求核实本次输入 Hook 是否执行。有本次输入回执时，再核对 `status.storage` 所示的任务目录。没有回执就保留未核实项，不反复要求授权。路径不符时停下，不改用公开旧版。结束时恢复原环境，核对日常目录和试用记录的去留。

### 首次安装与信任

<a id="ag-install-zh"></a>

#### 安装和更新 Google Antigravity 插件

1. **获取并核对发行包。** 3.3.25 发布前请用 [3.3.24 的安装说明](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/docs/user-guide.md#ag-install-zh)。发布后在 [3.3.25 发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25)找到 `yiyuan-accord-antigravity-3.3.25.zip`。核对 SHA-256，保留原 ZIP，解压到空目录。找不到对应附件或校验不符时保留原安装。下方的 `<插件目录>` 指解压后的 `yiyuan-accord-antigravity`，里面有 `plugin.json`。[构建记录 `build.json`](architecture.md#build-the-antigravity-delivery-package) 保存在 ZIP 注释中，解压后请回原包核对。
2. **核对现有安装。** 查用户目录 `~/.gemini/config/plugins/`、项目目录 `.agents/plugins/` 和桌面 Customizations。有 CLI 时可用 `agy plugin list` 查用户安装。项目副本不保证隔离。记录路径、版本和启用状态。想换安装范围时，先检查装完会不会多出同名副本。按名称停用可能影响两份。分不清生效来源或影响范围时，先保留原状。
3. **已有安装时，先备份再换装。** 将可用副本备份到插件搜索目录之外，保留个人规则、过渡规则与设置。保存工作，正常关闭占用该副本的应用或编辑器窗口。保留其他窗口仍在用的共享服务。若文件仍被占用，停止换装并核实旧文件，勿强制覆盖。
4. **只装一份。** 3.3.25 提供五个 Skill、一条规则和一个 Hook。宿主每次调用模型前用 Node.js 运行 `PreInvocation`，根据本次事件按需提醒。3.3.24 没有这项 Hook。请自行决定是否允许，拒绝或不可用时保留原设置。由 agent 核对新会话实际加载与提醒是否到达，回退或卸载后检查有无残留。有 CLI 时先运行 `agy plugin validate "<插件目录>" --strict --json`。验证失败就停。
   - **仅此项目**。将插件目录放在该项目的 `.agents/plugins/yiyuan-accord-antigravity/`。
   - **跨项目共享**。用 `agy plugin install "<插件目录>"` 安装到用户范围。没有 CLI 时，可按[宿主说明](https://antigravity.google/docs/plugins/)将插件目录放入上述用户目录。
   - **更新或迁移**。更新时沿用原范围。手动替换前，先把已确认的旧副本移出搜索目录。若已获准切换范围，先确认旧副本不再加载。
5. **在使用的入口验证。** 在 VS Code 中，请先审阅待处理的修改和排队批注。默认情况下，发送新消息或排队消息会接受后台文件的待审修改，当前文件的行内差异仍保留。即使关闭自动接受，发出下一条消息仍会清空排队批注。新开会话，从生效的规则或技能路径定位插件根目录，核实其中 `plugin.json` 的版本号 `3.3.25`。不读取宿主个人配置。如果无法确认生效副本和版本，先停下这次核验，其他工作可继续。确认目标副本已加载后，用不含敏感信息的练习稿让 agent 只列问题，对照原稿检查回复和文件，确认原文未改。只有菜单或任务结果，仍无法确认使用了哪份插件。桌面、交互 CLI、非交互 CLI、官方 VS Code 扩展与独立 `agy acp` 客户端按实际使用分别核实。官方扩展按窗口管理服务。使用 `agy -p` 时还要查工具结果。
6. **恢复或移除。** 若需恢复，用备份在原范围重装，恢复原启用状态。停用或移除前，先核对其他项目和入口的依赖，再用[宿主插件管理](https://antigravity.google/docs/plugins/)处理指定副本。在 `agy` 1.6.1 中，`plugin uninstall` 会把 `--help` 当作插件名。用新会话复查设置和实际效果。卸载用户副本后，检查项目副本是否仍在加载。确认过渡规则的职责已由正式包接管后，再单独决定是否移除这些规则。

**命令成功就说明收到了提醒吗？** 不一定。测试中，宿主找不到 Node.js 时仍能返回正文。让安装执行者在实际入口分开核对命令能否运行、提醒有没有到达和结果是否正确。无需为了核实而改变信任设置。[调用前提醒的实测](../research/evaluations/continuity-3325.md#hook-3325)

**独立 `agy acp` 拒绝编辑后没有文字？** 保留拒绝决定，先核对工具记录、目标内容和待写操作。别重发原请求。若仍不清楚，确认发送不会连带接受其他改动后，可以问“只读核对刚才那份文件。现在能直接用吗？还差什么？不要重试编辑。” [实测中追问能查清结果](../research/evaluations/continuity-3325.md#acp-callbacks-3325)，首次拒绝后仍没收到说明。

比较[各入口的已知限制](../research/evaluations/accord-toggle-v1.md#antigravity-entries-3322)或[从同一提交重建附件](architecture.md#build-the-antigravity-delivery-package)。

核实加载后，可以用一份不敏感的练习稿试试“只列出问题，保留原文”。对照原稿检查改动。[可直接给 agent 的安装请求](../README.zh-CN.md#install-antigravity)和[实际任务对照](../research/evaluations/accord-toggle-v1.md#release-pairs-3323)分别说明如何开始、怎样判断结果。

#### 安装和更新 ChatGPT/Codex 插件

3.3.25 公开发布后再使用本节命令。未发布时请看 [3.3.24 安装指南](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/docs/user-guide.md#首次安装与信任)。

三个动作分别完成：**安装插件、启用插件、信任 Hook**。还需确认实际加载，不能只看“已安装”。已经安装的用户可直接看[更新步骤](#排查更新与退出)。

1. 先确认你希望启用 Accord，且宿主和组织允许使用插件。若希望保持停用或当前不允许使用，到此即可。核对目标入口、运行时和配置目录，再对照正式发行的 tag 检查已有来源和插件版本。同名来源或已装版本不符时，先看[更新步骤](#排查更新与退出)。正式版本见 [Releases](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)，插件 ID 为 `yiyuan-accord-codex`，来源名为 `yiyuan-accord`。
2. 已登记目标来源就跳过这条命令。缺少来源时，你或已获授权的 agent 可用宿主的插件管理入口登记。若用终端，先确认它和目标入口使用同一 Codex 配置目录，包括自定义的 `CODEX_HOME`。如需回退，请[先检查旧版能否接续](#排查更新与退出)，再看 [3.3.24 安装指南](https://github.com/yiheng8023/YIYUAN-Accord/blob/473ad70bae3ac81a676e9a3e14463796089004c0/docs/user-guide.md#首次安装与信任)。[官方 marketplace 命令](https://developers.openai.com/plugins/build/plugins#add-a-marketplace-from-the-cli)

   ```sh
   codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.25
   ```

   确认目标入口能看到 `yiyuan-accord`。仅在缺少 YIYUAN Accord 时，从 CLI 的 `/plugins` 中选择该来源安装，或在桌面插件目录中安装。登记仓库来源不代表已进入官方公共目录。
3. 核对目标范围内 Accord 的当前状态。CLI 的 [`/plugins`](https://learn.chatgpt.com/docs/plugins) 中，`Space` 会切换已安装项的状态。只有当前停用且你希望启用时，才按一次。桌面端分别核对全局插件开关和 Accord 的开关。
4. **有待审的 Hook 时，由你决定是否允许。** 在桌面端点击对话输入框旁的提示，或打开 **设置 → 钩子 → YIYUAN Accord**。在 CLI 中输入 `/hooks`。逐项审阅，只允许你认可的项。若界面只提供「全部信任」，有一项不认可就先别确认。已信任的项无需重复确认，主动停用的项可以保持停用。按当前[插件 Hook 规则](https://learn.chatgpt.com/docs/hooks#plugin-bundled-hooks)，Codex 会跳过未获信任的插件 Hook。更新时若随附脚本发生变化，即使定义没变也需复审。旧版的提示可能不同，请核对所用入口的[审阅与信任](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks)状态。

   让 agent 在你实际使用的入口核对状态。仅凭 CLI 中的信任记录，无法判断桌面端是否已加载。若你暂不允许某项，或当前入口没有审阅方式，agent 应说明受影响的功能，继续不受影响的工作。不要替用户授权、修改信任摘要或跳过逐项审阅。

5. 核对插件来源、版本、实际 Hook 参与和所需的 MCP 连接。首次安装按所用版本完成会话初始化。升级或回退时保留原任务的暂停与未完工作，完成宿主要求的确认后，先查原会话能否加载目标版本。原会话无法切换时，再按该入口支持的方式重载或接续任务。

在实测的 Codex CLI 0.171.0 中，`/hooks` 的勾选框控制启用，详情里的 `Trust` 显示信任状态。事件总列表底部若显示 `t trust all`，按 `t` 可一次确认所有待审阅项。先审阅列表，仅在同意其中每一项时使用。[该版本的菜单实现](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/tui/src/bottom_pane/hooks_browser_view.rs)

如果已经授权 AI agent 安装插件，可以直接这样说：

> 请核对 https://github.com/yiheng8023/YIYUAN-Accord 的 refs/tags/v3.3.25 和我的宿主条件，保留无关配置、已有插件和未完工作，在授权范围内完成安装并验证生效。遇到需要我决定的插件启用、Hook 信任或本人操作时，先把具体事项与影响准备好再告诉我。

插件未启用或 Hook 未获信任时，不能依赖 Accord 自己完成这些前置动作。宿主提供的可选 `onboardingSkill` 声明也不保证存在独立 Setup 按钮；普通安装请求可由已有健康执行者处理，无需反复寻找或重装。

### 从目标开始

先给 agent 材料，再说清你想拿到什么。例如：“请把这两份记录整理成待办，标明哪些已完成、哪些现在能做、哪些要等。每条注明依据。”也可以直接交代要修改什么，或请 agent 核对进度后继续未完工作。你无需先选 Skill、工具或检查点格式。

交给同事的待办，agent 应在交付前核对谁负责、哪些事还在暂停。例如，你只改了发报价的日期，草稿就应保留你是发送人。你可以直接指出“我只改了日期”。agent 应按原话修正受影响的内容，保留你明确转交的工作。[待办与交接对照](../research/evaluations/accord-toggle-v1.md#pi-reader-3321)

换对话后，你可以说“接着做上次的报价，日期按我回到第一段补的那条，先别发”。有无工作区都要核实新对话能读到哪些原件。能查到的，agent 应自己核对。若只有日期缺失，它仍可以核好金额，等日期确认后再定稿。

工具、设置和集成交给 agent 按需处理。应用已有的能力够用，就可以直接做。已启用的 Matt Skills 等工作流能提高质量或减少返工时，agent 会按作者允许的方式使用。CC Switch 等管理工具可选。遇到能力缺口或有更好的办法时，agent 应按需比较宿主市场或公开来源中的方案。

**菜单里有这个技能，为什么没用？** 有的技能只能由你选择。你可以先问“它能帮我做哪一步”，不用背命令。比如你想梳理项目架构，名称相近的会话日志分析技能未必合适。只有确实有帮助且需要你选时，agent 才应说明用途和可用入口。你不选也能继续做其他已获准的事。

讨论几个候选时，先用普通名称。有些应用会把正文里的命令当成选择。选了技能，读其他会话、外发或部署仍要分别核对权限。停用旧的过渡规则后，沿用宿主支持的入口。若没有经过核实的自动选择方式，就保留手动选择。请勿凭名称或一个开关放宽限制，也不用把隐藏技能复制到别处。[各宿主的差异](architecture.md#skill-selection-3324)

例如，你想临时试用一个扩展，又想保留原配置。agent 应先查有无可复用的版本。需要新安装、启用或信任时，它应说明会改变什么、如何恢复，请你决定。由你亲自确认的步骤完成后，agent 应接着核实效果。替换或移除扩展前，还要查清谁在用它、替代方案是否有效、能否恢复。

有时 agent 能在目录中找到工作流，当前会话却无法读取它的原文。遇到这种情况，agent 应说明哪些内容还没核实，先用已有材料完成能做的部分。只有原文会影响交付时，才需要你提供材料或决定是否开放相应访问。

**什么时候需要我来选？** [选择与授权](operations/ACCEPTANCE-v3.3.md#entry-choice-3323)要求先用已有授权。例如，你已委托核对四份报表，拒绝发送后，独立核对仍可继续。允许本机读取和导出空模板，仍须另核原文能否交给外部校对。某个工作流若只允许本人启动，agent 应说明来源和影响，等你在应用里选择。同一次调用跨轮继续，无须重选。遇到几项决定，你可以分别拒绝。若回复可能顺带接受其他修改或清空待发批注，agent 应先说明已知影响，暂停这种确认方式。独立且已获准的工作仍可继续。

例如，核账与检查异常两个技能都能帮上忙。若需要你决定，agent 应说清每项多做什么、用哪些数据和额外代价。你可以只选一项，也可以都不用，改用已获准的普通办法。这次选择不改变长期设置。若拒绝读取账本，换工具也不能读。

维护项目时直接说明需要修复的现象。你、宿主和作者都允许时，agent 可根据诊断、写作或审阅的需要，代选通常要点名的工作流。若两种修复思路需要同一段历史作起点，且分别验证有助于选择，agent 可在已有授权内使用宿主分支，把核实的发现带回主线。简单工作在原聊天直接完成。遇到工具缺口或反复绕行时，应主动比较可用方案。

**长聊天什么时候会交接？** 多次压缩时，先看工作还有没有推进，以及重建是否正在妨碍交付。次数本身不能决定换会话。压缩后还能保留目标、暂停和未完事项，并完成下一步时，可以留在原聊天。如果继续工作会丢失这些信息，或剩余空间不足以完成下一步和必要的恢复，agent 应主动准备交接。入口须能在你的授权内启动接收方。接收方核对原件，交付首项实际结果或说明有据可查的暂停，才算接管。任务涉及写入时，还要确认同一份工作只有一方在写。入口受限时，agent 应说明具体卡在哪一步，并保留源端恢复能力。[本期压缩观察](../research/evaluations/continuity-3325.md#continuity-3325) · [3.3.20 的实测与限制](operations/PLAN-v3.3.md#r228-continuity)

**一次任务里，agent 具体帮了什么？** 在一次开发维护中，受托 agent 要回答“命令失败后，能否更早提醒”。它自行查阅宿主文档、试了两种退出结果。维护者随后把有效的方法接入开发包。在桌面内核使用预设收尾回复的试验中，失败提示已进入该回复的输入。另一次，作者先提醒留意可用的 Skill，协调者才代选平时需要点名的复盘方法，交出了用例漏检原因。两次记录分别说明了谁先提出方法、实际改进了什么。日常任务可以直接说目标。[维护实证与适用范围](operations/PLAN-v3.3.md#r158-work)

Accord 的目标是让 agent 按实际任务研究可行性，发现宿主设置、选项、模型、权限、工具、项目和会话操作、记忆、自动化及扩展能力，协调需要的部分并验证结果。工具列表不是发现范围的全集，发现也不代表全部启用。已选模型、推理强度、限制和用户操作继续有效；不要求先重置环境，不因发现另一种配置便擅自改回默认。

是否启用 subagent 由你决定。无法委派时，单个 agent 可继续完成力所能及的工作，并说明还缺哪些核验。委派不自动授权改变主模型。变更固定选择或跨越既有授权未涵盖的账户、数据、服务商与重大费用边界时，先说明影响并取得必要决定；已有明确授权不重复索取。

开始、过程与结果可以反馈、并行和嵌套。组件帮助保持目标、解释变化、修正受影响产物、恢复未完工作，并核验交付和资源后态；它不要求所有调用经过一个统一代理。第三方 App、Skill、MCP 等按用途组合、复用和退出，保护用户与其它任务仍在使用的共享依赖。

### 输入保存与隐私

在 Codex 中启用输入 Hook 后，根任务的原生输入文字保留在本机既有回执中，用于恢复。每份回执上限为 **8 MiB**。显式审阅和对账也会保留受支持的宿主上下文、目标控制文字及相应状态原文。对于受支持的结构化媒体，Accord 回执保存字节数、内容摘要和宿主原件定位等元数据。符合条件时可从宿主原件临时读取 PNG 供审阅。回执可能含敏感信息，中断时即使没有检查点也可能保留，结束会话不保证立即删除。状态按任务生命周期处理，清理前须确认未完工作和恢复依据。

Antigravity 的调用前 Hook 不保存提示词或会话记录。使用 ACP 客户端接续时，任务原件、写权和回执由客户端管理，保留范围与期限要查看该客户端的设置。

3.3.9 会在必要时保留每会话的最小失败确认记录，防止已确认的旧失败在退役后再次触发隔离；其中没有原输入或会话正文，后续输入成功保存后移除。原 3.3.8 发行包保持；各版发行、验证和实际采用分别从[历史导航](operations/CONTINUATION.md#目标与当前写者)核对，当前工作见[计划](operations/PLAN-v3.3.md#current-work)。

这不是完整对话或进度记录，也不产生新授权。subagent 使用宿主自己的任务状态，不承接根检查点。请勿公开上传原始回执、凭据或私人会话；报告问题可先描述现象，由执行者选取必要且脱敏的证据。保留、退役及失败边界见[架构](architecture.md#current-release-and-scoped-connections)与[状态调用指南](task-state-clients.md)。

### 排查、更新与退出

更新后若原聊天仍显示旧运行时，先保存当前工作、暂停条件和待处理操作。正常关闭并重新打开承载任务的宿主，在同一档案恢复原聊天。若新版 Hook 请求信任，请亲自审阅。用下一条输入核对实际加载的包版本或路径，并确认原有暂停仍有效，再继续获准的操作。

固定提交来源变更时，若宿主提示来源已登记且与新来源不同，先由执行者保留未完任务、原来源和恢复副本，再按当前宿主支持的流程只替换具名来源。3.3.12 更新时，Codex 0.166.0-alpha.6 实测使用 `codex plugin marketplace remove yiyuan-accord --json` 后重新登记当时 3.3.12 的固定提交并安装，已核默认来源与启用状态。安装结束时旧聊天仍加载 MCP 3.3.11；随后正常重启，在同一聊天实测 3.3.12 并另核包字节及当前输入。其余来源与当前用户设置保留，重启时的外部配置变化按实际字段另行对账。该观察仅适用对应版本范围，不将反复安装当作刷新。

| 现象 | 由执行者优先核对 |
|---|---|
| 看不到 Accord 标记或 MCP 调用 | 核对指导是否进入、适用 Skill 或原生操作是否实际发生、必要结果是否成立。Skill 读取可能显示为普通命令；MCP 按需调用，次数不代表参与程度。展示或读取本身也不证明全部职责落实或收益。 |
| 安装后看不到或不参与 | 入口是否支持插件、组织与全局开关、目标作用域内的启用状态、新会话是否加载。 |
| Codex CLI 0.171.0 启动时提示没有完整的本地安装包 | 先核对终端实际启动的 Codex。使用包含所需组件的官方发行包。若错误同时提示可跳过后台服务，可在原命令中加上 `--no-daemon` 重试，保留原有参数。 |
| Codex CLI 0.171.0 能回复，但工具报 `Code Mode` 的 `host executable was not found` | 让 agent 或安装执行者核对实际使用的 Codex 包是否包含同版本的 Code Mode 宿主组件。Ubuntu 首用中改用同版本官方完整包后，同一任务成功读取了文件。[首用实测](operations/PLAN-v3.3.md#r180-work) |
| Skill 可见，协调或恢复未发生 | 当前 Hook 是否启用、定义是否获信任、宿主是否能运行 Node、实际事件回执与 MCP 连接。 |
| 显示旧版本或更新后无变化 | agent 核对安装来源、安装包和原聊天当前应答的进程版本。 |
| 停用后，旧聊天里仍出现先前的指导 | 保留原聊天和待办。让 agent 分开查当前启用项和历史文字。需要比较时，用没有旧历史的新会话只读核验。先前的暂停与拒绝继续有效。 |
| 升级后旧聊天还能回复，agent 却打不开原来的工作流 | 先让 agent 在原聊天核对实际加载的版本，从当前目录查找工作流。3.3.21 也能用桌面自带的 Codex 内核查询。若工作流已停用或卸载，agent 可以用现有工具继续不受影响的工作。若所需 Hook 仍待审，由你决定是否允许。 |
| 只读聊天查找工作流时提示需要批准 | 宿主可能要求批准兼具查询和启动任务能力的工具。agent 可以先核对本聊天已有的工作流，用已获准的工具继续。如果目标确实还需要权限，由 agent 说明具体用途。 |
| 输入或身份恢复被拒绝 | 保留真实输入、回执和原失败，由受支持状态读取核对；不要手工改写会话身份或恢复记录。 |

切换版本、回滚或移除前，使用不依赖待变更插件的健康执行者，核对未完任务、稍后才触发的 Hook、有效权限和恢复副本。无法确认安全切换时保留准备成果；备份存在不等于已经恢复。安装状态、已进入上下文的内容、连接与运行进程分别核验和处理，卸载本身不能证明后两者已消失。维护引导见[生命周期 Skill](../plugins/yiyuan-accord-codex/skills/manage-plugin-lifecycle/SKILL.md)。

**准备回退到 3.3.22 或更早版本时**，请先让 agent 在副本里确认旧版能读完原消息、保留暂停和未完事项，并能接上下一条输入。长聊天在桌面更新后形成的检查点可能超出旧版能力。核实前请勿让旧版接收新消息。[重启后的回退与恢复](task-state-clients.md#restart-origin-3321)

回退到 3.3.19 前，在兼容版本中逐项核对并处置超额未决，减到 32 项及以下。先确认旧版能读检查点，再核对旧版能否续接实际输入。长转录仍受旧版读取上限约束。[检查点回退条件](task-state-clients.md#retained-unresolved)

3.3.20 能读 v2 交权记录。若你还在使用 v1 数据库，且可能回退到 3.3.19 等仅支持 v1 的版本，请在 3.3.20 或更高版本首次写入前，让 agent 创建并核验包含已提交 WAL 数据的 v1 快照。首次成功写入会升级为 v2。恢复快照前，要核清此后的交权和文件写入。[记录器兼容说明](task-state-clients.md#写权属摘要与图投影边界)

### 版本与证据

版本表链接指向各版的原始记录或收尾。当前工作见[计划](operations/PLAN-v3.3.md#current-work)，更多往期记录见[历史导航](operations/CONTINUATION.md)。

| 版本 | 公开记录与含义 |
|---|---|
| 3.3.2 | `ef8bde2a` 的原绑定 18 案、17 范围、52 义务资格及 11 项 CI，详见[发行复核](../research/reviews/2026-10-21-functional-realization-release-audit.md)。 |
| 3.3.3 | `1d965e79` 修复新版根会话格式误判，保留身份、输入和恢复校验。 |
| 3.3.4 | `e58f016a` 的文字与维护说明补丁，发行和 CI 记录见[更新日志](../CHANGELOG.md)及[原版接续记录][continuation-3.3.4]。 |
| 3.3.5 | `9825f03f` 的 Goal 来源与续轮兼容补丁，保留身份、暂停与恢复校验；精确 CI 全 11 项通过。发行、本机采用及未完恢复条件分别见[原版接续记录][continuation-3.3.5]。 |
| 3.3.6 | `fc30f8e6` 的推理设置、工具目录增量与新根 Goal 接续兼容补丁；精确 CI #1040 全 11 项成功，正式发行标签为[v3.3.6](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.6)。已核本机安装与实际加载，完整重绑仍待恢复。见[原版接续记录][continuation-3.3.6]。 |
| 3.3.7 | `d972da27` 的用户目标设置/清除、正文省略及独立状态观察兼容修正；精确 CI #1043 全 11 项成功，正式标签为[v3.3.7](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.7)。发布、安装、实际加载与完整重绑分别见[原版接续记录][continuation-3.3.7]。 |
| 3.3.8 | `213dbea2` 的 Skill 目录、环境组合与完整快照变化检测修正；[CI #1046](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41081944936) 全 11 项成功，正式标签为[v3.3.8](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.8)。发布、本机更新和实际加载见[原版接续记录][continuation-3.3.8]。 |
| 3.3.9 | 退役确认、精确文本/部分输入视图、有限并发读取及既有经验/接续/交互控制指导修正；发行、CI 和实际采用见[原版接续记录][continuation-3.3.9]，原失败及证据限制保持。 |
| 3.3.10 | 原生交接可选时间字段兼容、仓库转发与测试路径核验修正；验证、发行与实际采用状态见[原版接续记录][continuation-3.3.10]，不扩大实际恢复或收益承诺。 |
| 3.3.11 | `3a39ed98` 的入口指导和维护验证修订；[发行原件](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.11)与原 CI／采用记录各保其身份。 |
| 3.3.12 | 取消、严格来源兼容和仓库验证器修正，细化既有核验指导；[精确发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.12)，提交 `e6b3594c5f56091ecf9a03d58a845c1a206c53cf`。C11 本地 1,461 项及 18 案／17 范围资格通过；托管、安装和实际加载分别见[原版接续记录][continuation-3.3.12]，不证明普遍收益。 |
| 3.3.13 | 有界已批准命令前缀目录、精确空选区及普通输入 UTC 排序兼容；[精确发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.13)，提交 `2a1bf4cbb4e34de25cc144f1ef2693815dac3dfc`。精确 r100 候选通过 1,468 项本地检查及原 18 案／17 范围资格；托管终态、安装和实际加载分别见[原版接续记录][continuation-3.3.13]，历史角色及对照限制保持。 |
| 3.3.14 | 资产回溯与开发／发布链维护：修正 Shell 观察、Git 原件读取、CI 取消条件及独立脚本入口；[精确发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.14)，提交 `55b675ff5ef02c8b09470328b71f1b549f4c7b14`。本地 1,483 项及 CI #1064 十项通过；运行包仅版本清单变化。本机安装及当前聊天 MCP 采用已核，标签 CI 与收尾另见[原版接续记录][continuation-3.3.14]。 |
| 3.3.15 | 维护者 `check-snapshot --summary` 可选控制台视图、有限已选版本契约及文档校准；[精确发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.15)，提交 `f7bf747b950c777e717cc60760f13dc3397c730b`。本地 1,487 项及三静态、18 案材料四轴和正式两阶段已核；包内仅版本清单变化。托管、安装、实际加载与收尾分别见[原版接续记录][continuation-3.3.15]，不签新运行能力或普遍收益。 |
| 3.3.16 | 开发文档及资产维护、有限版本契约，统一 ChatGPT/Codex、本机 Work 和已选 VS Code 入口说明；[精确发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.16)，提交 `df7a198853dc7e71e98cbd2362f5451dcbc18199`。1,487 项本地回归、三静态、四轴审阅、正式两阶段和 CI #1069 十项均通过。包内仅版本与描述清单变化，本机安装、当前聊天新版加载和用户手动 Hook 允许已核，标签 CI #1070 十项成功。[收尾记录](operations/PLAN-v3.3.md#3316-发行结果与收尾) |
| 3.3.17 | 已核实配置 metadata 的兼容修复，补齐组合回归并隔离测试夹具前提。[发行源码](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.17)为 `1fe60c2c7febd83c60287510873fe830642825f6`。1,492 项本地回归、三静态、四轴审阅及正式资格均通过。CI #1071 的 10 项通过，标签 CI #1072 补跑后累计 10 项通过。本机安装、当前聊天加载和用户手动允许新版 Hook 已核。详情见[收尾记录](operations/PLAN-v3.3.md#release-3.3.17-closeout)。 |
| 3.3.18 | [正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.18)的精确源码为 `699b24c3092edbafc431f0760a539eeca3f175e3`。双语首页和架构图已更新，普通回执说明已精简。1,492 项本地回归、三项静态检查、独立审阅和正式验收通过，[CI #1074](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44351612238) 全部 10 项通过。[标签 CI #1075](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/attempts/2) 补跑后全部 10 项通过。每次更新仍需手动允许 Hook。 |
| 3.3.19 | 桌面端的安装 Skill 可说明两种 Hook 允许入口，CLI 可用 `/hooks`。四条安装命令指向已核验的发行标签。[正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.19) |
| 3.3.20 | [正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.20)。ChatGPT/Codex 插件增加 Skill 目录检索、任务关系查询和长输入复核。 |
| 3.3.21 | [正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.21)。ChatGPT/Codex 插件增强重启后输入、权限与检查点的核对。Antigravity 当时仍为预览。 |
| 3.3.22 | [正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.22)。ChatGPT/Codex 与 Google Antigravity 分别提供正式插件。各入口独立核对启用、使用与接续。 |
| 3.3.23 | 以[发行记录](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.23)为准。ChatGPT/Codex 核实开场通知归属和更新后的接续。Google Antigravity 通过生效来源核实插件副本。两者均按授权区分可继续和应暂停的工作。 |
| 3.3.24 | 以[发行记录](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.24)为准。ChatGPT/Codex 读取恢复副本前核对任务和目录。Google Antigravity 提醒你在发送前检查后台文件的待审改动和排队批注。它无法拦截发送。 |

原始失败、版本、环境和条件保持原身份；后续文档不移动发行标签，也不把旧通过直接当作新版本通过。CLI、SDK、桌面、IDE、Work 与 Remote 之间，在核对适用性和差异后复用共同机制证据。官方通用描述与具体版本实测不一致时，分别保留并核清适用范围，不以任一方直接覆盖另一方。

Accord 在宿主权限下使用已有的模型和上下文窗口。源对话在 Stop 后的续作由用户选择的宿主长程控制决定。经授权的受控交接会在接收方发起所需的原生回合。通过普通任务核对实际效果，并保留仍存在的限制和未完事项。

协调可能增加上下文、延迟、计算、指令冲突与维护负担。增量价值需要公平对照并同时考虑质量、自动化程度、人工协调和总成本；合理额外开销不等于失败，“省用量但仍需用户盯着”也不能替代必要自动化。首轮[两对有限试行](../research/evaluations/accord-toggle-v1.md#2026-10-30-首轮有限试行)已完成：两组交付均正确，启用组报告用量和耗时更高；这不构成普遍收益、性能或统计结论。

当前指导要求 agent 在经验可能影响下一步时，从获准的宿主记忆或任务记录中取回相关内容，核对来源、适用条件与反例，再观察实际采用的结果。重复尝试前应明确什么条件改变、哪项检查能区分原因，或正在等待什么可观察的变化；保留有依据的重试与等待。一次纠正不必写成永久规则，过期经验也应在权限范围内修订或退出。指导已提供不保证每次都被正确执行；普通任务中的实际采用和收益仍需观察。这不建立独立的跨项目经验库、全工具停滞监控或任意执行取消能力。发行状态、安装与实际采用分别核验，原记录见[历史导航](operations/CONTINUATION.md#目标与当前写者)，当前工作见[计划](operations/PLAN-v3.3.md#current-work)。

### 原理与进阶阅读

agents 和宿主组件可通过受支持的 MCP 接口读取结构化的任务目标、相关输入和未决责任。接口的适用范围、身份核对与接续方式见[任务状态调用指南](task-state-clients.md)。

3.3.25 的 Codex 插件通过一个协调入口 Skill、四个专用 Skill、原生事件 Hook 与可选状态机制参与工作。Accord 以[英文原文](../product/skill-sources/meta-guidance.md)为准，按需查阅[中文译文](../product/skill-sources/meta-guidance.zh-CN.md)。你可以用自己的语言或混合语种描述目标。元指导不改变宿主指令的优先级，也不要求你创建或替换 `AGENTS.md`。

状态工具读取已存根任务状态和输入，评估有界工作段，并管理 Accord 自有检查点；它们不重放输入、不写业务文件、不改变宿主模式、不派发交接。共享处理器在已有所属执行来源失效时可能保护性停止该执行并留证。单独的 `coordinate_task_execution` 提供能力库存、受托 Skill 准备及受当前根任务约束的有限目标，默认只读；范围写入另需实际原生限制、来源静止、写者归属及独立核验。它不控制已有 GUI 线程或自动替换根 agent。详见[能力接口](../plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md)和[交接接口](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md)。

自举、自纠、恢复与长期演进是[设计和验收方向](operations/PLAN-v3.3.md#自举的能力维度与证据)，不把“自知、自洽、自治、自学、自纠、自愈、自证、自进化”八项称为全部实现。详细职责、来源覆盖、动态顺序与资源治理见[系统图](operations/PLAN-v3.3.md#稳定关系与动态方法)、[工序关系](operations/PLAN-v3.3.md#工序与依赖)、[架构](architecture.md)、[验收](operations/ACCEPTANCE-v3.3.md)及[词表](../GLOSSARY.md)。

### 维护者检查

开发版 r154 的持久 Codex 会话在后续工具调用时，可以提醒 agent 核实上一次失败的效果。例如，浏览器测量失败时，agent 仍可先交付依据原数值改好的图表，并说明哪些屏宽尚待实测。可从实际答复、成品和测量结果判断这次补救是否奏效。[开发条件与实测](operations/PLAN-v3.3.md#r154-work)

在干净的完整 Git 检出中运行以下维护命令。维护目录保留本地原件时，请用贡献指南中的隔离快照检查。[隔离检查](../CONTRIBUTING.md#load-and-validate-a-development-package)

```sh
python -B -m yiyuan_accord verify-development --json
python -B -m yiyuan_accord verify --root . --json
python -B -m yiyuan_accord host-check --adapter codex --root . --json
```

仅有 `python3` 时替换启动器。仓库开发与验证支持 Python 3.13–3.15，以 3.15 为验证基准。CI 在 Ubuntu 配置 3.13、3.14、3.15，在 Windows 和 macOS 配置 3.13、3.15，均使用 Node 24。实际终态见对应 CI，配置范围不代表所有用户宿主已获行为验收。静态 `host-check` 不检查用户宿主运行时或实际参与。发布需符合[现行计划](operations/PLAN-v3.3.md)中的范围、证据、评审、精确提交及授权条件；冻结候选不是发布回执。历史 3.1 文件与 Golden Tasks 不定义当前后继版本的验收。贡献见[CONTRIBUTING](../CONTRIBUTING.md)，求助见[SUPPORT](../SUPPORT.md#支持说明)。

## English user guide

This guide carries the installation, use, privacy and mechanism details behind the README. General design, source interfaces and historical observations do not establish support for every host.

### Current entries and runtime

Accord's general design is separate from vendor-specific adapters. Check the [3.3.25 release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25) first. There are two plugins for 3.3.25. The ChatGPT/Codex plugin covers the selected local Codex entries, bounded SDK duties, and the Remote connection between a phone and its authorized computer. For Google Antigravity, use the [release asset](#ag-install-en). The repository also provides a Claude Code adapter preview, a Pi session extension, and a project-level Skill setup guide for DeepSeek Harness. [Other host versions and results](../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r233-multi-host-recheck)

ChatGPT/Codex installs from the named tag. Antigravity uses the ZIP asset. Until this version ships, follow the instructions for the [latest published release](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest).

**Using Antigravity?** Desktop and the CLI can share a global plugin directory. When you switch to the CLI or an editor, check that the plugin is available [where you plan to use it](../research/evaluations/accord-toggle-v1.md#antigravity-entries-3322). Choose user-only Skills yourself. By default, sending a new or queued message in the [official VS Code extension](https://antigravity.google/docs/ide/extensions/vscode/) accepts pending edits in background files. The active inline diff stays open. The next chat message clears queued code comments even with automatic acceptance off. Review both the edits and the comments before deciding whether to send. On Windows, save your work and quit Desktop before replacing a global plugin it is using to avoid a file lock.

**No Work tab?** [OpenAI is combining Chat and Work in stages](https://help.openai.com/en/articles/20001733-bringing-chat-and-work-together-in-chatgpt). Once your interface changes, ask directly in chat. Look for older local chats on the original computer. Desktop Codex has its own view and history. To use Accord 3.3.25, open desktop Codex or use the Codex CLI. We have yet to verify whether Accord loads in a combined conversation.

We first checked these entry conditions on **2026-11-14** using the official [plugin documentation](https://learn.chatgpt.com/docs/plugins#use-plugins-from-a-supported-surface), [shared configuration guidance](https://learn.chatgpt.com/docs/developer-settings) and [recorded entry observations](../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-14-chatgptcodex命名与ide入口纠正). Reuse applicable shared configuration and backend mechanisms; check the actual version, effective settings and entry differences.

| Entry | Current use |
|---|---|
| Codex CLI and Codex in the ChatGPT desktop app | Use a version and scope that support plugins and the required Hooks/MCP; enable, trust and verify actual loading. |
| Codex extension in VS Code | Open the same project in the desktop app and the IDE extension to open and continue active Codex chats from either surface. This applies when using the official Codex extension in a compatible editor such as VS Code, Cursor or Devin Desktop (formerly Windsurf). [Product rename](https://devin.ai/blog/windsurf-is-now-devin-desktop) |
| Local desktop tasks (Work Local) | Work Local remains outside the 3.3.25 release scope. Work retains its existing Hooks when both orchestration and execution run locally. The agent should check which plugins loaded for the task. [OpenAI Hook support](https://learn.chatgpt.com/docs/hooks) |
| Cloud orchestration (including Synced Work) | Cloud orchestration does not load Accord’s bundled Hooks, even when a tool runs on a connected computer. Only eligible workspaces can use administrator-configured Global MCP Hooks. [Cloud Hook compatibility](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration) |
| Mobile Remote and the connected computer | On iOS, open Codex (or Remote if still shown). Choose the connected Mac or Windows PC, the same project and the same task. On Android, use the available remote connection. Send prompts, review approvals and check results on your phone. The computer runs Accord and keeps permissions and recovery state. Recheck the same task after reconnecting. |
| SDK, ordinary Chat, web Chat and other IDEs | Backend-specific SDK evidence creates no universal installation UI. Independent ordinary Chat, web Chat, JetBrains and Xcode are outside current adaptation commitments; assess the exact route. |

On November 22, 2026, the official plugin page still directed users to the ChatGPT desktop app or Codex CLI for installation and listed the IDE extension as unsupported. This project has observed the management UI, delivery of guidance, MCP responses and input recovery in specific VS Code extension builds. Install through the desktop app or CLI. You can then continue a project chat across the desktop app and a compatible IDE. [IDE chat sync](https://learn.chatgpt.com/docs/developer-settings#ide-extension-sync) · [Official entry guidance](https://learn.chatgpt.com/docs/plugins#use-plugins-from-a-supported-surface) · [Tested extension builds](../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-14-chatgptcodex命名与ide入口纠正)

The desktop environment controls depend on the app build, account, and workspace. Work Cloud can coordinate a task in the cloud and access approved files and tools on a connected computer. Cloud orchestration supports only administrator-configured global MCP hooks. Connecting a computer does not activate local plugin commands. For Accord's command Hooks or state MCP, verify local orchestration, local execution, and actual loading in that task. If you cannot verify the Work environment, use a verified local project in desktop Codex. When enabling local computer access for Work Cloud, verify existing tasks in their original mode. [Continue across devices](https://learn.chatgpt.com/docs/use-chatgpt-for-work#continue-a-chat-across-devices) · [Hook support](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration)

[Codex on mobile](https://learn.chatgpt.com/docs/mobile) also offers [Cloud](https://learn.chatgpt.com/docs/cloud). To continue a local Accord task, check the selected computer and project. [Handoff between hosts](https://learn.chatgpt.com/docs/remote-connections#hand-off-a-chat-between-hosts) moves an existing chat and its Git state. To request that move in chat, name the target from another chat. A fresh successor still needs to verify the originals, pauses and writing authority.

The current Hooks and state MCP launch a separate `node` executable. The executor must check that the **actual host process** can find and run compatible Node; another terminal or a host's internal Node installation is insufficient evidence.

- Maintained Node 24 is the tested recommendation. CI uses Node 24; bounded local checks cover 24.19.0 and 24.21.0. The minimum version, other majors and every 24.x patch are not uniformly verified. See the [runtime assessment](../research/reviews/2026-10-09-node-runtime-compatibility.md).
- Reuse a suitable runtime. If missing, the executor prepares the dependency within the necessary authority. Ordinary use needs no Python, third-party npm packages, separate model deployment, evaluation-model account or extra third-party Skill/MCP service; individual tasks may need other tools or access.
- Scoped transfer and the optional SDK recorder require Node's built-in `node:sqlite.DatabaseSync`. Entry loading, state reads and Skill inventory do not open that recorder. Components sharing an interpreter must meet both sets of requirements.

<a id="invited-copy"></a>

### How do I check a build I was invited to try before release?

Start with something you want to do. A facilitator can handle the files and commands below. Use only an isolated test environment you agree to. You decide what to install, enable and trust. You can decline or stop at any time. Leave the setup unchanged if files are missing, a source or plugin has the same name, or the trial could affect your everyday settings.

**Where do I continue?** If the trial opened a separate Codex terminal, return to that window after signing in through your browser. Check the plugin and do your task there. This temporary installation won’t appear in your everyday ChatGPT plugin list. If you lose the window, stop here. No need to reinstall.

**For the facilitator.** Check the guide and files against the commit and checksums confirmed separately. Explain what will be registered, which inputs will be saved, what will run and how to restore the setup. Proceed only with consent for the chosen entry.

- **Google Antigravity desktop.** Keep the original ZIP. [Verify the whole archive and the `build.json` record in its comment](architecture.md#build-the-antigravity-delivery-package). Extract it into an empty directory. Place the single `yiyuan-accord-antigravity` folder at [`.agents/plugins/yiyuan-accord-antigravity`](https://antigravity.google/docs/plugins/) in the new project. It should contain `plugin.json` directly. The [`PreInvocation` hook](https://antigravity.google/docs/hooks/) uses Node.js before model calls. Verify the active source and files and whether the first reminder arrived.
- **ChatGPT/Codex CLI.** The [local marketplace root](https://developers.openai.com/plugins/build/plugins) must contain both `.agents/plugins/marketplace.json` and the `plugins/yiyuan-accord-codex/` folder it references. Use an isolated user profile. On a shared profile, set both `CODEX_HOME` and `YIYUAN_ACCORD_TASK_STATE_DIR` for the trial process, each pointing to its own empty directory. Setting only `CODEX_HOME` can leave task inputs in the everyday profile. Check the process paths before installation. Use `codex plugin marketplace list` to check for a name collision. Run `codex plugin marketplace add` with the verified absolute path of the marketplace root, then list the sources again. Run `codex plugin add yiyuan-accord-codex@yiyuan-accord` only if the path matches and installation is approved.

  Open Codex CLI in the same isolated environment. Check the source and whether Accord is enabled in [`/plugins`](https://learn.chatgpt.com/docs/plugins). The participant decides whether to enable Accord and personally reviews pending Hooks in [`/hooks`](https://learn.chatgpt.com/docs/hooks#plugin-bundled-hooks). If they decline, defer or cannot approve just the Hooks they accept, leave the settings alone and skip steps that need those Hooks.

Check the loaded path and version in a new conversation. For Codex, check the active copy’s `.codex-plugin/plugin.json`. With consent, use a non-sensitive request to check whether the input Hook ran. Check the task directory in `status.storage` only if that request produced an input receipt. Without one, leave the dependent checks unverified and respect the decision. Stop on a path mismatch. Keep older public builds out of the trial. Restore the prior environment and check the everyday profile and the agreed retention or removal of trial records.

### First installation and trust

<a id="ag-install-en"></a>

#### Install and update the Google Antigravity plugin

1. **Get and verify the release.** Until 3.3.25 ships, follow the [3.3.24 installation guide](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/docs/user-guide.md#ag-install-en). After publication, find `yiyuan-accord-antigravity-3.3.25.zip` on the [3.3.25 release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.25), verify its SHA-256, keep the ZIP and extract it into an empty directory. Keep your existing setup if the asset is missing or the hash differs. Below, `<folder>` is the extracted `yiyuan-accord-antigravity` directory containing `plugin.json`. The [`build.json` record](architecture.md#build-the-antigravity-delivery-package) stays in the ZIP comment after extraction.
2. **Check existing installations.** Check the user folder `~/.gemini/config/plugins/`, the project’s `.agents/plugins/` and Desktop Customizations. If available, use `agy plugin list` for user installs. A project copy alone does not ensure isolation. Record each path, version and enabled state. Before changing scope, check whether installing would create a second copy with the same name. Disabling by name can affect both copies. Leave the setup in place if the active source or the impact on other projects, entries or users is unclear.
3. **Back up before replacing an installation.** Save a working copy outside plugin discovery folders. Keep personal rules, transition rules and settings. Save your work. Close the app or editor window holding the copy through its normal exit controls. Keep shared services running if other windows use them. If files are still locked, stop and check the old files. Never force replacement.
4. **Install one copy.** Version 3.3.25 includes five Skills, one rule and one Hook. Before each model call, the host runs `PreInvocation` using Node.js. It may return a reminder for the current event. Version 3.3.24 lacks the Hook. You decide whether to allow it. Keep your settings if you decline or it is unavailable. Ask the agent to check delivery in a fresh session and check for stale hooks after rollback or removal. If you have the CLI, run `agy plugin validate "<folder>" --strict --json` first. Stop if validation fails.
   - **One project.** Put the folder at `.agents/plugins/yiyuan-accord-antigravity/` in that project.
   - **Across projects.** Run `agy plugin install "<folder>"` or, without the CLI, place the plugin folder in the [user directory](https://antigravity.google/docs/plugins/) above.
   - **Updates and moves.** Update within the original scope. Before manual replacement, move the identified old copy outside discovery folders. For an authorized scope change, first confirm the old copy no longer loads.
5. **Verify each entry you use.** Review pending changes and queued comments before sending a message in VS Code. By default, a new or queued message accepts pending edits in background files and leaves the active inline diff open. The next message clears queued comments even when automatic acceptance is off. In a fresh session, follow the active rule or Skill path to the plugin root. Check for version `3.3.25` in its `plugin.json`. Do not read personal host settings. If you cannot identify the active copy and version, pause this check. Other work can continue. Once the intended copy is loaded, ask the agent to list issues in a non-sensitive practice draft. Compare the reply and file with the original and confirm the text is unchanged. A menu listing or successful task alone cannot identify the active copy. Check Desktop, interactive CLI, non-interactive CLI, the official VS Code extension and independent `agy acp` clients separately where applicable. The official extension manages its own service per window. With `agy -p`, also check actual tool results.
6. **Restore or remove.** To restore, reinstall the backup in the original scope and return it to its previous enabled state. Before disabling or removing a copy with the [host’s plugin manager](https://antigravity.google/docs/plugins/), check other projects and entries that depend on it. In `agy` 1.6.1, `plugin uninstall` treats `--help` as a plugin name. Verify settings and behavior in a fresh session. After a user uninstall, check whether a project copy still loads. Confirm that the release covers each transition rule’s duties before separately deciding whether to remove that rule.

**No reply after denying an edit in standalone `agy acp`?** Keep the denial in force. Check the tool record, target and pending writes before drawing conclusions. Do not resend the request. If a follow-up cannot accept other changes, you can ask for a read-only check of that result. See the [observations in Chinese](../research/evaluations/continuity-3325.md#effects-3325).

See [known entry limits](../research/evaluations/accord-toggle-v1.md#antigravity-entries-3322) or [rebuild the archive from the same commit](architecture.md#build-the-antigravity-delivery-package).

After checking which copy loaded, try “List the issues in this sample draft and leave the text unchanged.” Use a non-sensitive example and compare it with the original. See the [installation request](../README.md#install-antigravity) and [paired tasks](../research/evaluations/accord-toggle-v1.md#release-pairs-3323).

#### Install and update the ChatGPT/Codex plugin

Use the commands in this section only after 3.3.25 ships. Until then, use the [3.3.24 installation guide](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.24/docs/user-guide.md#first-installation-and-trust).

Complete **installation, enablement and Hook trust** separately, then verify actual loading. An installed label is insufficient. If you already use Accord, see the [update steps](#troubleshooting-updates-and-exit).

1. Stop here if you want Accord to stay off or if the host or organization disallows plugins. Check the target entry, runtime and configuration directory. Compare the marketplace source and any installed version with the intended release tag. If a source with the same name points elsewhere or the installed version differs, follow the [update steps](#troubleshooting-updates-and-exit). Published versions are listed in [Releases](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest); the plugin ID is `yiyuan-accord-codex`, in the `yiyuan-accord` marketplace.
2. Skip the command if the intended source is already registered. If it is missing, you or an authorized agent can add it through the plugin manager. Before using the terminal, make sure it uses the same Codex configuration directory as the target entry, including any custom `CODEX_HOME`. To roll back, [test recovery on a copy](#troubleshooting-updates-and-exit) before following the [3.3.24 installation guide](https://github.com/yiheng8023/YIYUAN-Accord/blob/473ad70bae3ac81a676e9a3e14463796089004c0/docs/user-guide.md#first-installation-and-trust). [Official marketplace command](https://developers.openai.com/plugins/build/plugins#add-a-marketplace-from-the-cli)

   ```sh
   codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.25
   ```

   Verify that `yiyuan-accord` appears in the target entry. If YIYUAN Accord is missing, install it from that source in CLI `/plugins` or the desktop plugin catalog. Adding a repository marketplace does not list it in the official directory.
3. Check Accord in the intended scope. In the CLI [`/plugins` menu](https://learn.chatgpt.com/docs/plugins), `Space` toggles an installed item. Press it once only if Accord is off and you want it on. On desktop, check global plugin access and Accord separately.
4. **You decide which pending Hooks to allow.** On desktop, select the indicator beside the chat input or open **Settings → Hooks → YIYUAN Accord**. In the CLI, enter `/hooks`. Review each pending Hook and approve only those you accept. If the only option is **Trust all**, skip it unless you accept every item. You can leave disabled Hooks off. There is no need to approve a Hook that is already trusted. Under the current [plugin Hook rules](https://learn.chatgpt.com/docs/hooks#plugin-bundled-hooks), Codex skips untrusted Hooks and requires a new review when a bundled script changes, even if its definition stays the same. Older versions may differ. Check [review and trust](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks) in the entry you use.

   Ask the agent to check the app or CLI you actually use. CLI trust alone cannot confirm that the desktop app loaded the plugin. If you decline a Hook or the review controls are unavailable, the agent should explain which features are affected and continue the rest of the work. The agent must leave approval to you, keep trust hashes intact and preserve individual review.

5. Verify the plugin source and version, actual Hook execution, and any required MCP connections. Complete session initialization as required for a first installation. During an upgrade or rollback, preserve the task's pause and unfinished work. Once the host's required approvals are complete, check whether the existing session can load the intended version. If it cannot switch, use the entry's supported reload or continuation path.

In the tested Codex CLI 0.171.0, the `/hooks` checkbox controls whether a hook is enabled. The `Trust` field shows its trust status. If the event list shows `t trust all`, pressing `t` trusts every hook awaiting review. Review the list first and use this shortcut only if you approve every pending hook. [Menu implementation for this version](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/tui/src/bottom_pane/hooks_browser_view.rs)

You can ask an existing agent with suitable authority:

> Check refs/tags/v3.3.25 at https://github.com/yiheng8023/YIYUAN-Accord and my host's conditions. Preserve unrelated configuration, plugins and unfinished work. Install within my authority and verify actual participation. Prepare the concrete impact before asking for any necessary plugin enablement, Hook trust decision or personal action.

An inactive or untrusted Accord cannot perform its own missing prerequisites. The optional `onboardingSkill` declaration does not guarantee a dedicated Setup button. An ordinary installation request can use an existing healthy executor without repeated UI searches or reinstalls.

### Start with the goal

Give the agent your material and say what you want back. For example, “Turn these two notes into a checklist. Mark what is done, what I can do now, and what has to wait. Name the source for each item.” You can also ask for a change or ask the agent to verify progress and continue. You need not choose the Skills, tools or checkpoint format.

Before handing a checklist to a colleague, the agent should check who owns each action and what remains on hold. If you changed only the date for sending a quote, the draft should still name you as the sender. A correction can be as simple as “I only changed the date.” The agent should revise the affected wording against your instructions and keep any work you explicitly reassigned. [Checklist and handoff comparison](../research/evaluations/accord-toggle-v1.md#pi-reader-3321)

The agent handles tools, settings and integrations as needed. It can work directly with what the app provides. If enabled workflows such as Matt Skills improve quality or reduce rework, the agent uses them as their authors permit. Managers such as CC Switch are optional. When a capability is missing or a better route looks promising, the agent should compare options from the host marketplace or public sources as needed.

**Why did the agent skip a Skill I can see?** Some Skills require you to choose them. Ask what the Skill would contribute first. A session log review may be a poor fit for a project architecture review. When your choice would help and only you can make it, the agent should explain the benefit and point to the control. If you decline, other authorized work can continue.

Use plain names to discuss several options. Some apps interpret commands inside a message as a selection. Reading other sessions, sending material or deploying still requires the relevant permission. When retiring an older bridge, use the host's supported controls. Keep manual selection if automatic selection has no verified route. Avoid copying hidden Skills or relaxing restrictions based on a name or flag. [Compare host behavior](architecture.md#skill-selection-3324)

For example, you want to try an extension and keep your settings. The agent should first check for a copy it can reuse. If a new installation, activation or trust decision is needed, it should explain what would change and how to undo it, then ask you to decide. Once you complete a personal approval, the agent should continue and check the result. Before replacing or removing an extension, it should also check who depends on it, whether the alternative works and how to restore the original.

Sometimes the agent can find a workflow in the catalog but cannot read its instructions in the current session. It should tell you what it could verify and finish the work it can with the available material. If the missing instructions affect your result, it can ask you to supply them or decide whether to grant access.

**When do I need to choose?** The [selection guidance](operations/ACCEPTANCE-v3.3.md#entry-choice-3323)
calls for reusing valid approvals. If you asked for four reports to be checked
and declined to send them, independent checks can continue. Reading files locally
and exporting a blank form need not cover sharing the originals with an outside
reviewer. The agent checks that separately. If only you can start a workflow, the agent should
explain its source and effects and wait for you to select it in the app.
Continuing that invocation across turns needs no new selection. You should
be able to decline each choice separately. If replying could also accept
other edits or clear queued comments, the agent should explain the known
effects and pause that confirmation route. Independent work you already
authorized can continue.

For example, one Skill can reconcile a ledger and another can check
anomalies. If your choice is needed, the agent should explain what each
adds, which data it uses and what it costs. You can choose either, both
or neither for this task without changing future settings. Declining
a Skill still leaves other authorized methods open. If you decline access
to the ledger, that decision applies to every method.

For project maintenance, describe the problem you want fixed. When you,
the host and the author allow it, the agent can select workflows usually
started by name for diagnosis, writing or review. If two investigations need the
same history and separate checks can change the choice, it can use an authorized
host fork and bring verified findings back. Simple work can stay in one chat.
A missing capability or repeated workaround can justify checking alternatives.

**When should a long chat hand off work?** After repeated compactions, check whether the work still advances and how much it costs to recover. A count alone cannot decide when to switch chats. Work can stay in the same chat when compaction preserves the goal, pauses and unfinished work and the agent can finish the next step. If continuing would lose that information or leave too little room for the next step and recovery, the agent should prepare a handoff. The entry point must be able to start a receiver within your existing authorization. The receiver checks the original sources and delivers a first useful result or a verified reason to pause. For shared writes, verify that only one party can write to the affected target at a time. If the entry point cannot complete a step, the agent should identify it and keep the source available for recovery. [Current compaction observations (Chinese)](../research/evaluations/continuity-3325.md#continuity-3325) · [3.3.20 results and limits](operations/PLAN-v3.3.md#r228-continuity)

**What did the agent contribute?** In one development task, a delegated agent was asked whether a failed command could be reported sooner. It looked up the host documentation and tested two exit codes. The maintainer then added the working method to the development build. In a desktop test with a preset final answer, the failure notice reached the model input for that answer. In a separate review, the author had already asked the coordinator to consider available Skills. The coordinator chose a normally explicit retrospective and used it to explain a missed test condition. The records show who chose each method and what it changed. You can start an ordinary task by describing your goal. [Maintenance observations and limits](operations/PLAN-v3.3.md#r158-work)

Accord aims to have the agent assess feasibility and discover relevant host settings, options, models, permissions, tools, project/session operations, memory, automations and extensions. The exposed tool list is not the whole discovery boundary; discovering capabilities does not enable all of them. Explicit model/effort choices, restrictions and user actions remain effective. No reset to defaults is required, and an alternative configuration is not permission to undo your choices.

Subagents are optional. When unavailable or disabled, use an adequate single-agent route and retain any necessary review gap. Delegation does not authorize changing the main model. Explain and obtain a necessary decision before changing a pinned choice or crossing an uncovered account, data, provider or significant-cost boundary; do not ask again for existing clear authority.

Starting conditions, work and results may feed back, run in parallel and nest. Coordination connects faithful goals, changed requirements, affected artifacts, recovery, verified delivery and resource state without routing every call through one proxy. Compose and retire third-party Apps, Skills and MCP capabilities by need, protecting shared dependencies still serving the user or other tasks.

### Input retention and privacy

With the Codex input Hook enabled, root-task native input text is retained in an existing local receipt for recovery, bounded to **8 MiB per receipt**. Explicit review and reconciliation also retain supported host context, goal-control text and the corresponding state text. For supported structured media, the Accord receipt stores metadata such as byte counts, content digests, and host source locations. An eligible PNG can be read temporarily from the host record for review. The receipt may contain sensitive information and survive interruption even without a checkpoint. Session exit does not guarantee immediate deletion. Follow the task lifecycle and check unfinished work and recovery needs before cleanup.

The Antigravity pre-invocation Hook saves no prompt or transcript. An ACP client that handles continuity manages the task originals, writer state and receipts. Check that client’s retention settings.

The 3.3.9 implementation also retains a minimal session-specific failure acknowledgment when needed, so an already acknowledged failure does not trigger quarantine again after retirement. It contains no original input or conversation text and is removed after a subsequent input is successfully saved. The earlier 3.3.8 package remains unchanged; check each version's publication, verification and actual adoption through [historical navigation](operations/CONTINUATION.md#目标与当前写者), and current work in the [plan](operations/PLAN-v3.3.md#current-work).

This is not complete conversation history or a progress record, and grants no new authority. Subagents use their native task state rather than adopting the root checkpoint. Do not publish raw receipts, credentials or private transcripts; describe the problem first and let the executor select necessary redacted evidence. See the [architecture](architecture.md#current-release-and-scoped-connections) and [state-client guide](task-state-clients.md) for retention, retirement and failure boundaries.

### Troubleshooting, updates and exit

If the chat still reports the old runtime after an update, save the current work, pause conditions and pending operations. Close and reopen the host normally, then resume the same chat in the same profile. Review any request to trust the updated Hooks. With the next input, check the loaded package version or path and confirm that the original pause still applies before continuing authorized work.

When changing a fixed source revision, if the host reports an existing different source, have the executor preserve unfinished work, the previous source and a recovery copy, then replace only the named source through the current host controls. For the 3.3.12 update with Codex 0.166.0-alpha.6, `codex plugin marketplace remove yiyuan-accord --json` was followed by registration at that release commit and installation. The default source and enablement were verified. At installation close this chat still loaded MCP 3.3.11; after a normal restart, the same chat was observed loading 3.3.12, with package bytes and current input checked separately. Other sources and user settings were preserved; external configuration changes observed at restart were reconciled field by field. This observation retains its version scope; repeated installation is not a refresh.

| Symptom | Executor's first checks |
|---|---|
| No Accord label or MCP call is visible | Check delivered guidance, actual relevant Skill reads or native actions, and required outcomes. A Skill read may appear as an ordinary command; MCP calls are demand-driven and their count does not measure participation. Visibility or reading alone does not prove full compliance or benefit. |
| Installed but invisible or inactive | Entry support, organization/global gates, enablement in the intended scope, and a newly loaded session. |
| Codex CLI 0.171.0 reports that it has no complete local package at startup | Check which Codex the terminal actually launches. Use an official distribution that includes the required components. If the error also offers to run without the background server, retry the original command with `--no-daemon` and keep its other arguments. |
| Codex CLI 0.171.0 replies, but a tool reports `Code Mode` and `host executable was not found` | Have the agent or installer check whether the active Codex package includes the matching Code Mode host. In the Ubuntu first-use check, the official full package of the same version let the same task read the file. [First-use observation](operations/PLAN-v3.3.md#r180-work) |
| Skill visible but coordination or recovery absent | Hook enablement and trust of the current definition, host access to Node, actual event receipts and MCP connection. |
| Old version shown or update has no effect | The agent checks the installation source, package and version of the process answering in the original chat. |
| Earlier guidance still appears in a chat after you disable it | Keep the original chat and its open work. Have the agent check active sources separately from conversation history. If needed, compare in a fresh, read-only chat. Previous holds and refusals still apply. |
| The chat still replies after an update, but the agent cannot open a workflow at its old path | Ask the agent to check the version loaded in that chat and look up the workflow in the current catalog. Version 3.3.21 can also use the Codex executable supplied by the desktop app for this lookup. If the workflow was disabled or removed, the agent can continue unaffected work with the available tools. You decide whether to approve any required Hook still awaiting review. |
| A read-only chat asks for permission to look up a workflow | The host can require approval for a lookup tool that can also start tasks. The agent checks the workflows available in this chat and continues with the tools it can use. It explains any additional access the task actually needs. |
| Input or identity recovery rejected | Preserve actual input, receipts and original failure; use supported inspection rather than rewriting identity or recovery records. |

Before update, rollback or removal, use a healthy executor independent of the plugin being changed. Check unfinished work, later-triggered Hooks, authority and a recovery copy. If a safe switch cannot be established, preserve preparation. A backup is not completed recovery. Installed files, loaded context, connections and processes have separate lifecycles; uninstalling alone does not establish that context or activity disappeared. See the [lifecycle Skill](../plugins/yiyuan-accord-codex/skills/manage-plugin-lifecycle/SKILL.md).

**Before going back to 3.3.22 or earlier**, ask your agent to check a copy with the older version. It must read the original messages, preserve pauses and unfinished work, and bind the next input. An older reader may be unable to resume a long conversation after a Desktop update. Keep new messages on the compatible version until this check passes. [Restart recovery and rollback](task-state-clients.md#restart-origin-3321)

Before rolling back to 3.3.19, use a compatible release to verify and resolve outstanding items until the checkpoint contains at most 32. Then verify that 3.3.19 can read the checkpoint and resume the actual input. Long transcripts remain subject to the older reader's limit. [Checkpoint rollback conditions](task-state-clients.md#retained-unresolved)

Version 3.3.20 reads v2 handoff records. If your database still uses v1 and you may need a v1-only release such as 3.3.19, have the agent create and verify a consistent v1 snapshot that includes committed WAL data before the first write with 3.3.20 or later. The first successful write upgrades the database to v2. Reconcile later handoffs and file writes before restoring the v1 snapshot. [Recorder compatibility](task-state-clients.md#写权属摘要与图投影边界) · [SDK recorder contract](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#use-the-sdk-source-session-and-durable-recorder)

### Versions and evidence

The table links to the original records or closeout for each version. See the [plan](operations/PLAN-v3.3.md#current-work) for current work and the [historical index](operations/CONTINUATION.md) for earlier records.

| Version | Public record and meaning |
|---|---|
| 3.3.2 | Original qualification of 18 bound cases, 17 scopes and 52 duties, with 11 CI checks, at `ef8bde2a`; see the [release review](../research/reviews/2026-10-21-functional-realization-release-audit.md). |
| 3.3.3 | `1d965e79` fixes rejection of the newer root-session format while preserving identity, input and recovery guards. |
| 3.3.4 | Wording and maintenance guidance at `e58f016a`; release and CI records are in the [changelog](../CHANGELOG.md) and [release record][continuation-3.3.4]. |
| 3.3.5 | Goal source and continuation compatibility at `9825f03f`, preserving identity, pause and recovery checks; all 11 exact-commit CI jobs passed. Release, local adoption and remaining recovery conditions are recorded separately in [release record][continuation-3.3.5]. |
| 3.3.6 | Reasoning configuration, tool-directory delta and native root-Goal continuation compatibility at `fc30f8e6`; all 11 exact CI #1040 jobs passed, with official tag [v3.3.6](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.6). Local installation and loading were verified. Full state rebinding remained open. See [release record][continuation-3.3.6]. |
| 3.3.7 | User Goal Set/Clear, omitted body and separate state-observation compatibility at `d972da27`; all 11 exact CI #1043 jobs passed, with official tag [v3.3.7](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.7). Publication, installation, actual loading and full state rebinding remain separate in [release record][continuation-3.3.7]. |
| 3.3.8 | Skill directories, environment combinations and full-snapshot change detection at `213dbea2`; all 11 [CI #1046](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41081944936) jobs passed. Official tag: [v3.3.8](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.8). Publication, local update and actual loading are recorded in [release record][continuation-3.3.8]. |
| 3.3.9 | Retirement acknowledgment, exact-text/partial-input-view and bounded concurrent-read compatibility, plus existing learning/continuity/human-control guidance. Publication, CI and actual adoption are separate in [release record][continuation-3.3.9]; original failures and evidence limits remain. |
| 3.3.10 | Optional lifecycle-field compatibility in native handoff, repository facade and test-path verification corrections. See [release record][continuation-3.3.10] for checks, publication and actual adoption; broader recovery and value claims remain unproven. |
| 3.3.11 | Entry-guidance and maintenance-verification revisions at `3a39ed98`; the [release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.11), original CI and adoption records retain their identities. |
| 3.3.12 | Cancellation, strict source compatibility and repository-verifier fixes, with refinements to existing verification guidance; [exact release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.12), commit `e6b3594c5f56091ecf9a03d58a845c1a206c53cf`. C11 passed 1,461 local tests and qualification of 18 cases / 17 scopes. Hosted checks, installation and actual loading are separate in [release record][continuation-3.3.12]; general benefits remain unproven. |
| 3.3.13 | Bounded approved-prefix directory, exact empty-selection and ordinary-input UTC ordering compatibility; [exact release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.13), commit `2a1bf4cbb4e34de25cc144f1ef2693815dac3dfc`. The exact r100 candidate passed 1,468 local tests and the original 18-case / 17-scope qualification. Hosted terminal, installation and actual loading are separate in [release record][continuation-3.3.13]; historical roles and comparative limits remain. |
| 3.3.14 | Asset retrospective and development/release-chain maintenance: Shell observation, original Git object reads, CI cancellation conditions and standalone script entry. [Exact release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.14), commit `55b675ff5ef02c8b09470328b71f1b549f4c7b14`. All 1,483 local tests and ten CI #1064 jobs passed; only the runtime package version manifest changed. Local installation and current-chat MCP adoption are verified; tag CI and final closure are separate in [release record][continuation-3.3.14]. |
| 3.3.15 | Optional maintainer `check-snapshot --summary` console view, finite selected-version contracts and documentation calibration. [Exact release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.15), commit `f7bf747b950c777e717cc60760f13dc3397c730b`. All 1,487 local tests, three statics, 18-material four-axis review and formal two-phase qualification are verified; only the package version manifest changed. Hosted results, installation, actual loading and closure remain separate in [release record][continuation-3.3.15]; no new runtime capability or general benefit is claimed. |
| 3.3.16 | Development-document and asset maintenance, finite selected-version contracts and aligned ChatGPT/Codex, local Work and selected VS Code entry guidance. [Exact release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.16), commit `df7a198853dc7e71e98cbd2362f5451dcbc18199`. All 1,487 local tests, three statics, four-axis review, formal two-phase qualification and ten CI #1069 jobs passed. Only the package manifest version and description changed. Local installation, current-chat loading and user-confirmed manual Hook allowance are verified; all ten tag CI #1070 jobs passed. Closeout records are in the [release closeout](operations/PLAN-v3.3.md#3316-发行结果与收尾). No new runtime capability is claimed. |
| 3.3.17 | Compatibility for verified configuration metadata, combination regressions and isolated test-fixture premises. The [release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.17) points to `1fe60c2c7febd83c60287510873fe830642825f6`. All 1,492 local tests, three static checks, four-axis review and formal qualification passed. CI #1071 passed all ten jobs. Tag CI #1072 reached ten successful jobs after selective retries. Local installation, loading in the same chat and manual Hook allowance were verified. See the [release closeout](operations/PLAN-v3.3.md#release-3.3.17-closeout) for details. |
| 3.3.18 | [Released](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.18) from `699b24c3092edbafc431f0760a539eeca3f175e3`. Adds bilingual diagrams and shorter ordinary receipt guidance. All 1,492 local tests, three static checks, four-axis review and formal qualification passed. [CI #1074](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44351612238) passed all ten jobs. All ten [tag CI #1075](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/attempts/2) jobs passed after a selective retry. Review and manually allow Hooks after updating. |
| 3.3.19 | The desktop onboarding skill identifies both hook approval controls. CLI users can review hooks with `/hooks`. All four installation examples select the verified release tag. [Release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.19) |
| 3.3.20 | [Release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.20). The ChatGPT/Codex plugin adds Skill catalog search, task graph queries and review of long inputs. |
| 3.3.21 | [Release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.21). The ChatGPT/Codex plugin rechecks inputs, permissions and checkpoints after restarts. Antigravity was still a preview. |
| 3.3.22 | [Release](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.22). Separate plugins for ChatGPT/Codex and Google Antigravity. Enablement, use and continuity were checked by entry. |
| 3.3.23 | Check [release availability](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.23). ChatGPT/Codex checks which turn owns an opening notice and how work resumes after updates. Google Antigravity uses the active source to identify the plugin. Both distinguish work that may continue from actions on hold. |
| 3.3.24 | Check [release availability](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.24). ChatGPT/Codex checks the task and working directory on recovery. Google Antigravity guidance covers pending background edits and queued comments before sending. The plugin cannot intercept a send. |

Original failures, versions, environments and conditions retain their identities. Later documentation does not move release tags or validate changed versions through an old PASS. Reuse common-mechanism evidence across CLI, SDK, desktop, IDE, Work or Remote after checking applicability and differences. When general upstream descriptions and specific build observations differ, preserve both and resolve their scope rather than treating either as an automatic override.

Accord uses the host's existing model and context window within its permissions. After Stop, continuation in the source chat follows the host controls the user chooses. An authorized controlled handoff starts the necessary native turns in the receiving chat. Verify outcomes in ordinary tasks and carry forward remaining limitations and unfinished work.

Coordination may add context, latency, compute, instruction conflicts and maintenance. Incremental value needs a fair comparison accounting for quality, automation, human coordination and total cost. Reasonable extra cost is not failure; lower usage that still leaves the user supervising cannot replace necessary automation. The initial [two-pair pilot](../research/evaluations/accord-toggle-v1.md#2026-10-30-首轮有限试行) is complete: both arms produced correct outputs, while the enabled arm used more reported tokens and time. This establishes no general benefit, performance or statistical conclusion.

Current guidance asks the agent to retrieve relevant authorized host memory or task records when prior experience could change the next decision, check sources, applicability and counterexamples, then verify the result of actual use. Before repeating an attempt, identify a changed condition, a check that can distinguish causes, or an observable waiting condition; preserve justified retries and waits. A single correction need not become a permanent rule, and invalidated experience should be revised or retired within authority. Supplied guidance does not guarantee correct execution every time; ordinary adoption and benefits still need observation. This does not establish a separate cross-project memory service, all-tool stagnation monitoring or arbitrary execution cancellation. Publication status, installation and actual adoption are checked separately: use [historical navigation](operations/CONTINUATION.md#目标与当前写者) for original records and the [plan](operations/PLAN-v3.3.md#current-work) for ongoing work.

### Principles and further reading

Agents and host components can read structured task goals, relevant inputs and outstanding responsibilities through supported MCP interfaces. See the [task state client guide](task-state-clients.md) for scope, identity checks and recovery.

The 3.3.25 Codex plugin combines one coordination Skill, four specialist Skills, native Hooks and optional state mechanisms. Accord uses the [English original](../product/skill-sources/meta-guidance.md) and offers a [Chinese translation](../product/skill-sources/meta-guidance.zh-CN.md) on demand. You can describe your goal in your own language or mix languages. The guidance preserves host instruction priority. You can leave your `AGENTS.md` as it is.

State tools read saved root state/input, assess a bounded work span and manage Accord checkpoints. They do not replay input, write business files, change host modes or dispatch handoff. Their shared handler may protectively stop owned execution when its source becomes invalid and retain evidence. The separate `coordinate_task_execution` provides inventory, delegated Skill preparation and bounded targets under the current root task. It defaults to read-only; scoped writes additionally need verified effective native restrictions, source quiescence, writer ownership and independent checks. It does not control existing GUI threads or automatically replace the root agent. See the [capability](../plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md) and [handoff](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md) interfaces.

Bootstrap, correction, recovery and long-term evolution are [design and acceptance directions](operations/PLAN-v3.3.md#自举的能力维度与证据), not a claim that all eight dimensions—self-knowledge, coherence, autonomy, learning, correction, recovery, evidence and evolution—are implemented. Full duties, justified source coverage, dynamic ordering and resource stewardship remain in the [system diagram](operations/PLAN-v3.3.md#稳定关系与动态方法), [procedure relationships](operations/PLAN-v3.3.md#工序与依赖), [architecture](architecture.md), [acceptance criteria](operations/ACCEPTANCE-v3.3.md) and [glossary](../GLOSSARY.md).

### Maintainer checks

In the r154 developer build, a later tool call in a persistent Codex session
can prompt the agent to check the effect of an earlier failure. For
example, if browser measurement fails, the agent can still deliver a chart
using the supplied figures and identify which screen widths need testing.
Check the actual reply, chart and measurements to assess the recovery.
[Development conditions and observations](operations/PLAN-v3.3.md#r154-work)

Run these maintainer commands from a clean full-history Git checkout. If the maintenance checkout holds local evidence, use the isolated snapshot check. [Isolated checks](../CONTRIBUTING.md#load-and-validate-a-development-package)

```sh
python -B -m yiyuan_accord verify-development --json
python -B -m yiyuan_accord verify --root . --json
python -B -m yiyuan_accord host-check --adapter codex --root . --json
```

Use `python3` where appropriate. Repository development and verification support Python 3.13–3.15, with 3.15 as the validation baseline. CI configures 3.13, 3.14 and 3.15 on Ubuntu, and 3.13 and 3.15 on Windows and macOS, with Node 24. Actual results belong to their CI runs; this does not qualify behavior in every user host. Static `host-check` does not test the actual host runtime or participation. Publication follows the scope, evidence, review, exact-commit and authority conditions in the [current plan](operations/PLAN-v3.3.md). A frozen candidate is not a release receipt. Historical 3.1 documents and Golden Tasks do not define successor acceptance. See [Contributing](../CONTRIBUTING.md) and [Support](../SUPPORT.md).

[continuation-3.3.4]: https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L655
[continuation-3.3.5]: https://github.com/yiheng8023/YIYUAN-Accord/blob/61fb5b649b5e1662ccb3b892aafdcdf6eb0dedb0/docs/operations/CONTINUATION.md#L17-L27
[continuation-3.3.6]: https://github.com/yiheng8023/YIYUAN-Accord/blob/bff8fc36bfcc3e91e7c7026a47406734ecff23e4/docs/operations/CONTINUATION.md#L15-L19
[continuation-3.3.7]: https://github.com/yiheng8023/YIYUAN-Accord/blob/213dbea2ae0946b5beec3054ece6513792010bc2/docs/operations/CONTINUATION.md#L7-L13
[continuation-3.3.8]: https://github.com/yiheng8023/YIYUAN-Accord/blob/0e63dce228f1daecc87f197b3d87b110095abb37/docs/operations/CONTINUATION.md#L7-L15
[continuation-3.3.9]: https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L525
[continuation-3.3.10]: https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L419
[continuation-3.3.12]: https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L185
[continuation-3.3.13]: https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L99
[continuation-3.3.14]: https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L57
[continuation-3.3.15]: https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L9
