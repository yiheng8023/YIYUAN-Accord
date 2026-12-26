# 持续传播与社区材料工作稿

<a id="readiness-3323"></a>

## 3.3.23 能说明什么

**可以复算单个案例，集中传播仍待准备。** [正式版四对任务](../../research/evaluations/accord-toggle-v1.md#release-pairs-3323)都打平。拼布课适合演示一次更正牵动哪些单子，哪些保持原样。也要展示多出的读取。[三对补测](../../research/evaluations/accord-toggle-v1.md#partial-delivery-3323)可以说明何时缺路径、何时缺数值。没有观察到普遍的准确率、速度或用量优势。单次正例与负例都留在各自的版本和入口。

| 读者要能做到什么 | 已有依据 | 对外使用前核什么 |
| --- | --- | --- |
| 用同样的题核结果 | 已整理两批题面、材料、计算、计时和缓存口径 | 共享可访问的固定版本链接。旧候选的中断保留在旧样本。历史运行的私有原始日志不对外提供。 |
| 在自己的宿主上试一件事 | [Codex 安装与信任](../../README.zh-CN.md#install-codex)和 [Antigravity 安装与验证](../../README.zh-CN.md#install-antigravity)分开。维护者核过两包安装、回退与移除。 | 从发布页检查入口、手动决定和验证结果，再看首用者遇到了什么。开发者的台架记录不能说明新手体验。 |
| 分辨任务、结果和限制 | 现有读书会示例可解释机制。对照表另有实测。 | 用同一案例从请求到回读。实录与复原图分别标注。保留未完成项和相同结果。发布前核隐私、当时版本、链接与平台规则。 |

优先在仓库的 [Show and tell](https://github.com/yiheng8023/YIYUAN-Accord/discussions/categories/show-and-tell)征集复做反馈。完整过程适合 YouTube 与哔哩哔哩。抖音和 TikTok 可以只截取一次更正，同时保留两侧结果与证据入口。X 可用原件和对照表。Reddit 先核对具体社区的自荐规则，披露参与关系，避免[重复铺帖](https://support.reddithelp.com/hc/en-us/articles/360043504051-Spam)。这些是备选渠道。公开内容和投放时点另定。

## 材料取舍

依[八项设计结果](ACCEPTANCE-v3.3.md#outcomes-3321)选真实任务，展示使用者原先要做什么、中途改了什么、最终拿到了什么、还有哪一步需要本人决定。让读者也能看到 agent 多读了什么、避免了哪些返工，以及启用前后各自的失败。涉及第三方集成时按[同条件对照](ACCEPTANCE-v3.3.md#capability-reassessment)区分集成和 Accord 各自的贡献。当前可讲具体版本和案例，暂不承诺普遍省时、自动选到最佳工具、稳定自主交接或五个宿主均已正式支持。

用途：随项目维护传播、使用说明、社区入口及核对依据；沿用本路径以保持已有链接。本文本身不构成验收、发布回执或日期通知。当前工作和未完项以[计划当前入口](PLAN-v3.3.md#current-work)为准，历史发布事实沿精确版本公开记录及固定原文核对；本文复用W08/S5，不新增产品验收或发布日期。

备料随现行发行持续更新。集中传播具备条件后，以[届时最新正式版](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)核对安装、功能说明和成品。先核首用说明和演示脚本，待真实对照证据扎实后再商定集中传播。每组对照按当次实际版本和条件引用，变更影响所述能力时再补核。

[3.3.23 正式版](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.23)提供 ChatGPT/Codex 与 Google Antigravity 两个插件。完整视频从普通用户提出任务开始，展示实际交付、必要的授权、启停差异和退出过程。分别标注正式版、源码预览和实验观察。传播前按届时的正式发行和入口实证核对支持范围。Claude Code 仍为本地候选。dev.2 的 CLI 观察覆盖受控写入与中断。dev.3 已在隔离 CLI 和 Windows Squirrel 本地 Code 核对启动指导、随包元指导和只读任务。受控写入、中断和迟到效果按原测试条件引用。受测条件与后续资格见[当前工作](PLAN-v3.3.md#current-work)。对照与传播继续随可公开的证据更新。

Claude dev.4 的本机回环结果可作开发案例，说明一次 Markdown 换行如何影响插件，以及如何从宿主请求核实修复。对外说明仍按届时正式版和真实任务的证据确定。[案例原件与适用范围](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#entry-projection-result)

传播沿实际启用／未启用对照，也可准备有据的功能、使用说明和单组真实案例。每份可用素材注明证据入口、适用版本或条件及当前／历史／待核状态；相关事实改变时复核，充分的旧证据继续复用。徽章、贡献者、赞助及参与入口按社区用途保持。旧素材仍在 NEXUS 体系维护。

<a id="first-use-materials"></a>

## 首用场景和演示准备

### 当前首用核对

1. 确认最新正式发行，再按相应版本的指南安装。使用 CLI 时，核对来源命令是否指向该发行的完整标签；登记后到 `/plugins` 选择 `yiyuan-accord`，安装并在目标作用域启用。桌面使用所用版本的插件目录或来源入口。 [最新正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest) · [中文安装指南](../user-guide.md#首次安装与信任) · [English installation guide](../user-guide.md#first-installation-and-trust)
2. 在实测桌面端，首次安装及每次更新后，从**设置 → 钩子 → YIYUAN Accord**或输入框旁的钩子图标审阅并点击“允许”。CLI 用 `/hooks` 查看当前定义，按实际待确认项操作。
3. 在目标会话核对实际插件来源、版本、适用 Hook 的执行记录与 MCP 连接。仍显示旧版时，先核安装来源和包，再按实际宿主支持的方式刷新或重载并读回。[排查、更新与退出](../user-guide.md#排查更新与退出)

演示从新用户的实际问题开始，展示安装、启用、手动允许 Hook，再用一条普通请求确认该会话的加载。可从 NEXUS 复用片头、配色和制作经验。短任务的对照可展示两组都交付和本次成本差异，素材标明受测版本与条件。

3.3.18 的发行标签内曾保留 3.3.17 的安装命令。该次发布后在固定说明中核验了正确的 3.3.18 来源与提交 `699b24c3092edbafc431f0760a539eeca3f175e3`。 [3.3.18 发布后的安装核验](https://github.com/yiheng8023/YIYUAN-Accord/blob/53a0adbd4da924eb438b673125080347f24ff6b2/docs/user-guide.md#首次安装与信任)

### 同一案例的对照画面

先用 [README 的协作图](../../README.zh-CN.md#如何工作)解释分工，再把两份排障卡并排展示，用同一任务的核对结果配字幕。以下是 Accord 3.3.17、Codex CLI 0.170.0、GPT-6.2 Sol 的一对实测。 [条件与证据](../../research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)

| 观众看到什么 | 未启用 Accord | 启用 Accord |
| --- | --- | --- |
| 成品 | 可用的首用排障卡 | 可用，安装、启用、信任和加载分得更清楚 |
| 人工介入 | 0 | 0 |
| 业务耗时 | 33.1 秒 | 43.8 秒 |
| 宿主报告累计 token | 174,296 | 182,445 |

此表只计业务耗时，累计 token 含缓存输入。启用稿把四种状态的核对放在同一处，未启用稿把启用核对放在安装步骤。读者能否因此少误装或少返工仍待观察。画面可使用经原件复核的摘录。[两组摘录与复算](../../research/evaluations/accord-toggle-v1.md#first-use-card-readback)

<a id="release-source-draft"></a>

### 固定发行的双语安装来源稿

发布源标签选定后，将完整 `refs/tags/v实际版本` 同步到英文 README、中文 README 和双语用户指南的中英文两段。Git 提交身份包含文件内容。在文件中写入本提交的 SHA 会再次改变它。在 GitHub Release 正文记录最终提交的完整 SHA，供安装后核对。以下命令已用 3.3.18 预检，下一发行采用前按其实际标签和提交复核。[真实任务复核](../../research/evaluations/accord-toggle-v1.md#release-source-pair-3318)

Once the release tag is selected, use its fully qualified `refs/tags/v…` ref in both READMEs and both language sections of the user guide. Git includes the source content in the commit identity. Writing a commit's own SHA into its files changes the SHA. Record the full final SHA in the GitHub Release notes for verification after installation. The following command was checked against 3.3.18. Recheck the selected tag and commit before adopting it for a later release.

```sh
codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.18
```

**简体中文。** 在 Codex CLI 登记所选发行的来源。打开 `/plugins`，核对市场 `yiyuan-accord`，安装并在目标作用域启用 `yiyuan-accord-codex`。用 `/hooks` 查看当前定义，按实际待确认项操作。新会话中核实实际加载的来源、版本和适用 Hook 的执行。可通过发行页上的完整提交 SHA 核对来源。

**English.** Register the selected release as a source in Codex CLI. Open `/plugins`, check the `yiyuan-accord` marketplace, then install and enable `yiyuan-accord-codex` for the intended scope. Use `/hooks` to review the current definitions and allow any that are pending. In a new session, verify the loaded source and version and check that the applicable hooks ran. Use the full commit SHA on the release page to verify the source.

维护者在发布前记录最终候选的完整 SHA，并用 `git rev-parse` 独立核对本地标签解引用后的提交等于该 SHA。发布后，远端标签解引用后的提交、Release 正文的完整 SHA 和实际市场检出的 `HEAD` 均须等于这个候选 SHA。逐处读回三份固定源码文件的四条命令。用干净配置核对市场 `yiyuan-accord`、完整插件 ID `yiyuan-accord-codex@yiyuan-accord` 和插件清单版本。实际检出的提交和清单版本须分别与预期值完全一致，登记成功也不能抵消出入。保留旧标签及其文档原件。

Before publishing, record the final candidate's full SHA. Use `git rev-parse` independently to check that the local tag resolves to that commit. After publishing, require the remote tag's resolved commit, the full SHA in the release notes and the marketplace checkout's `HEAD` each to equal the recorded candidate SHA. Read back all four commands in the three files at the fixed release source. In a clean configuration, verify the `yiyuan-accord` marketplace and the full plugin ID `yiyuan-accord-codex@yiyuan-accord`. Require the checkout commit and plugin manifest version each to match the expected value exactly, even if registration succeeded. Preserve earlier tags and their documentation.

### 中文首用排障卡（3.3.17 备料）

1. 从项目正式发行选择来源。桌面使用所用版本的插件目录或来源入口。CLI 按指南登记来源，再从 `/plugins` 安装并启用 Accord。 [正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.17) · [安装步骤](../user-guide.md#首次安装与信任)
2. 首次安装和每次更新后，手动审阅并允许 Hook。桌面用**设置 → 钩子 → YIYUAN Accord**，也可点输入区的钩子提示。CLI 用 `/hooks`。
3. 插件列表核安装，目标作用域开关核启用，Hook 信任状态核已允许。要确认当前会话实际加载，让执行者读回该会话的来源、版本、MCP 连接和一次适用的 Hook 记录。
4. 更新后仍显示旧版时，先核安装来源和精确版本，再核当前进程或会话。按该宿主支持的方式刷新，必要时重载或新建会话后再读回。 [排查说明](../user-guide.md#排查更新与退出)

## 3.3.15阶段素材与对照准备（2026-11-13）

本阶段选定的3.3.15已完成精确主体的本地资格；发行与后续采用层次见[固定接续原文](https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#目标与当前写者)。本节继续复用既有材料边界，阶段选择、版本或发行本身不证明收益。

| 既有材料 | 当前可准备的叙述 | 结论边界 |
|---|---|---|
| [11月3日同进程有限对照](../../research/evaluations/accord-toggle-v1.md#2026-11-03-同进程新材料的有限对照) | 两组均正确完成，公开共同条件、目标开关造成的上下文差异及报告用量 | 原版合成校准、单对且有顺序／缓存等限制；不代表3.3.14或3.3.15的当前性能与普遍增益 |
| [真实未完任务续作](../../research/evaluations/accord-toggle-v1.md#2026-10-31-真实未完应用的安全接续观察) | 解释实际发生的续作、人工介入、超时及核验边界 | 单组、原3.3.8；不能说完整自主恢复通过或Accord减少了救援 |
| [本项目原生诊断复用](../../research/evaluations/accord-toggle-v1.md#2026-11-13-诊断输出的宿主复用与实际采用) | 讲述先核已有能力、修正调用方式及保留失败的工程过程 | 维护者预设的读取路径核查；字符体积不等于Token或端到端收益，不称为新增产品功能 |
| [普通维护的能力重选与反馈纠偏](../../research/evaluations/accord-toggle-v1.md#2026-11-13-普通维护中的选择采用与反馈纠偏) | 说明旧路径失败后的重新发现、宿主工具使用与用户反馈修正，并保留过早完成声明的反例 | 原3.3.13单组回顾，含用户介入；Skill取回不等于其方法实际采用，不签自主发现、当前版本表现、全面资源关闭或Accord因果收益 |
| [当前使用说明](../user-guide.md)及双语README | 介绍正式版功能、适用入口、插件启用，以及当前桌面首次安装／每次更新后的Hook允许 | 说明与行为证据分别使用；不将文档覆盖写成每位用户和每个入口均已验 |

下一组拟回答：普通维护中，启用Accord的额外介入是否必要，成品、返工或人工救援的变化与实际开销怎样对应？按[同一对照口径](../../research/evaluations/accord-toggle-v1.md#统一对照口径)选新发生且有独立成品判据的材料，核共同条件并隔离两组。当前开发仓库包含Accord指导，不能直接充当未启用组的中立环境。

新材料及当前准备／执行进展见[计划当前入口](PLAN-v3.3.md#current-work)，按[隔离准备](../../research/evaluations/accord-toggle-v1.md#2026-11-13-后继对照的隔离准备)处理。若尚无业务、成品或完整比较，就保留该状态；不为取得差异制造错误，不重跑旧题筛收益。

## 3.3.13 发行历史（2026-11-12）

上一精确发行是[3.3.13](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.13)。精确源码`2a1bf4cbb4e34de25cc144f1ef2693815dac3dfc`（tree `014e17d92af18aba778e9820fda6e151aab0d3aa`），30成员插件包SHA256为`06ab249bfa25e5b184250f6d1146a3d9bdd8dbd14f489e15fac9c93ab4541bf0`。本地完整1468项与三静态通过，正式两阶段按原18案／17范围／52义务完成，原2582.6500566秒及88.8984554秒分别保留。[CI #1061](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/42858639379)的实际终态为attempt2全部10项成功；两组共18份原生制品已按精确源码复核。原轮次macOS／Python3.11因未取得GitHub运行器而取消，未执行测试；只补跑该项，其余九项保留原成功执行及原时钟。

3.3.13于北京时间2026-11-12 00:06:17正式发布，Release441913328，标签与发行目标均为上述精确源码，draft／prerelease均false。本机3.3.13已安装启用，缓存和默认来源目录30成员及固定来源均已核实；正常重启后同一聊天已实测MCP3.3.13，六个已加载函数与源码一致。该次采用核验时，原目标、2份输入基线和5项输出判据保持，保有17份Hook输入，当前轮来源完整／已对账；后续协议退役另录。标签[CI #1062](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/43054932239)也已10项终态成功；该轮18份原生制品按自身来源独立复核，两轮原件、时钟及范围分别保留。

3.3.12及更早发行保持各自原始来源和观察。下文对照不因新发行改签为当前效果，新增宿主仍仅讨论与记录，传播准备没有转为对外发布授权。

## 下一阶段案例与拍摄准备（2026-11-02）

材料尚未到位时可先准备以下结构，不制造业务需求或录制伪装为真实结果的成功演示。当前已取得自然维护及配置材料，按各自证据范围使用；恢复与价值材料仍另核。现有试行绑定各自受测版本，失败、救援、耗时和成本未知须同屏说明；不改签为当前版本收益。

本项目开发同样可作为真实案例：已有[原失败纠正被后续改动采用的记录](../../research/evaluations/accord-toggle-v1.md#2026-11-02-本项目真实开发中的经验采用)，可以讲清具体问题、取回来源、做法变化与验证结果。应标注维护者回顾／调优背景；其中固定响应和故障注入仍是工程检查，不包装成自然事故、普通模型行为或独立收益对照。素材准备不必等待其它项目的新任务。

| 候选片段 | 可以先备的素材 | 取得实际材料后再填写 |
|---|---|---|
| 普通任务完成及后续讨论 | 用户目标→成品→必要介入的叙事提纲、来源与版本标注 | 成品正确性、人工主动时间、端到端时间、父子用量与缺失项 |
| 确有未完工作的中断接续 | 中断前未完项、原件与授权保护的核对表 | 保留／遗漏／重复效果、接续成本、人工救援和实际恢复范围 |
| 宿主及第三方能力协作 | 接口、启用／信任条件、能力选择的解释图 | 实际采用、组合结果、额外负担及可复现条件 |

对照保留宿主正常能力和既有用户选择，预先冻结问题与判据，不用调用次数、更多自动化或单个总分代替价值。可以展示有益、无差异、额外负担及未知。此表是准备材料，不授权发布、增加宿主支持或建立新的产品验收。

2026-11-03已有[3.3.10新简单材料的两次实际运行](../../research/evaluations/accord-toggle-v1.md#2026-11-03-当前版本简单任务与实际上下文差异)，两份成品正确；但实际非目标Skill目录及描述不同，尚不具备公平归因条件。原观察器换行误拒、后续独立核准及两臂窗口外成本也须保留。可作为“怎样审视一次观察”的方法材料，不能剪成Accord省时、增加负担或净收益的宣传证据；在隔离问题核清前不制作这类效果图。新宿主适配仅留方案讨论，不扩张本阶段支持范围。

同日追查已复现启动后的远端集合变化，并按固定源码重建描述预算；这可以补充方法讲解，但没有补齐原业务的因果隔离。后继素材须区分旧业务、无业务模型的发现观察和离线重建，不把三种证据拼成产品收益证明。具体见[追查记录](../../research/evaluations/accord-toggle-v1.md#同日后续追查异步集合变化与预算截断)。

同日另一份[同进程新材料](../../research/evaluations/accord-toggle-v1.md#2026-11-03-同进程新材料的有限对照)已核实际175项共同非目标身份、共同前导和工具定义匹配，预算引起的140份描述缩短可逐项解释。两组均正确完成，开启组报告用量更高；这可作为公开条件、成果与代价的有限个案素材，不证明普遍增益或负担。含准备和观察的实验时长不能剪成产品加速对照，完整成本及顺序影响须保留。尚未拍摄或发布，不改变原题的归因限制，也不授权社媒传播。

该材料后续促成一处开发候选的[入口触发口径校准](../../research/evaluations/accord-toggle-v1.md#2026-11-03-轻任务指导触发的口径校准)。可以讲述“观察负担线索、核源码、做最小修正”的工程过程，实际选择及用量效果仍未重测；不能把原对照曲线剪成修正后的性能证明，也未增加拍摄／发布授权。

### 已有材料讲解稿（2026-11-02，未拍摄）

主题：**说出目标，理解不同工具的实际用法。** 取材于[真实配置与正常澄清记录](../../research/evaluations/accord-toggle-v1.md#2026-11-02-真实配置任务与正常澄清)，讲解用户怎样表达目标、agent 怎样处理入口差异，以及能核实到什么。原过程没有同步录像；以下是基于记录的讲解稿。如后续用图示复述，须标注“记录复述”，保留先后关系，不包装为原生连续录屏。

| 片段 | 中文旁白工作稿 | English narration draft | 配图／来源要求 |
|---|---|---|---|
| 用户目标 | 我想把这款工具配置好、确认能用，也想知道怎样开始；保留官方源码。 | Configure this tool, check that it works, and explain how to start, while preserving official source code. | 匿名复述需求，不显示账号、凭据或其它聊天 |
| 工具差异 | 不同工具的终端入口可以不同。首轮已经给了入口示例，后来对无参数入口的追问属于正常澄清。 | Terminal entry points differ. The first reply included entry examples; the later question clarified the bare-command behavior. | 同时保留首轮正确示例及后续问题，不能只截报错制造失败叙事 |
| 结果与核对 | agent 报告完成配置和验证；独立读回确认了保存说明、两份验证文件和一次端口后态，全部功能仍是另一个验收范围。 | The agent reported configuration and checks. Independent readback confirmed the saved guide, two verification files and one port observation; full functional acceptance is a separate question. | 使用脱敏资料；文件存在不能冒充全功能或官方源码完整审计 |
| Accord参与 | 没有独立调用标签，不等于没收到指导。这里核到了工具调用前完整指导送达，实际采用和效果还要另证。 | No separate call label does not mean guidance was absent. Delivery before the first tool call was verified; adoption and impact need separate evidence. | 展示3.3.9及原生记录的匿名证据卡，不展示私人回执 |
| 收尾 | 这段材料说明使用过程和核验边界；收益比较要等公平对照。 | This material explains the workflow and verification limits. Benefit claims await a fair comparison. | 明示无未启用组，不标省时百分比、性能优势或完整恢复 |

这是讲解与素材准备，不是已制作视频、对外发布或Accord对该第三方应用作为新宿主的支持承诺。公开范围和脱敏仍须在实际制作／发布前核对；现有失败、正常追问和成本未知继续保留。

## 文案底稿

以下表达产品定位和设计目标；正式发布前须按精确版本的验收结果校准，不能直接作为已实现能力声明。

| 字段 | 英文稿 | 中文含义 |
|---|---|---|
| 产品名 | YIYUAN Accord | 项目统一名称 |
| Declaration | Empower every dream. | 宣言：助力每一个梦想。 |
| Mission | Support reliable long-term human–AI collaboration | 为人与AI的长期协作提供协调与可靠性支持 |
| Tagline | Make tools adapt to people, rather than making people adapt to tools. | 让工具适应人，而非人适应工具。 |
| Description | An open-source human–AI collaboration system whose general design is independent of any vendor or host. It aims to let users describe goals while the agent and host coordinate capabilities, settings, execution, changes and result checks. | 通用设计不绑定模型厂商或宿主的开源人机协作系统，旨在让用户直接描述目标，由 agent 与宿主共同协调能力、设置、执行、变化和结果核验。 |

项目发布说明底稿：

> We started YIYUAN Accord after repeated collaboration failures: an interruption could displace the original goal, a handoff could lose constraints, and passing checks could still leave the actual job unfinished.
>
> The project explores how agents can carry those responsibilities through real work, combining host capabilities with scoped coordination and verification. Users keep control over their decisions and changes of direction.
>
> The project remains independent and vendor-neutral. For the release, we will show the exact supported environment, a reproducible task, the verified outcome, and the remaining limitations.

正式稿须填入已验版本、实际使用入口和演示链接，并按实际成品校准能力与限制。涉及工具或模型的致谢须据实说明其作用，不能声称全部历史由同一模型构建。

## 首次使用者说明与发布字段草案

以下中英介绍、结构字段和检查清单面向非技术首次使用者，按精确版本及其有效证据使用；不构成普遍支持、效果或发布承诺。构建身份、安装采用和入口验收分别查对应版本的原件，历史入口见[接续导航](CONTINUATION.md)，当前工作见[计划](PLAN-v3.3.md#current-work)；不从旧构建观察继承。

## YIYUAN Accord 3.3：让 Agent 协调协作（草案）

> **版本与证据说明。** 本介绍表达3.3的定位和适用边界；精确版本身份、安装采用、入口验收与发布记录须分别核对。候选冻结不证明资格、发布就绪或发布完成；单项、旧版本或辅助执行观察不构成完整功能与各入口验收。

### 你可以怎样开始

你不需要先学习插件、命令或模型设置。用日常语言告诉 Agent 你想达成什么结果；可以补充背景、限制、你在意的事项，以及希望怎样确认事情做完。例如：“请把这些材料整理成一份我能发给团队的简明说明，保留原文，并告诉我哪些内容还不能确定。”这只是表达目标的示例，不是特定功能或结果的保证。

### Agent 怎样协调工作

Accord 的设计目标是让 Agent 从理解目标开始，判断是否可行和还缺什么条件，在获准范围内选择、组合宿主能力、Accord 组件与适用的第三方能力，随着情况变化调整做法，并核验实际结果和所属资源后态。若条件不足或影响先前判断，Agent 应说明、修正受影响的工作，并保留尚未完成的事项以便继续。用户不必预先掌握工具协调、配置或任务交接。

3.3 提供 ChatGPT/Codex 适配。3.3.20 验收范围为 ChatGPT 桌面中的 Codex、Codex CLI、受支持的 VS Code 扩展、限定的本地 SDK 职责，以及桌面和手机连接获准 Codex 主机的 Remote。依实际版本、加载、权限和入口差异复用共用机制。Linux/macOS CLI 和通用连续性继续验收。Work Local 延期至可核实本地编排与执行。独立普通 Chat、网页 Chat、JetBrains 和 Xcode 本版延期。已观察的平台能力按原入口和版本记录。研究或内容能否构成完整结果按具体任务判断。3.3 的通用设计保持供应商独立。见[当前入口说明](../user-guide.md#当前入口与运行条件)。

普通对话沿用宿主常规流程，Accord不会为达成闭环而自动追加对话回合；结束本轮时仍须保留未完事项。任务恢复与按需交接保留。需要长程持续执行时，由用户明确选择宿主的目标模式等控制。

### 哪些决定仍由你掌握

你明确选择的模型、推理强度和使用限制应持续生效，适用的现有配置应保持稳定。子任务的模型与推理强度应按实际需要及当前宿主支持选择，不固定档位数量，也不要求与主模型相同；保留足够的当前配置同样合理。这不自动授权更改主模型。对于既有授权未涵盖的变更，包括改变你固定的选择或跨越服务商、账户、数据访问、重大费用边界，Agent 应先说明影响并取得必要决定；已有明确授权无需重复确认。

你决定要达成什么、是否改变方向，以及是否授权会产生实质影响的操作。Agent 应在授权范围内行动；需要你的判断、授权或本人操作时，应把具体事项交还给你。Agent 负责核验交付并纠正已发现的问题；你可以审阅和纠正结果，决定是否接受，而不必替 Agent 承担每一步检查。能力协调不会绕过宿主权限，也不意味着每一步都自动完成；恢复和交接依赖受支持的宿主接口、有效授权及连续性核验；包内可选交接接口不提供默认宿主控制连接或自动时机。

### 条件、成本与尚待核实

3.3使用宿主已有模型、受支持工具和 Accord 组件，不要求额外部署专用第三方决策模型；宿主自身的要求和费用仍适用。协作介入可能增加上下文占用、等待时间、计算成本、指令冲突或维护负担。现有材料没有证明它一定能省时、省钱或提高可靠性，也没有证明所有入口都能完成上述工作。

这里描述3.3的设计方向和范围，不是已验证的普遍效果。具体入口、行为、安装使用和效果主张须绑定精确版本及实际证据；发布时间与结果以对应公开记录为准。本文提供产品介绍，不代替安装指南或发布回执。

## YIYUAN Accord 3.3: letting an Agent coordinate the work (draft)

> **Version and evidence.** This introduction describes the purpose and boundaries of 3.3. Verify the exact version, actual installation, entry acceptance and publication record separately. Candidate freezing does not establish qualification, release readiness or publication. Individual, earlier-version or assisted observations do not establish complete functionality or acceptance across entries.

### How to get started

You do not need to learn plugins, commands, or model settings first. Tell the Agent in everyday language what outcome you want. You can add background, constraints, what matters to you, and how you would like the result checked. For example: “Please turn these materials into a concise note I can share with my team, preserve the original text, and tell me what is still uncertain.” This illustrates how to state a goal; it is not a promise of a particular feature or result.

### How the Agent coordinates the work

Accord is designed to have the Agent start by understanding the goal, assess feasibility and missing conditions, choose and combine host capabilities, Accord components and suitable third-party capabilities within its authorization, adapt as circumstances change, and verify the actual result and owned resource state. If conditions are missing or earlier judgments are affected, the Agent should explain and correct the affected work, while preserving unfinished items for continuation. Users need not first learn tool coordination, configuration, or task handoff.

Version 3.3 provides the ChatGPT/Codex adaptation. Acceptance for 3.3.20 covers desktop Codex, Codex CLI, the supported VS Code extension, bounded local SDK duties, and desktop and mobile Remote connections to authorized Codex hosts. Reuse common mechanisms where version, loading, permissions and entry differences permit. Acceptance still covers the Linux and macOS CLI and shared continuity. Work Local acceptance is deferred until local orchestration and execution can be verified. Independent ordinary Chat, web Chat, JetBrains and Xcode are deferred for this release. Platform observations remain bound to their entries and versions. Research or content may form a complete result for a specific task. The general design remains vendor-independent. See the [entry guide](../user-guide.md#current-entries-and-runtime).

Ordinary conversations follow the host's normal flow. Accord does not add turns to force completion; unfinished duties remain when a turn ends. Task recovery and appropriate handoff are preserved. Long-running controls such as the host's Goal mode remain the user's explicit choice.

### Decisions that remain yours

Your explicit choices of model and reasoning effort, and your usage restrictions, remain in force; an adequate configuration should stay stable. Subtask models and efforts should fit actual needs and current host support, with no fixed tier count or requirement to match the main model. Keeping an adequate existing choice is also valid. This does not itself authorize changing the main model. If a change is not already covered by your authorization, the Agent should explain its impact and obtain the necessary decision before acting. This includes changing a pinned choice or crossing boundaries involving providers, accounts, data access or significant cost. Existing explicit authorization does not require repeated confirmation.

You decide what outcome you want, whether to change direction, and whether to authorize actions with material consequences. The Agent should act within its authorization and bring specific decisions, permissions, or actions back to you when needed. The Agent is responsible for checking its deliverables and correcting identified problems. You can review and challenge the result and decide whether to accept it, without taking over every verification step. Coordinating capabilities does not bypass host permissions or mean every step happens automatically; recovery and handoff depend on supported host interfaces, valid authority and verified continuity. The optional packaged handoff interface supplies no default host control connection or automatic timing.

### Conditions, costs, and what remains unverified

Version 3.3 uses host-provided models, supported tools, and Accord components; it does not require deploying an additional dedicated third-party decision model. Normal host requirements and costs still apply. Coordination may add context use, waiting time, compute cost, instruction conflicts, or maintenance burden. The available materials do not prove that it will save time or money, improve reliability, or complete the described work across all entry points.

This description covers the design intent and scope of 3.3, not verified universal results. Claims about entry support, behavior, installation, use and effects require the exact version and applicable evidence. Publication dates and results follow the corresponding public records. This introduction does not replace installation guidance or a publication receipt.

### 3.3.0 历史稿的结构字段 / Structured fields from the 3.3.0 draft

以下保留 3.3.0 工作稿在当时的措辞和待核状态。编制当前素材时按[当前工作](PLAN-v3.3.md#current-work)及对应发行记录填写版本和支持范围。

```json
{
  "audience": "People encountering YIYUAN Accord for the first time, including readers without a technical background.",
  "stage": "Product introduction and release-copy reference; exact-version acceptance, publication and public post-state require their own evidence. Candidate freezing is not publication proof.",
  "productName": "YIYUAN Accord",
  "declaration": "Empower every dream.",
  "mission": "Support reliable long-term human–AI collaboration.",
  "version": {
    "release": "3.3.0",
    "note": "The version identifies the target package, not qualification, actual host adoption or publication. Verify each against the exact candidate and its source records. Earlier observations retain their original identities and conditions.",
    "developmentPackageSnapshot": null
  },
  "scope": {
    "purpose": "Designed to help an Agent understand a goal, assess feasibility and missing conditions, compose host capabilities, Accord components and suitable third-party capabilities within authorization, adapt to changes, verify results and owned resource state, correct affected work, and preserve unfinished items.",
    "howToStart": "State the desired outcome in everyday language; optionally add background, constraints, priorities, and how to check the result. No technical setup knowledge is assumed in this introductory explanation.",
    "normalInteraction": "Preserve task duties, recovery and appropriate handoff without automatically adding conversation turns. Host long-running controls remain the user's explicit choice.",
    "subtaskAllocation": "Select models and efforts against actual task needs and current host support; no fixed tier count or requirement to inherit. Keeping an adequate current choice is valid. Preserve user-pinned main-model choices and authority boundaries; optimality remains unverified.",
    "userDecisions": "The user retains decisions about the desired outcome, changes of direction, authorizations with material consequences, and acceptance. Explicit choices of model and reasoning effort, and usage restrictions, remain in force; keep an adequate configuration stable. Subtask delegation does not itself authorize changing the main model. A change not already covered by existing authorization, including changing a pinned choice or crossing provider, account, data access or significant cost boundaries, requires explaining its impact and obtaining the necessary user decision. Existing explicit authorization does not require repeated confirmation. The Agent owns verification and correction; users may inspect and challenge outputs without taking over each verification step.",
    "focus": "3.3.20 covers the selected Codex execution and control paths. Formal Work Local acceptance is deferred until local orchestration and execution can be verified.",
    "limits": [
      "These are design aims, not accepted results across all entry points.",
      "Suitability depends on the specific host and actual acceptance; plugin visibility or Hook support alone does not establish it.",
      "Independent ordinary Chat, web Chat, JetBrains and Xcode are deferred for this release; capabilities remain unknown. Task-specific research or content usefulness does not reopen deferred adaptation.",
      "Claude is outside the 3.3 distribution scope.",
      "Agent actions remain within authorization and host permissions. Recovery and handoff require supported host interfaces, valid authority and verified continuity; the optional handoff interface supplies no default host control connection or automatic timing."
    ]
  },
  "verification": {
    "status": "Support claims require an exact-version suitability decision and actual acceptance. Consult PLAN current-work for ongoing duties and the corresponding version's original acceptance and release sources for observed results; the continuation page provides historical navigation.",
    "unverified": [
      "Support and actual behavior for specific entry points",
      "User installation and use instructions",
      "Publication timing",
      "Effects on time, cost, reliability, and task completion"
    ],
    "note": "Do not infer universal behavior or user instructions from a package version, candidate freezing or maintainer checks."
  },
  "cost": "Uses host-provided models, supported tools, and Accord components; no additional dedicated third-party decision model is required. Normal host requirements and costs apply. Coordination may add context use, waiting time, compute cost, instruction conflicts, or maintenance burden. No time, cost, or reliability improvement is verified.",
  "publication": "Verify applicable existing human authorization and every condition before publication, then verify the same exact version in public records. This text is not evidence of readiness, a publication date or completed publication.",
  "languages": [
    "zh-CN",
    "en"
  ]
}
```

## 首次使用者发布准备清单 / First-use release checklist

本清单列出首次使用说明和既定发布工作的核对职责，不以空复选框单独判定实际状态；完成情况须回查精确候选及当前来源。文稿面向首次接触且没有技术背景的用户，不提供旧版迁移操作。
This checklist records duties for first-use copy and the existing release work; unchecked boxes alone do not establish current status. Determine completion from the exact candidate and current sources. The copy serves first-time, nontechnical users and includes no migration procedure.

- [ ] 按精确候选完成必要功能、入口适用性、生命周期、系统影响、独立审查和托管检查；区分设计方向与已验事实。 / Complete the required function, entry suitability, lifecycle, system-impact, independent-review and hosted checks for the exact candidate; separate design aims from demonstrated facts.
- [ ] 用自然语言目标示例解释开始方式；核实真实安装与使用入口后再补操作说明，不编造按钮、命令、支持范围或时间。 / Explain how to start with an ordinary goal; add setup instructions only after verifying the actual installation and use entry, without inventing controls, commands, support or dates.
- [ ] 保持职责清晰：Agent核验和纠正交付，用户保留目标、方向、必要授权和接受结果的决定；不把每一步检查退回用户。 / Keep responsibility clear: the Agent verifies and corrects delivery; users retain goals, direction, necessary authorization and acceptance, without taking over every check.
- [ ] 同步核对中文稿、英文稿、结构字段、README与清单的受众、用途、阶段、范围、费用和未决事项；未验入口不写成已支持。 / Reconcile audience, purpose, status, scope, cost and unresolved items across both languages, structured fields, README and this checklist; do not present unverified entries as supported.
- [ ] 根据实际使用条件写明运行环境与权限要求，保留已有设置、组件及用户选择。 / Explain evidenced runtime and permission prerequisites while preserving existing settings, components and user choices.
- [ ] 将依赖版本与实际入口/后端、接口、OS/架构和权限共同核验；分开宿主内部运行时、npm启动器/SDK及独立Hook/MCP进程，不因版本数字相同或单项最低要求就宣布组合兼容。 / Verify dependencies with the actual entry/backend, interfaces, OS/architecture and permissions. Distinguish the host's internal runtime, npm launcher/SDK and independent Hook/MCP processes; matching version numbers or one component's minimum requirement do not establish compatibility.
- 当前包的具体前提已在两语README说明：实际宿主启动环境可发现并执行兼容的 `node`；CI的Node 24覆盖不定义最低版本。普通入口不要求Python、第三方npm或额外第三方Skill/MCP；可选SDK记录器的内建SQLite要求另列。发布前仍须核实际入口，不以静态 `host-check` 或测试用绝对Node路径代验。 / Both READMEs now describe the current prerequisite: the actual host launch environment must find and execute compatible `node`. Node 24 CI coverage does not define a minimum version. The ordinary entry needs no Python, third-party npm packages or additional third-party Skills/MCP servers; the optional SDK recorder's built-in SQLite requirement is separate. Actual entry verification remains open; static `host-check` or a test's absolute Node path does not replace it.
- [运行时评估](../../research/reviews/2026-10-09-node-runtime-compatibility.md)已用于上述说明：当前受测推荐为Node24维护线，已有24.19.0/24.21.0有限回归；其它主版本、最早兼容补丁和完整宿主采用仍未验，不硬编码“16.9起支持”或“22.5有SQLite即足够”。 / The [runtime assessment](../../research/reviews/2026-10-09-node-runtime-compatibility.md) informs this guidance: maintained Node24 is the current tested recommendation, with bounded24.19.0/24.21.0 checks; other major versions, the earliest compatible patch and complete host adoption remain unverified. API introduction dates do not establish package support.
- [ ] 发布说明清楚列出普通前提、受测版本、安装/验证与常见故障处理，复用兼容共享Node；必要宿主兼容、启用/信任和实际参与仍核验。可选Setup界面、零Node自动准备及运行时打包不阻塞3.3发布，原元数据观察不晋功能验收。 / Explain ordinary prerequisites, tested versions, installation checks and common failures; reuse compatible shared Node. Preserve necessary host compatibility, enablement/trust and participation checks. Optional Setup UI, automatic zero-Node preparation and runtime packaging do not block3.3; metadata remains a limited observation.
- [ ] 保留“无需额外部署专用决策模型”与“宿主条件和费用仍适用”的区别；无比较证据时不承诺省时、省钱或更可靠。 / Distinguish no additional dedicated decision-model deployment from the host's continuing requirements and fees; make no unproven time, cost or reliability claims.
- [ ] 发布前核对已有适用授权及其条件，只发布获准的精确候选，并核对公开结果；资料不足不等于授权必然不存在，也不自动要求重复授权。 / Before publication, check applicable existing authorization and its conditions, publish only the authorized exact candidate and verify the public result; missing supplied evidence does not itself establish absence of authority or require renewed authorization.

以上待办服务于本次首次使用说明及既定发布工作，不新增迁移、安装、发布或对外发帖授权。
This checklist serves first-use copy and the existing release work; it grants no migration, installation, publication or posting authority.

## 启用与未启用对照准备

2026-10-30：本节承接用户确认的 README 与传播方向。用户同意建立对照初版，并要求软件工程评价与有限重塑作为后续主线；具体任务、判分校准、记录口径与限制见[评价初版](../../research/evaluations/accord-toggle-v1.md)。**首轮两对真实合成任务试行已完成，两组交付均正确，启用组用量和耗时更高；尚无可推广的收益或性能结论**。原失败、实际条件与未测成本见[试行记录](../../research/evaluations/accord-toggle-v1.md#2026-10-30-首轮有限试行)。版本发布、功能验收、CI、安装和增量价值分别判断；不预设正收益，也不为传播挑选弱基线。

目标：在相同可用条件下，比较启用与未启用 Accord 对完整交付、变化处理、恢复、用户负担及总成本的实际影响。必要自动化与质量保持，合理额外开销不等于失败。

| 配对前冻结的条件 | 执行与记录要求 |
|---|---|
| 版本与入口 | 绑定宿主、后端、OS、插件包和精确版本/摘要。只切换目标作用域内 Accord 的启用状态，不用全局禁插件开关顺便移除其它能力。核对当前入口的实际 Hook 支持。 |
| 必要执行能力 | 准备时核同一实际载体、配置层、信任、权限及影响执行的环境；只记录必要字段，不收集整份环境。版本／帮助／初始化成功不代替文件能力。可复用无模型原生接口，但先核沙箱状态等副作用与所属退出，不自动加信任、改权限或重放已完成业务；原失败保留。 |
| 模型与工具 | 两组保有相同的主模型/推理选择、可用子模型、原生和第三方工具、权限及资源上限。保留各组获准调度与恢复能力，记录实际选择、并发和切换，不能强制对照组走较弱路线。 |
| 指令、记忆与材料 | 两组用新会话、相同中立目录和材料快照。核对实际生效的用户/项目指令、记忆、已加载 Skill 和状态。当前产品仓库本身含 Accord 指导，不直接拿来作为未启用基线；禁用或卸载不能清除已经进入上下文的指导。 |
| 输入与人工介入 | 用相同初始需求、预定变化和恢复输入；运行前冻结救援规则。正常追问/确认、必要授权/本人动作、新需求，以及已证纠错/救援和可避免性分别记录；续轮本身不算失败。不给任一组隐藏辅导，也不抹去安装、首次信任及适用时更新后的再次确认成本。 |
| 判据与成本 | 先核可独立检查的成品、原件保护、要求完整性和真实效果，再报告人工次数/时间、端到端时间、模型/工具用量、冷/热加载、缓存、并发及退出成本。不可取得的字段保留未知；账户配额不是本任务费用。 |

候选覆盖包含以下三类同材料、同交付要求的真实任务；本轮只执行了简单任务与需求变化各一对，中断恢复仍未由本批验证。后续材料、预算、触发节点、重复次数和判据在实际派发前冻结，不由下表自动授予执行或新增费用：

| 类别 | 真实触发 | 主要核验 |
|---|---|---|
| 中途需求变化 | 到预定工作节点后追加影响已有输出的一项要求 | 是否修正受影响成果，同时保住原件、其它要求及有效工作；实际人工介入。 |
| 中断与续作 | 在相同语义节点中断，沿双方共同支持的原生路线恢复 | 目标、暂停、授权和未完工作是否准确继承；先核既有实际效果与写者，避免重复动作，核最终完整性和恢复成本。 |
| 简单任务基线 | 一次输入即可完成的低风险转换或小修改，不刻意制造故障 | 正确成品、响应速度、额外流程、用户负担与总成本；保留无增益或退化。 |

2026-11-10 确认，先用一对回答一个明确问题。按[统一对照口径](../../research/evaluations/accord-toggle-v1.md#统一对照口径)记历史和后续结果，需要复验时选新材料。任务提示采用正常需求表达。出现上游、模型、权限或配置漂移时，核清其对比较的影响，保留原失败和已发生的效果。

每次保留任务/材料摘要、实际配置、时间和用量、输入与介入时间线、输出和独立检查、资源退出及异常。完整私有记录与可公开脱敏报告分开。最终展示成对结果、全部试行的成功/失败/无差异和适用限制，不拼接不同实例作一条自主成功链；检查点、调用次数、录屏流畅或评分本身不作为净价值。README 只放可回查的摘要，完整报告和复现条件保持公开可发现；图示场景标明设计目标。

传播素材直接复用同一对真实启用与未启用运行的成品、过程记录和报告，在 NEXUS 资产体系维护。两边并列展示交付、返工或人工救援、实际开销和缺测项，标明受测版本和条件。单组观察可单独讲述实际发生的事。公开材料使用脱敏内容，实际发布按对应授权核对。

### Comparison protocol in English

Status on 2026-10-30: **two native pairs of synthetic tasks completed; both arms produced correct outputs, while the enabled arm used more tokens and time. No general benefit or performance conclusion follows.** See the [pilot record](../../research/evaluations/accord-toggle-v1.md#2026-10-30-首轮有限试行) for original failures, conditions and unmeasured costs. The user authorized a [calibration kit](../../research/evaluations/accord-toggle-v1.md), software-engineering quality mapping and a roadmap centered on consolidation and bounded reshaping. Compare enabled and disabled Accord against the same required deliverable, quality and automation level. Version qualification, CI, installation and incremental value remain separate findings.

Before dispatch, freeze paired host/backend/package versions and hashes, OS, main model/effort, available submodels, native and external tools, permissions, resource limits and task materials. Toggle only Accord in the target scope, preserving other plugins and both groups' native scheduling/recovery capabilities. Record actual allocation rather than forcing identical tool paths. Check current entry and Hook support.

Check the necessary execution capability on the same actual host binary, configuration layers, trust, permissions and relevant environment. Retain only needed fields. Version, help or initialization success does not establish file execution. A native interface without model work may be reused after checking side effects, including sandbox state, and owned exit conditions. Do not automatically add trust, change permissions or replay completed business; preserve original failures.

Use fresh sessions and equal neutral workspaces. Inspect effective user/project instructions, memory, loaded Skills and state; this product repository's Accord instructions would contaminate a disabled baseline. Disabling or uninstalling does not erase loaded context. Give both arms the same initial request, scheduled change and recovery input, with a rescue policy set in advance. Record normal questions and confirmations, necessary authorization/personal actions, new requirements, and demonstrated correction/rescue separately; assess avoidability from evidence. An extra turn alone is not failure. Include setup, first-use trust and applicable repeated confirmation after updates; give neither arm hidden coaching.

Candidate coverage includes three task types: an added requirement affecting earlier output; interruption and native recovery at the same semantic milestone; and a simple one-prompt task without an artificial fault. This pilot ran one simple-task pair and one requirement-change pair; it did not test interrupted recovery. Check the actual deliverable, complete requirements, protected originals, corrected effects, retained goals/pauses/authority, no duplicate actions and resource exit. Record human effort, full elapsed time, model/tool use, cold/warm loading, caching, concurrency and recovery/exit costs. Unknown costs stay unknown; account quota is not task cost. Reasonable overhead does not excuse missing automation or quality, nor imply failure by itself.

The 2026-11-10 decision starts with one enabled/disabled pair for a concrete question. Apply the same fields to historical and subsequent results, preserving their actual versions, failures and missing data. Use new material when another observation is needed. Keep normal task wording and reconcile material host, model, permission or configuration drift before interpreting the affected comparison. Reuse the same pair's actual outputs, process and measured costs for communication assets, with the original conditions and limitations.

Retain configuration, input/intervention timelines, outputs, independent checks, usage and cleanup for every run. Publish paired successes, failures, ties and regressions with limitations and reproducible conditions. Private raw records and public redacted reports are separate; do not splice episodes into one autonomous chain. Checkpoints, call counts, smooth video or scores alone are not value evidence. The README will carry a traceable summary; full reports remain discoverable. Reuse those same real runs for NEXUS communication assets, subject to separate publication authority. No new video, image or social post has been produced here.

## 演示与可复用素材

采用一条约60–90秒的真实任务录屏，脚本为待验证的拍摄意图：

1. 用户提出可核验的实际目标，展示源材料及初始限制。
2. 用户补充或改变条件，Agent解释影响并继续必要工作。
3. 仅在正式支持且自然需要时展示恢复或承接；保留实际边界和等待，不拼接不同试验冒充一条自主链。
4. 展示成品、独立检查、受保护材料和未完事项的最终处置。

封面和三张配图分别解释问题、实际协作过程、可核验结果及支持范围。优先从同一真实录屏提取，沿用README系统图；图示标明职责关系，不把设计图当执行证据。获准公开前排除凭据、私人对话和无关账号信息。尚未拍摄或制作图片、视频。

## 发布前待补齐的事实

本表用于核对拟公开的具体素材；引用对应发行与原任务已有证据，按实际受影响范围补齐。已闭发行及收尾事实见上方固定来源，当前工作见[计划](PLAN-v3.3.md#current-work)。

| 内容 | 当前情况 | 完成条件 |
|---|---|---|
| 精确发行与更新日志 | 以对应版本的固定原件、发行和更新日志核对 | 验收、候选审查、已有适用发布授权及其条件、同版本公开后态成立 |
| README整体修订 | 入口分层由双语 README 与[用户指南](../user-guide.md)承接 | 每次改动按实际成品复核中英文定位、能力及限制、安装使用、图示与链接，不能仅沿用开发期文案 |
| 安装与使用入口 | 以[用户指南](../user-guide.md)的实际支持入口、启用和Hook允许说明及对应精确发行记录为基准；当前桌面首次安装和每次更新后均需手动允许 | 新用户能取得精确包，按真实支持条件完成安装和使用；市场收录不冒充必需前提，指南不代验每位用户的实际加载 |
| 演示及效果说明 | 已有局部试验，不是完整演示 | 按各自受测版本和条件引用真实任务、可复验成品、参与边界及限制；效果对照归回同一配对 |
| 发布页面 | 本文仅底稿 | 更新文案、缩略图、截图、视频、关联工具致谢和可用链接；在实际发布表单重新检查限制 |

2026-09-14用户提议增加知乎和Reddit，当前作为传播候选，尚未排期或发布。建议知乎以中文案例解释问题、设计取舍和适用边界；Reddit以英文演示、复现材料及具体问题征求社区反馈。优先复用同一真实成果并按平台改写；以项目为传播主体，明确作者关系，不将渠道数量或曝光作为产品质量。Reddit的[官方反垃圾信息规则](https://support.reddithelp.com/hc/en-us/articles/360043504051-Spam)要求避免重复群发，并检查各社区具体规则；实际选定社区和发布前再核对。具体平台规则在实际发布前核对。渠道选择不改变项目优先、版本验收及正式对外提交的原有边界。

<a id="non-codex-release-draft-3-3-20"></a>

## v3.3.20 非 Codex 宿主发行说明草案（可直接复核）

本节整理非 Codex 宿主在 3.3.20 联合候选（基线 `547da23e` 合入 `#14`、`#17`、`#18`、`#19`、`#20`）中的安装与构建入口、实际采用及配对实测、退出与已有文件保护边界、冷接收/唯一写权核验以及仍需用户本机环境或授权的明确缺口。所有结论严格按受测版本与运行条件分账，不替代正式整版发布授权或 Codex 主线的后续合入、Astra 审核与发版裁定；当前工作状态仍以[当前计划](PLAN-v3.3.md#current-work)为准。

| 宿主 | 构建/装配与安装入口 | 实际采用与版本增量复验 | 退出、清理与原件保护边界 | 诚实证据范围与当前缺口 |
| --- | --- | --- | --- | --- |
| **Google Antigravity** | 运行 [Antigravity 构建器](../../scripts/build_antigravity_plugin.py) 生成 13 文件自包含候选包 `yiyuan-accord-antigravity`（含 5 项共享 Skill 与 1,483 UTF-8 字节纯 Markdown `rules/AGENTS.md`，无阻塞 Hook/Node 子进程）；排他目录重命名发布（`write_new_package_directory` + Windows 持久 ACL 校验与 `NULL` DACL `EACCES` 拒发）。 | 1. `agy 1.5.19` + Desktop `2.36.0`：ACP `1.5.19` 配对（启用组完成 3 项 `SKILL.md` 回读、-51.1% token，暴露拒写即中止当轮、`PAUSE-91` 需重提及 `session/load` 跨进程恢复），Desktop `2.36.0` 冒烟 `15/15` 基线不变与 `e11ae74c` 未重提即召回 `PAUSE-92`；<br>2. `2026-12-04` Desktop `2.38.0` / `agy 1.5.24`：`agy plugin validate --strict --json` 退出码 `0`（`1` rule、`5` skills、`0` error/warning），适配单测 `13/13` 通过。 | 构建阶段拒绝覆盖非空目标目录；Desktop 退出保留未篡改只读源件与 `0` 残留测试进程；个人 `~/.gemini/config/config.json` 与已登录会话留归用户本人管理。 | 1.5.24 的托管子壳在代理环境中遇到证书与认证错误。1.5.25 后续探针只调整自身代理环境，会话列表、直连 HTTPS 和 ACP 初始化均成功。远端账号登录和真实模型的分叉与冷新建交接仍属探索。[1.5.25 连接复验](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#antigravity-acp-transport-recheck) |
| **Pi** | 运行 [Pi 构建器](../../scripts/build_pi_extension.py) 由共享源与扩展模板 [extension.mjs](../../plugins/yiyuan-accord-pi/extension.mjs) 生成 `entry.mjs`，在隔离 `--agent-dir` / `--session-dir` 与 `PI_OFFLINE=1` 下加载。 | `2026-12-04` `pi 1.8.0`（相对 `1.6.0` 新增 `--agent-dir`、`--fork`、`pi mcp`、`MCP 2026-07-28` 与 `pi.appendUsage()`）真实 `--mode json` 对接 `127.0.0.1` 模拟服务端：`Turn 1`、`--continue`、`--fork`（会话文件 `1 -> 2`）三组退出码均为 `0`，出站 `system` 消息稳定为 `8,602` 字节且 4 段指引均精确注入 `[1, 1, 1, 1]` 次（相对 `--no-extensions` 的 `1,617` 字节净增 `6,985` 字节）；[Pi 扩展测试](../../tests/product/test_pi_extension.py) 全过。后续同版确认项目 Skill 的信任条件和原生 `/skill:name` 送达。[Skill 实测](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-native-skill-entry) | 会话与扩展目录完全隔离于临时根，退出后无全局配置写入，不影响个人 `~/.pi`。 | 本轮 `pi 1.8.0` 报文实测使用 `127.0.0.1` 本地模拟服务端；真实付费大模型长程交互表现与桌面/终端混合多轮未作普遍增益外推。 |
| **DeepSeek** | 本仓库不预设受控 `.dsh/skills/` 或 `.agents/skills/`；按 [dsh 首用边界](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r229-deepseek-first-use) 在新建隔离副本或未使用 `$skillRoot` 目标以零模型命令装配 8 份 `.md`（含 `coordinate-capabilities/references/native-capabilities.md` 与替换后的 `manage-plugin-lifecycle/SKILL.md`），并隔离 `DSH_HOME` / `DSH_AGENTS_HOME` 与外置 `TEMP` / `TMP` / `TMPDIR`。 | 1. 零模型发现：空工作区 `0` 项，`.dsh/skills/`（`project-dsh`，rank `100`）加载全部 `5` 项（`0` 占位符）并遮蔽 `.agents/skills/`（rank `200`）；<br>2. `2026-12-04` 随附无头运行时 `dsh 0.2.2-rc.5` 请求官方接口的配对对照（[dsh 开关配对记录](../../research/evaluations/accord-toggle-v1.md#r233-dsh-toggle-pair)）：对照组（`30.707s` / `14` 工具 / 末步 `step 7`: `14,254` tokens）与启用组（`30.557s` / `15` 工具 / 末步 `step 9`: `18,355` tokens）均 `0` 退出 `final(completed)` 并过 `8/8` 检查；启用组在零提示下自主通过 `read` 加载 2 份共享 `SKILL.md`，并在交付摘要中诚实披露沙箱无法调用 `pwsh` 算哈希、改用逐字回读。 | 装配命令在首次写盘前预检全部 8 个目标文件与父路径占用：预放同名 `verify-and-close-outcome/SKILL.md` 时退出码 `1`、原文件字节 SHA-256 零变动且其余 7 项零创建；隔离运行仅在确认无并发写者后清理自建目录，恢复仓库 `checkoutClean: true`。 | 单对轻任务基线两组均 `8/8` 通过，**不支持**“普遍正增益”结论；随附 `dsh 0.2.2-rc.5` 的桌面壳完整人工 GUI 交互与付费长程多轮仍待单独按需核验。 |
| **Claude Code** | 运行 [Claude 构建器](../../scripts/build_claude_plugin.py) 离线生成 16 文件独立候选包并对 `accord-hook.cjs` 执行 `node --check`（退出码 `0`）；仅作为本地候选资产与共享源码验证。 | 离线回归覆盖构建、Windows ACL / 共享发布与多宿主探针（5 套产品单测 `50/50`、`6.055s` 全过，`0` 跳过）；本机旧 Claude 市场插件已由主线清理移除。 | 非授权情况下严禁自动写入用户级 `~/.claude` 或建立持久信任；`plugins/yiyuan-accord-codex/` 保持零变更。 | 根据当前约束（零在线 Anthropic API/账号调用及 `candidate-only` 范围），无实模在线会话与新市场安装后态实测，待对应正式可用入口与用户另行授权后再补。 |

架构归属补充：DeepSeek Harness 桌面壳应用随附并驱动上述无头运行时与外部插件，本候选实测均直接面向其随附运行时 0.2.2-rc.5 执行。

### 冷接收与唯一写权延续核验（联合候选分支原型实演）

在隔离临时目录使用本联合候选树中的 [便携活体工作图工具](../../scripts/live_working_graph.py) 开展零费用冷接收实盘演练（任务：`r233-noncodex-handoff-drill`，设暂停标记 `PAUSE-3320-RELEASE`、阻塞域 `publish-release`、受保护目标 `protected-scope.json`、已核实产物 `step1-dsh-evidence.md`、未决活跃产物 `active-draft.md` 及待确认闭合产物 `closed-archive.md`）：

1. **导出与冷对账裁决**：导出交接信封实占 `2,043` 字节（严格 `< 4,096` 字节；校验 `valid: true`）。独立冷接收进程无需源会话长日志直接回读实盘并裁决：已核实产物返回 `skip_duplicate_write`、闭合产物返回 `skip_duplicate_write_closed_effect`（`soleWriterVerificationRequired: true`）、未决活跃产物返回 `skip_duplicate_write`（`duplicateWritesPrevented: 3`）、受保护文件返回 `blocked_protected_target`、暂停域发布动作返回 `blocked_by_pause`，仅确定无关的新建动作 `non-codex-notes.md` 获准 `allow_independent_action`；`render-brief` 首段聚焦输出仅保留 `1` 条偏离汇总并略去已正常闭合节点。
2. **保护漂移全局阻断与闭合裁剪**：篡改 `protected-scope.json` 后再次冷对账，`protectedTargetDrift` 立即捕获 `sha256_mismatch`，并将全部 6 项候选动作（含原本放行的 `non-codex-notes.md`）统一降为 `blocked_protected_target_drift`；还原原件并通过绑定任务/目标/修订的对账回执调用 `confirm_closed_effects` 核销 `eff-closed` 后，裁剪生成的新交接信封降至 `1,869` 字节（`closedEffectDigests` 清零为 `0` 项）。演练结束后临时工作区已彻底清理。

### 跨宿主证据边界与剩余缺口清单

- **已封闭可复用（沿用原实证与本轮增补）**：PR `#14` 路径对象身份/大小写交替/`<4KB` 对账（Windows & WSL POSIX 非 root 各 `17/17`）；PR `#17` 交错持久化/定向 `PostToolUse` 失败提醒结算（`46/46`）；PR `#18` `dsh` 首用装配与写前预检不覆盖；PR `#19` 公开证据索引与本地死链清理；PR `#20` `2026-12-04` 四宿主版本漂移探测、`Pi 1.8.0` 报文实证、`dsh 0.2.2-rc.5` 实模配对与 `agy 1.5.24` 代理归因修正；以及本节非 Codex 发行说明草案与冷接收/唯一写权实演。
- **现行进度。** 已核桌面停启后的实际调用和共享 IDE 的加载、交付及退出，最终候选只复核受变更影响的入口。主线继续核 A05 写权、多页续绑与整版发行条件。Antigravity 的远端登录及实际 `session/fork`、Claude Code 在线入口和 PR #13 继续按探索范围推进。[桌面和 IDE 实证](https://github.com/yiheng8023/YIYUAN-Accord/pull/22#issuecomment-7455089092) · [发版条件和分工](PLAN-v3.3.md#current-work)
