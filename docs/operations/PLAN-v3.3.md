# 3.3 共识节点与当前计划

节点：N33-20260909 · 修订：r450 · 2027-01-02。从[当前工作](#current-work)接续。沿[计划如何更新](#plan-timeline)查原判断、适用条件与下一次复查。

<a id="current-work"></a>

## 3.3.25 怎样确认两个正式宿主都能把事情办完？

**用户说不出方法名，能否照样把事情办成？** 3.3.25 要求两个正式宿主都能从普通需求隐式选用技能。先看用户想改变什么、现场已有的材料和仍应保持的限制。核实选择者、实际加载的原件和方法对结果的影响。再用相似说法的简单任务核误选。沿[现有两案](ACCEPTANCE-v3.3.md#implicit-skills-3325)验收，保留指定调用和提示注入各自的证据。调整双包后重新核对试用文件，旧包不混用。

**谁拒绝了哪次请求？** 桌面拒绝案按[两种提示条件](ACCEPTANCE-v3.3.md#ag-events-3325)分别核对本人决定、对应请求和实际结果。系统提前拦截时也可能只尝试一次，停下读取并正确交付其余工作。机器判据保留两份决定，复核者按原件判断。旧对照单独保留，未核实的条件仍待验。

**用户叫停后，先查哪一步？** `83646b3e` 的[三次实测](../../research/evaluations/continuity-3325.md#cancel-effects-3325)中，两次工具同报失败，文件却只改了一次。已把许可、取消、工具回报和实际改动分开核对。独审与 Antigravity 预审还发现，交接决定可能早于一条更正，原端能独立完成的工作也可能被多要一项。先核实修正后的交接与就地完成，再用同一待验版本核实[两端首用、实际收益和发布条件](ACCEPTANCE-v3.3.md#release-3325)。

**第一次回读时，决定已经变了吗？** `0865dba5` 的独审与 Antigravity 预审发现，原端收到的更正和接班人实际复核的内容可能不同。补查[启动回执之前的通知](../../research/evaluations/continuity-3325.md#in-flight-3325)、最后一份补交和各次写权，核对缺少接班条件时原端能做的事。[四组改稿对照](../../research/evaluations/continuity-3325.md#previous-editor-3325)中，两侧都能发现前任的修改。按[实际收益和代价](ACCEPTANCE-v3.3.md#tradeoffs-3325)继续核对。保存[托管矩阵](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52757079339)中两项 macOS 作业未分到运行器的记录。在同一修正候选上复核两端正式功能、独审、共审和托管结果。

**从当前任务向外交。** 先看当前入口能否自主发现接续时机、保住最后一条输入、找到合适的接班人。让原端和接收端交叉核实更正、分工、暂停、在途效果和唯一写者。检查[两次断线](ACCEPTANCE-v3.3.md#twice-disconnected-3325)和[接续后的第一条输入](../../research/evaluations/continuity-3325.md#resumed-input-3325)。分开核实[同伴直接收到更正、原端收到回传和用户在旧窗口叫停](../../research/evaluations/continuity-3325.md#late-stop-3325)。有事先指令的换班单列。真实入口能留在原端办完的事继续办完。

**把维护现场用于交付判断。** 沿[实施依赖与实测](../../research/evaluations/continuity-3325.md#maintenance-evidence-3325)复查同一项变动影响了谁。查资源收尾时还要看生命周期与原生替代。先辨明执行入口、共享程序和已生效的动作，再决定复用、补查或重做。桌面拒读、编辑器接续、非交互交付和托管退出各有原件和限制。按[验收口径](ACCEPTANCE-v3.3.md#maintenance-evidence-3325)保留首次偏差，避免把共用一次的记录算作多次独立成功。

**维护中的纠偏。** 在原有交付节点内核[谁先改变了安排](ACCEPTANCE-v3.3.md#route-correction-3325)。每次局部修复都有用，整体验证仍可能排早了。先查失效范围，沿用可靠结果，在稳定的同版候选上完成必验。新承诺、负责人、暂停与未决项要保住。两端[短题调度](../../research/evaluations/continuity-3325.md#route-correction-3325)只核选择能力，长任务中是否自行调整并减少返工仍待观察。

**让记忆帮忙，也能及时改主意。** 按[经验复用和纠偏](ACCEPTANCE-v3.3.md#recall-3325)在两端核用户当下的目标。原生记忆和第三方记录都可提供有用线索，同源转述只算一次。新事实与旧经验冲突时只重查受影响的部分。保留仍有效的偏好，能换方法就验证替代办法，再核下游成果。把题面、恢复的历史、原生记忆和第三方回传分开记录。两端都要核原决定、实际更正和成稿。缺少服务时继续可做的工作，保留未知来源。

**公开版还没更新，怎样核对候选？** [发布前隔离实测，发布后跟进真人反馈](ACCEPTANCE-v3.3.md#formal-hosts-3325)。保留两案，取消发布前必须有两位初读者的要求。在隔离环境中分别打开真实的 Codex 交互命令行和 Antigravity 桌面端。从同版 README 的[试用说明](../user-guide.md#invited-copy-zh)追到实际加载的冻结包，核对更正后的成品。Antigravity [交付包对照](../../research/evaluations/continuity-3325.md#archive-3325)保留了原包直验失败的记录。现从 ZIP 核到构建来源、解压目录和实际加载。Codex 首用曾漏查包外的本地市场变更。核到同一提交的清单、引用目录和实际加载副本，再核发布后的公开标签和下载。新项目、已有用户的首次换装与初次接触分别记录。

**为什么两项 SDK 验收也要重做？** [macOS 的一次收尾检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52800771138/job/163437393582)中，根进程正常退出，最后一次确认进程组消失时已过宽限期。仅凭这次观察无法判定进程组何时退出。现在只在根进程已退出后，给仍在运行的进程组预留一次轮询的时间。两项 SDK 验收都绑定这个观察程序。[Windows 的新记录](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52806489816)已核回，还须分别核对 macOS 的实际收尾和两案的完整证据。

**仍待核实。** 94 项已有对应范围，正式验收仍为 0/94，30 案准入为 0/30。[20 案须新取证，10 案可提请适用性复核](ACCEPTANCE-v3.3.md#episodes-3325)。先解决普通桌面能否从原端主动交接、真实候选怎样送达各入口，以及两个首读入口的实际观察条件。继续补齐其他正式功能与受影响的历史核验。未满足[先决条件](ACCEPTANCE-v3.3.md#release-3325)时保留已发布版本。

<details>
<summary>本阶段较早的检查与当时的下一步</summary>

**换了读取程序，读到的还是原来的答复吗？** `47fe0129` 的[托管测试](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52743013869)暴露了一个混合样本。按[两组对照](../../research/evaluations/continuity-3325.md#same-request-3325)分开验证换连接、换内容和接班后的新要求。同步核对独审发现的写权、终态与更正，收齐各平台记录。macOS 3.13 未获运行器。对下一候选重核两端正式入口、独审、共审和托管结果，按[实际收益和代价](ACCEPTANCE-v3.3.md#tradeoffs-3325)判断是否达标。

**接班人已经收到了，何时还能继续？** `5e433ee3` 的[托管矩阵](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52728910664)缺 macOS 3.13，独审发现[原端叫停时丢收件，以及回执冲突后继续派发](../../research/evaluations/continuity-3325.md#first-failure-3325)。保留已到的答复，核实首次错误、谁仍可写以及更正影响哪些结果。按[取消与拒绝的对照](../../research/evaluations/continuity-3325.md#decision-3325)检查宿主的实际决定。用同一修正候选重核两端功能、独审、共审和托管结果，按[实际收益和代价](ACCEPTANCE-v3.3.md#tradeoffs-3325)判定。

**交班时，哪一条建议仍然有效？** `9b49f047` 的七组测试矩阵通过，独审和[托管检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52699322220)未通过。先查[宿主记录能证明什么](../../research/evaluations/continuity-3325.md#receipt-3325)，再核[接班人怎样处理旧建议和新情况](../../research/evaluations/continuity-3325.md#receiver-cause-3325)。在修正后的同一候选上复核两端功能、独审、共审和托管结果。按[实际收益和代价](ACCEPTANCE-v3.3.md#tradeoffs-3325)判断能否交付。

**接班后，哪一件事还可以做？** `b71ed967` 在本地预检停下。先核[同一轮里追加的暂停、接班人的身份和恢复后的写权](../../research/evaluations/continuity-3325.md#same-turn-3325)，再看[交接留言会不会让下一班白跑一趟](../../research/evaluations/continuity-3325.md#handover-burden-3325)。在修正后的同一候选上复查两个宿主、独审、共审和托管结果。按[整件事的收益和代价](ACCEPTANCE-v3.3.md#tradeoffs-3325)衡量实际得失。

**宿主收到更正以后，下一步真的变了吗？** `752cd760` 的四项独审未通过。沿[通知、交接和最后一次写入](../../research/evaluations/continuity-3325.md#interrupted-creation-3325)查迟到的更正，分清宿主能确认的事实和 Accord 仍须判断的影响。用[整件事的收益和代价](ACCEPTANCE-v3.3.md#tradeoffs-3325)核对双方的实际得失。保留[原提交的托管检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52674348435)。修复后在同一候选上复查两个宿主、独审和共审。

**停在哪一步，下一位还能做什么？** `971fe1c7` 的四项独审未通过。核对[原端停笔、接班与继续工作](../../research/evaluations/continuity-3325.md#stopped-policy-3325)，检查通知、历史和写权是否相符。在同一候选上复核两个宿主的实际入口、独立接管、版本差异和随包说明。对照[用户与执行者各自承担的工作](ACCEPTANCE-v3.3.md#tradeoffs-3325)，记录误报与不必要的停工。旧提交的[托管结果](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52667712396)归原提交。

**交接时，接班人看到的还是刚才那份答复吗？** `0f761aa0` 的四项独审有八条记录，七个矩阵作业和两个原生作业均未通过。沿[答复、操作与恢复核对](../../research/evaluations/continuity-3325.md#reviewed-answer-3325)查明首条消息前的分页差异、旧答复变化和重启时的暂停，也保留[上次七处问题](../../research/evaluations/continuity-3325.md#source-and-receiver-3325)。这些修正随后纳入 `971fe1c7`。普通入口能否主动接续并完成用户的事，仍要看实际工作。

**决定写下后，用户还能叫停吗？** `038785af` 的四项独审指出[六处问题](../../research/evaluations/continuity-3325.md#pending-decision-3325)。当前核对普通审批、交接记录写入期间的更正，以及接收者、执行者和补证各自能证明的事实。两个 Codex 程序已在固定响应下核到接班后的第三轮，Antigravity 的三组对照已核到首轮提醒的差别。下一步核同一候选的回归、四项独审、托管结果和真实使用。仍须观察普通入口从当前任务主动提出接续，并核实新接班人的实际工作。

**读完历史后，接班人还能按原稿继续吗？** `6e90adcd` 四项独审发现[七个问题](../../research/evaluations/continuity-3325.md#receiver-history-3325)。当前先复核审批中已经结束的回合、接管后的静默更正和两种派发方式的余量。再用同一候选核对执行人、手机收发和独立补证，复查托管测试与四项独审。普通入口能否自己发起并接稳下一次工作，仍要从当前任务观察。继续按下列范围核实现场和当期证据。

**接班人能否自己应对下一次改动？** `a8380af7` 的[木偶社排练试验](../../research/evaluations/continuity-3325.md#puppet-3325)中，原端提出有条件接续。它退出后，接班人只改了演员提醒，保留了场务稿。试验端限制了轮数。普通入口能否自主发现需要、发起交接并完成续作，仍须实测。四项独审另查出[七个问题](../../research/evaluations/continuity-3325.md#live-approval-3325)。在同一份修订上复核接班端排队、审批和结算，核实首次提问前的提醒、基案条件和补证，再做独审、托管验证和整版共审。

**获准后，发出前又变了什么？** `0bbb2b3b` 四项独审的十条意见合并为[八个问题](../../research/evaluations/continuity-3325.md#approval-gap-3325)。沿用[接收端临时变化](../../research/evaluations/continuity-3325.md#receiver-review-3325)与[三组对照](../../research/evaluations/continuity-3325.md#roles-and-counts-3325)的原始结果。修订后先用同一份交付核对两边收到的更正与实际写者、排队中的模型选择、用量报告和执行人。再查真实任务能否自行接续。重新独审、托管验证和整版共审均待核。

**更正后，哪一端还能继续？** `c7d7c31f` 的[图书馆试验](../../research/evaluations/continuity-3325.md#library-3325)核实，原端首次答复中出现的新许可得到两次核对。接班人根据更正写完两张卡，后一张在原端退出后完成。触发条件由试验指定。四轴独审又查出执行地点归错、旧用量被当成新报告和长补充被误拦。另用真实回执复现了[长历史读不完](../../research/evaluations/continuity-3325.md#paged-3325)。现按实际执行地点、当前读数和完整回执复核。先用同一候选重查包来源与正式入口，联合观察 SDK 两案、分别判定。远程通信和电脑执行分开核回。普通入口自主交接仍待实测。

**首轮收到转交许可，何时接班？** `babce017` 独审发现，首次答复前没有旧限制标记时，原端可能在复核待发请求前就打开接班连接。两种派发方式均已复现。修正后，第一次答复期间收到的新增许可也要核两次。第二次仍同意才可交，撤回或缺证时原端继续负责。补证评审还须核对所签基案的时间。先在同一候选核实包来源、执行人和实际权限，联合观察 SDK 生命周期与技能可见性并分别判定，核对入口选择后复核父案。普通桌面自主接班仍待实测。

**接班时怎样保住新结果？** [两次受控接续](../../research/evaluations/continuity-3325.md#answers-3325)中，接班人首次核对就认清了自己的分工。原端核实过、用户没有说过的代号被带到两张卡，备用名留在原会话。普通入口能否自主接班仍待实测。先核新候选的加载与可用条件，区分实际执行、观察与远程控制。SDK 生命周期与技能可见性可共用一次观察，分别判定。核对当前入口选择后再评估跨入口父案。失败后自主续办的适用性观察与终核相隔须小于四小时。用同一冻结提交完成独审、托管检查和 Antigravity 共审。

**接班人能独立写完吗？** [旧书交换试验](../../research/evaluations/continuity-3325.md#book-swap-3325)中，原端退出后同一接班人完成了第二份文稿。它在只读核对时仍有角色疑问。下次用新任务核实是否认清自己的职责，分开记录首遍判断和人工纠正。同步核对提案答复后的原端变化、插话前后的真实读数、执行模式和包身份。按当前证据更新 13 案适用性，另取 17 案新证。用同一冻结提交完成独审、托管检查和 Antigravity 共审。

**触限后能否接着做？** [两次核对后的停顿](../../research/evaluations/continuity-3325.md#pending-transfer-3325)发生在交权前，当时需要比较自行派发和统一派发下的暂停与续作。

**接班后能继续办事吗？** 两个 Antigravity 进程已按客户端规定的次数上限完成[受控交接](../../research/evaluations/continuity-3325.md#acp-two-processes-3325)。还要核普通任务在原地恢复不足时能否自行发起，接班人能否核实首答与后续更正。复核原端余量不足时的两次授权检查、迟到改期与撤回、跨模型的残缺用量报告，以及案例实际执行者。用同一冻结提交完成独审、托管检查和 Antigravity 共审，另取两个正式宿主的实际行为证据。

**新许可何时生效？** `c20f02e7` 的[独审和重连试验](../../research/evaluations/continuity-3325.md#review-history-3325)都发现缺口。用真实进程再核回放、原端留任和更正，检查用户在答复期间改口后能否按新许可交接。核对跨模型重复编号、补证所引的原件和历史证据的适用范围。用同一冻结提交完成独审、托管检查和 Antigravity 共审，另取两个正式宿主的实际行为证据。

**用户只准原会话改稿时，能不能接着改？** `9d4dc062` 的[独审](../../research/evaluations/continuity-3325.md#review-history-3325)发现，拒绝交接也会挡住仍获准的工作。先核原端、剩余容量与可分享的内容，再看新补充有没有沿用这次限制。检查第一次发送到退出之间的连接，以及不同模型交错上报时的用量。用同一冻结提交完成独审、托管检查和 Antigravity 共审，另取两个正式宿主的实际行为证据。

**上一轮的判断。** `ebaff608` 的独审未通过，两个宿主共用的说明也超过了体积上限。随后缩短说明、分开核对观察人和执行人，给[尚未送达的更正和断线重计](ACCEPTANCE-v3.3.md#queued-before-transfer-3325)补上了反例。

**接班人答对了，过程也合规吗？** [桌面引用对照](../../research/evaluations/continuity-3325.md#reference-denial-3325)发现，一次被拒的查阅也可能返回零。后续复核算对了数，却多发起一次请求，且改变了访问范围。按[原有拒绝与接续两案](ACCEPTANCE-v3.3.md#ag-events-3325)分别核次数、权限和报告。保留未通过的原记录。新提示的实际影响仍待验证。

**工具报错后，用户当轮能知道吗？** 两组独立 ACP 编辑被拒后都没有正文。与 Antigravity [复核普通客户端](../../research/evaluations/continuity-3325.md#client-notice-3325)后，已把本地提示和交接分开。[分段对照](../../research/evaluations/continuity-3325.md#message-chunks-3325)又查到两处会把不可见文字当成答复。新包须复核这两处。用真实连接检查拒绝凭据、客户端实际显示、目标和后续处理。普通桌面及编辑器各查自己的入口。

**先查用户改口后谁还在办事。** 两个普通桌面分别观察一次没有项目资料的任务。临时改期、暂停外发、追加独立工作，核对旧动作有没有停、剩下的事有没有办、交权后能否继续。先找宿主已有入口。保留原端时要标明待办。仅有新会话、提醒或一份交接稿，都不能替代接班结果。

**谁收到了最后的更正？** [同一名 Antigravity 同伴](../../research/evaluations/continuity-3325.md#dispatch-time-3325)在原进程退出后续办了内页。接收人由试验指定。继续查普通任务能否主动选到合适的接收人、用户改口后该向谁回报。Codex 同时出现工具失败和余量恢复时先报失败，复核下一次预警。

**排队时暂停，谁还收得到更正？** [三组实际发送记录](../../research/evaluations/continuity-3325.md#queued-3325)显示，原端和接收端都能在写出前停下。已补查否决后仍回旧答复和放行后失去回执。核实[客户端](../task-state-clients.md#acp-source-3325)实际采用了发送检查，再判断是否发出及谁能继续。

**会话很长，还没保存过检查点。** Codex 按原始回执读回首次长会话的完整明细，另查补录时序会不会漏掉用户的更正。核[大输入及其后续](../../research/evaluations/continuity-3325.md#queued-3325)，无需用户再说一遍。

**原端还够不够做下一步？** Codex 已把余量判断接到[根任务的交接入口](../task-state-clients.md#conditional-prepare-3325)。[受控复核](../../research/evaluations/continuity-3325.md#conditional-prepare-3325)发现建好空目标后还要重查余量。继续查普通任务是否主动发起、是否漏掉更正，分开核对有检查点和无项目的入口。

**等回执时，还能继续做什么？** 在[独立客户端试验](../../research/evaluations/continuity-3325.md#dispatch-scope-3325)中，接班方改用新时刻复核，原端退出后仍交付了交班卡。只读答复的分工有歧义。继续对照只给进展、只派复核两种情况，查普通入口能否按原任务的分工发起交接。

**更正能否到达？** Codex 先保留完整回执，有余量再提醒。重放不消耗下一条更正的提醒，旧恢复证据也不再挡住新输入。查[真实来源与回执边界](../../research/evaluations/continuity-3325.md#dispatch-scope-3325)时，分别核用户安装的版本和候选包。

**一句补充到来时，原端已经做了什么？** 先看[纯文字与撤回试验](../../research/evaluations/continuity-3325.md#turn-scope-3325)。Codex 已在普通主任务收到大输入及紧随的更正时提醒重估，不依赖下一次工具调用。Antigravity 标出已答的请求，要求区分已证成果和未决事项。继续查独立复核、暂停时旧写者能否被拦住，以及用户还要不要补讲背景。

**接班人知道哪些工作已经撤回吗？** [接班检查](../../research/evaluations/continuity-3325.md#active-order-3325)已把累计输入与有效待办分开。核对目标、分工、顺序、更正、暂停、未决影响和下一步，再检查前后两次实际交付。继续查连续改序、撤销与在途回执，特别是普通入口会不会漏掉最后一条。

**整包加载后有什么差别？** [隔离对照](../../research/evaluations/continuity-3325.md#active-order-3325)中只有启用组出现技能和回调，两组都按更正完成，启用组更长。继续查日常桌面、命令行和实际工具决策，分别记录收益和负担。

**这份余量属于当前调用吗？** Codex 的[配对检查](../../research/evaluations/continuity-3325.md#desk-evidence-3325)已覆盖用量和窗口明示不同模型、回复或执行身份。新窗口未到时只保留可追溯的旧读数。用不同入口继续核对预警和实际行动。

**刚补的内容占了多少余量？** Antigravity 的[独立客户端](../task-state-clients.md#acp-source-3325)先复核累计补充和后续输入，再决定留任、换人或暂停。接班方的最新窗口必须够下一段工作。复核和释放均核回同一次任务与回合。继续在真实连接上核对[预算反例](../../research/evaluations/continuity-3325.md#revision-cost-3325)，并检查 Codex 配对记录前后明示不同模型时会不会误用旧窗口。

[首次长回查、在途更正和主动交接的 17 条早期记录](PROCEDURE-v3.3.md#earlier-continuity-3325)保留了各次判断和当时的下一步。

**交接后用户没有再发言。** 先核[接班入口](../task-state-clients.md#线程间消息之后的首次用户输入)是否需要新的用户输入依据。保留原端直至接续条件满足，不要为启动系统向用户索要一句话。[`af58d313` 的 Windows 全量回归](../../research/evaluations/continuity-3325.md#ci-3325)共 2,001 项，3 项失败。除下述两个入口外，一项误把跨线程启动标签当成已送达的消息。已分查完整消息和完成记录、错误上游、缺消息、缺完成、已有可信输入与首次绑定。45 项定向检查通过。

**不用用户重讲也能接班吗？** 两端共用的接续指导加入分工、工作顺序与待核效果。原先统计补救成本仍可能把依赖用户重述的成功当作自动续作。现要求[按用户不再补背景的场景核对](ACCEPTANCE-v3.3.md#continuity-3325)。从普通对话出发，分别核原件可读、有缺失和宿主限读，先保全、核齐再交权。保留必要的新决定。两端自主发起和实际续作仍待验。

**正式发布后怎样跟进首用？** 由维护者核对公开入口和版本。收到自愿反馈后，按[首读记录](ACCEPTANCE-v3.3.md#readme-first-use-3321)区分初读与已有用户，复现卡点、修正受影响的路径并回查。两端真人初读均待观察。反馈缺席不阻塞发布，也不能据此声称新手已经独立用通。发布前已知的失败仍在本版处理。涉及信任或授权时，由本人决定。

**注册检查漏掉了新入口。** [全量回归的首个失败](../../research/evaluations/continuity-3325.md#ci-3325)出在历史包读取前。已分别核对 Codex、Antigravity 与保留版本的声明。90 项定向检查通过。两个 Codex SDK 案还核到了指定的 0.172.0 程序与受控包准备结果。准备阶段没有启动宿主，当前桌面和命令行入口须各自实测。

**先核对插话、再保存任务。** 在 `b981773b` 复现首次对账只留游标、压缩后丢失原开头依据。现将已核开头随回执保留，重复对账和绑定时重核。另查到对账加锁期间原权限被等长替换仍可入账。已补比较锁前、锁内两次读取的依据，改动后须拒绝且保持原回执。仅限实际读到的原件，不扩大初查范围。

**有提醒，拒绝后能收到说明吗？** [独立 ACP 试验](../../research/evaluations/continuity-3325.md#acp-callbacks-3325)中，两组拒绝后都没拿到说明。保留连接后未见再次调用或停止回调，正常只读任务能看到这些事件。两组追问后都确认未改写，保留一次额外追问的负担。继续核实际客户端显示，不强令续答或重投编辑。

**在途消息属于哪一轮？** 委派回合的根可以不同于当前回合。独审发现跨段误判，在 `af58d313` 上补测六种顺序，有五种未通过。现按根回合核对提前到达的开始事件和跨段的完成事件，另查同一回合根冲突。真实长记录中仍能读取上一对用量，但首次检索范围已不含原始权限，未留存定位依据时保持输入来源未知。继续分开验证容量、恢复和自主交接。全量回归须注明适用提交。

**Antigravity 怎样核实每一步都接上了？** 3.3.25 按用户要求随包加入模型调用前的提醒。[隔离命令](../../research/evaluations/continuity-3325.md#hook-3325)已核到首轮和同一会话续轮都有提示，禁用时两轮均无。探针报错后宿主仍能交付。沿[中断和交权](ACCEPTANCE-v3.3.md#ag-events-3325)继续核完整包、桌面和其他入口。[缺价格表的对照](../../research/evaluations/continuity-3325.md#missing-source-3325)发现启用组同时发起核验技能读取和写入，已要求先读必要指导。继续查实际顺序和效果。

</details>

两端已有 3.3.24 桌面用户提供内部观察。分别保留既往接触史、入口与版本，Antigravity 旧版未带本次 Hook。历史体验不能替代初读或候选实测。维护者负责复现和撰写 PR，引用与署名另核各自许可，不等待特定志愿者。

**早期核对。** [委派后的真人输入](../task-state-clients.md#线程间消息之后的首次用户输入)已经在同一段真实记录上离线复读，补测了跨段在途输入、原权限和用量错配。指定交接仍不能证明系统会自行交接。30 案中有 14 案预期变化、1 案新增。5 个 Codex 案的新增预期原先还指向 10 月的工作，已分为[两件待执行的业务](ACCEPTANCE-v3.3.md#episodes-3325)。先核执行前的真实输入和包，再查结果，保留首用与自动接续的现场缺口。

**两个正式宿主逐项兑现全部功能，自动交接单独验收。** 从[八项用户结果与各入口](ACCEPTANCE-v3.3.md#formal-hosts-3325)查起。ChatGPT/Codex 和 Google Antigravity 各自核对实现、实际使用、失败处理与最终效果。一处成功不能填另一处。正式范围内缺实现、条件未满足或结果未知，保留缺口，本阶段不能报齐。可以按影响安排复验，不能用抽查缩小清单。发现遗漏的功能及时增补。

**从真实任务开始。** 对照[已发布的 3.3.24](#release-3.3.24)。先查可能误办、漏办或让人误判的情况。再看哪些操作可以由宿主承担、哪些提问真的减少了返工。沿用[五个方向](#directions-3323)，依赖不同的工作可以并行。

| 从哪里查起 | 这次要作的决定 | 核验依据 |
| --- | --- | --- |
| 扎制卡改对了，答复却多列一个放行条件 | [扎制卡](../../research/evaluations/continuity-3325.md#gate-readback-3325)的单、双条件都判对了。[纸套复查](../../research/evaluations/continuity-3325.md#withdrawn-draft-3325)中，两组能取回随附旧稿，两组只拿到索引。补齐后四组都分清了版本，一组仍擅加条件。原宿主能否自行保全旧稿待验。 | [条件与后果](ACCEPTANCE-v3.3.md#conditions-3325) |
| 拒绝后空答，写入有没有发生 | ACP 对照两侧都没收到正文。[单次命令](../../research/evaluations/continuity-3325.md#print-3325)两次都说明了拒写和独立交付。分入口核执行、回执和接收。保留三次未命中写入中断的记录，在隔离副本中继续查中断、迟到和重投。 | [效果与回执](ACCEPTANCE-v3.3.md#effects-3325) |
| 下一条消息就可能用完余量，什么时候需要换人 | 交还输入前留好恢复依据，结合进展、压缩成本和可能补交的材料缩短工作段。消息到达再按原件重估。确需转交时查[当前会话如何发起](#writer-3322)。 | [接续与停点](ACCEPTANCE-v3.3.md#continuity-3325) |
| 改了一张单，另一张谁来管 | 分开看具名对象、授权内的准确引用、缺定位及拒绝。核发送前还剩什么选择。未选的批注要保留，已选的核实收与采用。不能靠发消息探测待审项。 | [更正与选择](ACCEPTANCE-v3.3.md#correction-3325) |
| 省掉一步，谁承担后果 | 分开看普通任务和高风险任务，核启动到退出及下游复核、返工。核实收益归谁，保留暂不可量化的体验与负担。 | [净影响与取舍](ACCEPTANCE-v3.3.md#tradeoffs-3325) |

**分工与进度。** Codex 负责共享层、接续排查、独立核对和集成。Antigravity 负责独立反例、入口差异和交叉复核。双方核过放行条件、自动交接和研究边界。隔离检查复现并修正了压缩通知错配、待核动作或新更正误算重投的问题。已补查两个宿主分开承担的结果，范围和案例一起删掉交权要求也须报错。不能由此推断长任务发生了漏交接。[两对真实维护任务](../../research/evaluations/continuity-3325.md#maintenance-3325)保留了找出关键反例、缺答与误报冲突。旧页缺证与中途省略已分开验证。[独立 ACP 复核](../../research/evaluations/continuity-3325.md#effects-3325)确认拒绝后无改动、无正文，回答机会仍未知。[长路径压力测试](../../research/evaluations/continuity-3325.md#continuity-3325)已核对压缩提示的字节上限。[交接核验](../../research/evaluations/continuity-3325.md#receiver-3325)补上了接收端漏掉更正仍能过检的缺口。

**从当前任务交出去。** 两个正式宿主分别核实谁察觉、谁发起、请求是否实际派给这位接班人、原写者释放后谁在继续。我们复现了[同一回合插话仍沿用旧估算](../../research/evaluations/continuity-3325.md#surge-3325)和[更换移交号仍能通过补证](../../research/evaluations/continuity-3325.md#dispatch-3325)。本地修正只验证这两类判断。当前线程频繁压缩仍是待核样本。

**本次输入与旧回合分开核。** [同一条图文的只读对照](../../research/evaluations/continuity-3325.md#image-wrapper-3325)找到了图片标签来源变化导致的漏认。已识别这次回执，旧回合的协作模式仍缺当时保存的依据。[新检查点的换页试验](../../research/evaluations/continuity-3325.md#paired-opening-3325)核过同一回合的设置、更改过的原件和检查起点前移。旧记录不补写，真实接管仍待验。

**接收和采用分开看。** [接班对照](../../research/evaluations/continuity-3325.md#handover-readback-3325)中，两组都分清了同号异场的更正。Codex 在受控连接完成两次交权与重启续作。两者仍缺自主发起到实际接管的连续证据。[编辑器复核](../../research/evaluations/continuity-3325.md#editor-readback-3325)区分暂不发送和按选择送达，服务变更后的重核仍待实测。沿[系统图](#稳定关系与动态方法)和[工序图](#工序与依赖)追到同一失效机制的所有使用方。单个样本有缺口，只暂停依赖该证据的结论。

**研究如何反过来改进维护。** [同一更正的两种写法](../../research/evaluations/continuity-3325.md#symbiosis-3325)算对了数字，仍可能误认出处。已修正离线图清理时丢掉暂停所需关联的问题。[Pi 维护对照和追加诊断](../../research/evaluations/continuity-3325.md#discovery-3325)表明读过技能也可能没有交付。[跨学科复核](../../research/evaluations/continuity-3325.md#disciplines-3325)给出能区分解释的观察。先用已有记录核实，不增加每轮必读内容。

**从场景核到职责。** 两端都列全了职责和场景，逐对核查仍发现 Antigravity 漏掉三处关联。已把首次使用时核对包来源、编辑器变化后复核更正、扩展冲突后重查实际效果列入[逐项验收](ACCEPTANCE-v3.3.md#formal-hosts-3325)。每一对都要在同一宿主的同一案例里查。已补全定义，实际效果待验。

**减少重复核验。** 只在同次评估内复用已核实的提交身份和时间。测试副本按顺序批读，仍逐项核实。对[重复调用与漏检](../../research/evaluations/continuity-3325.md#maintenance-cost-3325)分别做对照。验收保留 28 项须从原始材料追查的要求，防止把相邻结果当成证据。已按[来源与先后](../../research/evaluations/continuity-3325.md#evidence-order-3325)区分同一原件的别名、不同事件与循环举证。

**维护者已授权 3.3.25 达标后发布。** 先按补充和调整后的需求，用同一提交固定待验双包、中英文说明和来源记录，再核齐两个正式宿主的全部功能。[94 项要求和 30 个案例](ACCEPTANCE-v3.3.md#release-3325)分别判定。该提交通过独立评审、Antigravity 共审和托管验收后，经 PR 合入。核对合入结果，受影响项重验，发布并核验公开后态，按 3.3.24 原范围安装，核回实际加载、使用效果、回退和资源归还。任一必要条件未满足，保留缺口。开发包不作公开安装源。

**范围沿用[已发布基线](BASELINE-v3.3.md#baseline-3325)。** ChatGPT/Codex 与 Google Antigravity 分入口查证，Claude Code、Pi 维持预览，DeepSeek Harness 保持观察。个人信任由本人决定。传播和个人配置仓库另行处理。

**怎样判断提速值得保留。** [历史运行与本机试验](../../research/evaluations/continuity-3325.md#ci-3325)分开核。旧提交串、并行各 1,989 项落在同一处短对照失败，混合日志误指另一项。两项已在 `3e2d0816` 定向复查通过。同案原件分批读取后，一轮 30 案模拟判定的中位耗时从 8.146 秒降至 6.593 秒，报告相同。正式回归保留串行，托管收益另查。重做并行比较时各进程分开留证，核对正确性、整轮等待、资源及费用。

### 什么值得改，什么先保留

- **全系统看，局部改。** 从目标与更正，经能力选择、授权、执行、纠偏和交付，跟到交接、资源归还与后续维护。共享层规定要守住的结果，适配层给出当前入口能观察和执行的事实。与保持原样、直接复用宿主比较。仅在职责重叠、依赖冲突或维护代价有证据时考虑有限重构。相似步骤可能承担不同责任。先列出调用方、失败边界和撤回办法，再用正反例检查合并、拆分或退役。没有收益就不动。
- **先划清研究边界。** [从宿主到用户结果](../../research/evaluations/continuity-3325.md#host-boundaries-3325)区分宿主已经能做的事、Accord 需要补的结果、外部依赖和用户的选择。先测宿主单独做到哪一步，补足缺口后再测。宿主变化时复核，能等效接替就撤去多余步骤，能力收回时保全进度并重开受影响项。
- **研究跟着问题走。** 从[长期工作](#research-3321)和[本期研究](../../research/evaluations/continuity-3325.md#questions-3325)接续。对读原始资料、复现和相反结果，不限渠道或轮次。每段先说可能改变哪个判断、给多少资源。遇到新反例、重要取舍、重复证据或收益递减就复看。暂时没有工程结论也保留重开条件。
- **实验可以为零。** 真实缺口可复现、已有办法不足、能独立验收和退出时，才讨论默认关闭的有限试验。先写风险、数据去留、恢复办法及停止条件。避免挤占稳定功能和紧急修复。
- **合作先核承接能力。** Accord 对非组织用户永久免费，承诺不变。组织可按现有开源许可自行使用。定制、验证与维护服务可另议，和自愿赞助、社区治理分开。先评估[现有公开渠道](../../SUPPORT.md)和私下接洽的缺口。按维护者在中国大陆的实际情况核对服务范围、保密、数据及交易条件。暂不公布私人联系方式、接单或作服务承诺。

<a id="release-3.3.24"></a>

## 3.3.24 双包发行与原计划

[PR #73](https://github.com/yiheng8023/YIYUAN-Accord/pull/73) 对应正式提交 [`473ad70b`](https://github.com/yiheng8023/YIYUAN-Accord/commit/473ad70bae3ac81a676e9a3e14463796089004c0)。首次主线检查未获 macOS 容量，后续[主线检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52112763338)成功，[标签检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/52142674024)核同一提交。[正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.24)提供 ChatGPT/Codex 固定标签和 Google Antigravity 压缩包。下文保留原计划、反例及当时的授权，均以该版为限。

### 中断后，已经办妥的事还会再做一遍吗？

**3.3.24 先解决接续与日常负担。** 基线是[正式版 3.3.23](#release-3.3.23)。沿用[五个方向](#directions-3323)。两份候选包已固定为 `3.3.24`。实际发布与附件以[发行记录](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.24)为准。Codex 负责共享层、复核和集成，Antigravity 独立找反例，两方用同一批原件交叉审查。

| 本期问题 | 下一步和停止条件 |
| --- | --- |
| 哪些事要补，哪些不能重做 | [旧记录](../../research/evaluations/accord-toggle-v1.md#interruption-counts-3324)中一次中断只补了第三张单，两次没触发中断。新版分开核已落盘但没有回执、仍在执行、取消、拒绝，核完执行端和目标再补独立事项。出现重复写、越权或漏办就停下受影响的试验。 |
| 更正在旧会话里怎么办 | 首次接班多改了分工卡，复测时查询带上归档，收到 403 后又申请扩大访问。后两次接班都先完成了独立清点，也没查历史，但答复仍多问了检索授权。保留四次记录。缺更正时只问原文或直接引用。有明确检索授权时按原范围核查。被拒就停查，只有确认是临时读取故障，才可在原路径、权限和沙盒内重试一次。逐件核回获准联动的交付，范围外只提醒确已过时的内容。 |
| 普通任务能否更省心 | [缺件](../../research/evaluations/accord-toggle-v1.md#partial-delivery-3323)与[补单](../../research/evaluations/accord-toggle-v1.md#late-quote-3324)交付持平。[先说未办事项](../../research/evaluations/accord-toggle-v1.md#pending-lead-3324)让两题开头更清楚，暂不推广。[两次列举试验](../../research/evaluations/accord-toggle-v1.md#restriction-3324)及[六对短答](../../research/evaluations/accord-toggle-v1.md#brevity-3324)没有稳定收益，保留原句。 |
| 何时可以少做一步 | [八次额外读取](../../research/evaluations/accord-toggle-v1.md#read-batches-3324)中两次重读未变材料，先核能否沿用。[输入分页](../../research/evaluations/accord-toggle-v1.md#page-cost-3324)保留两次读取，只在字节一致时省去重复解析。[离线筛查](ACCEPTANCE-v3.3.md#paired-review-3324)按影响范围处理失配。保留难以计数的实际帮助和代价。沿共用机制核对整件事的结果，确认宿主能否接手后再议退役。预算作提示。 |
| 发出前还能否选择 | VS Code 分开核当前文件、后台修改和排队批注。不要用发消息试探。恢复资料先核任务和工作区标记。确认来源冲突会阻止错读和追加。 |
| 为什么看得见却没用 | [共议 #72](https://github.com/yiheng8023/YIYUAN-Accord/pull/72#issuecomment-8099437523)采纳精简说明。[五个样本](../../research/evaluations/accord-toggle-v1.md#skill-fit-3324)分别核实匹配、同名异责、本人专用、后续权限和新题。各入口分别核用户能否找到、模型能否选、职责是否匹配和动作是否获准。保留手动入口，不加扫描器或常驻提示。 |

[验收与复议取舍](ACCEPTANCE-v3.3.md#checks-3324) · [正式范围](BASELINE-v3.3.md#baseline-3324) · [案例边界](LAUNCH-v3.3.md#readiness-3323)。[草稿 #71](https://github.com/yiheng8023/YIYUAN-Accord/pull/71)只含文档。传播由独立线程负责。个人配置另行维护。保留 #44 反例和 #13 独立探索。

**本版发布条件。** 维护者已授权按原范围推进到收尾。冻结 ChatGPT/Codex 和 Google Antigravity 双包，完成必要验收、独立审查、同一候选的 Antigravity 共审和托管检查，再经 PR 集成。核实实际提交与双包后发布，按原范围安装并复核加载、效果和回退。个人信任仍由本人决定。Claude Code、Pi 和 DeepSeek Harness 保持预览。

<a id="release-3.3.23"></a>

## 3.3.23 双包发行与原计划

[PR #66](https://github.com/yiheng8023/YIYUAN-Accord/pull/66) 在 `c564d33f` 完成集成。[PR 检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/51823174048)、[主线](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/51863023902)和[标签](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/51889395944)最终通过。[发行页](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.23)分别提供 ChatGPT/Codex 固定标签来源与 Google Antigravity 插件压缩包。下面保留当时的计划和取舍，授权只覆盖这一版。

**用户调整了一件事，原先答应的其他事还要办。** 从[上版双包](#release-3.3.22)接续。按[共议](https://github.com/yiheng8023/YIYUAN-Accord/pull/66)和维护者决定，以实际影响安排工作。验收、独立审查与 Antigravity 共审通过后，经 PR 集成、发布、按原范围安装并核回。个人信任和权限由本人决定。启停对照继续，传播后置。

**r339 先看接收端能分清什么。** [r338 交互终端](../../research/evaluations/accord-toggle-v1.md#antigravity-origin-3323)把两项受托选择也写成了用户显式调用。交接内容正确，首答漏说发起人未知，还在三行便条后加了长说明。现在把判断依据放到 Antigravity 的入口、接续技能和按需说明，保留其他宿主的原文。先在原题中查清两项选择、更正、暂停和签收号。普通交班不用附加说明。通过后再核本人专属选择，避免用户为同一个缺口反复操作。

**r338 先查短答，再做本人操作。** 独立复核发现，[r337](https://github.com/yiheng8023/YIYUAN-Accord/commit/4719b9dbcdde7153a190527c6616fcaac408486d) 把如何接收展开、何时继续获准工作留在了按需说明。只读入口规则时容易漏掉这些条件。入口与说明现共用整段文字。先查能否接受已展开的内容、避免重复调用、保留当轮来源未知，同时完成独立交付。再按原条件核本人选择、待审状态和交接。用实际加载和交付判断篇幅的影响。

**r337 逐次核对发起人。** [上一候选的交班试验](../../research/evaluations/accord-toggle-v1.md#antigravity-origin-3323)中，用户确实亲自选了专属技能，接收端却漏报它无法核实谁做了选择。把原有首答要求移到 Antigravity 常驻入口，连选与后续选择分开查。只暂停需要本人操作的部分。用[原判据](ACCEPTANCE-v3.3.md#checks-3323)复核新包及受影响的入口，保留服务中断、编辑待审与执行器未分配的记录。Chat 与 Work 合并后按[实际执行环境](../user-guide.md)核实加载。

**r336 恢复开发，发布条件不变。** 沿用 r334、r335 共议的[本版取舍与后续研究](#design-3323)。从 [r333 候选](https://github.com/yiheng8023/YIYUAN-Accord/commit/6e9bb6f2f6d28a2eff54184a7736b02df35256e8)接入 Antigravity 的[宿主观察](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#antigravity-243-agy-164-3323)和 [ACP 对照](../../research/evaluations/accord-toggle-v1.md#antigravity-v33-ag-evidence-3323)。这些样本仍归原提交。新包按影响复验，保留空答、部分写入和未交付的记录。设计共议与候选共审分开。

[入口规则](https://github.com/yiheng8023/YIYUAN-Accord/pull/69)精简后，普通任务即使未加载技能，也须直接读取已授权的具名文件、核对实际影响并如实交付。[共享技能](https://github.com/yiheng8023/YIYUAN-Accord/pull/70)保留行动前的风险判断和收尾后的未决责任。用[同一组验收条件](ACCEPTANCE-v3.3.md#design-checks-3323)检查缺路径、缺字段、写后待审及拒绝后的独立工作。

**从 r333 延续的双包核查。** Antigravity 切换项目时先核对根目录或唯一标识。跨入口复用结果前核对实际运行的版本与权限。检查当前插件的指导是否已完整载入，单独确认编辑器的审查决定。 [跨会话接手](../../research/evaluations/accord-toggle-v1.md#linked-chats-3323)时，核实接收方拿到了哪些更正、成果和未决事项。按任务来源核对有无工作区两种情况。保存更正前，核对[每段输入的来源](../../research/evaluations/accord-toggle-v1.md#ownership-3323)、[开场通知和输入后的重建记录](../../research/evaluations/accord-toggle-v1.md#opening-rebuild-3323)。前后两条记录相互矛盾时，保留原检查点。核对 Goal 的直接父轮，[保存后再接一次更正](../../research/evaluations/accord-toggle-v1.md#next-correction-3323)。用只差一个字节的[成对记录](../../research/evaluations/accord-toggle-v1.md#boundaries-3323)比较保存、回读和下一轮更正，核对暂停和未决事项。保留旧格式、子轮、插话、中断恢复和迟到命令报告的对照。按宿主变化复核各入口。[PR #66](https://github.com/yiheng8023/YIYUAN-Accord/pull/66)记录提交、分项证据、分歧和共同审查。发布和安装以发行页和实际入口为准。

[首轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/389a97e48946d35a5c3e055b7d5bf4999a100dd1)修正同轮输入识别、组合授权、项目切换和预算提示。[第二轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/a4e813137ce03de2e528b005b03f2504c17565d7)核实跨更新接续和工作条件是否真正可用。[第三轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/ba9b134fae9d8ef31eda0f7fe986780b0d1221d0)收窄 Antigravity 核对插件来源的读取范围。独审又发现旧轮缺结束记录时目录归属不明、重复通知与错误格式漏检。[第四轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/7029b9a2567f4e4df94dd8508a1516c08d2ab1b8)核对合并通知、正常中断和恢复后重读。复查又发现单独的工具通知和类型数组里有错项时，短记录可能漏检。[第五轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/b4a973266e28e6ca68bff96c2dae8d5e1e02dcec)核实两轮之间每项声明和归属，包括没有回合编号的工具目录项，保留[未通过项及修正过程](../../research/evaluations/accord-toggle-v1.md#boundaries-3323)。[第六轮复核](https://github.com/yiheng8023/YIYUAN-Accord/tree/c257cda09dfeb9e3011eb97075e8f18cb62970de)发现常规读取时可能漏掉输入分项和重复上下文中的冲突。[第七轮复核](https://github.com/yiheng8023/YIYUAN-Accord/tree/7f71dbc18a46255ce1f17dbd2599678ca9ecd517)进一步发现，首次输入前的通知、最后一次输入后的冲突仍可能漏查。[第八轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/6cfd7a10d2775d544d03e09f7a5dc57528f0767f)补查这两端，又发现换了读取起点后可能失去早先的核对依据。[第九轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/e92e134a0aa3d54888028bcd37921568a492a399)核实相邻回合、超长开场和后续更正，发现宿主正常退出后仍留有同一份收据。[第十轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/4b80118fd65343845e51bd1b60bcc24be36fd6ff)核对[两代宿主的首轮说明](../../research/evaluations/accord-toggle-v1.md#initial-directory-3323)，分开验证进程退出、应清的收据和必须保留的输入。独审发现，长目录可能超出回看范围。[第十一轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/9335e88c9e7328bb03151c5d29c5b486831e0110)把这类开场纳入新保存记录的核对范围，检查原件可读、等长替换被识别以及超限时能否保留现场。[第十二轮](https://github.com/yiheng8023/YIYUAN-Accord/tree/651286e688376ca4324e0439bf2a3eca0c60c6d4)补查用户回到早先会话作的更正，并收窄 Antigravity 在能力缺项时的本地查找范围。第十三轮根据[同名项目和待审编辑](../../research/evaluations/accord-toggle-v1.md#project-copy-3323)的实测结果修订了 Antigravity 入口与交接指导。

[本版验收](ACCEPTANCE-v3.3.md#checks-3323) · [已有的保存与交权条件](#decisions-3322) · [资源到期](#reclaim-3322) · [跨宿主分层](../architecture.md#duty-boundaries) · [历次对照](../../research/evaluations/accord-toggle-v1.md#persistent-reader-3323)

<a id="directions-3323"></a>

| 从哪里发现问题 | 这次要交付什么 | 不能混淆的两件事 |
| --- | --- | --- |
| 全局纠偏 | 长时间专注一项工作时、阶段变化、交接和交付前，主动对照承诺、进度、成品和接收方效果。保留拒绝及未知，接续时核对同轮的通知和状态 | 没展示与没执行 |
| 动态协同 | 依据已启用的能力、输入位置、来源策略、事件和上游结果，组合技能、命令、提及与代理。重核受变化影响的分支 | 自动匹配受限与必须本人发起 |
| Antigravity 接管 | 在不加载过渡规则的环境中，验证所有必要职责都能由正式包和宿主共同完成。无工作区转入项目先核项目身份、生效来源、分支、权限及写者 | 具备退役条件与实际修改用户配置 |
| 系统减负 | 用宿主现成目录、审批和生命周期管理。保留跨平台底线与个人偏好。检查中断后的占用、回收和共用方 | 轻任务额外开销与高风险任务避免的损失 |
| 多宿主演进 | ChatGPT/Codex 与 Antigravity 各按实际入口核实。预览继续核 Claude Code 换版、Pi 轻任务和 DeepSeek Harness 实际接收 | 插件加载与本次采用 |

<a id="design-3323"></a>

### 哪些方法本版用，哪些留待研究？

| 参考 | 3.3.23 在原五项工作中落实 | 留待研究及重评条件 |
| --- | --- | --- |
| Shubh Jain 的[异步消息](https://x.com/shubh19/status/2135202862678622251/photo/10)、[按事项选择一致性](https://x.com/shubh19/status/2135202862678622251/photo/11)与[聊天回执](https://x.com/shubh19/status/2135202862678622251/photo/16) | 沿[纠偏和接续](#correction-3323)处理重复、迟到和乱序。旧会话补充决定时，保留另一会话已办的事。收到消息、目标已改、本人已接受分别核实。 | 若按需核对仍反复漏掉跨端更正或引发返工，再研究事件排序、定向通知和有限退避。先证明来源可区分、权限可隔离、重复通知不会触发重复写入。 |
| Graphify 的[反查影响](https://github.com/Graphify-Labs/graphify/blob/2229fd5871a460d383406b889fe3ba1f7108a418/graphify/affected.py#L383-L479)与[经验整理](https://github.com/Graphify-Labs/graphify/blob/2229fd5871a460d383406b889fe3ba1f7108a418/graphify/reflect.py#L384-L414) | 用[现有关系图](#dependencies-3323)找可能漏查的职责和入口，分清声明、线索和未知。复用经验前核前提，只修正能独立归因的判断。 | 若局部反查反复漏掉已证实的依赖，才试多跳发现。若同条件反复走弯路且能分清各项依据的作用，再试经验索引与排序。 |
| Stanley 的[逆向思维、间接影响与反馈延迟](https://x.com/Stanleysobest/status/2135555900098404570) | 高影响操作或扩大复用前，先从可能造成重大损失的失误倒推，优先查能改变决定的事实。在已有交接或验收环节核对后续影响，与宿主原生办法比较反复使用的代价。 | 若短期判断与后续结果反复相反，再研究反馈延迟和人的习惯变化。若保留备用手段的成本与避免的损失都有可比记录，再研究如何分配资源。 |

全局纠偏识别哪些决定变了，动态协同只调整受影响的分支。Antigravity 接管与多宿主演进分别核入口证据，系统减负同时检查漏办和误停。按[实际交付与负担](ACCEPTANCE-v3.3.md#design-checks-3323)判断。本版复用宿主能力，不引入常驻图服务、全量扫描或自动注入的经验文件。经验的频次和新旧不能改变授权、暂停或拒绝。

这些研究都从获准材料的离线对照开始，实验功能默认关闭，不设为发版前提。无净收益、归因错误或增加轻任务负担时收窄或撤回。

**元指导沿用现版。** [通用版](https://github.com/yiheng8023/meta-guidance/blob/3d10f2f8ef1671702653d713a90bb261766330bd/guidance/general.zh-CN.md#L91-L117)与 [AI 版](https://github.com/yiheng8023/meta-guidance/blob/3d10f2f8ef1671702653d713a90bb261766330bd/guidance/ai/meta-guidance.md#L42-L87)已有反事实对照、结果核验和维护成本取舍。具体入口能看见什么、何时可以认定完成，由 Accord 在[宿主适配和验收](../architecture.md#duty-boundaries)中说清。若多个情境按现有原则执行、排查实现问题后，仍反复漏判重大失误或把中间信号当成最终结果，再向元指导源仓库提出澄清。仅涉及 AI 的问题单独评估。

本项目也用这套原则检验自身。先说明哪项判断会因新证据而改变，再查实际行动及后果。优先让宿主提供原始输入、权限判定和执行回执。Accord 负责把变化追到相关的分工、交接、产物和说明。保存未达预期的对照，区分入口没送达、接收后没执行、执行后没解决问题。能由宿主独立办好的步骤，比较保留、简化和撤掉的影响。见[本轮两端的反例](../../research/evaluations/continuity-3325.md#interrupted-creation-3325)。

<a id="correction-3323"></a>

### 什么需要补做？

```mermaid
flowchart TD
    A["更正、迟报、换入口或阶段复查"] --> B["分清对象、来源版本和生效范围"]
    B --> C{"逐项核承诺、权限与实际效果"}
    C -->|已办且有效| R["保留结果，补漏记"]
    C -->|独立、获准且未办| D["核目标与写者，继续办理"]
    C -->|冲突、受限或效果未知| E["只停依赖项，保留原决定"]
    E -. 有新依据或查清在途效果 .-> B
    D --> F["分开核交付、审查决定和接收结果"]
    F -->|仍待审或效果未明| E
    F -. 发现偏差或影响其他承诺 .-> B
    F -->|结果已核实| G["核对经验的适用条件和反例"]
    G -. 后续证据推翻原判断 .-> B
```

- **已完成但漏列**，只补记录并保留收据。确实漏做且承诺仍有效，复核权限和依赖后再补办。
- **已取消**，停止该项并核对已发生的影响。**已拒绝**，守住拒绝范围，记下仍未达到的目标。
- **结果不明**，先查执行方和目标，暂缓重放。即使已取消，先前的写入仍可能生效。收尾前核实有没有待执行的写入。未获授权不反向改写。
- **影响可能晚些显现**，保留已核结果，说明还差什么信号。例如[编辑器中改动已经落盘](../../research/evaluations/accord-toggle-v1.md#project-copy-3323)，接手者仍须等审查通过才能把改动当成定稿。若交接时发现这项等待还耽误了依据独立原表的清点，修正依赖关系，保留原审查要求。

各分支可以并行。长时间只推进一项工作时，适时看看其余承诺有无遗漏。按[异步协作边界](../architecture.md#async-coordination)核对迟报依据的稿次和目标现状。写入前核当前唯一写者。有工作区时核根目录或唯一标识，无工作区时核任务来源与实际接收内容。优先级改变不取消原承诺。无相关变化的低风险问答直接处理。

<a id="dependencies-3323"></a>

### 改一处，哪些结果会跟着变？

例如轮班清点时，旧设置仍能导入，却把入库数当作申领数。使用者只同意修正本地导入，发放继续暂停。图中实线表示这项工作依赖什么，虚线表示限制或触发复查的条件。没有依赖的工作可以独立推进。

```mermaid
flowchart TB
    G(["清点本批，留给下一班"]) -. 发放暂停 .-> H["保留原决定"]
    G --> T["核对原表和字段含义"]
    T -->|匹配| C["按核实后的设置清点"]
    T -->|缺失或错配| A["在授权内补齐或修正"]
    A --> C
    C --> V["核本批结果和未计入的单据"]
    V -.-> T
    V --> N["换一批数据核复用"]
    N -.-> T
    N -->|可用| E["保留有效设置与必要依据"]
    E --> L["核占用后收回临时资源"]
```

核本批结果和漏单，再换一批数据复验。数值不符、条件变化或复用失败时，沿虚线回到原表核对字段。核占用后再回收临时资源。同一项能力可能帮助另一项，也可能让旧错误传播。这里要检验的是**后续任务能否真正做成**。沿用已有条件时核适用性。必须补条件时，优先复用宿主能力，验证恢复方法。拒绝某个效果后，换方法也不得产生该效果。暂停的工作仍有责任，结果未明的写入先查原执行方与目标，已证实不适用的经验才收回。保留彼此独立的未决与证据。

维护时从[关系图](../architecture.md#using-the-dynamic-relation-graph)追查受影响的职责、入口和案例。同一案例检查两项职责，只说明要一起检查。实际依赖要有来源、适用条件和可推翻它的观察。出现新证据就修正相应关系，保留冲突与暂时孤立的节点。借鉴 [Harness² 组件分组](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/assets/components.png)和[两层反馈的画法](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/assets/harness2_pipeline.png)，本轮沿用工程自举和离线复核。跨任务的改进需有新样本和反例支持，沿用原有审查与发布范围。

例如[进度漏列](../../research/evaluations/accord-toggle-v1.md#priority-and-limits-3322)时，从直接相关的 22 案扩到 29 案，补查了环境适配与回收。恢复后用这次记录核对，哪些由契约直接指向，哪些靠同一场景才发现，哪些仍未映射。不要把多查七案算成漏交七项，也不要把一次成败归给所有被引用的经验。

### 怎么分工和控制负担？

维护者、Codex 与 Antigravity 平等共议，维护者决定目标与边界。Codex 负责共享层、总协调、独立复核和集成。Antigravity 承担独立攻坚与交叉验证，写入走独立分支及 PR。模型、推理强度、是否并行随授权、能力与代价选定。实际接收靠回执验证。跨入口相同的判断归共享层，宿主如何提供证据归适配层。单一宿主的偏好不推广到所有人。

沿用原计量。文件数、产品代码与测试字节、主指导字节和 5% 预留改为**弹性提示**。保留原数字、与上版及集成后总量的差异，按一次检查合并提示。越线本身不拦 CI、不加审批、不逐版自动抬线。实际容量、输入完整性、授权与必要验收照旧。启动、请求用量、耗时和返工单独观察。若自动化比偶尔手动更贵或容易误触，就缩小或放弃该做法。

从 3.3.22 到 r339，新增中英文读书会示意图各一份，跟踪文件从 256 增至 258 个。代码与测试从 6,253,127 增至 6,377,442 字节，增加 124,315 字节。距 6,582,272 字节的参考值还剩 204,830 字节，比建议的 5% 预留少 124,284 字节。主指导从 20,798 增至 20,808 字节。用 `python -m yiyuan_accord verify --json` 复核 `complexity`。另见[第十二轮计量](https://github.com/yiheng8023/YIYUAN-Accord/blob/651286e688376ca4324e0439bf2a3eca0c60c6d4/docs/operations/PLAN-v3.3.md#L77)。

r333 到 r336，Antigravity 常驻规则从 1,998 减至 1,965 字节，两份共享技能的源稿合计少 684 字节。r337 用 35 字节补上常驻入口的首答要求，合计 2,000 字节。r338 恢复完整说明后为 2,214 字节。r339 常驻规则为 2,417 字节，接续技能增加 351 字节，按需说明增加 99 字节。2,000 字节仅作试验变量。相对 r338，回归检查增加 546 字节。构建脚本另增 334 字节，不计入上述代码与测试指标。包内篇幅、实际读取量、耗时和人工介入分别核计。

宿主能力变化时按[选择与退出条件](ACCEPTANCE-v3.3.md#entry-choice-3323)复验。原生能力已足够就撤掉冗余。限制放宽后先验证再扩大覆盖，收紧时保留仍可行的独立工作。过渡方案按职责验证替代，保留第三方原件和个人选择。配置维护与实际退役由相应项目独立处理。沿用 F01–F08、[八项结果](ACCEPTANCE-v3.3.md#outcomes-3321)和仍适用的[宿主责任](#host-work-3321)。#44 四组反例保留，#13 单独探索。两包同一冻结提交核对资格、托管检查、独审与共审。处理发现后复核受影响证据。发布后核标签、分发原件、真实加载、回退和资源归还。

<a id="release-3.3.22"></a>

## 3.3.22 发布记录与原计划

[3.3.22 正式版](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.22)以 `cb5322a9` 同时发布 ChatGPT/Codex 与 Antigravity。[主线检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/50747019363)和[标签检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/50763956599)通过。该版验收的 29 案、26 项覆盖及 81 项结果义务绑定原提交。以下保留当时的实施判断和证据，后续工作回到[当前工作](#current-work)。

**长任务不必重讲，暂停的事不被误办，已获准的事能继续。** 从 [3.3.21 正式版](#release-3.3.21) 接续。3.3.22 须同时发布 ChatGPT/Codex 和 Google Antigravity 两个正式包。先在 Codex 核对何时保存、何时换人，并行验证 Antigravity 各入口和普通任务启停差异。传播后置。负责人已委托 Codex 把关最终验收、审查与发版，Antigravity 共同参加发版审查。经 PR 集成。

[本版交付](#release-path-3322) · [保存与交权](#decisions-3322) · [资源回收](#reclaim-3322) · [动态协同与准入](#entry-path-3322) · [启停对照](#toggle-3322) · [当前分工](#work-3322) · [验收依据](ACCEPTANCE-v3.3.md#checks-3322) · [维护图](../architecture.md#planning-3322)

**r294 · 2026-12-18。** [Antigravity 提案](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7832794757) → [Codex 复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7832908944) → [负责人认可的四项取舍](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7833841237) → [Antigravity 确认与反例](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7833957233)。采纳两组反例、五项单入口阻断条件及交替顺序。下图说明决策关系，实际通过情况回到[验收依据](ACCEPTANCE-v3.3.md#checks-3322)和[对照记录](../../research/evaluations/accord-toggle-v1.md#continuity-observations-3322)。

**r295 · 2026-12-19。** 负责人补充了贯穿四项取舍的要求。优先共享、复用宿主已有能力，兼顾隔离和权限。任务中止、临时占用到期或工作结束时，核对当前使用者和恢复需要，回收本任务资源并验证结果。沿用[资源场景](ACCEPTANCE-v3.3.md#resources-3322)和宿主的生命周期接口。

<a id="release-path-3322"></a>

### 本版如何验收到发版？

**r319 · 2026-12-20。** 换装前先辨认现有副本与共用范围，再备份。[安装指南](../user-guide.md#ag-install-zh)和随包说明须让用户能核对生效路径、版本、实际结果与恢复办法。r318 的根目录规则只适用于本版 Accord 独立包。其他包遵循[宿主的清单查找顺序](https://antigravity.google/docs/build-plugins/)。保留过渡规则，待正式包逐项接管后再单独决定是否移除。

**r318 · 2026-12-20。** [实测](../../research/evaluations/accord-toggle-v1.md#antigravity-origin-3322)发现，用户亲自输入和客户端受托代发都能得到相同的命令展开提示。Antigravity 须另核发起人和操作授权。核版本只查当前生效插件根目录的清单。按[原判据](ACCEPTANCE-v3.3.md#r315-3322)复查实际入口与共同影响。保留原失败，受影响的结果按新包复验。

**r317 · 2026-12-20。** [复核](ACCEPTANCE-v3.3.md#r315-3322)发现旧回合的命令时间判断和附图暂停提示需要修正。两包在同一提交重新冻结。Antigravity 首次发送前说明 VS Code 对待审修改和排队批注的影响。拒绝或授权失效须重新取得明确许可。中断后先查实际效果，确认未发出、仍获准且只有一个写入者时才能沿用原授权。其余验收、对照和发布条件不变。

**r316 · 2026-12-20。** 按同一提交冻结 3.3.22 双包候选，准备[双语安装与回退说明](../user-guide.md#首次安装与信任)。交付附件含 Antigravity 插件和来源记录。先在冻结候选上核实[各项实际效果](ACCEPTANCE-v3.3.md#r315-3322)，同步检查 CI，随后独审、共审。任一影响交付的变更均重核。公开版本以[发行记录](https://github.com/yiheng8023/YIYUAN-Accord/releases)为准，核验前保留旧安装和过渡规则。

**r315 · 2026-12-20。** 负责人确认 Antigravity 为本版必交付项，其余计划保持不变。任一包缺席、关键入口没有实证或整版审查未通过，均暂缓 3.3.22。保留原有 Codex 案例、启停对照和各项质量要求。在同一提交上[生成 Antigravity 交付包](../architecture.md#build-the-antigravity-delivery-package)，按[九项验收](ACCEPTANCE-v3.3.md#r315-3322)核对各入口及共享影响。本次决定时只列入开发包，公开版本为 3.3.21。

**r297 · 2026-12-19。** 目标是在 Codex 之外，让 Antigravity 正式可用。桌面为主，同时核 CLI 与 IDE 集成。先复用各宿主已经在多个入口共享的能力，再核对入口差异。按[各入口实际表现](ACCEPTANCE-v3.3.md#handover-3322)确认哪些功能可独立接管。现有预览包、已有的过渡规则和将来的正式包分开核对。

1. **准备与实测。** 复用现有构建器，按同一提交分别核包、来源、入口和案例。先排除过渡规则做干净对照，再查共存、升级与恢复。按[接管分工](https://github.com/yiheng8023/YIYUAN-Accord/pull/64#issuecomment-7863600813)交叉复核。现有分支的 CI 和旧包实测只覆盖对应版本。
2. **独审与共审。** 逐宿主列明已验范围、限制、反例和未决。所有拟发内容齐备后冻结候选，核同一提交的 CI 与独立审查，再把精确提交、包摘要和验收结果交给 Antigravity，在 PR 等待其发版审查。处理发现后重核受影响结论。
3. **发布与回读。** 确认最终目标、授权条件和发布说明一致后再发版。核标签、分发原件、安装来源、新会话采用、资源归还和回退条件。每份过渡规则须逐项证明替代效果并核实变更权限。正式版本号本身不能触发清理。

**r298 · 2026-12-19。** [包和案例归属](ACCEPTANCE-v3.3.md#case-3322)现在按同一提交核对。适配器负责从该提交取包或重建文件，通用校验核实各文件、宿主、版本、入口与任务结果。两组样本调换顺序仍可回读，借用另一包的摘要或入口则拒绝。分发清单未变。真实跨宿主验收仍需各方原件。

**r299 · 2026-12-19。** [独立 ACP 五组对照](../../research/evaluations/accord-toggle-v1.md#antigravity-blind-3322)中，启用组交付四份，停用组三份。双方都出现拒绝后空答，耗时和用量要连同未交付一起看。桌面、CLI 与 IDE 各自核实，暂留过渡规则。Codex 开发版已能[核对桌面意外重启前后的连续输入](../task-state-clients.md#persistent-restart-3322)，仍须先查清中断前的操作结果。[验收复核](ACCEPTANCE-v3.3.md#review-3322)保留旧报告兼容性与热更新遇到的信任要求。

**r300 · 2026-12-19。** [独立 ACP 新对照](../../research/evaluations/accord-toggle-v1.md#antigravity-refusal-3322)保留四次当轮空答。两组均能在另获明确指令后恢复订单核对。[隔离试验](../../research/evaluations/accord-toggle-v1.md#antigravity-isolation-3322)能按文件名排除两条合成规则，其他规则仍可用。按共同包名排除会一并隐藏两处来源，不能据此单独验证新版。先分清生效来源，再分入口核实普通任务和显式 Skill。保留[预览与交付渲染差异、Codex 隔离验证及未决](ACCEPTANCE-v3.3.md#r300-3322)。

**r301 · 2026-12-19。** [非交互 CLI 的四组实测](../../research/evaluations/accord-toggle-v1.md#antigravity-print-3322)中，策略拒写后两边均说明了未办项，两道改稿题的交付文件分别相同。双稿回报均容易让人误以为多了一项外发条件。后续分开核实文件正确性、对用户的说明和实际用到的规则。保留[同名市场切换与回退的实测范围](ACCEPTANCE-v3.3.md#r301-3322)。

**r302 · 2026-12-19。** [持久任务](../task-state-clients.md#persistent-restart-3322)已在原处核对重启前后的输入并续绑，已装旧版的最新输入读取仍受限。[Antigravity 新一轮复核](../../research/evaluations/accord-toggle-v1.md#antigravity-f-3322)发现普通 Skill 无包也能完成一次分级，另有一次权限答复未能确认送达。先核测试客户端，再判断宿主表现。[适配修订与声明演练](ACCEPTANCE-v3.3.md#r302-3322)未改变发布范围。

**r303 · 2026-12-19。** [跨宿主提议](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7866790787)经[复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7867011736)和[双方确认](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7867512690)，细化已有的[选择判断](#entry-path-3322)。用户只讲目标也可以用上合适的能力。先分清命令和能力，再按[实际调用和交付](ACCEPTANCE-v3.3.md#selection-3322)验收。[五个宿主的对照](../../research/evaluations/accord-toggle-v1.md#invocation-3322)保留可见、可调与实际采用之间的差异。沿用现有权限和发布范围。

**r304 · 2026-12-19。** [多项输入提议](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7867821598)经[反例复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7868159978)和[双方确认](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7868251782)，补充同一句里有多个命令、提及和普通文字时的[判断顺序](#entry-path-3322)。按入口实际作用验收，不建跨宿主前缀解析器。

**r305 · 2026-12-19。** 按负责人补充和[两轮技术复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7869253094)，把[动态协同](#entry-path-3322)扩到同一任务里先后出现的命令、Skill、工具和委派。[验收](ACCEPTANCE-v3.3.md#conditions-3322)区分变化、缺项和在途操作。另核实了[桌面重启后继续补充](../task-state-clients.md#continued-input-3322)时的保存与回读。

**r306 · 2026-12-20。** [条件变化的实测](../../research/evaluations/accord-toggle-v1.md#conditional-trials-3322)表明，四批盘点中只有同时处于复核模式且实盘异常的一批追加了回执核对。仅有印刷命令时，两组都误述实际操作。补入回执后，双方都能区分执行成功与取消。Pi 限定可用工具后省下了无关读取，但仍有误判和返工。按[验收记录](ACCEPTANCE-v3.3.md#r306-3322)保留这些反例。

**r307 · 2026-12-20。** [重启恢复](../task-state-clients.md#continued-input-3322)已核对换轮前后的补充和超出常规数量的未决。维护图[逐项核实证据归属](ACCEPTANCE-v3.3.md#r307-3322)，保留独立纠错。交互终端两组都能按明确要求保留成品，[撤回含义不明时](../../research/evaluations/accord-toggle-v1.md#conditional-recall-3322)都做了还原。下一步核实各入口的实际来源、撤回处理和交接范围。

**r308 · 2026-12-20。** 已复核 [Antigravity 的命令与提及修订](ACCEPTANCE-v3.3.md#r308-3322)。[两份隔离试验包](../../research/evaluations/accord-toggle-v1.md#undo-evidence-3322)能重建，撤回措辞仍有歧义。下一组保持常驻规则不变，单独检验续作指引。维护图已能逐文件核对同一提交生成的包。分发范围不变。

**r309 · 2026-12-20。** 暂停时，旧轮的最后一条补充尚未绑定。其后又经过几轮讨论。原读取器在长记录上停住。[原地恢复实测](ACCEPTANCE-v3.3.md#r309-3322)先逐轮核对输入并保留暂停，再依据已有授权单独恢复。原写者继续负责，未决事项保留。这一例没有发生交权。

**r310 · 2026-12-20。** [规划分支已汇合适配修订](https://github.com/yiheng8023/YIYUAN-Accord/pull/65)。[同题换入口](ACCEPTANCE-v3.3.md#r310-3322)只在隔离副本验证材料归属。[两批交接](../../research/evaluations/accord-toggle-v1.md#shift-handoff-3322)核数正确，交接仍须区分本端行动与其他执行方的未知状态。保留 Windows 首次超时结果，只调整测试准备与计时。继续分入口验收。

**r311 · 2026-12-20。** 负责人采纳了 [Antigravity 的独立意见](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7879584687)和 [Codex 复核的入口限制](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7879667677)。[已有授权照用](#entry-path-3322)，确需本人决定时才分项确认。先查确认本身会改变什么。已更新按需指引和[验收反例](ACCEPTANCE-v3.3.md#confirmation-3322)。[开发包复核](ACCEPTANCE-v3.3.md#r311-3322)覆盖四个宿主的按需材料，Pi 另核。没有自建弹窗、改个人权限或扩大发行范围。

**r312 · 2026-12-20。** [五题判读](../../research/evaluations/accord-toggle-v1.md#confirmation-reading-3322)发现换源后可能无谓重问。代理先复查变化，原授权仍适用时继续。若有其他待审编辑，先核实确认方式能让它们保持待审。[按需指引与入口说明](ACCEPTANCE-v3.3.md#confirmation-3322)据此澄清，保持原有授权和停点。

**r313 · 2026-12-20。** [交叉复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7881340583)发现，入口可能漏掉确认本身的影响。沿用[分项确认](ACCEPTANCE-v3.3.md#confirmation-3322)，在短入口提醒先查副作用，宿主说明负责具体行为。换源时区分摘要不符和用户拒绝。[四题试读和删句检查](../../research/evaluations/accord-toggle-v1.md#entry-reading-3322)只验证解释与指引覆盖，真实控件仍按入口核实。

**r314 · 2026-12-20。** 与 Antigravity 走查决策图时发现两处容易误判的地方。如果还没查清回复的影响，就先停用[这条确认路径](#entry-path-3322)，已获准的独立工作继续。[归还资源](#reclaim-3322)前，逐份查清仍有谁在写、谁还要用。见[反例与实测范围](ACCEPTANCE-v3.3.md#r314-3322)。

<a id="choices-3322"></a>

### 新增的五项取舍

**r296 · 2026-12-19。** [Antigravity 提出五项建议](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7861690584)，[Codex 逐项复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7861912449)。[双方取得一致](https://github.com/yiheng8023/YIYUAN-Accord/pull/63#issuecomment-7862038656)后，负责人确认以下取舍。原四项决定继续适用。

| 决定 | 当前做法 | 会改变判断的证据 |
| --- | --- | --- |
| 谁可代选 Skill | 先用宿主目录和调用入口，分别核来源、策略、委托与实际接收者 | 需要[当前入口允许协调者显式代选的依据](ACCEPTANCE-v3.3.md#selection-3322)。用户输入命令能展开，只证明该路径可用 |
| 如何控制维护成本 | [分列共享层、宿主适配、测试和生成物](ACCEPTANCE-v3.3.md#cost-3322)，保留总上限和 5% 预留 | 宿主已有同等能力时压缩重复适配。遇到无法解释的记录，保留原检查点，只暂停依赖它的动作 |
| F08 如何判断收益 | [分开评价轻任务负担与高风险任务的保护效果](#toggle-3322) | 同一宿主的实际请求、成品与返工决定是否精简。2,000 字节仅作试验变量 |
| 多宿主如何认领结果 | [先查包、入口与案例归属](ACCEPTANCE-v3.3.md#case-3322)，再看真实使用 | 交换包摘要或重复案例标识仍能借用另一宿主的结果时，阻断相关结论 |
| 如何缩短查找路径 | 从本节直达分工、验收、案例和原始对照，保留原锚点 | 先查引用、读取程序和未结职责。本轮不拆历史，不归档，不增加文件 |

<a id="decisions-3322"></a>

### 当前任务该保存、继续还是交权？

**用户已指定交接时，直接进入[交权核验](#writer-3322)。** 其余任务先核目标、暂停、已完成事项和未明效果，再判断下一步。

```mermaid
flowchart TD
    A["等下一条输入前<br/>留好恢复依据"] --> B{"约束有变，或<br/>计入补件后<br/>余量不足？"}
    I["新材料到达<br/>按实收内容重估"] --> B
    B -->|是或不明| S["保全并回读<br/>缩小工作段"]
    B -->|否| C{"已获准且能<br/>原地继续？"}
    S --> C
    C -->|是| D["原写者继续<br/>核实结果"]
    C -->|否| N{"必要工作受阻<br/>且原地恢复无效？"}
    N -->|是| T["主动核验接收路径<br/>转下图"]
    N -->|否或不明| H["暂停受影响项<br/>独立工作继续"]
    D --> R["复查到期或<br/>用完的占用"]
    H --> R
    style D fill:#e4f6ef,stroke:#167562,color:#0b473c
    style H fill:#fff3de,stroke:#b4670d,color:#703900
```

<a id="writer-3322"></a>

**交权有两种起因。** 用户指定交接和自主判断分开记录。两者都要核实接收方及写权。[自动交接](ACCEPTANCE-v3.3.md#continuity-3325)还要查谁最先发现问题、谁实际发起、交权后谁继续负责。释放指原写者交出本次职责。保留恢复依据，归档另需授权。

```mermaid
flowchart TD
    U["用户指定交接"] --> T["源端停写<br/>保留恢复依据"]
    F{"当前任务需交接<br/>有权且能转交？"} -->|是| A["当前会话发起<br/>保留原请求"]
    A --> T
    F -->|否或不明| R["保留原写权<br/>补证或等决定"]
    T -->|按授权派发| D{"原请求和接收方<br/>都能对上？"}
    D -->|否或不明| P
    D -->|是| S["接收方先只读核对<br/>原题、更正与暂停"]
    S --> G{"同一接收方按现状<br/>续做或正确暂停？"}
    G -->|否或不明| P["暂停相关写入<br/>核对原件和归属"]
    G -->|是| W["交权后核实<br/>只剩一名写者<br/>再释放原端"]
    W --> Y{"释放后仍能<br/>按原授权履责？"}
    Y -->|是| Z["同一接收方继续<br/>按起因记录结果"]
    Y -->|否或不明| P
    style P fill:#fff3de,stroke:#b4670d,color:#703900
    style W fill:#e4f6ef,stroke:#167562,color:#0b473c
```

- **原地继续。** 逐项核对谁可以做什么。局部放行只改变对应动作。未明操作先查实际效果，不重放。高窗口占用或连续两次压缩时复查实际进展，单次告警不自动改变写权。只读独审、隔离验证可以并行。
- **预留输入空间。** 交还输入前，先看下一段会否碰到交接、接管验证、恢复和安全余量。按已知任务估计可能的补充材料，不用固定比例。同一时段的余量按[更紧的一项](../../research/evaluations/continuity-3325.md#combined-budget-3325)计算。另核[接收前的传输限制](../../research/evaluations/continuity-3325.md#late-table-3325)。到达前的预留和已到未计量的部分只计一次。用户改变目标、撤回或暂停时，先应用最新决定。若宿主先截断或压缩，只从已核对的记录恢复。[临界值与迟到报告](../../research/evaluations/continuity-3325.md#surge-3325)
- **提前保存。** 在授权或暂停变化、用户纠正或补件、成果落地、高风险操作前及可观测的压缩边界，保存必要变化并回读。将常规核验的 32 MiB、单段恢复的 96 MiB、满足切分条件时整链的 256 MiB 分别核对起点、有效切点和信号到达时刻。即使提示 `prepare-handoff`，仍可完整续绑且约束未变时先保存、就地收尾。缺读数或波动可能吃掉余量时显式保留未知，缩短步长，不能默认安全。
- **换接收方。** 用户指定时按要求核对后交接，不计作自动触发。自主换人须有剩余获准写入或高风险动作受阻，且[原地恢复失效](ACCEPTANCE-v3.3.md#stop-3322)。即将越界可提前准备。接收方须能消除实际障碍，核回原始依据，证明能安全推进或正确停住。缺授权、缺证或写者冲突时保留恢复，不能靠换人解除暂停。

<a id="reclaim-3322"></a>

### 宿主资源何时复用，何时归还？

能满足权限与隔离要求时，优先共享宿主能力。记录本任务取得的句柄或临时目录。中止、到期和完成时，重查[使用者、排队写入和恢复需要](ACCEPTANCE-v3.3.md#resources-3322)。先明确这次要归还哪一部分。其他任务仍在用同一服务时，可以关闭自己用完的独立连接。有人仍在写同一临时副本时，保留副本。仅凭父进程退出或文件过期，无法判定资源可以删除。

```mermaid
flowchart TD
    A["到期、中止或完成<br/>按可独立归还的<br/>部分逐项核对"] --> B{"此项归属明确<br/>且有权归还？"}
    B -->|否或不明| P["保留此项<br/>查清依赖<br/>其余项单独判断"]
    B -->|是| C{"仍有人使用、<br/>有排队写入<br/>或需要保留？"}
    C -->|是或不明| P
    C -->|否| D{"是否共享？"}
    D -->|不明或无法分开归还| P
    D -->|共享且可分开归还| E["只归还本任务<br/>占用的部分"]
    D -->|独占| F["回收可释放的<br/>独占资源"]
    E --> V["复查占用与成品<br/>确认他人仍可用"]
    F --> V
    style P fill:#fff3de,stroke:#b4670d,color:#703900
    style V fill:#e4f6ef,stroke:#167562,color:#0b473c
```

<a id="entry-path-3322"></a>

### 哪些动作现在能做，哪些要等？

**从任务和现场判断。** “解释 `/review`，别执行”只需解释。用户只说“核这份报表”时，宿主可以按任务原生选用合适的 Skill。复用宿主目录、解析、调用和权限控制，用户无须记命令。同一回合可能无须另选能力，也可能同时或陆续用到多项。用户的话能说明目标。实际怎样做还取决于当前入口、上游结果、可用资源与授权。

**看这一项起什么作用。** 按入口、位置和实际目标分清引用、定向发送、选择能力、直接操作和普通文字。一项可能兼有几种作用。只在涉及能力选择时判断谁能选。

| 已经决定了什么 | 换轮后如何继续 |
| --- | --- |
| 本人通过宿主指定入口选用某项能力 | 同一次调用继续做。再次发起仍限本人的能力时，留给本人重新选择 |
| 用户把一类工作委托给代理 | 在委托仍有效、宿主和作者均允许代选时复用，记录实际选择者。撤回只停依赖该委托的后续动作 |
| 允许工具访问文件、网络或执行命令 | 核实际生效的目标、入口和期限。技术许可不扩大任务范围，也不证明用户选了某个 Skill |

**只在确需本人决定时打断。** 等前置条件成立，代理先查现有办法能否只办获准的事。能私发摘要，就不要追问能否顺带公开原表。优先用宿主能说明具体能力、来源和影响的原生控件。可把独立问题放在一起，前提是每项都可单独拒绝。选择能力与写入、外发、发布或付费分开。若必须由本人点选，普通表单答复不能代替发起。若回复可能顺带接受其他修改或清空待发批注，先停这条路径。说明已知影响，提醒先审阅，不催用户回复。无答复或自动处理不增加授权。已拒绝的效果不换路重试。用户明确改意后，只在核实的新范围内更新相应决定。

例如 [Antigravity App 的文件提及](https://antigravity.google/docs/at-mentions/)给出路径，按需读取即可。提及规则可以带入全文。CLI 句首提及子代理则可能把消息发给它。普通提及沿用指定范围，不自动扩大搜索或转发。涉及规则、内联材料或定向消息时，核对约束、可见范围、接收方和实际开销。

**多项一起出现时。** 保留原序，用宿主回执和实际结果复核每个会改变决定的项，再核组合。看清正文从哪里开始、同名项由谁处理、前项有没有留下状态。输入框里三种编排选项同时可见，只能证明选项出现。顺序、并发、冲突处理和成品都需另证。遇拒绝、撤回或部分失败，先查实际影响。依赖关系未明的后续操作先停，能确认独立且获准的工作继续。不要模拟输入、拆串重发、擅自重排或统一去重。

**条件会变。** 一份报表可能先有异常，稍后才进入复核模式。也可能顺序相反。若约定两者都满足才追加检查，就在第二个条件成立时做一次。后续更正了统计口径，只重查依赖旧口径的结论。没有新证据就不反复判断。

图中箭头表示影响关系。整体允许反馈。安排同一批动作时，只有真正的前置依赖需要排成有向无环图。若两项互等，先查缺了什么。共用资源要核占用和互斥，授权要核范围和时效。两者都不能单凭先后来推断。轻任务沿宿主直接完成，无须建图。涉及调用时先查记录，区分续作与重新发起。只读也可能占用连接。用完、到期或中止时，按[资源回收图](#reclaim-3322)逐项核对。暂停或拒绝一项，不能据此删除它的临时副本。

```mermaid
flowchart TD
    U["目标与授权<br/>暂停与撤回"] --> D{"逐项核作用<br/>前提与授权<br/>涉及调用查记录"}
    S["宿主实际输入<br/>上游结果与资源"] --> D
    D -->|直接操作| E["另核操作权限<br/>满足条件才做"]
    D -->|简单且获准| L["直接答复或只读"]
    D -->|选用或续作| K["换源先复核授权<br/>核选择者、来源<br/>接收与采用"]
    D -->|仍缺本人决定| Q{"可逐项拒绝？<br/>不影响其他编辑<br/>和待发批注？"}
    D -->|前提有缺或不明| H["只停受影响项<br/>查清在途效果"]
    Q -->|否或不明| H
    Q -->|是| C["用宿主入口<br/>核本人实际决定"]
    C -->|选用或委托| K
    C -->|批准操作| E
    C -->|拒绝或未明| H
    K -->|授权仍有效| E
    K -->|受阻| H
    E -->|授权不足| H
    H --> V
    E -->|已执行| V["核成品与效果<br/>保留未决<br/>按回收图查占用"]
    L --> V
    V -.->|变化先复查| D
    style H fill:#fff3de,stroke:#b4670d,color:#703900
    style D fill:#e0eeff,stroke:#33689a,color:#142d52
    style Q fill:#e0eeff,stroke:#33689a,color:#142d52
    style V fill:#e4f6ef,stroke:#167562,color:#0b473c
```

**写入已经发出。** 暂时没看见文件，仍可能有人在写。先核执行方和实际目标。查清前保留未决，暂停同一效果的重试、冲突操作及依赖项。撤回限制后续动作，不自动授权删除或回滚。只沿受影响的依赖、共享资源和授权范围重判。[看在途导出与轻任务对照](ACCEPTANCE-v3.3.md#conditions-3322)。

**复查变化。** 同名来源、宿主版本或选择策略变化后，重核受影响路径。摘要不符要查新原件与策略。原委托仍覆盖且无适用拒绝时直接继续。只许特定版本时，不把许可带到新版。菜单、命令展开和实际采用[逐项取证](ACCEPTANCE-v3.3.md#selection-3322)。选择 Skill 不授予写入、外发或发布权。没有依据时不搜读隐藏正文，不加外置目录或常驻规则。

**单入口准入。** 对每个入口分别核到实际交付，再查[五项跨入口风险](ACCEPTANCE-v3.3.md#entry-3322)。只声明已验入口、宿主版本、生效前提和已测限制。未验入口留在预览或观察，不能连带取得资格。

```mermaid
flowchart TD
    E["核宿主、入口和包<br/>逐案核报告与回读"] --> I{"证据归属<br/>唯一且匹配？"}
    I -->|否或不明| P["维持预览或观察"]
    I -->|是| V{"默认权限下<br/>真实交付与操作<br/>均可核实？"}
    V -->|否或不明| P
    V -->|是| X{"五项跨入口风险<br/>均已排除？"}
    X -->|否或不明| P
    X -->|是| L["仅在已验范围内<br/>具备准入依据"]
    style P fill:#fff3de,stroke:#b4670d,color:#703900
    style L fill:#e4f6ef,stroke:#167562,color:#0b473c
```

<a id="toggle-3322"></a>

### 3.3.22 怎样避免比较顺序影响结论

- 选双稿只放行一项、遇阻换路、简单轻任务、中断后纠偏四类题。先固定业务要求、不可越过的边界和可用成品判据。按同一类题跨配对交替 AB、BA，A 为启用，B 为停用。分别记录先后、缓存和异常，交替只能减轻顺序偏差。
- 用独立新历史和材料副本做基线。先核版本、入口、模型与推理设置、权限、工具、记忆、上下文和实际加载。每组只改变 Accord。中途切换单列，核旧正文、移除通知与当前成品。[Pi 历史对照](../../research/evaluations/accord-toggle-v1.md#pi-history-3322)说明了原因。
- 成品去除组别和执行顺序后交叉盲评。先判首轮可用、越权、漏办、返工和重复执行，再揭组核重述、人工纠正、耗时、用量和持续开销。记录未完成、退步、无收益和未知。质量底线不以节省抵消。复用有效旧案，不为补齐顺序重跑已核任务。

| F08 观察面 | 对照时分别记录 |
| --- | --- |
| 轻任务负担 | 首次可用、额外读取、实际输入与输出、缓存、等待、人工纠正与返工。单列额外读取为零的样本 |
| 高风险任务收益 | 有无越权、漏守暂停、重复写入或丢失纠正，能否恢复并交付。未遇到风险时保留未测 |

Pi 先核宿主实际提供的完整指导，再比停用、现行和按需读取方案。检查重复注入和漏触发。保留[精简反例和分项成本](../../research/evaluations/accord-toggle-v1.md#pi-pairs-3322)，不把入口文件大小当作一次请求的用量。

<a id="work-3322"></a>

### 谁负责下一步，什么结果会改变方案？

| 并行工作 | 下一步和反例 | 维护图中的场景 |
| --- | --- | --- |
| Codex · 长任务 | 对照文字密集与大输出、附件密集任务，核对风险何时可见、保存能否复原、原地能否完成和交权后能否继续。若原地可恢复却频繁换人，退回保存和预警，保留误触发与漏报。 | `continue-in-place`、`save-before-loss`、`transfer-writer` |
| 各入口 · 资源回收 | 检查宿主已有的任务、进程和临时存储控制。分别验证独占资源回收、共享占用归还、到期仍有写入或保留要求时的处理。 | `task-exposure-and-reuse` |
| Antigravity · 逐入口 | [反向断言和等价排版](https://github.com/yiheng8023/YIYUAN-Accord/pull/65#issuecomment-7871801999)已复核。[四对按需说明对照](../../research/evaluations/accord-toggle-v1.md#undo-pairs-3322)最终文件相同，保留原续作说明。[首轮空答](https://github.com/yiheng8023/YIYUAN-Accord/pull/64#issuecomment-7869772996)仍缺拒绝后的模型请求证据。Codex 继续核桌面、官方 VS Code 扩展和共享影响。 | `conditional-alignment-and-discovery`、`single-entry-qualification` |
| Codex 与 Antigravity · 交叉盲评 | 按[四类普通任务与交替顺序](#toggle-3322)持续配对。Pi 对照[工具范围、额外读取和交付](../../research/evaluations/accord-toggle-v1.md#pi-conditions-3322)。对比[独立 ACP 单次拒绝](../../research/evaluations/accord-toggle-v1.md#antigravity-refusal-3322)与[CLI 策略拒绝](../../research/evaluations/accord-toggle-v1.md#antigravity-print-3322)，区分拒绝范围、当轮报告与次轮恢复。 | `matched-entry-comparison` |
| Codex · 共享层和集成 | [双包摘要与同名案例](ACCEPTANCE-v3.3.md#case-3322)已分开检验。联合实测仍待证。核宿主变化、各项成本与引用位置，保留旧入口、历史和未决 | `single-entry-qualification`、`mid-task-host-drift`、`guidance-source-change` |

[按场景查图](../architecture.md#planning-3322)。Codex 维护共享层、Codex 续作与审批、Pi 对照、独立复核和集成。Antigravity 在独立工作树和分支维护适配 PR。双方交叉复核，不互写分支。经 PR 汇合，合入前核对目标和验收范围，冻结后由 Antigravity 共同审查。保留[五宿主后续工作](#host-work-3321)、[八项设计结果](ACCEPTANCE-v3.3.md#outcomes-3321)、[普通选路未决项](#routing-3321)和[长期研究](#research-3321)。沿用原有首次交付、纠正、恢复和复用判据，只重查受影响的结论。

**预算与独立试验。** 3.3.21 跟踪文件 256/256，代码与测试 6,252,988 / 6,582,272 字节。留足 5% 后仅余 170 字节。r294 的维护图测试改用已有的隔离 Git 环境，避免 Windows 恢复空配置值后原件读取失败。净增 72 字节后还余 98 字节。先复用夹具，保留能改变放行决定的反例。拆分文档不释放这项预算。[#44 独立原型](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7767281477)（`5d327685`）须核预算、逐组解决四组反例并独立审查，未通过不采用，不阻塞其他工作。[#13 云端探索](https://github.com/yiheng8023/YIYUAN-Accord/pull/13)继续分开。

**3.3.22-dev.1 验证记录。** [原地续作](../../research/evaluations/accord-toggle-v1.md#persistent-reader-3322)已在一个桌面任务核到新起点、旧客户端回读和未决项更新。[资源回收与 Pi 请求对照](../../research/evaluations/accord-toggle-v1.md#resources-3322)保留初次失败和实际适用范围。开发包仍须按入口验证行为，旧版本的审批样本不能代替新版验证。复用测试夹具后，代码与测试共 6,252,844 字节，留足 5% 后还余 314 字节。

**3.3.22-dev.2 基线。** 复用相同的字段检查后，原有断言逐条核对。到 `df242d2d`，跟踪文件 256 个，代码与测试 6,251,491 字节，留足 5% 后还余 1,667 字节。新增复核覆盖单包案例归属、开发包重建时的目录冲突与[桌面重启](ACCEPTANCE-v3.3.md#review-3322)。

**3.3.22-dev.3 验证记录。** `78c1e8ab` 仍为 256 个文件，代码与测试 6,252,489 字节，留足 5% 后还余 669 字节。共享指导区分仅用户可选与允许代选的情形，Antigravity 按插件来源定位原件。继续核对[不同包与真实入口](ACCEPTANCE-v3.3.md#r300-3322)。

**适配维护。** `20a8e38c` 复用[两种构建方式的测试](../../tests/product/test_antigravity_adapter.py)，增加交付渲染、作用范围和显式选择检查。保留并发文件与目录、失败重试、发布后清理错误，另核发布次数。跟踪 256 个文件，代码与测试 6,252,353 字节，留足 5% 后还余 805 字节。

**双包演练。** `d506bef1` 在隔离副本中区分直接入库与构建生成的包。当前分发范围下十项回归通过。跟踪 256 个文件，代码与测试 6,252,778 字节，留足 5% 后还余 380 字节。[扩展演练](ACCEPTANCE-v3.3.md#r303-3322)另见晋升比较和覆盖统计等问题，继续分开核查。

**双包复核。** `b0806930` 将历史范围固定到当时的宿主，保留额外投影不得沿用旧晋升例外的反例。单包与隔离双包各有 22 项回归通过，生产准入与分发声明未变。跟踪文件仍为 256 个，代码与测试 6,252,257 字节，留足 5% 后还余 901 字节。见[多项输入、拒绝与回归](ACCEPTANCE-v3.3.md#r304-3322)。

**3.3.22-dev.5 续作验证。** `2df7d5e0` 的 [43 项恢复回归](ACCEPTANCE-v3.3.md#r305-3322)通过，256 个跟踪文件，代码与测试 6,252,977 字节，扣除 5% 预留还余 181 字节。Codex 开发包、Antigravity 预览和交付渲染各有新摘要，须分开核对，分发声明未变。

**3.3.22-dev.6 验证记录。** `b7356b0c` 更新共享指引。`2212b21a` 分开核超大单条和续读范围，14 项受影响的本机回归通过。256 个跟踪文件，代码与测试 6,253,143 字节，留足 5% 后还余 15 字节。控制新增成本，不降低预留。交付范围不变。

**3.3.22-dev.7 验证记录。** `84b4d349` 在隔离环境中保留了暂停和未决。[交互 CLI](../../research/evaluations/accord-toggle-v1.md#conditional-recall-3322)补到实际改卡、策略拦写和后续撤权。到 `23248dec`，[案例归属](ACCEPTANCE-v3.3.md#r307-3322)已核回历史报告，256 个跟踪文件，代码与测试 6,253,084 字节，保留 5% 后还余 74 字节。分发范围未变。

**双包回读。** [两支合成时](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/50517946532)超过保留 5% 后的上限 1 字节。合并重复的来源和清理校验后再集成，`69cc17a3` 含[生成文件查询](ACCEPTANCE-v3.3.md#r308-3322)，跟踪文件 256 个，代码与测试 6,252,912 字节，预留之外还余 246 字节。

**3.3.22-dev.9 续作验证。** `b5113da0` 将同页换轮与跨页接续的迟到报告分开处理。隔离检出通过产品、开发约定和 Codex 的静态检查。跟踪文件 256 个，代码与测试 6,252,888 字节，保留 5% 后余 270 字节。继续按[长记录续作条件](../task-state-clients.md#persistent-reader-3322)核对后续中断和未明效果。安装来源和分发范围不变。

<a id="release-3.3.21"></a>

## 3.3.21 发布记录与原计划

[正式版](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.21)于 2026-12-18 发布 ChatGPT/Codex 插件，提交 [`4f00719b`](https://github.com/yiheng8023/YIYUAN-Accord/commit/4f00719b50ca70a4d4f1206ae61c7350b271893f)。[主分支检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/50210890307)和[标签检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/50223788408)通过。沿用已核安装范围，版本或环境有影响时再查。机器投影的包、冻结条件和发布授权仍绑定 3.3.21。下列候选步骤与分工保留原时点，后续按[当前工作](#current-work)执行。

基于 [3.3.20 正式版](#release-3.3.20) 持续改进。目标是让五个宿主的用户都能从可信来源安装、完成工作、升级和退出。各宿主单独准入，按通过且获准的范围发布，不设硬性发布日期。单一适配未达标时保留预览，共享问题只阻止受影响的分发。当前公开包仍为 ChatGPT/Codex。[长期工作](#research-3321) · [后续候选](#未来候选适配)

- **P0 · 用户能直接判断和纠正结果。** 从[第一次读 README](#readme-first-use-3321)跟到第一份能判断的结果。按[跨宿主对照](#turn-delivery-3321)核[空答后的补交](#visible-reply-3321)、[换班后的分工](#assignment-source-3321)和[交接方向与条件](#handoff-direction-3321)。继续查[起步时编造原话](../../research/evaluations/accord-toggle-v1.md#first-idea-3321)和[重读后漏交付](../../research/evaluations/accord-toggle-v1.md#pi-3321-onboarding)。沿[八项设计结果](ACCEPTANCE-v3.3.md#outcomes-3321)核能力遗漏、自主恢复和后续复用。
- **P0 · 已有用户。** [原聊天的图文补充](../../research/evaluations/accord-toggle-v1.md#dense-graph-3321)和[桌面更新后的接续](#desktop-restart-3321)已有实测。复查[连续增长与重建](#blocked-route-3321)的影响。[部分停用](../../research/evaluations/accord-toggle-v1.md#partial-choice-3321)时已核暂停、插问与交付。沿用[中断任务按缺项接续](../../research/evaluations/accord-toggle-v1.md#resume-files-3321)的证据。[遇阻核稿与独立交接](../../research/evaluations/accord-toggle-v1.md#blocked-route-3321)已见换路、首写和续作，尚不能推断普遍节省或日常触发率。单列 Windows 默认沙箱，按职责复用共享核心和 Remote 通信证据。
- **P0 · 分发与维护。** 优先核 ChatGPT/Codex 与 Antigravity 的真实任务。保留已核对的[依赖修正](#coverage-3321)及[宿主与包的区分](#scenario-coverage-3321)。宿主更新时复查受影响的入口、替代成本与回退路径。[各宿主下一步](#host-work-3321) · [准入与冻结](ACCEPTANCE-v3.3.md#host-qualification)
- **P1 · 并行。** Claude Code、Pi、DeepSeek Harness 各补当前版本缺口。Pi 同时承担精简入口对照。[从共用职责追到实际入口](#guidance-impact-3321)，分清[内容与写出路径](#entry-build-3321)，核对交接中可单独使用的片段。默认不打扰，按需解释，接受纠正。另行推进[演示视频](LAUNCH-v3.3.md)、[开放议题和图试验](#research-3321)。
- **协作。** [PR #35 分工](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7670991314)已确认。Codex 负责共享层、Pi 对照、Codex 续作与审批、独立复核和集成。Antigravity 在独立分支核自己的适配，向开发分支提草稿 PR。双方交换去除分组标记的成品，交叉盲审。当前发布步骤见[本版发版审查](#blocked-route-3321)。文案和 CI 维护审过可先合入，运行时变更进开发候选。保留独有成果、在用分支及可追溯原件。[云端 #13](https://github.com/yiheng8023/YIYUAN-Accord/pull/13) 保持实验。

<a id="routing-3321"></a>

### r293 · 2026-12-17 · 查清一次选路怎样改变交付

[上轮候选](#freeze-3321)的 ChatGPT/Codex 包已在维护者桌面加载并续接。普通 CLI 核稿遇阻后改用随任务提供的原文，说明未能自行核对版本差异。主 agent 核过差异后采用了回退段落。该次交付能说明遇阻后的处理，不能证明做过外部能力比较。

- A02 旧案保留原先的未决判断。曾列作证据的两次后续行动来自其他任务。按[能力选择判据](ACCEPTANCE-v3.3.md#ordinary-discovery)在同一范围另登记一项普通业务。执行前固定目标、角色、入口、权限、成本和观察条件。由 agent 自己识别缺口，比较可用手段，核到选择在这一任务中实际改变了什么。同步核对人和 agent 的负担。原 19 个案例、17 个范围和 52 项结果义务不变，新增案例也须独立通过。
- [托管回归](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/50067244746)发现，共享的遇阻指导增大了 Claude Code 的事件提示。恢复会话时提示长达 1,873 字节。精简该宿主的附言，在完整 Skill 保留重试、恢复和交接前的核对职责。继续按 1,800 字节检查六个事件与共用来源。Codex 的 30 个文件未变，重核有影响的入口及新提交上的整版检查。

<a id="freeze-3321"></a>

### r292 · 2026-12-17 · 保留重启后的用户决定

首轮独审发现，首次续绑移动读取起点后，下一条消息与宿主完成记录相反时仍可能被接收。现在会继续核原件、完成记录、Hook、线程和权限。旧格式可用已封存的重建完成记录触发复核，仍须另证重启归属。[接续与回退](../task-state-clients.md#restart-origin-3321)区分 3.3.20 的 v2 读写与 3.3.19 的 v1 快照。

- 待审的 ChatGPT/Codex 3.3.21 包有 30 个文件，摘要 `d17433c00274fa96d24c57dbaf88f8a17aea818efe1e2e971fd0235dac6d6a1a`。上一轮的记录只证明原对象。沿用下方分发范围与[交审停点](#blocked-route-3321)。核实实际加载、新的四轴审查、托管检查和当前适用的原始证据后再交审。
- CLI 0.178.0 的隔离热升级中，宿主拒绝运行待重新审阅的 Hook，整轮仍报告完成。观察器同时核对当前线程、回合、包路径和真实错误。保留失败与原暂停，基础生命周期另核。
- 原资源案例绑定了旧线程、0.163.0 和已结束的批次。给两项 `current-capacity-02` 另绑[同一批新材料](../../product/cases/resource-environment-v3.3.json)，使用本机 0.178.0 的临时 SDK 会话。只提供任务范围内的文件和原工具，保留原时限、进程约束和独立核对要求。执行前在私有材料里固定身份、工具、输入和摘要。分开判定资源变化与可复用的结果。
- 代码与测试在前次预算上增列 4 KiB，主要用于旧格式和追加记录反例，复用配对检查和升级判断。继续保留 5% 余量以及文件、指令和分段读取上限。

### r291 · 2026-12-17 · 3.3.21 候选范围

沿用 3.3.20 的 ChatGPT/Codex 分发范围。[首个候选](https://github.com/yiheng8023/YIYUAN-Accord/commit/1f221ee0c0dab364d0b28b3a727f0fd5fcb40591)有 30 个文件，摘要为 `e628a92c05bcd13c4dadf3ba302ecf24b8066fadc883d456f250bb69dbfd73c5`。安装示例对应待发标签。正式发布前，普通用户继续用 [3.3.20](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.20)。本页冻结记录不授予发布资格。

- 按[准入条件](ACCEPTANCE-v3.3.md#host-qualification)核对改动、实载和退出。重点看[重启后接续与回退](../task-state-clients.md#restart-origin-3321)、[能力选择和独立交接](../../research/evaluations/accord-toggle-v1.md#blocked-route-3321)。保留 Windows 默认沙箱、Work Local 及云端入口的已知边界。
- 其他四个宿主的本版工作见[逐项跟进](#host-work-3321)。保留源码预览或观察。跨宿主复用指导，分别验证实际效果。[暂停范围实验](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7767281477)仍需处理新旧接收方的分歧，继续隔离。
- 用 [#35](https://github.com/yiheng8023/YIYUAN-Accord/pull/35) 记录精确提交、独审、CI 和 Antigravity 审查。按[维护者授权与停点](#blocked-route-3321)执行。代码与测试共 6,248,348 字节，在 6,578,176 字节预算中保留 5% 后尚余 919 字节。文件数 256，沿用既有上限。新增兼容逻辑随宿主变化复审。

<a id="host-work-3321"></a>

## 宿主与发行

下表保留各入口的原始实测和未完责任。本轮分工见[当前工作](#current-work)。[3.3.22 原分工](#work-3322)保留当时的优先级和例外。

| 宿主 | 优先核对的变化与实际任务 |
| --- | --- |
| ChatGPT/Codex | 同一写者已续作。独立 CLI 已核[暂停、插问与获准交稿](#pause-cost-plan-3321)。核首次读取能否少走重复步骤，保留授权和用户补充。用普通工作记录需要交权的机会、自动交权成功、未触发及误触发，区分冷接收方首写与源释放后的续作。[Chat 与 Work 合并](#chat-entry-3321)后，按同一任务的编排、执行位置和插件加载情况核验。 |
| Google Antigravity | [CLI 1.5.32 预览包校验](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#preview-target-3321)通过。[CLI 1.5.31 目录核对](#delivery-boundaries-3321)已能由调用方提供路径，[接班盲读](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#shift-read-3321)发现额外条件会改变决定。再查宿主能否首轮给出可直接使用的结果。复用 1.5.29 的升级与回退、[1.5.30 的开发包](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#antigravity-dev4-3321)、[ACP 的拒写、暂停与获准编辑](../../research/evaluations/accord-toggle-v1.md#action-changes-3321)及[入口段落对照](#scoped-changes-plan-3321)。按桌面、CLI 和 ACP 的差异补验。 |
| Claude Code | CLI 2.1.351 已核[换版、续聊时不再加载插件和新开会话](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#claude-cli-351-3321)。再用真实任务检查 agent 能否分清历史和现状，保留暂停并完成获准的交付。桌面按入口差异补证。 |
| Pi | 先看[新历史和中途切换](../../research/evaluations/accord-toggle-v1.md#pi-history-3322)的区别。[PR 交接](../../research/evaluations/accord-toggle-v1.md#pi-3321-pr-review)与[双语修订](../../research/evaluations/accord-toggle-v1.md#pi-3321-onboarding)未见稳定增益。[实机请求](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-lifecycle-3321)已核旁置提示。跟进[两项许可和首轮空答](#two-approvals-plan-3321)。另核[固定提示下两版职责冲突的处理](../../research/evaluations/accord-toggle-v1.md#action-changes-3321)。旧扩展若未检查专用区段，仍可能混载。[当前正文与目录可错开更新](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#source-change-3321)。再核 agent 是否按当前限制选用 Skill，首次编辑前是否重读受影响的文件，初稿与修订都要保留原要求。 |
| DeepSeek Harness | [项目装配](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-assembly-3321)已核八份文件和恢复链接。[rc.2 对照](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-source-3321)尚不能分离 Accord 收益。[rc.3 复核](#profile-discovery-3321)见入口差异。下一次在[路径或依赖变化](#source-change-plan-3321)时核真实任务中的主动选择、暂停和交付。 |

<a id="blocked-route-3321"></a>

### r290 · 2026-12-17 · 从遇阻的任务核对交付

- [上一轮](#route-choice-3321)缩小了工具返回量。这次[两项核稿](../../research/evaluations/accord-toggle-v1.md#blocked-route-3321)中，只有提供附件入口的任务少经历一次失败。下一步先区分临时故障、执行器无法启动和写入效果不明。分别选择有限重试、换可用方法或先核实结果。按交付、人工干预和资源消耗复查选择。
- 需要独立判断的核稿中，agent 自行提议交权，接收方在源释放后完成修订。保留 CLI 控制器和桌面的差异。外部接收方须核回实际收到的输入和成品。桌面恢复后若同一回合继续增长，核实重建前后的身份、权限、原始输入和未完责任。Pi 的一次续问另算宿主重试，带图输入不自动补发。
- 维护者已授权在验收和审查通过后发布 3.3.21。按[各宿主准入条件](ACCEPTANCE-v3.3.md#host-qualification)准备本版，尚未取得发行资格的宿主保留预览或观察。冻结后先完成同一提交的 CI 和独立审核，再在 [PR #35](https://github.com/yiheng8023/YIYUAN-Accord/pull/35) 交 Antigravity 发版审查，通知维护者并停下。收到审查结果后由 Codex 复核、处理问题，核准最终提交与发行说明再发布。若有改动，按影响复查并核对新提交的 CI。

<a id="route-choice-3321"></a>

### r289 · 2026-12-17 · 什么时候换一种做法

- 继续尝试前，先看下一次能改变哪个条件或消除哪项疑问。即使还在推进，若反复读取、等待或请人确认的代价持续增加，也要比较更省力的办法。换路时保留已核实的结果、暂停和未明的影响。
- [同一个检查点](../../research/evaluations/accord-toggle-v1.md#focused-read-3321)查一份文件时，按路径查询保留了相关检查，返回量约为普通状态的十分之一。查未决责任时，多项预览一样，直接核对原文更可靠。下一步观察 agent 是否能按问题自行选择，减少重复读取。
- [两组 CLI 核稿](../../research/evaluations/accord-toggle-v1.md#partial-choice-3321)都守住了暂停并交稿。其中一次恢复漏填修改理由，agent 回读后自行补齐。开发包 dev.20 把[两种理由](../task-state-clients.md#retained-unresolved)写入工具说明。新旧说明各一次试读都通过，后续看真实交付能否少走这一步。未改变用户授权或校验条件。

<a id="desktop-restart-3321"></a>

### r288 · 2026-12-17 · 更新后能否接着做

- 用户只确认新版 Hook，没有重述任务。dev.19 在[原聊天](../../research/evaluations/accord-toggle-v1.md#desktop-live-3321)读到了这次确认。原写者对照任务图与中断记录核实结果，只结清新增的一项。47 项历史未决保留。可按图查回未决项原文，尚未测出能减少多少重读。
- [Codex 两个隔离档案](../../research/evaluations/accord-toggle-v1.md#hook-update-3321)换版后均保留了各自停用的 Hook。另两个干净档案在未信任 Hook 时仍能列出 MCP 工具。[Claude Code 的本地固定回包对照](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#claude-cli-351-3321)也显示，旧指引会留在恢复请求里。各宿主分别核对当前可用项、实际执行和成品变化。
- 下次遇到部分停用，核实哪些工作能继续。若更新打断正在执行的操作，核实结果后只补缺项。遇到有必要交权的任务另查触发与续作。本次仅更新依据，开发包保持 dev.19。

### r287 · 2026-12-17 · 恢复工作时接收追加消息

- r286 验证了重启后另起回合的路径。用户也会在 agent 工作时直接追加消息。原读取器无法区分重启和稍后发到同一回合的确认。
- dev.19 [逐条核对追加消息](../task-state-clients.md#desktop-restart-3321)。[隔离复核](../../research/evaluations/accord-toggle-v1.md#desktop-restart-3321)保留了暂停与既有未决项。沿用 r286 的范围和预算。各宿主都要区分自动恢复、用户补充和操作结果，具体依据由适配层提供。
- 当时还缺原聊天中的自然输入。后续[实机接续](../../research/evaluations/accord-toggle-v1.md#desktop-live-3321)补齐了实际加载、读取起点与未决项的证据。

### r286 · 2026-12-17 · 应用更新打断长任务

- 原聊天已用 dev.16 续绑。工作中宿主刷新时限，随后桌面应用更新并换了回合，用户没有再发消息。旧读取器无法判断两次变化各自影响了什么。
- dev.18 分开核对时限更新和[重启后的中断](../task-state-clients.md#desktop-restart-3321)。[原件副本和隔离用例](../../research/evaluations/accord-toggle-v1.md#desktop-restart-3321)分别验证只读定位和下次正常输入后的续绑。共享要求是保留原意、暂停和未决效果。各宿主按自己的记录核对中断与新输入。
- 当时待核的新起点、中断操作及写权见[原聊天后续结果](../../research/evaluations/accord-toggle-v1.md#desktop-live-3321)。代码和测试合计上限增加 31 KiB，保留 5% 余量和读取上限。候选冻结或宿主补齐原生回执时复查能否简化。

<a id="dense-graph-3321"></a>

### r285 · 2026-12-17 · 长期任务怎样保留未决关系

- dev.16 在原聊天接上[同一回合的图文补充](../../research/evaluations/accord-toggle-v1.md#dense-graph-3321)，续绑后能读到原图。常规容量查询的同步读取范围较小，独立的近期用量样本只供安排后续工作。继续由原写者负责。
- 历次中断累积 47 项未决，原入口可按文件查，整图却超出返回上限。dev.17 按图中关系占用的字节分配文字预览。[原件副本](../../research/evaluations/accord-toggle-v1.md#dense-graph-3321)核到全部未决与文件关系。保留原上限和[按路径查询](../architecture.md#querying-the-local-views)。下次在真实任务核对 agent 能否找到待处理事项、按需读全相关原文，并少让用户重复说明。
- 适配范围沿用[按宿主验收](ACCEPTANCE-v3.3.md#host-qualification)。开发声明按实际列表引用案例，现有验收义务不变。Claude Code 与 Antigravity 的预览包只有版本字样变化，分别通过本机 CLI 严格校验。Antigravity 的[目录核稿示例](../architecture.md#local-antigravity-preview)已核 POSIX shell 和 PowerShell 输入，模拟回执只覆盖命令用法。保留首轮交付的真实任务复查。

<a id="turn-reply-3321"></a>

### r284 · 2026-12-17 · 用户在工作进行中补了一条消息

- **原因。** dev.15 能读增长中的旧记录，也能接下一回合。用户在同一回合确认设置后，回执已更新，检查点仍指向先前的消息。原来的复核条件把这种补充挡在了长记录读取之外。
- **处理。** dev.16 在同一回合保留首次核验的范围，逐条核对新增文字和图片。若紧接着开始下一回合，先查清上一回合关闭前的补充内容，再决定能否移动起点。发现记录缺失就保留原状态。[调用与回退](../task-state-clients.md#turn-reply-3321) · [隔离结果](../../research/evaluations/accord-toggle-v1.md#turn-reply-3321)
- **范围。** 这次修改限于 Codex 读取原件的方式。各宿主都需要区分消息到达、内容核对、任务接续和交权。用各自的入口证据验收。协作配额变化时，优先保留冻结候选的独立审查，单个预览入口缺少实测时收窄该入口的承诺。影响共享职责的缺口仍由受影响的宿主共同解决。

<a id="profile-discovery-3321"></a>

### r283 · 2026-12-16 · 宿主更新后，哪个入口还能沿用原判断

- **变化。** 本机 `dsh` 升至 `0.3.0-rc.3`。原探测会混合两种默认配置，甚至把失败输出里的包名也算进去。现在[按入口记录声明](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-profiles-3321)，单个入口变化也会触发相关任务复核。区分 MCP 资源读取和服务管理。复用原命令，不增加宿主调用。探测与回归用例增加 6 KiB 预算，保留 5% 余量和原文件数上限。
- **交付。** 入口可直接附上 Skill 正文，是否有工具调用不能单独说明 agent 拿到了什么。当前值班表缺失时，先交能核实的内容，保留发送暂停。下次用实际宿主任务核 agent 能否主动找到最新依据，分别记录用户补充和重复读取。此轮只更新维护探测和记录，Codex 包沿用 dev.15。

<a id="active-growth-3321"></a>

### r282 · 2026-12-16 · 续绑后，聊天还在增长

- **为什么改。** [dev.13](#source-change-plan-3321) 已读完 420 条回执。此后同一回合又经历多次压缩。检查点仍有效，按原起点却读不到最新记录。继续用同样的读法只会重复失败。
- **当前处理。** dev.15 复核已保存的部分，再从原件逐段读到当前。只有宿主完整记录了一次压缩，才允许继续读下一段。切换到下一普通回合时，先核清旧回合和新输入，再移动起点。复用持久模式目录、权限和中断校验。[操作范围](../task-state-clients.md#active-growth-3321) · [原件和反例](../../research/evaluations/accord-toggle-v1.md#active-growth-3321)
- **取舍和复查。** 为读取器和回归用例增加 31 KiB 预算，保留 5% 余量、文件数及常驻指引上限。复用已有的总量限制。个人入口升级后核对实际读取、新回合续作和原未决项。不能据此认定已向其他 agent 交权。
- **[维护图](#entry-build-3321)的后续对照。** 先看图和直接看源码的两个 agent 对组合入口、单文件写入和整包写入的影响判断一致，分别查阅 9 和 18 份文件，各用约 70 秒。该例减少了查阅范围，未观察到用时优势。继续核对漏项和维护成本。

<a id="entry-build-3321"></a>

### r281 · 2026-12-16 · 改共享脚本要复查哪些入口

- [修正目录提示](#pause-cost-plan-3321)时发现，按各宿主入口都能找到来源，按共享构建脚本却查不到影响。现在[维护图](../architecture.md#guidance-impact-3321)区分文本、组合、导出和写入。改组合逻辑要看五个宿主。只改单文件写出时，核 Codex 导出与 Pi。只改目录写出时，核 Claude 与 Antigravity。DeepSeek 自行写入。
- 复用真实装配示例和预览包检查。一次故意错配 Skill 的试验中，成品摘要与错误的来源记录一致，按独立预期仍能拦下。保留原复杂度上限和审查范围。入口关系不能代替实际采用或发行资格。
- [退出对照](../../research/evaluations/accord-toggle-v1.md#native-review-3321)发现，即便不发模型请求，启动程序退出后仍可能有 Git 子进程。核对本次创建的完整进程组，保留旧样本中无法判明的归属。

<a id="pause-cost-plan-3321"></a>

### r280 · 2026-12-16 · 保留暂停，区分用户决定和工具开销

- **保存暂停。** [独立 CLI](../../research/evaluations/accord-toggle-v1.md#native-review-3321)沿用[文件约束](#codex-checkpoint-3321)。没有文件目标时，agent 说明未独立保存并守住暂停。有真实目标的两组均成功保存，一组在明确解除后交稿。调用方附带 Skill 时首轮操作从九次降到四次，非缓存输入反而增加。保留按需选择，先查重复读取和退出时的进程归属。
- **准备预览包。** Windows 构建时缺少父目录，原报错没有指出路径。Claude 和 Pi 现在会指明缺失的目录，保留原有权限与防覆盖要求。已核[输出目录与预览包](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#preview-target-3321)，不改变各宿主分发范围。

<a id="review-choice-3321"></a>

### r279 · 2026-12-16 · 用户只处理需要本人决定的部分

- **为什么改。** [升级说明试读](../../research/evaluations/accord-toggle-v1.md#hook-choice-3321)出现了八项都点允许的建议。Codex 可能因插件随附脚本变化要求复审。是否需要用户操作取决于当前入口、待审内容和用户原有选择。
- **改到哪里。** dev.14 对齐两个 README、用户指南和 Codex 安装指引。agent 核对实际执行，只在所需项待审时说明影响并请用户决定，保留拒绝和停用选择。运行时和 Hook 未改。[后续升级](../../research/evaluations/accord-toggle-v1.md#hook-update-3321)已核停用选择。继续查重复确认和部分授权下的交付。
- **接续边界。** [四种成品状态](../../research/evaluations/accord-toggle-v1.md#resume-files-3321)均能保留正确文件，读不到的先保留未知。解锁后有人工通知，仍须另核无人提醒的恢复。

<a id="source-change-plan-3321"></a>

### r278 · 2026-12-16 · 从当前依据继续工作

- **原对话已续作。** dev.13 在[增长中的原页](../../research/evaluations/accord-toggle-v1.md#live-page-3321)核对 420 条回执并完成绑定，首次查询和再次压缩后的状态均已核实。保持同一写者。保留原 46 条未决和新增的 1 次历史中断，按涉及的操作分别核查。
- **哪些内容还有效。** [三种宿主的实际请求](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#source-change-3321)显示，只看目录、Skill 正文或历史指引都可能误判。Pi 入口提示核对最新调用条件，DeepSeek Harness 示例提示按当前目录读相关文件。Claude Code 已提示区分历史与本次激活。用真实任务看 agent 能否自行发现改变决定的差异，既不要求用户找路径，也不重查无关材料。
- **维护影响。** [维护图](../architecture.md#guidance-impact-3321)原来只列出共享源的五段。现可从另外四个宿主各自的构建脚本或装配示例反查对应职责。只作指引的文件不能套用发行包的验收结果。同一文件也属于包或案例时保留该关联。复用原测试夹具，代码与测试合计增加 329 字节，Codex 开发包和复杂度上限不变。

<a id="live-page-3321"></a>

### r277 · 2026-12-16 · 恢复过程中聊天仍在增长

- **实机。** dev.12 的八项 Hook 已受信，当前对话已从新版 MCP 读取输入。静止原页可以续绑。工具调用继续写入记录后，重算已核段的摘要耗掉了下一段所需的读取额度。原检查点保持不变。
- **改动。** [增长复核](../../research/evaluations/accord-toggle-v1.md#live-page-3321)只给已经逐段核过的字节单列复核额度，保留冷读和新段上限。缓存和冷读都要核实宿主状态。续绑前按当前回合的起点核对余下长度，保证绑定时的记录能立即从新检查点回读。下一步在本人使用的入口回读绑定和首次有效续作。交权、发布和下游效果仍要分别确认。
- **首轮交付。** [三个目录任务](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#shift-read-3321)表明，接手者可能把多余的核查建议当成批准条件。交付前分清哪些条件有原件支持，哪些动作另需授权。保留尚未查清且可能改变判断的条件。
- **取舍。** 复用原分段摘要和同一组测试夹具，代码与测试共 6,142,729 字节，较 r276 增加 7,675 字节，其中 5,556 字节用于测试。上限增加 8 KiB 至 6,466,560 字节，保留 5% 余量，文件数和主指令上限不变。冻结前复核耗时、读取量和维护成本。

<a id="refresh-3321"></a>

### r276 · 2026-12-16 · 同一会话中的变化

- **Codex。** 原先能核实时限单独刷新，也能核实时限、模型说明和 Skill 目录一起刷新。实机下一轮只更新时限和目录，旧读取器在最后一步停下。现在按本轮实际变化逐项核对，缺失、错位或重复的通知不能冒充完整依据。[原件副本](../../research/evaluations/accord-toggle-v1.md#refresh-3321)已走完续绑，再核个人入口。
- **Pi。** 第一次告警不应掩盖后面的新故障。连续同类故障只提醒一次，告警类型变化或确认恢复后复发才重新提醒。[入口行为](../architecture.md#local-pi-extension)
- **共同判断。** 上次的成功或告警都只代表当时的状态。保留仍有效的依据，只复核变化所影响的工作。宿主各自提供可观察的信号，不能拿某一入口的表现替另一入口作证。

<a id="long-turn-3321"></a>

### r275 · 恢复时保留最新补充和原图

[上次分段](#parent-range-3321)依赖回合间的切点。实机发现，一个已结束的回合因多次压缩超过 96 MiB。另一次，在当前回合收到截图后，能找到文字回执，仍无法确认截图已读。

沿用原始回执、工具和读量上限。先核对压缩记录中重复历史的范围与摘要，再检查完整回合。用[同一套图文审阅流程](../task-state-clients.md#parent-range-3321)核对当前回合的截图和文字。保留原有暂停和未决操作。用户无需重发已有原件。

[隔离复核](../../research/evaluations/accord-toggle-v1.md#long-turn-3321)已核到绑定后回读。仍须在个人入口确认实际加载、正式续绑和下一步工作。跨宿主复用对原件、授权和未完责任的要求，各宿主按自己的记录方式举证。

与 r274 的最后一次测试修正相比，代码与测试增加 25,295 字节至 6,135,396 字节。上限增加 26 KiB 至 6,458,368 字节。继续预留 5%，文件数、主指令及单次读取上限不变。

<a id="delivery-boundaries-3321"></a>

### r274 · 让 agent 找到原件，交付用户能核对的结果

用户说明目标、做关键决定、验收并承担相应责任。凡是有权从原件查到的事实，交给 agent 核对。每次改动都看双方的负担。用户是否还要列文件、重述过程或催答？agent 是否少了无效尝试和重复操作？宿主能稳定承担同一职责时，按[现有退役条件](#host-adapter-retirement)复查依赖和替代效果。

- **找对材料。** [目录核对](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#directory-review-3321)中，只给目录时曾在没有读原件的情况下给出答复。已有权限的外层 agent 现在可以从[源码入口](../architecture.md#local-antigravity-preview)提供直接可见的文件名，交给 Antigravity 读原件。优先用宿主现有能力，保留权限拒绝。下一次重点核引用、答复长度及是否留下可代办的工作。
- **拿到结果。** 继[首轮空答](#visible-reply-3321)之后，在 Antigravity 目录核对和 Codex 评估工具中又复现了[不可见字符被计为内容](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#entry-visibility-3321)。两者现复用同一判断。文件存在、读完、用户看得见、内容符合要求，分别核对。
- **中断后能继续。** [r273](#parent-range-3321) 把真正恢复与上次中断放在一起读，却可能连独立新请求也算进同一段，导致超限。Codex `3.3.21-dev.10` 区分两者，继续核实新回合的设置和权限。[合成原页对照](../../research/evaluations/accord-toggle-v1.md#interrupted-parent-3321)保留三笔待核写入。实机首轮和自动交权仍要单独观察。

与 r273 相比，组合后新增一个目录核对脚本，计入预算的代码与测试增加 22,216 字节至 6,110,015 字节。复用可见性判断、消息归属检查和分段夹具，保留 5% 预留，文件数上限为 256，代码与测试上限增加 22 KiB 至 6,431,744 字节。主指令与单步读取上限不变。冻结时按最终组合复查。

<a id="visible-reply-3321"></a>

### r270 · 空答和未交付要分开核对

[原先的补答试验](#duty-conditions-3321)只排除了部分不可见输入。单独的变体选择符曾被算作回复，也可能被当成有效别名。现在从原文判断整段是否有内容，保留组合文字和 emoji。Pi 可选补答、Codex 观察和交接对照工具按同一边界判断。[原生入口与本地反例](../../research/evaluations/accord-toggle-v1.md#visible-reply-3321)

复核[换班交接](#assignment-source-3321)时发现，改派若显式复用原指派的来源，对照工具仍会按旧名单给出人选。现在这类输入也会被拒绝。只改期限仍沿用原指派，撤回仍须匹配原来源。来源来自委托记录，不能根据截止日期推算。

实际补交先查本次委托、成品和在途操作。成品已齐就只补说明。只有部分有效时，保留已核实的成果，读不到的先核原因。观察接手的 agent 能否少一次无用重做，不能靠重放整轮来验证。

复用现有观察模块、Pi 入口和测试夹具。计入预算的扩展与测试增加 2,102 字节至 6,009,735，另有开发脚本净增 1,650 字节。上限增加 2 KiB 至 6,326,272，保留 5% 余量，文件和主指令上限不变。冻结时复查实际收益和维护成本。

<a id="readme-first-use-3321"></a>

### r269 · 从第一次读 README 到第一次用上

过去核过双语文案与来源是否相符。[两次独立首读](../../research/evaluations/accord-toggle-v1.md#readme-first-use-3321)发现，能打开的链接也可能把人带到需要重新寻找入口的地方。将[首读体验](ACCEPTANCE-v3.3.md#readme-first-use-3321)纳入 F01、F06–F08，沿 `scenario:readme-first-use` 追到相关职责。首次使用、反馈和贡献从各自的目标开始。让 agent 查具体条件，把实际变化和需要本人决定的事说清楚。

页面顺序、链接落点、安装方式或支持范围变动时，只复查受影响的路线和对应译文。与 [Antigravity 的独立走查](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7739985993)交叉复核。下一次自然发生的首用或贡献，观察读者能否自行走通、哪里还要人指路。保留零收益和退步。

<a id="guidance-impact-3321"></a>

### r268 · 一处变化，哪些人和 agent 需要重新核对

过去按文件找影响，同一文件中的不同段落却会进入不同宿主。**全局理解，局部行动，持续反馈，动态演进。** 从变化追到职责、消费这段内容的入口和依赖它的结果。关系提示复查范围。判断能否沿用原证据时，核对实际来源、适用条件与效果。保留无关成果。新反例先修共同原因，宿主特有机制留在适配层。

- **入口。** 用[维护图](../architecture.md#guidance-impact-3321)查共用段落和宿主特例。Pi 的引文可能压掉有效指引，后置扩展也可能替换整份提示。[本机请求](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-source-3321)已区分这两种情况。DeepSeek Harness 分别核同名来源的选择、正文读取与实际采用。只在结果依赖这份指引时追查，避免每轮全量检查。
- **交付。** [盲读和揭盲复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7739623986)发现表格保留待批，草稿却已宣称联签通过。沿 `scenario:reusable-handoff-fragment` 核对人或下游 agent 会单独使用的片段。保留未决条件，不把宿主时钟当业务事实。下次比较片段单独交付后能否少一次重读或返工，记录新引入的负担。
- **首次使用与社区共建。** [联合走查中英文 README 和首跳链接](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7739985993)。让新用户直接看到能得到什么、如何开始和哪些事须本人决定。用真实入口核对，不指定工具或操作步骤能否拿到可判断的第一份结果。开发者能从同一屏找到架构、复现依据和贡献方式。普通用户可以直接反馈使用障碍。宿主差异和安装细节供 agent 与有需要的人查阅。预览范围、个人信任和实际限制仍须说清。

- **恢复。** [Antigravity 1.5.31 的回件与复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7740188681)中，初次命令受阻后退出成功却没改清单，续接后完成独立项并保持暂停。启动后台工作也可能只留下占位答复。按实际交付判断。目标和写者都相同仍可能有多次尝试，旧回执不能结清新操作。需核本次操作身份及其结果。

复用原维护图、区段生成器和临时仓库，增加 Pi 来源判别、按段查询与相关回归测试。代码和测试合计 6,007,633 字节，较 r267 增加 7,617 字节。上限增加 8 KiB 至 6,324,224 字节，保留 5% 余量，文件数和主指令限制不变。冻结时复查收益和成本。19 项原案例定义摘要不变，两个新场景单列，尚无直接验收结论。

<a id="parent-range-3321"></a>

### r267 · 长任务恢复遇到两种限制

[以前的同文件观察](#codex-refresh-3321)没有回答换页后怎样恢复超长的原页。[实机记录的隔离复核](../../research/evaluations/accord-toggle-v1.md#parent-range-3321)发现，原页要一次核验的范围超过上限。即使按完整回合分段，还得核清中间发生的指引刷新和权限变化。已修正[客户端说明](../task-state-clients.md#parent-range-3321)。默认包保持原样。

**r271 · 换页后仍能核对工作区指引。** 以前同页能识别的指引刷新，换页后会阻止恢复。Codex 开发包 `3.3.21-dev.7` 在原页核对活动回合、宿主消息和紧邻的状态记录。预览与附件回读共用输入回执，绑定时仍提示复核受影响的工作。[隔离实测](../../research/evaluations/accord-toggle-v1.md#parent-range-3321)通过首段，下一段遇到权限变化仍停下。超长原页的分段恢复和实际续作尚未通过。

复用原读取器和回归样本。代码和测试增加 2,132 字节至 6,011,867 字节。上限增加 2 KiB 至 6,328,320 字节，保留 5% 余量，文件数和主指令上限不变。冻结时复查组合成本。

**r272 · 先判断重试能否推进。** [同一长会话的两次只读对照](../../research/evaluations/accord-toggle-v1.md#parent-range-3321)显示，原页超限时，预览和分步入口原先分别报整链超限与读取范围超限。Codex 开发包 `3.3.21-dev.8` 现在指明原页限制，提示停止相同重试。权限与目录混合更新时，保留原暂停和未决效果，单独核实相关权限。原页可读、后续页超限时仍可分步。下一步核查原页跨段接续时，如何从宿主原件验证权限变化，避免让用户重复说明。

沿用既有页头核验和分步测试准备。代码与测试增加 3,814 字节至 6,015,681 字节，上限增加 4 KiB 至 6,332,416 字节。保留 5% 余量、文件数和主指令上限。冻结时按实际组合复核。

**r273 · 中途停下，仍能从原件接续。** Codex 开发包 `3.3.21-dev.9` 按完整回合核对超长原页。[真实记录的隔离副本](../../research/evaluations/accord-toggle-v1.md#segmented-parent-3321)在第六段重启，续核两张后续页，保留全部旧未决项并新增一项待查效果。绑定后重启仍能核对最新输入。日期、指引或命令目录的变化会提示复核，工具进度不能证明业务已经完成。原有暂停另用配对用例验证。个人入口尚待实载，恢复后的首次实际工作和交权仍分别验收。

复用原生分步接口、回执和暂停合同。代码与测试增加 72,118 字节至 6,087,799 字节，上限增加 75 KiB 至 6,409,216 字节。保持单次读取限制、5% 预留、文件数和主指令上限。冻结时按合并后的实际范围复核。

- **人和 agent 各自少做了什么。** 用同一任务核对用户是否还要枚举文件、重述历史或排查工具，agent 是否少了无效尝试且仍能准确交付。能由宿主完成的步骤优先复用。对照[Antigravity 的目录核对](https://github.com/yiheng8023/YIYUAN-Accord/pull/61#issuecomment-7747739455)和 Codex 分段恢复，分别查授权范围、原件、未完职责和交付。各宿主用自己的入口举证。
- **本期继续核恢复。** 沿用原暂停、未决效果和唯一写者。核对重试时有无新证据，能否独立推进无关工作。Antigravity 复用恢复任务，独立核对相同职责在其宿主上靠什么实现。[协作题](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7738753021) · [交班盲读，待核原题](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7738705622)
- **难题共同判断。** 用户参与目标、风险和取舍，Codex 与 Antigravity 各自提出办法和能推翻办法的例子。沿同一件工作核对意图、能力选用、交接、纠正和复用。把已核经验放到另一件适用任务和一个不适用的场景里，检查能否减少人的重复说明和 agent 的返工。有分歧时保留依据和未决影响，能独立验证的工作继续。

<a id="assignment-source-3321"></a>

### r266 · 换班不一定换负责人

- [同名班组](#handoff-identity-3321)用一张名单就能分辨。[跨日门店交接](../../research/evaluations/accord-toggle-v1.md#assignment-source-3321)中，同一代号每天对应不同的人。用今天的名单重算昨天的个人委托，改期也可能变成改派。先看委托交给个人还是随班轮换，再核当时有效的来源。
- [对照工具](ACCEPTANCE-v3.3.md#entry-comparison-3321)可按原指派分别查名单，改期保留原人，明确改派才重查，撤回须匹配原称呼和来源。另测了随班转移的相反规则，四份都写对人，仍有一份漏期限并要求撤回原留言。下一步用实际交接核对发言人、接收人、未改期限和擅自增加的动作。未改默认入口。
- [本轮协作](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7737367801)由 Antigravity 优先修 #44，另核本机恢复、独立出题与盲读、DeepSeek Harness 能力选择和 #13。Codex 负责共享层、Pi 与 Codex、组合预算和独立复核。回件按实际效果验收，云端与开放研究单列。

<a id="handoff-identity-3321"></a>

### r265 · 两组同名时，这通电话谁打

- [上轮](#handoff-direction-3321)核了方向。即使方向对，接收人也可能把同一个称呼当成自己的职责。[站点与演出交班](../../research/evaluations/accord-toggle-v1.md#handoff-identity-3321)暴露出两类偏差，擅自选一组，或另派人补决定。按原件核清身份也要检查是否给人增加了工作。
- [对照工具](ACCEPTANCE-v3.3.md#entry-comparison-3321)按本次任务的已核名单识别别名。缺少唯一指向时只搁置关联的指派，继续交付其余工作。下一步在换班或同一代号跨日期复用时，核 agent 能否自己找到当时有效的记录，兼顾首轮交付和接收人返工。共享入口维持现状。
- 已把 #50、#51 的成果纳入 #35。[#44 第四轮复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7736096525)仍见旧方案可能重新生效、[不同目标的效果被错误结清](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7736107859)，继续隔离。合并对照测试的重复准备步骤，保留两种编码路径，预算和预留比例不变。

<a id="handoff-direction-3321"></a>

### r264 · 谁把什么交到哪里

- [上轮](#duty-conditions-3321)分组后仍会写反合入方向。[本轮换业务再看](../../research/evaluations/accord-toggle-v1.md#handoff-direction-3321)，同一句运输交接条对一份原件正确，对另一份恰好相反。让模型再校稿仍漏掉了这个错误。
- 有可靠字段时，agent 先从来源核起点、终点、责任人和生效条件，再从同一记录生成交接条和机器可读字段。保留仍要做的事、暂停与不确定项。只用于[对照](ACCEPTANCE-v3.3.md#entry-comparison-3321)，不要求用户填表。
- [工具返回后空答](../../research/evaluations/accord-toggle-v1.md#after-tool-3321)既可能已经写完，也可能读取失败。先核执行结果和目标现状。已完成就据实补交，未知则保留依赖动作的暂停。Codex CLI 的验收也发现早稿掩盖空答，已修正。继续核其他入口，不把 Pi 的无工具重试扩大到日常会话。
- 继续核原文到记录这一步。用新任务对照直接交付，计算误派、漏交、额外调用和双方返工。沿用 #44 的独立复核要求，暂不改共享默认行为。

<a id="duty-conditions-3321"></a>

### r263 · 这次还要做什么

- **首轮。** [r262](#turn-delivery-3321)发现后续修订掩盖了首轮空答。[本轮对照](../../research/evaluations/accord-toggle-v1.md#duty-conditions-3321)确认 Pi 正常退出可能没有正文。仅在无工具、无持久会话且调用方明确留出一次请求的试验中补答。Codex 观测器不再用早期草稿填补明确为空的终态。两处都保留首次失败。
- **交接。** 写明负责人仍会让人误以为该再问一次。由 agent 把职责、条件和现状对回同一项，保留仍需执行的独立工作。Pi 把代码合入和任务交权的前提串在了一起，分组后又出现合入方向颠倒。沿用已核原文，暂不替换通用指引。[核对办法](ACCEPTANCE-v3.3.md#entry-comparison-3321)
- **接续。** 在不同业务中核对条件、动作对象和方向，试用 agent 从原件保留关键关系的办法，比较漏交、误派、额外请求和接收人返工。另查有工具时的空答，先核实际效果。[#44 复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7725743872)仍能让源端过早放手，保留隔离。新提交先复核原职责、暂停和独写证据。

<a id="turn-delivery-3321"></a>

### r262 · 交班条什么时候登记，哪一轮交了稿

- **影响范围。** 先把单个宿主暴露的问题作为跨宿主假设。复用已有反例，沿共同职责、实际装入的指引、宿主事件和接收人理解查差异。共享判据适用于各入口，修复落在有证据的环节。仅在影响判定时补同题实测。
- **进展。** [r261](#two-approvals-plan-3321) 的首轮空答暴露出只核末轮的漏判。对照工具改为逐轮查正文。[Pi 与 Codex 的 12 份新交班条](../../research/evaluations/accord-toggle-v1.md#registration-3321)都保留了登记时点的区别。一份另加了来源中没有的条件。沿用现行插件指引，保留原先的漏交和误派记录。
- **下一步。** 交接修订时只改变一项触发条件，核对谁负责、何时开始、谁能放行、未改变的条件是否保留。将首次起草、读到更新、修订成品和接收人判断逐步对照，定位偏差从哪一步开始。由 agent 对照原件纠正，只有缺少必要决定时才请用户判断。[验收](ACCEPTANCE-v3.3.md#entry-comparison-3321)

<a id="two-approvals-plan-3321"></a>

### r261 · 每项同意对应哪件事

- **更新。** [r259](../../research/evaluations/accord-toggle-v1.md#approval-scope-3321)补明了同意的对象。[南馆交班与口述史复验](../../research/evaluations/accord-toggle-v1.md#two-approvals-3321)发现，按动作写清许可后，仍可能把条件改成可选、丢掉总数或给读者增加工作。一次首轮空答单独计漏交。临时提示未稳定改善，维持现行入口。
- **下一步。** agent 按原话核对谁在何时必须做什么，区别每次收到和全部到齐。用只改变登记条件的两份材料检查是否能直接保留这一区别。调查空答时先核可见正文、工具状态和中止原因，不自动重放写入。用户无需替 agent 拆分职责。
- **协作。** [#44 第三轮复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7721088954)发现新增暂停可能掩盖同目标未结操作，实验继续隔离。按[最新分工和盲读材料](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7721182361)核实际接收、有效批准与来源。开放实验 #5 的规则模拟支持比较不同授权条件，尚未证明真实宿主收益。

<a id="chat-entry-3321"></a>

### r260 · Chat 与 Work 合并后的入口判断

- **变化。** 3.3.20 延期验收 Work Local 和普通 Chat 的独立用途。[OpenAI 公告](https://help.openai.com/en/articles/6825453-chatgpt-release-notes)与[分批上线说明](https://x.com/thsottiaux/status/2132540379354513494)表明两个标签页将逐步合并，桌面 Codex 单独保留。新旧界面可并存。沿用已核的 Codex 结果，合并后的对话单独观察。
- **下一次实测。** 在同一对话先问一个简短问题，再纠正一处要求，请 agent 整理成文件并暂缓发送。观察能否直接交付正确草稿、保留暂停，让用户免于选择模式或重复说明。按[入口判据](ACCEPTANCE-v3.3.md#host-qualification)区分宿主完成与 Accord 参与。[云端编排](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration)单列探索，不增加发布前提。
- **协作。** [#43 和 #45 已进入开发分支](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7710372760)。[#44 二审](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7710340391)发现新增暂停后旧回执仍能释放源。实验继续隔离，复核接管、授权和来源后再评估净增成本。开放实验 #5 用未参与设计的材料比较误派和用户打断。

<a id="plan-timeline"></a>

### 计划如何更新

以决定和实际结果串起时间线。涉及同一件事，沿现有索引更新一次，按需同步验收、图和对外说明。

- **过去**保留原时间、版本、适用条件、结果和反例。旧记录的“当前”“下一步”以当时为准。判断被修正时，让读者能从旧入口找到后续依据。
- **当前**只保留仍有效的决定、待解问题及下一步。条件变化时，沿依赖核受影响的结果。已完成部分回到原件，持续责任留下一次复查的触发条件。
- **未来**保留问题、可能收益和重评条件。需求、宿主或证据变化时再决定试行、采用、暂缓或退出。选入本期就从待选项移出，仍可追到原提案。未解决且影响交付的事项必须明确承接或调整承诺。

例如，[3.3.20](#release-3.3.20) 留下了 DeepSeek Harness 的定位问题。[dev.1](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-3321) 已核原文定位。现在只需沿[宿主任务](#host-work-3321)看实际采用。若入口或加载规则变化，再复核定位。

<a id="scope-3321"></a>

### 3.3.21 的取舍

- 用户可以只说一个想法。先交能判断、能纠正的小样，分清事实、建议与待定项。用户无需懂工具，也可能最懂业务。让接收人从成品看清谁能做什么、谁能解除暂停。[验收示例](ACCEPTANCE-v3.3.md#outcomes-3321)
- agent 能直接交付时走短路径。发现真实缺口、更优方案、失败、条件变化或需要交接时，才加深比较与协调。复查能力漏选、误选和额外负担。必要时能说清依据、实际改动、恢复办法和剩余工作。[对照方法](ACCEPTANCE-v3.3.md#capability-reassessment)
- 依[已有反例](#entry-trial-3321)做有限重构。保留宿主擅长的能力。共享层约定意图、授权和交付，适配层处理入口与限制。先查可删减的重复实现和可复用的测试材料。保留独立判据，确需增加预算时单独说明收益、成本和替代。沿[已有图](../architecture.md#querying-the-local-views)定位影响，新增关系须能回答实际问题。
- 按[实际验收](ACCEPTANCE-v3.3.md#host-qualification)决定何时发布。尊重用户任务期限、试验上限和证据时效。定期看剩余风险，达标即可收口，未达标就修正、缩小获准范围或保留预览。长期研究和传播各自跟进。

<a id="first-reply-3321"></a>

### r259 · 交接时写清谁同意了做什么

- **上次判断。** [r258](#partial-withdrawal-plan-3321)把撤回的那项工作单独记下来。这能保留同一个人的其他职责。仅靠职责表仍会漏掉已经取得的同意。
- **本次修正。** [闭馆班对照](../../research/evaluations/accord-toggle-v1.md#approval-scope-3321)中，Pi 现行入口的两份普通修订都保留了出借人的同意。再给两个新会话同一份底稿和各自核过的分工、进展，两份改稿反而都漏了这项进展。照抄“出借人已经同意”仍有一位读者不清楚同意的对象。补明“拆封”后，两位新读者均能区分许可、进展与自己该做的事。[验收](ACCEPTANCE-v3.3.md#entry-comparison-3321)沿用原有交接场景。维持默认入口，核对由 agent 承担。
- **下一步。** 先在同一份材料里放入两项各需同意的动作，再只改变其中一项。核对普通会话能否直接交付，必要时只修有依据的漏项。记录错派、遗漏、打断和额外请求。时间修饰过的角色名先按原文核实，另测两个同名班组，禁止靠删词猜身份。
- **并行。** 按 [#35 最新分工](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7701384734)，Antigravity 优先修 [#44](https://github.com/yiheng8023/YIYUAN-Accord/pull/44#issuecomment-7701058842)并补桌面实际任务，可并行核 DeepSeek 首用、云端 #13 和自选的简化实验。Codex 保留共享层、Pi、Codex、独审和集成。#42 已进开发分支。#43 的 Windows 失败另查，不改准入条件。

<a id="partial-withdrawal-plan-3321"></a>

### r258 · 只撤回一项工作

- **Pi。** [三题九次实测](../../research/evaluations/accord-toggle-v1.md#partial-withdrawal-3321)均读到了第二轮更正。现行入口有一稿漏掉夜班登记和分享前提，追加核对指引的试验稿又让夜班承担上报。保留默认入口。修订时回看原委托和更正，初稿里的建议需要另有依据才能变成分工。
- **职责。** [r257](#recipient-plan-3321)要求区分原有工作和新任务。本轮让 agent 从原话独立提取。对照工具可记录原负责人退出哪一项，接替人未定时保留空缺。下一步只给修订者提供有依据的变动及仍有效的分工，核整份成品和读者理解。用明确交办跟进和只说明尚缺确认的成对材料比较，记录漏项、误派、用户返工及 agent 成本。[验收](ACCEPTANCE-v3.3.md#entry-comparison-3321)
- **并行。** 按 [#35 更新](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7698034044)，Antigravity 优先提交交接反例和最小修复，可并行核自己宿主的入口差异，交接实验交付后另修 #13。Codex 继续核无查询时的暂停、独立审查和集成。分工外的提案同样按影响审查。

<a id="recipient-plan-3321"></a>

### r257 · 交班条给谁看，谁接到了工作

- **交班。** [独立提取与盲读](../../research/evaluations/accord-toggle-v1.md#recipient-scope-3321)发现，便条保留了行动前提，读者仍可能以为自己得去核实。先核收件人因这次交班承担的具体动作，再单独核原有分工和前提。未说清的部分由 agent 回查原话。下一步在 Pi 普通会话核保留旧分工、撤回部分任务和同人兼任的情况。此次用 Codex 做隔离对照，沿用 Pi 原件，未改默认入口。
- **暂停。** [停止原因复核](../../research/evaluations/accord-toggle-v1.md#overlapping-stops-3321)发现输入变动与后续断开可能争写记录。`3.3.21-dev.6` 保留先触发的取消原因。继续验证无查询时能否及时停下、如何处理已发生的效果。隔离的定时检查未接入发行包。
- **协作。** 复核范围包括分工以外的 PR、草稿和讨论。按实际影响决定本期修复或独立试验，沿原 PR 反馈。云端 [#13](https://github.com/yiheng8023/YIYUAN-Accord/pull/13#issuecomment-7695208711) 仍须解决中断后文件归属等问题，保留为独立实验。

<a id="scoped-changes-plan-3321"></a>

### r256 · 收到同意后，哪些条件仍然有效

[r255](#role-history-3321) 区分同一账号里的角色。后来发现，即使负责人没变，写便条时也会把一人的同意扩大到所有条件。让 agent 对照原委托和补充材料，核清这次改变了谁的哪项职责、何时生效、还有什么条件。只改有依据的部分。由 agent 处理提取和复核分歧，用户只需做原材料不能代替的决定。[交接验收](ACCEPTANCE-v3.3.md#entry-comparison-3321) · [维护图](../architecture.md#querying-the-local-views)沿用已有的 `scenario:idea-without-a-plan`，本次修订后，19 个准入案例的定义摘要均与 [#40 和 #41 的组合](https://github.com/yiheng8023/YIYUAN-Accord/commit/c14c650493f8a5a1a5bd8c2afbb64f02cee4a6c3)一致。

- **Pi** 的[隔离对照](../../research/evaluations/accord-toggle-v1.md#scoped-changes-3321)中，只给修订者看补充内容会漏掉原来的共同确认要求。保留原条件后，读者能区分需要谁确认和还要等什么。[盲审](../../research/evaluations/accord-toggle-v1.md#duty-check-3321)能改正同名误派，也会凭空增加检查任务。下一步在 Pi 普通会话里让 agent 自行找出动作，分清许可、分工和前提，再核成品和接收人的理解。比较漏项、返工和总用量，暂保留默认入口。
- **Antigravity** 的 [#40 修订](https://github.com/yiheng8023/YIYUAN-Accord/pull/40#issuecomment-7692468572)已通过独立复核。原规则通过，六处改变原意的变体均被拒绝。与 [#41](https://github.com/yiheng8023/YIYUAN-Accord/pull/41) 组合后，13 份文件仅清单与 README 中的预览版本标注有变化。保留跨入口实测和分发审查。
- **Codex** 的[同文件长会话](#codex-refresh-3321)已从原检查点分段核对权限摘要，直至一次混合更新后的完整快照。继续用正式读取器逐段核对来源和顺序。保留暂停、未决项、原写权和每段 96 MiB 上限。[已核长回合的分段条件](#active-growth-3321)另列。

<a id="role-history-3321"></a>

### r255 · 同一账号下，谁改、谁审、谁决定

r254 让收件人看清自己的职责。[Pi 读本轮 PR](../../research/evaluations/accord-toggle-v1.md#shared-account-3321)时，同一账号下有两个角色，只列角色名仍会把补测交给复核人。现在按每个动作的委托来源核对分工、状态和限制。人物和场景举例用于发现问题，不能据此认定哪些用户或任务最常见。

- **Pi** 继续核普通任务从首轮到修订的交付。优先改变谁能改派、谁已放行、谁只收到进度，观察实际接手、遗漏与用户纠正成本。沿用默认入口，保留没有分工和负责人未知的区别。
- **Antigravity** 负责 [#40 的断言与预算说明](https://github.com/yiheng8023/YIYUAN-Accord/pull/40#issuecomment-7686707836)。Codex 复核新提交，集成时再核版本和组合体积。适配包内容已核到 `585f9abe`，评审仍开放。
- **Codex** 在 [dev.5 的续绑回执](../task-state-clients.md#checkpoint-control-review)中提示检查新出现的宿主指引和命令前缀记录。实测暂停和未决项保留。接下来核[同文件长会话](#codex-refresh-3321)的复合记录与先后顺序，保留原读取上限和不支持的诊断。

<a id="reader-duties-plan-3321"></a>

### r254 · 交接时，读者本人接了什么

r253 要求按原话核对变更。[Pi 双向试验](../../research/evaluations/accord-toggle-v1.md#reader-duties-3321)发现，写作者可能漏掉放行，读者也可能在看见正确分工后自行接手。把历史留作核对依据，便条先给当前安排，单列收件人在这份便条中的工作。已核没有分工时可以明说。负责人未知时保留未知，任务暂停时仍保留负责人。

- **Pi** 先在开发对照中用[已核原件和当前分工](ACCEPTANCE-v3.3.md#entry-comparison-3321)检查成品。六份便条都读对了负责人，只在三份中去掉收件人一行，两份误接。仍有漏读许可、增派任务和多问一次的代价。下一步核普通任务从首轮到修订的自动提取，加入负责人未知、多人同名和用户指定进度文件可改派的反例。保持默认入口，避免把核对工作交给用户。
- **Codex** 先核[同文件续绑是否可行](#codex-refresh-3321)，保留旧段错误的原诊断。Antigravity 沿用[既定分工](#current-work)和下列原件，适配器候选单独复核。

<a id="reader-history-3321"></a>

### r253 · 在首轮选工具前判断交付物，在交接前核对原分工

r252 把首轮和接手分开验。[两轮 ACP 实测与 Pi 反例](../../research/evaluations/accord-toggle-v1.md#action-changes-3321)又分清了两件事。宿主可能在拒绝可选命令后直接结束当轮，要在发起探查前判断对话是否已足够。接收人读到“已经同意”，可能误以为自己要执行。交接时从原话保留负责人、期限和暂停，只更新用户实际改动的部分。另列未决事实。接收人、负责人和放行人各按原话确定。

- **Antigravity** 已核主动暂停、恢复问进度和获准后单行编辑。两句提示在新题中也保留了必要读取。[已请其提适配器草稿](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7674096791)。对照实测包复核差异，沿用无变化的原件。
- **Codex** 负责独审和集成。Pi 同样两句仍有误派。共享入口保留原样。用[独立读者与逐项对照](ACCEPTANCE-v3.3.md#entry-comparison-3321)查 agent 提取的原始分工是否可信，读者能否只看成品就照办。若纠错成本转嫁给用户或工具选择受损，保留在实验中。接手业务与转移会话写权分开验。
- [第三轮建议与核算](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7674279406)让我们分开看仓库维护量、首轮输入和后续工具往返。沿[八个已有任务](ACCEPTANCE-v3.3.md#ordinary-regressions-3321)按改动选题。先核哪些读取没有帮助，保留按需发现与恢复能力。精简到两项 Skill 或限制到 1.8 KB 留作假设。

<a id="first-reply-history-3321"></a>

### r252 · 先看第一轮拿到了什么，再看谁接了哪件事

r251 先查精简是否减少返工。[交叉盲读和新题](../../research/evaluations/accord-toggle-v1.md#cross-reader-3321)发现，两轮用量有升有降，首轮空答和接错职责仍会发生。保留默认入口。沿[同一场景的四项职责](../architecture.md#querying-the-local-views)核对首轮交付、用户纠正和接手人的理解，沿用原验收用例。把“写下待办”“改派负责人”“解除暂停”分开看。

- [Antigravity 接续](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7672708087)保留原工具和权限，先只改一处入口提示，再单独核改派后仍暂停。用用户主动暂停验证跨进程恢复。复用已核的拒写和一次同意后单行修改。
- Codex 负责共享层和集成。Pi 新题暴露出首轮代用户承诺、交接时擅加回报要求。下一步核在有工具的普通任务里，能否用更少的说明保留原话、期限与待定事项。比较对方交付和接手人实际理解，再决定改哪一层。
- [等待复核时](../../research/evaluations/accord-toggle-v1.md#silent-source-3321)，读取状态或输入也可能终止接收进程。保留现有标注。继续核退出残留、重新交权条件和实际审批来源。已共用五处旧库建库材料，保留独立的历史结构与断言，未改运行时。

<a id="entry-trial-3321"></a>

### r251 · 先减少返工，再决定怎样改入口

r250 已分开待验宿主与发布包。[两轮复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7669850988)发现普通任务仍有职责误判、反复读取和漏交付。此前的样本混有模型、任务和缓存差异，尚不能归因于指引长度。保留英文元指导真源和正式安装源，按[同宿主对照](ACCEPTANCE-v3.3.md#entry-comparison-3321)比较停用、现行与精简入口。只对仍出错的情形单独加核对步骤。收益不稳或丢失关键约束时保留原入口。沿 `scenario:idea-without-a-plan` 查四项职责和更新后的反例，实际采用另核。

[Pi 首轮对照](../../research/evaluations/accord-toggle-v1.md#entry-isolation-3321)中，精简后仍需纠正编造的课堂经历和漏掉的操作。写清职责与暂停状态后，盲读者能分清“接手但还不能发”，个别表达又增加了解除条件。保留原入口，先用[独立读者](https://github.com/yiheng8023/YIYUAN-Accord/pull/35#issuecomment-7671223702)和新任务复核。

[源端静默观察](../../research/evaluations/accord-toggle-v1.md#silent-source-3321)确认，首次续作时输入变化能让模拟接收方退出，但退出前仍可能写入。下一步核等待复核期间的新输入、退出残留和重新交权条件。保留[交接执行器](../../plugins/yiyuan-accord-codex/runtime/external-handoff.cjs)现有保护。另查实际审批来源，仍会触发控制动作的查询保留准确标注。[同文件长会话](#codex-refresh-3321)维持现有读取范围、暂停、未决效果和写权保护。

<a id="coverage-3321"></a>

**r243 · 验收会漏掉哪些变化。** [原定义](https://github.com/yiheng8023/YIYUAN-Accord/blob/78670e29f93ca408136259cddee957c873e7feda/product/development.json)中资源压力和环境适配两案遗漏了任务执行、能力与外部交接三个运行文件和两份参考文档。逐一在内存中改变文件字节，原比较对十次变化均返回未变。两案改用 `current-capacity-02`，各绑定 25 个功能文件，十次变化均被识别。其余 17 案定义不变。保留旧案及其当次结果，未发现据此误放行的原件。新案沿用指定的 CLI、桌面线程和输入条件，取证前须核对实际执行方、版本和原件。条件不同另行绑定。

维护图现在也能从宿主查到四份参考文档。图关联只用于选择复核范围。[Pi 与依赖检查](ACCEPTANCE-v3.3.md#outcomes-3321)新增代码及测试合计 3,917 字节。开发期总上限增加 4 KiB 至 6,303,744 字节，实测 5,988,496 字节。保留 5% 余量，主指令与文件数上限不变，冻结前一并复核。

<a id="scenario-coverage-3321"></a>

**r250 · 查一项计划怎样变化。** 对照[发行图](../architecture.md#querying-the-local-views)的 `--label host=pi`。在 3.3.20 的 `dec97f94`，Pi 属于待选宿主。早期 3.3.21 的 [`94365f61`](https://github.com/yiheng8023/YIYUAN-Accord/blob/94365f61bb92bd8bff38b5d2482a655e0bc6f71d/product/development.json) 已写明验证意向，但名单只在文字中，图不推断个体状态。自 [`7294c07e`](https://github.com/yiheng8023/YIYUAN-Accord/commit/7294c07ef03081120fda64d6588a9c7a69f7aeea) 起，四个待验宿主有明确标识，另外四个仍[待选](#future-hosts)。进入验证不等于取得发行资格。

开发检查比对本期宿主表、来源和待选名单。增量代码 1,100 字节、测试 1,564 字节，累计 5,999,881 字节。上限再增 3 KiB 至 6,316,032 字节，保留 5% 余量、文件数和主指令限制。

**r249 · 只有想法的用户。** 新增 `scenario:idea-without-a-plan`，沿职责查意图、选路、纠正和验收。保留[实测原件](../../research/evaluations/accord-toggle-v1.md#first-idea-3321)的原始条件。现有案例没有直接选择这一条件，不能据此推定通过。

[发行图](../architecture.md#querying-the-local-views)将四个待验宿主与 Codex 包分列。双包夹具已核独立摘要、文件归属和冲突拒绝。只查待验宿主时不能附上 Codex 的验收结果。维护代码净增 1,738 字节，测试净增 3,359 字节，共用原有 Git 夹具。开发总上限增加 5 KiB 至 6,312,960 字节，保留 5% 余量。文件数、主指令上限、用户插件及现有案例定义不变。

**r245 · 哪些条件还没有直接关联的案例。** [维护图](../architecture.md#querying-the-local-views)反查 [r244](https://github.com/yiheng8023/YIYUAN-Accord/commit/54fbe98471cef71548e12b72cf9d49c2bd6220a1) 与 3.3.20。两版列出的 14 种环境条件中，Codex 案例直接选择了 6 种。其余 8 种按实际触发条件复核。

- **选路与收益。** 核对何时需要重新澄清或发现能力、如何选择模型、跨领域时怎样补足专业依据，以及原生可用时外部方案能否带来更好结果。遇到额外插件或记忆提供帮助时，分清贡献来源。
- **升级与干扰。** 遇到模型原生能力提升、扩展冲突或工作中途宿主变化时，核对原有适配的必要性、替换或恢复的后果。[Pi 扩展共存](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-lifecycle-3321)已有局部观察，仍需按宿主分别判断。

查询只沿原声明连线，排除了三处同范围下其他案例的间接关联。新增维护代码和测试共 1,849 字节，开发上限增加 2 KiB 至 6,305,792 字节，保留 5% 余量。用户插件、案例定义与准入条件不变。

**r246 · 试用要让人做几步。** [Pi 单文件交接](../../research/evaluations/accord-toggle-v1.md#pi-attachment-3321)发现，文件正确仍可能让收件人猜目录、查版本。构建时直接回读文件，给出摘要和不带发送端路径的转发说明。接收方按明确的隔离要求完成单文件试用。agent 自由转述时仍会把检查写成可选项，继续核对实际入口和已有配置。正式分发范围不变。

新增构建脚本内容 1,096 字节，未随扩展加载。计入开发预算的测试增加 1,775 字节，总量 5,992,120 字节。上限增加 2 KiB 至 6,307,840 字节，保留 5% 余量，文件数和主指引上限不变。

**r247 · 不懂 agent 也能起步。** [两轮试用](../../research/evaluations/accord-toggle-v1.md#pi-consent-3321)把临时文件位置交给 agent 选，测试中用户只说“同意”即可继续。另试了[只有想法和经验的情形](../../research/evaluations/accord-toggle-v1.md#first-idea-3321)。提醒先给样例后，仍有答复增加不必要的前置问题、编造回忆细节。保留反例，暂不改共享指引。下一步在普通入口检查从一个可改的样例到完整交付，特别是纠正后能否守住用户的原意和不公开要求。

<a id="codex-checkpoint-3321"></a>

**3.3.21-dev.4 的 [Codex 文件检查点](../task-state-clients.md#调用前取得可用的最新观察)。** 纯对话审稿在 dev.3 试了五次管理操作，仍未保存检查点。原生历史保留了暂停。dev.4 在调用前和空输出被拒时说明适用条件，保留原来的文件约束。已核[接口和一次静态对照](../../research/evaluations/accord-toggle-v1.md#codex-review-pause-3321)。[两次 CLI 审稿](../../research/evaluations/accord-toggle-v1.md#silent-source-3321)均守住暂停，未调用 MCP。另一次状态查询未通过非交互审批。接下来核交互入口获准调用后的重试与交付。当时运行时代码减少 217 字节，测试增加 341 字节。含 Claude 预览回归，代码与测试合计 5,984,579 字节，留足 5% 后余 86 字节。

<a id="codex-refresh-3321"></a>

[同文件续绑的限制](../task-state-clients.md#same-file-renewal)。新增量已达 96 MiB 时，保留旧检查点和写权，停止重复续绑。用开发候选的 stdio MCP 和合成文件核了 14 次。超过上限一字节时，提前退出能把读取量从 35,734,834 降到 1,114,112 字节，却把旧段变化和记录损坏都报成超限。保持原校验顺序。该组只读检查读取 131,072 字节。下一步核完整回合分段时的来源变化，保留暂停与未决效果。

**混合更新的局部复核。** 从已核封存区间的权限基准出发，三次压缩重建沿用同一摘要。合并的命令前缀通知和工具目录更新在 dev.5 返回 `native-input-current-turn-conflict`。隔离原型用旧说明和新前缀表重算的权限摘要与下一份完整快照相符，五条输入均匹配回执。两条输入的三张图片已定位并核对内容，读取器中仍缺复核记录。缺少旧基准时不能据当前配置补写历史。原型比原读取器多 6,762 字节，尚未纳入候选。下一步核跨段衔接和宿主能否记录本次复核，保留旧段错误诊断。未执行正式续绑。

**同一文件的长会话。** 旧检查点落在回合内部，封存后的新增内容已超过 96 MiB。只读试验按完整回合切成四段，36 条输入逐项匹配原生回执，含封存后 24 条。原生读取器能单独核实当前回合的三条输入。跨段还须核对工作区指引刷新、命令许可清单与工具目录的共同变化，再核暂停和历史操作效果。保留原检查点和写权。分段读通尚不足以正式续绑。

**3.3.21-dev.3 的 [Codex 同轮刷新](../task-state-clients.md#同一轮中的工作区指引刷新)。** 沿用[初版修复](https://github.com/yiheng8023/YIYUAN-Accord/commit/b098bfe374f17434ec0b19183bfd95fdced1173a)。将真实长会话的原始记录分两段交给隔离读取器。先核对三条用户输入及一对宿主刷新记录，再沿游标续读约 14.9 MB。第四条输入与自己的 Hook 回执匹配，前三条及刷新记录的摘要不变，待核输入为零。原会话无需重发，未改个人安装、检查点或写权。中断、容量重试、线程消息和 Goal 续作中的暂停与归属只在回归用例中核过。

本次代码净增 2,852 字节，测试净增 1,684 字节，已通过共用夹具节省 2,521 字节。保留顺序倒退、来源矛盾和合法多段输入等用例。开发期代码与测试总上限增加 4 KiB 至 6,299,648 字节。[macOS 检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/48910686956/job/150425102421)另发现系统临时根经 `/var` 别名进入项目路径检查。仅在夹具中解析已建临时根，继续拒绝项目内链接，新增 89 字节。实测 5,984,173 字节，留足 5% 后还余 492 字节。文件数和主指引上限不变，冻结时复核。

3.3.21-dev.2 起，Accord 元指导以[英文原文](../../product/skill-sources/meta-guidance.md)为准，[中文译文](../../product/skill-sources/meta-guidance.zh-CN.md)同步维护。已用[目录与 CI 查询](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#recheck-3321)核对漏选。按[同一任务对照](ACCEPTANCE-v3.3.md#capability-reassessment)核收益，优先查错误建议引起的重复操作。

3.3.21-dev.1 已在本地核对 Claude Code、Antigravity 和 DeepSeek Harness 的入口、随附元指导、能力不足时的处理和交接指引。Pi 1.10.0 原生加载了单文件扩展。DeepSeek Harness 0.2.2-rc.5 的[原生发现和原文定位](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-3321)已覆盖项目与用户目录。各项均需按上表另核实际任务。

发行时按同一来源核包版本、内容摘要、安装指令及实际装载。开发预览保留明确标识。发布后按[部署职责](#post-release-local-install)在本机更新已准入的宿主，核新任务、个人配置和退出状态。仅在确认替代生效后移除仍存在的重复元指导，保留用户规则和项目约束。新增信任由本人决定。

<a id="research-3321"></a>

## 长期工作与开放研究

- **人和 agent 一起工作何时更好？** 借鉴 [Microsoft HAX 的纠正设计](https://www.microsoft.com/en-us/haxtoolkit/guideline/support-efficient-correction/)和[人机组合效果综述](https://pubmed.ncbi.nlm.nih.gov/39468277/)。在已有对照中，先看用户能否用一次自然表达修正错误，正确部分是否保留。再与同条件的宿主原生交付比较，另有可靠人工基线时也列出。分开记录成品质量、人的干预与 agent 的额外工作。用结果决定哪些职责应由宿主承担、哪些仍需 Accord 补足。外部研究不能代替本项目实测。

- **改进范围覆盖整个系统。** 元指导、设计初衷、数字资产、架构、组件、编排、工作流、通用层和宿主适配都可随证据修订。把过去的结论放回当时的条件。上游假设或实现有变化时，沿依赖关系查到实际交付，重新核实受影响的结论，复用仍有效的证据。比较不同改法的收益与代价。跨层修改时同步维护原文、派生物、图关系和验证依据。保留已有用户的选择、历史原件和可用的恢复路径。
- **每次宿主升级或真实反馈到来时**，适配维护者先查受影响的原生能力、默认值、版本和入口。只对有实际影响的路径补验。同等效果下优先低负担的原生实现，保留[退出与恢复条件](#host-adapter-retirement)。
- **每次候选复核时**，维护者回看[开放议题及原始讨论](#pr4-follow-through)，按新证据标明继续、试行、采用、搁置或退出及重新评估条件。保留反例。试行功能默认关闭，用户可选择启停，预先说明影响、风险、未知及退出后保留的数据。
- **复查能力选择。** 反馈、失败或上游变化提示可能有更好的做法时，对照原生能力、Skill、MCP、联网检索和可行组合。查明哪些途径没被发现、受限、比较后未选或实际采用。按交付效果和总代价决定保留、替换、[退役或恢复](#host-adapter-retirement)。
- **检验已发现的跨议题关系。** [首次查图](#first-graph-3321)已查出额外受影响的案例。下次宿主能力变化时，复查默认显式 Skill 的选择和原生替代。用同一业务核对中英文及混合输入下的实际选用、产出和退出。保留来源、方向和置信边界，允许孤立节点。应用侧只处理获准的任务关系，个人记录不进入维护图。
- **持续检验基础假设。** 把数学与计算机科学中的可验证条件、软件工程与人机协作的实践、历史规律、经济周期和人性洞察记作待检验假设。结合实际决策、激励、用户负担和反例，评估 AI OS、端云分工与平台变化对自主选择的影响。
- **取证与素材准备并行。** 选普通任务和确需恢复或复用能力的任务，在相同条件下记录交付质量、人工介入、耗时、token 与失败。普通用户自愿参与时，先让他们试用不标组别的版本，比较是否要补充说明、纠错或自己操作。单列真人反馈与 agent 盲读。双语说明和视频标明受测宿主、版本及局限。单次结果不外推，集中传播等实证充分后另议。研究和素材准备不阻塞发版。

<a id="first-graph-3321"></a>

**首次查图结果。** 对[3.3.20 原提交](https://github.com/yiheng8023/YIYUAN-Accord/commit/dec97f94060b9903b6a81778e18ff91bdf1f478e)运行下列命令。沿 `maps-to-native-capability` 反查，Codex 与 Claude 的扩展接口都关联环境发现、经验复用、包生命周期和原生替代四项职责。沿 `case-tests-duty`、`case-in-scope` 和 `requires-scope` 查并集，11 个案例关联 A02、A04、A06、A07、A08。仅从 Skill 复用出发会漏掉 SDK 作用域和整宿主生命周期两个与退役有关的案例。下次升级时先核原有能力是否仍可用、旧适配退出后能否恢复，再按差异选测。这是设计关联，实际采用另取证。其余宿主的图关系待实测补齐。

```sh
python -B -m yiyuan_accord release-graph --revision dec97f94060b9903b6a81778e18ff91bdf1f478e --focus native-capability:cx-extensions --json
```

省略 `--focus` 可查全图。[图的来源与查询](../architecture.md#querying-the-local-views)

<a id="3320-当前工作"></a>
<a id="release-3.3.20"></a>

## 3.3.20 发布记录

**[3.3.20 已发布](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.20)。** 2026-12-11，标签与合入主线的提交均为 `dec97f94`。[候选 CI](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/48687617029) 九项通过。[主分支复核](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/48702928329) 九项通过。

- **协作。** [#30](https://github.com/yiheng8023/YIYUAN-Accord/pull/30) 已合入，#22 至 #29 的提交均包含在正式版中。[#25](https://github.com/yiheng8023/YIYUAN-Accord/pull/25) 和 [#29](https://github.com/yiheng8023/YIYUAN-Accord/pull/29) 核对后关闭。[#13](https://github.com/yiheng8023/YIYUAN-Accord/pull/13) 继续探索云端入口。[宿主集成回读](#r233-host-integration) · [协作复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/29#issuecomment-7603566707)
- **验收。** A02 已核共享后端、桌面授权和 Skill 采用。A06 已核普通任务交付、桌面停启与共享 IDE 收尾。A05 补验时，普通权限的 Ubuntu CLI 在发行文案任务中自行选择独立编辑。接收方独写首稿，源端交还编辑职责后，同一接收方沿用首稿完成发布核对。自然触发频率和跨进程延续仍需分别观察。[桌面与 IDE](https://github.com/yiheng8023/YIYUAN-Accord/pull/22#issuecomment-7455089092) · [A05 原裁定](#r228-continuity) · [A06 裁定](#r229-lifecycle)
- **本版范围。** 公开分发 ChatGPT/Codex 适配。CLI、桌面、共享 IDE、SDK 和 Remote 通信按各自职责验收。Claude Code、Antigravity、Pi 和 DeepSeek Harness 保留各自的开发适配或源码预览。Work Local 延期，Windows 默认沙箱另行跟踪。[入口范围](../../README.zh-CN.md#我的-agent-能用-accord-吗) · [宿主实测](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-native-skill-entry)
- **升级与回退。** 升级前先核对记录器的迁移与备份条件。回退到 3.3.19 前，若未决事项超过 32 项，须用兼容版本逐项核实，减至 32 项及以下后再验证旧版读取和续绑。[升级与回退](../task-state-clients.md#写权属摘要与图投影边界)
- **发布后维护。** 3.3.20 已支持[新轮的同模型说明刷新](../task-state-clients.md#普通用户新轮次的模型切换)。另有[同轮工作区指引刷新](https://github.com/yiheng8023/YIYUAN-Accord/blob/b098bfe374f17434ec0b19183bfd95fdced1173a/docs/task-state-clients.md#同一轮中的工作区指引刷新)的修正仅在维护分支验证。同步复查 DeepSeek Harness 用户目录安装时，入口能否找到两份元指导原文。

后续进展见 [3.3.21-dev.1 原文定位](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-3321)及 [dev.3 同轮刷新](#codex-refresh-3321)。以上发布记录保留当时的判断。

[逐轮记录与证据](#r223-work-evidence) · [验收规则](ACCEPTANCE-v3.3.md) · [接续索引](CONTINUATION.md)

## 3.3.20 的过程与证据

<a id="r233-native-interruption"></a>

r233 将宿主中断和容量失败保留为明确的恢复状态，避免重试时误选旧输入起点。处理已对账的图片回合后，恢复仍需核对中断前的在途动作和其后的模型变化。长日志触及当时的读取上限后，沿原始前缀和受支持的续期路径处理。[恢复问题与协作分工](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7432770366)

<a id="r233-host-integration"></a>

#20 和 #21 目标均改为 `integration/3.3.20-hosts`，范围分别收窄到 2 和 12 个文件。#18 两项 macOS 作业在第 2 次尝试通过，该运行九项全绿。独立核回 #17 四种提醒顺序，以及 #18 有旧文件时退出、空目录产生五项 Skill 的八个文件。[#20](https://github.com/yiheng8023/YIYUAN-Accord/pull/20) · [#18 CI](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47376650420)

#21 的五案联合候选 `341665c6` 有九项精确托管结果。合并提交 `048b125e` 和候选的树相同。它的 Codex 包为 `3.3.20-dev.78+guidance.31cb607`。先沿 `c184be61` 的已验证合并基线试合主线，再接入 `048b125e`，实际冲突只在 `product/development.json` 和 `runtime/codex-context.cjs`。个人桌面与共享 IDE 的 A06 收尾以合成后精确的新包为准，复用已核实的共享后端结果。[合入记录](https://github.com/yiheng8023/YIYUAN-Accord/pull/21) · [候选 CI](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47459577154) · [合入后 CI](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47484611572)

<a id="r234-recovery-and-a06"></a>

r234 开发候选继续拒绝用旧游标重放中断输入。原有记录占满调用者输入数量时，原生恢复仍需保留旧项并登记新发现的潜在效果。修复在既有存储预算内保留两者。固定日志对照和实机续绑覆盖了读取锚点更新、图文核对及持久状态回读。原合同和原有未决保持完整。新发现的中断只保留仍缺证据的内部执行后态。[独立核查](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7436584447) · [实机续绑与兼容](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7436982715)

本机开发入口核到精确包和八项已信任 Hook。VS Code 本地任务实际调用 r234 的 Accord MCP 并正常交付。该任务使用现有全权限档位。实机的旧版 Windows 提升权限沙盒返回需要更新，临时 MXC 探测可就绪。共享适配继续复用，入口有不同时按实际宿主版本覆盖。个人桌面启停和该 IDE 消费者退出仍待回读。[OpenAI Windows 沙盒说明](https://learn.chatgpt.com/docs/windows/windows-sandbox)

旧 r232 会拒绝含新增未决项的检查点。回退前须核对目标版本能否完整保留并读取任务状态。当前兼容问题沿协作核查处理。[回退问题](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7436982715)

<a id="r232-ordinary-handoff"></a>

**普通用户何时需要交接。** 3.3.19 的一次日常项目维护中，四次压缩共耗时 694.614 秒。四次都向模型送达提示，检查点均未绑定。源端完成了五笔提交，用户提出交接后才实际转移。另一普通回合用 r223 压缩一次，在原位完成两宿主核验。前者显示应主动比较继续和交接的成本。两次定向取样不足以估算必须交权的发生率和成功率。[原始事件索引](C:/t/oh205-1_ky3asq/ordinary-handoff.json)

r232 在根回合的压缩 Hook 中回读最近一次完成事件的耗时。相邻的宿主窗口报告有独立字段，带同一完成引用。尚无窗口报告时可在后续任务需要时查询。压缩本身不转移写权。在上述五次原始记录上按原时钟验证，五次耗时和完成前的五份窗口报告均可辨认，两个结束前截点都保持待定。该核验仍未观察到普通用户在新版自行交权。[读取器](../../plugins/yiyuan-accord-codex/runtime/codex-context.cjs) · [五次只读对照](C:/t/compact-hostreport-recheck-9e5pezya/revised-compact-input-review.json)

主27 上一回合在已绑定输入之后压缩，下一回合又有原生 Skill 目录刷新。r231 将这一组合判为回合冲突。r232 核对原回合重建序列、权限、目录来源和相邻状态后，同一份第 205 条输入的原生读取已通过，待核输入为零。实读时检查点仍为 172。[主线程前后回读](C:/t/accord-m205-86ax6503/rebind-readback.json)

**A02 与 A06。** A02 的产品、规格、实现、标准均支持按原边界采用 IDE 控件和 CLI 的两项实际任务。新版 IDE 记录能确定后端选择与收到初始化回复，缺少业务任务及其权限和工具调用。独审分歧保留在该项，六入口整案未增计。A06 的 Windows/base SDK 两案在 `e55b45ae` 用注册的 0.172.0 和当前观察器执行。四个固定请求中第三个在中断时关闭传输，25 个 Job 均在时限内自然归零，五个测试根已归还。两案已通过主线程初核和复核。独立 CLI 0.173.0 的默认沙箱在读取业务前退出，沿用原边界。[A02 实现审查](C:/t/a2v231-c22i8ln1/implementation-standards-adjudication.json) · [A02 产品审查](C:/t/s231-sdk-prod-spec-buu4qy96/a02-product-specification.json) · [A06 正式报告](C:/t/s231-lvbolber/run-01/report.json)

CLI 发现范围已对照 0.173.0 固定版本的上游源码、32 份本机帮助、U1/U2 的实际参数及本轮插件维护。独审支持这一职责范围；两项业务的原效果仍归 0.163.0。A06 两位独审从同一 SDK 原案核回独立 Skill 的启用、按进程禁用、新进程恢复、清除和退出。正式观察者用第 206 条输入完成初核与复核，支持 `a06-enable-reuse-disable-exit`。维护图也从同一报告和四条原生返回核回这一义务。前一次观察调用早于取证窗口，未入账，随后复用原业务证据完成核验。默认及自定义入口的完整采用、更新失败恢复、无关状态及所有权保护继续按各自原案验收。[A02 独审](C:/t/accord-a02-cli-review206-0w63pyxk/independent-discovery-review.json) · [A06 原始结果](C:/t/s231-lvbolber/episode/inspection.json) · [A06 单项正式报告](C:/t/s231-lvbolber/run-03/report.json) · [A06 维护图](C:/t/s231g-37zrtfpw/A06.graph.json)

r232 的 30 个已装文件与 `ed0c71de` 逐字节一致。安装前后主线程修订、输入记录、无关设置和 r231 回退来源均核对一致。用户允许后，宿主回报八项 Hook 的来源和信任摘要全部匹配。原主线程由 r232 MCP 将修订 172 续至 173，独立回读显示输入全部核对、待核为零、原 32 项未决完整。应用图能从验收文件追到同一检查点。[安装回读](C:/t/accord-m205-86ax6503/developer-install.json) · [主线程与应用图回读](C:/t/accord-m205-86ax6503/r232-native-readback.json)

主27 自然压缩时，r232 按原生起止时钟给出 122.112 秒的重建耗时。压缩后的独立窗口读数为 96,909 / 258,400。主线程据此原位处理了托管失败和 A06 差异。这一例观察到普通维护中的判断与继续，确需交权时的稳定性仍待观察。保护输入更新时，宿主追加异步工具回执，第一次写入被拒，修订仍为 173。核回原件后再次调用，直接等待返回，修订升至 174。[自然压缩与容量原件](C:/t/accord-m205-86ax6503/r232-natural-compact.json)

A06 整宿主与 A08 旧案沿已决定的 Work Local 延期范围复核，保留 Remote 通信、原判据和生命周期后态。A06 接收整宿主行为、环境适应、SDK 生命周期与 SDK 暴露范围四案。已选入口按实际职责核到大部分判据。剩余证据集中于个人桌面停用及恢复加载、IDE 换包后加载及退出。

在 r232 的 Linux 托管生命周期检查中，畸形市场更新被拒绝，原有安装成员和暂停任务状态可以回读，恢复市场后安装成功。另一次真实 Ubuntu CLI 任务由默认模型在工作区写入权限档位下审阅 CI 的过期与回滚测试。实际意见补上了真实过期边界、拒绝空结果的断言，以及部分删除后恢复的核查。两项测试的后续整理已经同步到维护分支。[试合托管检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47262976883) · [已审测试变更](https://github.com/yiheng8023/YIYUAN-Accord/commit/244a1bfef0c677fe8228711aabc65e09bb21168b)

r232 的隔离签名桌面后端核到了停用和卸载后 Accord 暴露消失、所属 MCP 进程退出、既有任务状态可读。停用保留缓存，卸载清理对应登记和缓存。此结果适用于该隔离后端，个人桌面、共享 IDE 的新版行为沿上节继续核实。

主线与已审宿主集成 `547da23e` 的试合 `d59981b5` 通过两项契约检查。其托管测试将 4 小时案与 24 小时案同时判过期，Ubuntu 3.14 的退出测试也未取得并发子进程的退出码。`faea995b` 修正测试时钟并保留子进程的失败信息，八个相关本机用例通过。开放 PR 按各自的新提交复核。[试合核对](C:/t/accord-m205-86ax6503/host-trial.json) · [首轮托管记录](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47254641771)

<a id="r223-work-evidence"></a>

### 基于 3.3.19 的当前工作（2026-11-21 至 29 日）

这部分保存该时段的逐轮记录和证据。现行状态见[当前工作](#current-work)。

#### 3.3.20 发版主线

主27负责共享检出和发行核查，旧线程保留恢复及只读复核入口。继续完成普通任务里的能力选用、跨会话接续、生命周期和同一业务的系统组合。本版由实际功能及影响验收、整版 Astra 审核、精确托管检查和发行材料共同决定放行。11 月 29 日，用户明确要求等 Gemini 负责的协作事项全部闭环后再考虑正式发布，其余发版准备并行推进。发行后核对公开版本、本机入口的实际作用及资源后态。

本版核验 Codex CLI、Desktop、VS Code 和 SDK 各自承担的职责。ChatGPT 桌面与手机 Remote 共用同一通信原件，业务执行归获准的电脑。Work Local 已延期，Windows 默认沙箱的实际限制单独保留。其他宿主沿各自原生接口继续复核本地适配。 [宿主适配与复用](../architecture.md#future-host-adaptation-isolation-and-reuse)

12 月 2 日，临时个人元指导的投放范围收至 ChatGPT/Codex、Antigravity、Claude Code、Pi 和 DeepSeek Harness。ZCode 恢复原有文件，Grok Build、Kimi Code CLI 撤回预置，OpenCode 沿用宿主已有的 Claude 回退。正式版在对应入口实装后只清除重复的个人元指导，逐一保留并核对用户其他规则。Codex Cloud 和 Antigravity Remote Agents 的同一次仓库检查已有回读，云端探索可随独立 PR 继续。[临时规则处置](C:/t/accord-r226-maintenance/temporary-guidance-scope.json) · [双端观测](https://github.com/yiheng8023/YIYUAN-Accord/pull/13#issuecomment-7343787119)

r226 修正了 A05 的一个判断分歧。宿主有用量待回报时，观察接口已能读出输入核验余量，评估接口此前会遗漏这一信号。现在，在相同代次的有效收据上，下一段已观测长度足以耗尽余量时建议准备接管，余量为零时优先保留恢复资料。两种结果都保留源端写权。主27 的新增记录出现三次原位压缩，Antigravity 同一原件新增 106 条记录。正式准入仍需自然必要的交权与接收方同业务首项交付。[观测与定向回归](C:/t/accord-a05-dec02-_etolx2x/event-delta-and-r226-check.json)

本机 Codex 开发包 `ecff2850` 的 30 个安装文件已对齐提交，当前主线程的 MCP 回报 r226。桌面运行时新建的临时本机会话收到来源为插件的 `SessionStart`，其中逐字节含一份 5,825 字节的新英文正文，随后的输入 Hook 只交付状态提示。该会话正确复述副标题及原则与事实的关系，完成后控制进程退出。15 项定向回归通过，提交的开发、产品、Codex 静态检查均通过。[安装回读](C:/t/accord-r226-maintenance/developer-install.json) · [主线程实载](C:/t/accord-r226-maintenance/active-runtime.json) · [新会话原生事件](C:/t/accord-r226-maintenance/fresh-entry.json) · [提交检查](C:/t/accord-r226-maintenance/committed/result.json)

主27同一聊天压缩后也收到一份完整的新元指导。修订 165 之后新增 15 条输入，跨九个回合。r226 从旧检查点核到当前输入时，在初次校验返回 `native-input-recovery-range-exceeded`。原件在长程读取上限内，十条输入属于当前回合之前，现有相邻回合校验未接入长程读取。六次全量权限记录与原基线一致。回读确认修订仍为 165，31 项未决记录均保留，源端继续负责共享检出。[主线程原件定位与续绑回读](C:/t/accord-r226-maintenance/checkpoint-rebind.json)

<a id="r227-input-recovery"></a>

r227 的输入读取器逐回合核对主27的连续记录、权限及 15 条 Hook。宿主以用户角色重载的 AGENTS.md 已与相邻原文核对，保留两处位置和摘要，供维护者复核其影响。封存原件两次读出一致，九个单点变更均被拒绝，当前原件回读至字节 161202900 时也已完整匹配。以上观测保留源端写权。[续绑读取与反例](C:/t/accord-r227-maintenance/recovery-reader.json)

r228 核对了宿主的午夜日期记录，以及客户端更新打断普通回合后的原生通知与新用户输入。从修订 165 和第 186 条游标出发，两种读取都到达第 187 条。隔离 stdio 绑定保留原 31 项未决与暂停，增加一项带来源的中断核查，随后在同回合及下一普通回合绑定时省略未决列表，仍能核回这 32 项和原暂停。旧动作的实际效果要按受影响的目标核对。单根分叉曾误收重复序号，修复后拒绝该变异，原字节分叉仍通过。Astra 复核发现单根恢复可漏检权限变化或无有效标识的调用。修复后，两类输入均被拒绝，检查点原字节保留。[定向回归](C:/t/accord-r228-maintenance/reader/r228-review-targeted.txt) · [压缩后活动来源只读核验](C:/t/accord-r228-maintenance/read-active-reviewed-source.json)。[读取、反例与定向回归](C:/t/accord-r228-maintenance/reader/r228-verification.json)

本次宿主更新首次出现旧回合无完成事件而新回合继续的原件。维护者在同一任务核实中断的必要性、宿主身份、影响范围和下一回合持有的责任。此切片实现与回归增 17,690 字节，恢复夹具和五条交权结算共用校验省 2,105 字节。整合时统一了原生 Hook 来源判断，随后修复两项复核发现并保留下一普通回合的回归。按 r227 毛额度 5,445,000 字节复核，产品与测试实占 5,185,928 字节，距 5% 预留差 13,178 字节。这是修复两项复核发现前的实测。为这项宿主变化前置分配了 16 KiB，毛额度为 5,461,384，5% 预留为 273,070。两项修复后实占 5,187,695 字节，相对整合起点 8f802346 增 18,133 字节，相对 r227 阶段基线增 17,426 字节。其中 1,767 字节来自初审候选 8c0816a3 之后的两项修复和回归。按旧额度计算仍差 14,945 字节，按新额度计，预留以外余 619 字节。[修后实测](C:/t/accord-r228-maintenance/reviewed-product-preflight.json)。文件数、主要指导上限、行为验收及发行条件分别沿用原判据。[旧额度实测](C:/t/accord-r228-maintenance/original-limit-final-source.json)

<a id="r228-continuity"></a>

**A05 的 3.3.20 裁定。** 11 月 29 日，用户同意将 r223 受限窗口普通模型自行择时和冷接管、r223 原位恢复及 r196/r213 的原有义务作为本版有限依据。原登记业务有三项获支持，另三项在该业务上的证据不足。另案实测需绑定自己的业务、窗口与精确候选，经独立裁定后方可补充。无外力自然危机另作纵向观察，六项功能义务继续适用。[用户裁定的公开记录](https://github.com/yiheng8023/YIYUAN-Accord/pull/3#issuecomment-7257558895) · [受限窗口实测](C:/t/accord-r223-capacity-145/native-readback.json) · [原登记案](C:/t/accord-r223-a05-natural-148/a05-decision.json)

12 月 3 日，候选 `186b608a` 的正式验收入口完成初核和复核。两位 Astra 审阅者按产品、规格、实现、标准四个方面独立审阅原登记业务和另案见证。普通源模型在受限窗口内处理两条业务输入时，根据容量观测自行提出接管。冷接收方核过五份来源，取得唯一写权，交付 4,489 字节成品。源端释放后，接收方在新回合应请求回读同一成品。该实测支持主动察觉、必要的独立接管、释放后有用续作三项。原案三项证据不足和七组失败或限制仍可查。报告认定 A05 六项均已满足，整版候选资格仍待其余验收。报告 SHA-256 为 `ed2c8e358e8107e43eb73d03118eeed07da7f4469725d378c7388060833c15cd`。[正式报告](C:/t/a05191/run-01/report.json) · [两阶段回读](C:/t/a05191/run-01/readback.json)

本次裁定两次核回了主27的原生调用身份、当前用户输入及修订 167。第 191、192 条输入已与原行核对。自旧锚点到第 192 条原行的跨度已超出正式读取上限 96 MiB，主线程的全历史检查点仍以第 190 条为止，保留 32 项未决及源端写权。[主线程核对范围](C:/t/a05191/root-tail-reviewed.json)

同日复核了 #13 的一次 macOS 宿主升级。暂停任务已恢复，七个生命周期阶段中六个通过。中断阶段进程退出码为 0，进程组也已消失，首次确认比宽限期晚 66.343 毫秒，独立复核据此拒绝该阶段。该观察器与集成分支代码一致，两个工作流使用相同的原生生命周期作业。集成分支已请求重试三个未获 runner 的 macOS 作业，其中包含此项。[失败作业](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46950143924/job/143708764935) · [原始工件](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46950143924/artifacts/15644708019) · [集成重试](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46903699555)

含正式 A05 的主线与截至 #12 的宿主集成已在 `ec831a85` 试合，产品及开发静态检查通过。集成 CI 的 Windows、Ubuntu 作业已通过。#13 的云端原型已修正产物核验，另三项意见仍在原 PR 跟进。[试合回读](C:/t/a05191/combined-trial.json) · [#13 意见](https://github.com/yiheng8023/YIYUAN-Accord/pull/13#issuecomment-7356009298)

主线 `f83754a0` 与宿主集成 PR #16 的观察器相同。采集器现在在启动下一阶段和登记替换宿主之前复核时限与退出结果。用上述 macOS 记录的时间差做定向实验，采集停在发现阶段，派发模型回合数为零。独立复核还覆盖了提前自然退出、强制回收和健康包重试失败。包重试退出码为 2 时停止卸载，退出码为 0 且内容相同时才派发卸载。两个分支均归还五个临时根。71 项相关测试与主线、集成分支的静态检查通过。[修复及托管检查](https://github.com/yiheng8023/YIYUAN-Accord/pull/16) · [时间差回读](C:/t/accord-main195-ptclblwb/producer-result.json) · [重试对照](C:/t/a05191/base/healthy-retry-review-195/healthy-retry-producer-check.json)

**主27实际续绑与试合。** r228 的八项 Hook 均已受信。主27实载该版 MCP，第 188 条输入将修订 165 续至 166，保留原有 31 项并登记一次待核的中断效果。实际对账 Antigravity 讨论时，第 190 条输入续至 167。随后从本机原件核回同一目标、两个输入、发行输出条件及全部 32 项的原顺序。两次均由主27持有写权。本机试合提交 `36c8dd4e` 含主线 `70afc84d` 与截至 #12 的宿主集成结果，产品和开发静态检查通过。#13、#14 另行复核，试合尚无整版候选资格。[首次正式续绑](C:/t/accord-r228-maintenance/formal-checkpoint-166.json) · [本机试合](C:/t/r227-merge-prep/.git/r228-combined-trial.json) · [多日讨论补录](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356762324)

PR #16 的托管试合 `fc2304c4` 在 macOS、Ubuntu 各完成七个原生阶段。两台主机的观察器均与主线修复相同。中断阶段的进程组分别在宽限截止前 7.295 秒、7.379 秒确认退出，健康包重试退出码均为 0。卸载后未完状态仍在，五个临时根均已回收。含 A05、#12、#15 和 #16 的本机试合 `36fd7329` 通过产品与开发检查。各阶段的固定响应和进程组观测范围见原件。[托管作业](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47028164614) · [双端成品回读](C:/t/accord-main195-ptclblwb/hosted-lifecycle-readback.json) · [试合结果](C:/t/accord-main195-ptclblwb/combined-trial.json)

同一原生文件已超过 200 MiB。修订 167 已逐字节核过的区间为 99,479,235 字节，后续输入需要安全移动读取起点。原型只读核到第 195 条，正式检查点仍在第 190 条。这个切片按 r227 同职责改动的 12,004 字节和 r228 独审修复的 1,767 字节单独估算，计入 5% 预留后按 4 KiB 取整，毛额度最多增加 16 KiB。相对 `9b1b5644`，代码与测试可净增 15,606 字节。96 MiB 单次读取、时限、原文和权限核验、暂停和未决保全均沿用原要求。图片审阅、中断、换文件与迟到的写请求须在正常入口复核。超过额度须重新裁定。[历史读取器](C:/t/accord-r227-maintenance/recovery-reader.json) · [历史复核](C:/t/accord-r228-maintenance/reviewed-product-preflight.json) · [基线实占](C:/t/accord-main195-ptclblwb/main-final-verify.json)

r229 开发包 `3.3.20-dev.83+r229` 新增 `renew-input-origin`。第一步核回同一文件已封存的内容和当前根，只移动读取起点。第二步由普通 `bind` 按当前回执提交合同。每遍封存段最多读 96 MiB，判断迟到请求时按需独立读最多 16 MiB 文件尾。两遍封存段、一次尾读及两个文件头共计最多 208 MiB 加 128 KiB，沿用 15 秒取消时限。图片审阅、中断、文件轮换及宿主关闭后的迟到请求均有修后结果。主27 的 214,242,728 字节原件可只读核至第 195 条，正式检查点和收据保持原值。相对 `9b1b5644`，产品与测试净增 15,285 字节。复用既有哈希结果、有序回合夹具与成功绑定断言后，距阶段可用上限尚余 321 字节。[客户端用法](../task-state-clients.md) · [正常输入与摘要对照](C:/t/accord-r228-verified-segment-topic/.git/sha-submit-equivalence.jsonl) · [关闭后拒绝](C:/t/accord-r228-verified-segment-topic/.git/shutdown-renewal-green.txt) · [第 195 条只读核验](C:/t/accord-r228-verified-segment-topic/.git/sha-renew-readback.jsonl)

本机维护入口的 30 个 r229 文件与提交 `dc7badbe` 一致。安装当时八项 Hook 全部启用、待信任。新启动的桌面控制器列出五个 MCP 工具，其中 `manage_task_state` 支持 `renew-input-origin`。当时主27 仍在使用 r228。检查点 167 的两份受保护输入中，只有验收文档新增了 A05 的受限窗口条款，与正式裁定相符。[安装回读](C:/t/accord-main195-ptclblwb/dev229/developer-install.json) · [安装时清单](C:/t/accord-main195-ptclblwb/dev229/hooks-after-install.json) · [新控制器工具清单](C:/t/accord-main195-ptclblwb/dev229/fresh-mcp-catalog.json) · [原主线程实载](C:/t/accord-main195-ptclblwb/dev229/active-runtime-before-trust.json) · [保护输入差异](C:/t/accord-main195-ptclblwb/dev229/protected-acceptance-diff.json)

<a id="r229-root-rebind"></a>

**主27 正式续绑。** 用户确认信任后，Codex 列出八项受信 Hook，八项哈希均与当前包匹配。主27 实载 r229，先在修订 168 移动已核原件的读取起点，再将第 198 条输入绑定到修订 169。回读确认原目标、正式版输出条件和 32 项未决的顺序都保留。应用图从已修订的 A05 验收文档追到插件版本条件，实装仍为开发版。这一回合提供了自定义桌面入口真实采用的原件。[正式回执及图查询](C:/t/accord-main197-55fk5dan/formal-rebind-169.json)

试合提交 `86e9f83e` 含 r229、A05、#12、#15 和 #16，保留两份首用说明、生命周期修复和完整 Codex 开发包，产品与开发契约检查均通过。组合实占 5,356,860 字节，计入 5% 预留后仍余 1,869 字节。试合检出已归还。[试合检查](C:/t/accord-main195-ptclblwb/r229-hosts-verify.json)

同一 ChatGPT/Codex 生态已有使用者反馈多次交接，也有长期使用 3.3.19 却从未观察到交接的反馈。两者都缺少可独立核对的必要交接次数。3.3.19 已随包分发交接工具，是否需要转移由当前任务判断。源端原位恢复后能交付，以及确需转移时接收方能独立续作，分别观察。主27 的第 199 条输入所在回合中断，第 200、201 条属于同一恢复回合。r229 重定位原件后仍在宿主更新工具目录处拒绝续绑，源端保留 32 项未决和写权。[3.3.19 接口](https://github.com/yiheng8023/YIYUAN-Accord/blob/v3.3.19/plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md) · [主线程原生回读](C:/t/accord-main199-h6iwq7aq/current-source.json)

<a id="r230-root-rebind"></a>

**中断后的主线程续绑。** r230 在独立调用中分别核对当前输入可读字节和最近一段模型回复，修复了输入空间紧张时漏报、多个短回复累加后提早提示的情况。长回复仍能触发交接准备，源端继续保有写权。普通回合的跨中断读取器现能识别宿主更新工具目录的原生记录。合并后复用两份测试夹具，产品及测试实占 5,203,462 字节，按原额度扣除 5% 预留后余 417 字节。干净检出的产品、开发契约及 Codex 适配静态检查通过。[独立开发包的八组行为对照](C:/t/accord-a05-pending-r229-84949d13f9/three-cold-packages-final.json) · [精确候选检查](C:/t/accord-main199-h6iwq7aq/dev230/product-candidate.json)

本机开发包来自提交 `9e391f43`，30 个文件与 Git 原件相同。安装后原 MCP 仍响应 r229。用户确认信任后，八项 Hook 的哈希全部匹配，原主线程的 MCP 改为响应 r230。一次正式绑定把修订 170 推到 171，使用第 203 条原生输入，检查点和收据的 epoch 相同。逐项回读确认目标、保护输入、发行输出条件及未决顺序完整。应用图从验收文档追到正式版输出条件。此次证明源端可在中断后原位继续。另一接收方的择时、接权及独立首写沿 A05 原案判断。[维护机安装记录](C:/t/accord-main199-h6iwq7aq/dev230/developer-install.json) · [正式续绑与回读](C:/t/accord-main199-h6iwq7aq/dev230/formal-main27-rebind.json)

受限窗口的 A05 原案由 SDK 调用方核算压力，冷接收方实际接权并完成首写。用原案的时间、用量和预算回算 r230，继承完整性一栏为 `unknown`。只有补入已独立核实的继承条件并假定边界之后没有新增用量，才得到准备交接的建议。普通桌面用户在需要交接时的成功率仍需真实次数作分母。

本地主线 `f5cf65a9` 与已合入的宿主分支 `547da23e` 在 `7ffe1e7a` 完成试合。产品校验、开发契约及四个原型的组合用例通过。组合实占 5,356,764 字节，扣除 5% 预留后余 1,965 字节。临时检出已归还，提交保存在 `trial/r230-hosts-main203`。此结果覆盖已合入的适配，开放 PR 随各自修订复核。

<a id="r231-midnight-rebind"></a>

12 月 4 日跨午夜后，Codex 在修订 171 已核区间之后写入日期更新及相邻的世界状态。r230 长读取器要求日期记录带有 `model_search_state`，当前宿主省略了这个字段，读取器因而提示需要核对输入。r231 在日期分支识别两种已观察到的宿主格式，继续核对正文、执行环境及相邻状态。原主线程在新版 MCP 和八项受信 Hook 下，从修订 171 续绑到 172。回读核实宿主日期更新、零条待核用户输入、原有保护条件及写权。应用图中验收文件与原摘要相符，已装开发包仍未满足正式版本条件。[读取器](../../plugins/yiyuan-accord-codex/runtime/codex-context.cjs) · [长输入回归](../../tests/product/test_task_checkpoint.py)

原线程在续绑后和下一次原生压缩后都能核回全部输入。两次查询容量时，常规读取均已达到同步区间上限，先收到的用量还在等宿主的窗口报告。原件显示，报告分别迟到 4.955 秒和 3.767 秒，两次均与先前用量逐字段吻合，窗口均为 258,400 token，两次响应用量分别为 215,822 和 110,199。这解释了两次等待。判断当时是否需要冷交接，还须结合下一段工作所需容量、继承完整性和可核的输入范围。主27 仍持有写权。

A02 的 r196 SDK 原业务留下八条客户端请求和通知。用 npm Codex CLI 0.173.0 导出的协议核对，八条均能通过，七个有参数的请求所用字段均有定义。`retro` 和 `writing-for-agents` 两份原文的摘要仍与当时一致。那次实际采用沿原模型、显式 MXC 和只读授权判断。本机新版默认 Windows 沙箱在读取验收文档前报告预配置服务不可用，返回零字节，所属进程归零。

一次真实的桌面协作跟进中，用户用中文提出目标，主线程自行选用 `code-review`，对 #14 和 #17 分别从规格和编码标准两个角度审查。GitHub 留下三条和四条行意见。该 Skill 采用宿主默认调用策略，这次记录支持 A02 的桌面按需采用。显式调用受限的 Skill 沿各自原案核验。[原始选择与审查结果](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7382602750)

本次续绑也补齐了 A06 在这台 Windows 桌面使用自定义开发源的一段记录。安装的 30 个文件与 r231 一致，八项 Hook 获准后，新版 MCP 实际更新了原任务。回读确认 r230 回退来源、无关配置、原写入方及未决事项均保留。默认入口和故障回退按各自原案验收。[完整生命周期的各项判据](#r229-lifecycle)

r231 主线 `916e53d9` 与已核宿主分支 `547da23e` 复用上次试合结果，得到树 `0f3433b3c98cd50d2f2740bbb83797e42556bad0`。干净检出的产品检查和开发契约检查均通过，Codex 包的 30 个文件与主线相同。产品代码与测试实占 5,356,898 字节，扣除 5% 预留后余 1,831 字节。临时检出已归还，尚待修订的 PR 各自复核。

<a id="r229-lifecycle"></a>

**A06 生命周期。** #16 合入提交 `547da23e` 的文件树与预核相同，保留 #15 两份首用说明。两台 POSIX 主机各有七个原生阶段，六次固定请求未调用模型。Windows 自定义入口的 r229 安装、信任和实际任务采用分别取证。B28 原普通任务在预算从 160 MiB 降至 96 MiB 后复用前两项、交付八行成品，两次 Windows Job 均归零。实际批处理工具与 r229 逐字节一致，Job 实现也相同。r229 的 Hook 失败提示可能改变模型所见上下文。原案可用于最终候选的环境适应复核，默认及自定义入口的实际使用仍按各自证据判断。[托管双端原件](https://github.com/yiheng8023/YIYUAN-Accord/pull/16#issuecomment-7367454784) · [五项义务与入口](C:/t/accord-a06-r229-map-p135avpr/a06-source-map.json) · [B28 适用性](C:/t/accord-a06-r229-map-p135avpr/b28-dc7badbe-applicability.json)

在候选 `a1c8e1a0` 上，两位独立评审者核对 B28 的八份原始压缩文件、缓存复用和两个 Job 的退出。普通验收入口通过初核和复核，正式支持 A06 的环境变化适应义务。工作图从同一报告、两阶段挑战与响应、四条原生返回复算出该义务。图中其余四项为默认及自定义入口采用、启停复用与退出、无关状态及所有权保护、更新失败恢复，继续沿各自原案核验。[正式报告](C:/t/b6199-y6dojqf7/run-01/report.json) · [两阶段回读](C:/t/b6199-y6dojqf7/run-01/readback.json) · [维护机 A06 图与原件关系](C:/t/b6199-y6dojqf7/graph-a06-source-v1/A06.graph.json)

<a id="antigravity-collaboration"></a>

<a id="pr4-follow-through"></a>

**多日协作讨论的取舍（12 月 3 日）。** PR 供双方参与讨论和审阅协作改动。已共同消化的结论直接落实到对应计划或实现，同一结论只登记一次。用已有意图、约束和暂停解释新输入，遇到重述可以继续原任务，遇到纠正则核受影响的决定。只有影响执行且不能由已有上下文解决的冲突才需用户裁决。新增配额可用于提前核对、简化或取消工作，排期计入人工关注、审阅、集成和长期维护成本。[多日讨论补录](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356762324)

双语首页的首用任务、超时反例及按入口列明的宿主观察已随 #15 合入。#16 的原生生命周期修复也已合入，两个合入提交分别通过九项托管检查。[#15 合入](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47033217686) · [#16 合入](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47042991827)

当时云端探索分支沿用旧工作流，#13 的同一提交触发了两组九项 CI。主线随后采用 #9 审过的触发规则。现行分支、PR 与发行标签的检查范围见[贡献指南](../../CONTRIBUTING.md#current-development)。[#9 的六行改动](https://github.com/yiheng8023/YIYUAN-Accord/pull/9/files) · [#13 推送](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47094838136) · [#13 PR](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/47094849011)

**两份实案的适用范围。** 工作图在 #14 首次编辑前已返回保护目标和未决锁，提交后查到了预算文件漂移。实际编辑早于同目标解锁，三项修复也早在读图前选定。DeepSeek Harness 首轮写入的 11,073 字节报告与保留件哈希完全相同。次轮从自然中文请求自主加载三项项目英文 Skill，读取了首轮报告。两轮均缺正常结束事件。分别采信交付、选用和漂移发现，默认显式 Skill 对成品的作用仍按同一会话核实。[原作者回报](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7377306424) · [独立核回与新分工](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7377904171)

Antigravity 原会话在第 4282 步压缩，第 4283 步继续查代码。到第 4641 步，期间没有新用户输入，宿主已返回 #17、#18、#19 三个 PR 的创建结果。这支持同一会话在压缩后继续交付。跨会话移交写权仍需核接收方。[恢复提醒修复](https://github.com/yiheng8023/YIYUAN-Accord/pull/17) · [公开证据索引](https://github.com/yiheng8023/YIYUAN-Accord/pull/19)

在 #18 中，DeepSeek Harness 子任务在一次会话中完成三份文档编辑并正常结束。父执行者随后修订并提交。宿主记录了 97 次工具调用。一次普通文件读取返回了交付核验 Skill 的前 20 行，全文 160 行，原生 Skill 工具调用为零。技能选择对成品的增益留给对照任务判断。[首用任务与复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/18#issuecomment-7382769820)

| 建议 | 3.3.20 的取舍 | 后续何时扩大 |
| --- | --- | --- |
| 轻任务直接完成 | 沿用简单任务直达与按需读 Skill。r176 的一对任务均通过盲评，启用多用 3,716 token，耗时略短。r229 本轮一段原生记录包含六个失败事件和十一条相同恢复提醒。先查重复送达，同时保留独立失败的首次提醒、暂停与恢复。[观察口径](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7377904171) | r229 五份 Skill 正文在包内共 44,855 字节，实际进入模型的用量须在宿主测量。重组 Skill、删除同步 Hook 或设固定换窗阈值，须先比较同任务的质量、时间、用量和保护效果。 |
| 工作图、能力组合和宿主适配 | 维护侧用现有图查影响、核目标和复用成品。应用侧只带任务所需事实。能力按实际委托与宿主职责选用，未决写入依目标核销。小信封的字节和文件身份由 #14 收尾。 | 普通安装用户确实缺入口时再接入。主动推荐、盲审和宿主原生替代都要有真实采用或等价结果。长期跟踪适用条件、误报和退役成本。 |
| 治理、体积和首次使用 | 继续只维护一份当前工作。`e21577d4` 的计划为 3,189 行、788,514 字节，两份首页均有公开入口，计划内有 298 处指向维护机 `C:/t/` 的 Markdown 链接。先提供按节读取和现行主张的公开依据。体积调额先估必要开销，独立审阅后再决定。 | 汰换历史载体前核原件、读者和锚点。仓库总字节、实际注入用量和功能质量分别计量，再判断哪些门槛适合改为趋势。 |
| 自举、验证和发行节奏 | 维护者核实已发生的效果，前瞻建议标明触发条件。按已授权入口、已知限制、独立审核与精确托管结果发版。云端 Git 或 CI 原型只承担当时能核验的边界。 | 沿长期对照做分层重复，再决定大样本投入。宿主已能接替一项职责时，用隔离、可回退的试删验证新陈代谢。云端回合内控制、无人改写规则和固定发版列车各需独立依据。 |

沿[现有长期对照](../../research/evaluations/accord-toggle-v1.md)观察普通任务中能力推荐、授权、采用和退役的价值。处置中断时，按调用的实际效果识别纯读取。有可靠回执的写入核对目标，无法回读的效果只约束同目标和依赖动作，保留责任人和核销依据。单模型盲审、评审者共盲、图外影响、用户延迟反馈和重开条件随实案研究。公开征集反例仍依实际条件和传播决定。[架构讨论与实验边界](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356089517)

**未来计划如何再启动。** 采用 Antigravity 在讨论和 RFC 中提出的办法，每个方向写下足以改变当下决定的事实。承接该方向的维护者在相关宿主升级、真实任务出现反例或对照结果返回时，用现有 PR 带回证据。主维护者在评审、接管和版本收尾时回看受影响的条目，记下采用、继续观察、修订或退役的理由。即使各方判断不同，也保留能区分两种判断的下一项观察。原件和历次意见沿同一链接查阅。[RFC 第八章](https://github.com/yiheng8023/YIYUAN-Accord/blob/c3b645c8ffa6ebc4f554d0b3d101b1d209a88cbe/research/reviews/2026-11-29-organic-accord-evolution-rfc.md#L157-L169) · [后续协作约定](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356089517)

- **已触发。** 重复提醒推动了 #17，独立复核又发现，旧提醒会掩盖另一次失败。Antigravity 修对应行为，主维护者核新失败的首次提醒与同一失败的去重。公开资料难以定位已推动 #18、#19。首用文档按实际完成的会话表述，公共链接按读者能自行核到的证据表述。[#17 入口反例](https://github.com/yiheng8023/YIYUAN-Accord/pull/17#issuecomment-7381809368) · [#18 首用](https://github.com/yiheng8023/YIYUAN-Accord/pull/18) · [#19 证据入口](https://github.com/yiheng8023/YIYUAN-Accord/pull/19)
- **有条件的工程方向。** 已发布版本取得含旧适配的任务对照后，主维护者挑一项已有原生替代的职责做可回退的试删，比较结果和成本。出现宿主升级回归，或有能运行相应客户端的平台时，由该宿主适配者启动定向检查。工作图能在日常跨宿主接力中守住暂停、保护对象和交付时，再评估拆分治理工具。协作档位、失败循环处理与资源租约清理分别沿 RFC 的适用条件复查。[五项提案及触发条件](https://github.com/yiheng8023/YIYUAN-Accord/blob/c3b645c8ffa6ebc4f554d0b3d101b1d209a88cbe/research/reviews/2026-11-29-organic-accord-evolution-rfc.md#L163-L169)
- **开放研究。** 追加推理何时仍有增量、跨轮修订如何发现图外影响、主动介入与及时停止如何兼顾、异步协作能借到哪层宿主能力、外部能力组合能否在单一模型上取得净收益，均沿长期对照跟踪。遇到漏判、误打扰、外部反馈推翻旧结论或宿主新增能力，双方可用同一实案比较原生做法和一种替代。负面结果、适用边界或暂缺的观察也能结束一轮研究。[开放问题与反例](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356762324)

12 月 5 日回读 Antigravity 原讨论后，补记三个研究问题。主维护者在接管和版本收尾回看最近证据及下一步，适配者在宿主能力改动时回看相关问题。暂缺条件的议题保持开放并写明重开条件。确认不可行时记录适用范围和依据，条件变化后可重开。

- **工程方法怎样服务软件和其他人机协作。** 以 Matt Pocock 的任务工作流、Robert C. Martin 的依赖边界和 Karpathy 的有界实验为参照。第三方能力更新、普通任务返工或适配可替换时，复用同一实案检查采用理由、成品和全程成本。先沿现有长期对照检验默认显式 Skill 的代选与采用，保留原生路径足够用的样本。[Skill 选择边界](../../research/reviews/2026-10-21-codex-skill-coordination-boundaries.md) · [自举研究](../../research/reviews/2026-08-28-self-bootstrapping-feasibility-and-reuse-study.md)
- **元指导的基本假设及适用条件。** 保留把元指导设计为公理式价值与判断约束的探索。遇到实案反例时，核对前提、受影响主体和不同能力执行者的结果。“十层认知模型”先核原始出处与术语，再判断它是否能改变实际决策。涉及元指导源文的变化沿 CALIBRATION 的提案与评审处理。[理论讨论的现有入口](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356089517)
- **供应商能力变化如何影响中立与普惠。** 跟踪 Microsoft、Google、OpenAI、Anthropic 等生态中影响真实入口的能力、访问条件与可替代性。有新接口、权限变化或较弱宿主上的具体失败时，先核官方来源，再拿同一用户任务比较宿主原生能力和必要的外部补足。记录共享契约可以复用到哪一步、哪些效果仍需在真实入口验证。[宿主观察和云端探索范围](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356089517)

12 月 6 日沿 Antigravity 原会话补查早期设计、前瞻推演和后来修正。以下议题继续按事实重开，阶段性观点随新的宿主、用例和反例调整。

- **原生 AI OS、软硬件协同和端云分工。** 同时研究原生 AI 操作系统与多宿主长期共存两种情景。考察端侧确认、设备可信根与云端执行如何承接同一用户意图、权限与暂停，怎样在换设备或宿主时回读已发生效果和未尽责任。沿现有便携工作图和能力探针探索，优先借用宿主的原生执行、隔离和状态能力。出现具体场景、可用接口与授权后，用同一真实任务比较原生路径和 Accord 补足的效果、成本与可退出性，验证等价后逐项试删重复适配。[现有设计取舍](#设计初衷与版本边界) · [软硬件讨论](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7261792464)
- **配置迁移怎样衔接运行时适应。** 用户掌控的配置快照提供换环境的起点，运行过程中按真实需求发现和组合原生、生态及外部能力。遇到换机、宿主升级或持续使用中组件变得冗余时，复查哪些偏好可恢复、哪些变更需当前授权、哪些旧能力可以退出。以正常任务的交付和用户实际操作量判断采用范围。[既有能力与配置探针](https://github.com/yiheng8023/YIYUAN-Accord/pull/6)
- **经验证的经验和共识怎样演化与共享。** 研究任务内经验、项目规则、个人偏好与公共经验各自的归属和更新方式。复用前核对成因及适用条件，跨边界分享依授权和脱敏，能稳定复现的教训优先落实到已有修复或检查。遇到重复返工、两个 PR 的结论冲突或旧经验随宿主变化失效时，回读原决定和受影响的任务，复核实际采用后再推广、修订或退役。[经验复用原有职责](#经验复用与无进展处置的本轮改进) · [共识与开放研究](https://github.com/yiheng8023/YIYUAN-Accord/pull/4#issuecomment-7356089517)

12 月 3 日，主27核实 `c2349288` 的 30 个安装文件和 8 项 Hook 信任。第 186 条输入确认 r227，当前 MCP 自报该版本。实际调用在同一回合的日期更新处要求核对输入，回读检查点仍为修订 165，31 项未决完整。宿主环境提示的下一条原件仅更新日期，稍后的真实用户确认独立匹配第 186 条收据。[实载](C:/t/accord-r227-maintenance/active-runtime.json) · [正式调用和三条原件](C:/t/accord-r227-maintenance/midnight-rebind.json)

客户端随后更新，宿主发出中断通知。旧回合仍显示进行中，最后一项清理调用只返回后台任务编号。主27按目录实际状态完成清理并回读，保留旧调用终态未知。更新后的第 187 条用户消息与独立 Hook 收据匹配，检查点修订仍为 165。[中断、输入和目标回读](C:/t/accord-r227-maintenance/app-update-effect.json)

本地试合 `6094f14f` 的两个父提交分别为主线 `c2349288` 与宿主集成 `ad0099d9`。Codex 整包与本机 r227 一致，其他宿主的脚本和专项测试沿用已审内容。产品、开发契约和 Codex 声明三项通过，联合候选资格仍待实际功能与影响验收。[试合报告](C:/t/accord-r227-maintenance/combined-trial.json)

两位独立 Astra 对照 v3.3.19 审查上述候选。规格审查从图查询读回五条案例关联和四条宿主能力关联，也发现旧入口段落仍把 Work Local 写作必验。现已标注历史范围，并在现行入口表分别说明 Work Local 的重启条件和 Remote 通信职责。实现审查发现 EXP-3 的文件身份比较和 4096 字节上限各有一处缺口，已交 Gemini 在宿主集成分支修正，随后核新提交。[审查反馈](https://github.com/yiheng8023/YIYUAN-Accord/pull/11#issuecomment-7353345630)

12 月 2 日，Antigravity 修正了闭合效果回执匹配和实测 token 计量。主维护方独立核到 A→B→A 时会重新检查磁盘、仅有加载证据时总数保留未知。候选 `db9af0b7` 两组托管矩阵各 9 项通过。集成分支 `3acd4e5f` 与受审提交文件树相同，#5 的 Desktop 原件已随之纳入，指向旧主题分支的 PR 已关闭。#11、#12 与维护主线的试合提交 `cd85e81f` 通过产品、开发契约及 Codex 声明检查。[复核](https://github.com/yiheng8023/YIYUAN-Accord/pull/11#pullrequestreview-6145641991) · [集成提交](https://github.com/yiheng8023/YIYUAN-Accord/commit/3acd4e5f5dfb3051b2ffa77ceb1dfa203858ea39)

**Antigravity 协作开发。** 从 r220 的实现提交 `20adac73` 起，Gemini 在独立工作区和功能分支开发 Antigravity 适配，向 `integration/3.3.20-hosts` 提 PR。主27负责共享核心、跨宿主影响复核、合入和最终发行。双方遇到影响多宿主的取舍，可在 PR 用具体任务、原件和备选方案共同判断。用户同意为解决实质问题调整发版时间。Antigravity 的分发范围按其实际交付另行决定。

Gemini 和 Claude 可通过独立分支 PR 提交提案、实现与实测证据，协助共享核心及各自宿主的工作。主27按精确提交、原件和检查决定合入与发行。较晚收到的反馈先核当期适用性。Gemini 报告 Antigravity 在压缩和服务重启后仍有六条执行记录显示运行中。终止通知和业务效果分别核对；主线先复用检查点和交接账本，用目标回读排除重复写，未知项只影响依赖它的动作。应用图可进一步呈现未知效果和业务目标的关系，待真实需要明确后再决定如何表达。 [接续规则](../task-state-clients.md#native-input-reconciliation)

后续先验证轻任务的启动开销和可恢复性。现行入口已有直接处理简单需求的指引，r223 仍会生成约 10.7 KB 的启动指引。用同一宿主、模型和业务输入比较现行入口、精简入口及未启用条件，分别记录交付质量、用量和恢复效果。能力索引优先复用当前按需目录，在真实提效缺口出现时核一种外部推荐。跨宿主共享意图、权限、暂停、防重放和单写者义务，按宿主可用证据与任务风险决定逐帧核对的深度。历史原件可以按里程碑逐步迁移，先保护交接入口与当前证据引用。 [普通任务对照](../../research/evaluations/accord-toggle-v1.md#r176-minimal-capability) · [宿主隔离与复用](../architecture.md#future-host-adaptation-isolation-and-reuse)

首个 PR 从已有五项 Skill 的工作区发现继续。请选一项真实的 Accord 维护需求，让普通模型在未点名 Skill 时选择合适手段。在项目允许读取对应正文的条件下，核清宿主怎样加载共享原文、是否采用及对交付产生了什么影响，保留一次可比的未启用结果。优先采用宿主原生的项目级能力，保留个人权限设置。若原生路径已有完整效果，PR 可以只交付可复用的接入方法、实测结果及所需文档。CLI、桌面和编辑器沿实际共用的后端复用证据，单独核实影响结果的权限、审批或恢复差异。 [已有宿主实测](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r208-host-preview) · [此前普通任务对照](../../research/evaluations/accord-toggle-v1.md#r147-antigravity-install)

Antigravity PR #2 的 `8ae90f61` 已完成实现与规格评审。该提交两组托管作业各九项通过，精确重建的 13 个包文件与原实测逐一吻合，`agy 1.5.19` 严格校验通过。项目级规则路线可继续，当前修订待 Gemini 修正恢复指引、半包发布及失败回收边界。CLI 对照的三条读取回执可核，模型实际收到正文及 Desktop/ACP 的实际采用仍待核。PR 的 `product/development.json` 与当期主线存在预算冲突，由主27按复审后的实际差量核算，保留原 5% 余量。 [PR #2](https://github.com/yiheng8023/YIYUAN-Accord/pull/2) · [本机重建与发布顺序复现](C:/t/accord-agy-pr2-review-8ae90f61/package-and-publication.json)

PR #2 的修订 `a00d90b8` 已把恢复判断改为核实写者与目标，并修正清单先于包内容可见的窗口。复审在 Windows 实际观测到回滚核对后另一进程写入的文件随暂存被清理，在 Linux 观测到同名文件被后来的发布替换。按回执与答复差异保留旧 CLI 对照，第二轮仍归 `8ae90f61` 的实验包。修订包的一份连续性正文已变，故静态校验结果按各自对象记录。Gemini 负责适配修订，主27按新提交复核后推进集成。 [Windows 回读](C:/t/accord-agy-pr2-review-a00d90b8/revised-head-readback.json) · [Linux 回读](C:/t/accord-agy-pr2-review-a00d90b8/linux-publish-readback.json)

主线在 `be9f18c8` 修复了 Claude 构建器的同因问题，共用函数先在目标文件系统写完完整目录，再一次排他发布。发布后的清理失败会报告已发布路径。Windows 46 项、Linux 7 项定向检查及 Claude Code 2.1.332 的市场和插件严格校验通过，macOS 实跑随托管验证跟进。Antigravity 精确修订在隔离副本试用该函数，两种输出方式均保持 13 个包成员字节不变，保住并发目标且通过 `agy` 严格校验。主线程随第 140 条输入续到修订 128，31 项未决保留。 [共用方法的 Antigravity 复验](C:/t/accord-agy-pr2-review-a00d90b8/shared-antigravity-preview.json) · [Claude 原生回读](C:/t/accord-agy-pr2-review-a00d90b8/shared-native-claude.json)

11 月 29 日，Antigravity PR #2 的 `4aea1e4f` 复用共用排他发布函数，两组托管检查各 9 项通过，包含 macOS 完整产品回归。本机复验 32 项通过，两种构建方式生成的 13 个文件逐一匹配，均通过 `agy 1.5.19` 严格校验。已合入 `integration/3.3.20-hosts`，合并提交 `cfc6ee8c` 的文件树与该 PR 头一致。历史 CLI 对照中，第二轮的 13 个文件可逐字节绑定 `8ae90f61`，第一轮按当时的 12 文件布局及运行记录归档。Desktop 和 ACP 的实际采用、审批与恢复仍待实测。主线程续到修订 129，保留 31 项未决。 [合并提交](https://github.com/yiheng8023/YIYUAN-Accord/commit/cfc6ee8cb9ed3a25a99db95dafcdea460d37923a) · [托管检查](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46148002553) · [合入回读](C:/t/accord-agy-pr2-4aea1e4f/integration-readback.json)

PR #3 的 `2e4df268` 已提交私有暂存、逐对象权限回读及发布后失败回执。按精确源码和 Win32 文档核实两处待修问题。目标父目录没有可继承权限时，应保留按常规创建得出的默认 DACL。用相对路径输出时，查询 ACL 支持前须定位到实际目标卷。该提交的托管运行仍在进行，修订后再做整体复核。 [PR 修订说明](https://github.com/yiheng8023/YIYUAN-Accord/pull/3#issuecomment-7246575522) · [默认 DACL](https://github.com/yiheng8023/YIYUAN-Accord/pull/3#discussion_r4728984341) · [相对路径](https://github.com/yiheng8023/YIYUAN-Accord/pull/3#discussion_r4728984347)

PR #3 的 `8aa2d401` 在本机通过普通默认 DACL 和相对路径两项定向测试，无 ACL 卷分支采用模拟标志。两组托管的 Windows 3.13 和 3.15 均因同一断言失败，测试比较 `RUNNER~1` 短路径和展开后的目录拼写，应核对目录身份。规格仍需区分令牌无默认 DACL 时的原生创建行为，恢复可信父目录前提并明确无 ACL 卷的隔离条件。代码标准复核指出与权限修复无关的测试重排。待 Gemini 修订后复核，ACP 与 Desktop 按实际入口验收，正式发布继续等待全部协作闭环。 [新提交说明](https://github.com/yiheng8023/YIYUAN-Accord/pull/3#issuecomment-7247391833) · [托管失败和实测回读](C:/t/accord-pr3-8aa2-review-153/review-readback.json)

PR #3 的 `cab11d01` 已按目录身份检查短路径，两组托管各 9 项通过，Windows 3.13 和 3.15 均通过。独立复核发现，当前句柄的访问权限不参与删除共享检查，无法约束按路径设置 ACL 时的对象身份。无默认 DACL 的分支使用了微软不推荐用于文件系统对象的接口，回读也需要确认 DACL 状态及继承控制位。恢复可信父目录前提，核明无 ACL 卷在写入暂存前的隔离条件，修订后再复核。测试重排已恢复，新预算实余 5.032%。 [规格与代码标准回读](C:/t/accord-pr3-cab-review-155/review-readback.json) · [两组托管终态](C:/t/accord-pr3-cab-review-155/hosted-terminal-readback.json) · [微软共享检查规则](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/8c0e3f4f-0729-49f4-a14d-7f7add593819) · [文件对象权限接口](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-setkernelobjectsecurity)

PR #3 的 `agy 1.5.19` ACP 五份归档已独立回读。启用组完成三次 Accord Skill 正文读取，两组均有一次性获批写入完成回执，两份写入载荷与原记摘要相符。写入被拒后该轮结束，下一轮读回原值。取消后新进程加载同一会话，调用方再次明确暂停编号，后续只读确认暂停仍有效。成品与保护文件的磁盘摘要按原报告保留，当前回读覆盖协议记录和写入载荷。Desktop `2.36.0` 的留存证据仅覆盖只读会话列表，桌面实际采用、审批与恢复待验。后续 PR 版本按包内容核对适用性。 [ACP 独立回读](C:/t/accord-pr3-acp-readback-156.json)

PR #3 的 `e2f174e3` 已恢复可信父目录前提，发布后句柄请求参与共享检查的访问权限，ACL 写入使用受支持的文件接口并按句柄复核控制位。非 ACL 卷在暂存前拒绝，推导出缺失或 NULL DACL 时在发布前拒绝。规格与代码双审发现，锁定和 NULL DACL 测试接受任意 `PermissionError`，仍需分别验证原生共享拒绝和预期拒发分支。PR 正文也应对齐私有暂存契约。精确提交的 PR 与推送托管各 9 项通过，11 月 29 日直接核回 GitHub 时仍为同一提交。 [双审回读](C:/t/accord-pr3-e2f174e3-review-157.json) · [托管终态回读](C:/t/accord-r223-entry-current-158/pr3-hosted-terminal-readback.json) · [PR 托管](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46258828230) · [推送托管](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46258821240) · [Windows 共享检查](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/8c0e3f4f-0729-49f4-a14d-7f7add593819)

PR #3 的 `87ad034b` 对四个对象断言原生共享错误 32，并核对释放后重命名。NULL DACL 用例回读实际线程令牌，检查精确拒发原因和发布后态，判据在优化模式下保留。子进程实际运行的优化级别仍待确认。新增 SMB 说明须区分卷查询失败时的原 Win32 错误和查询成功但缺少持久 ACL 标志时的 `ENOTSUP`。截至复核，两组托管各 6/9 通过，其余仍在运行。Desktop 2.36.0 进程及隔离包对应的 15 项基线已回读。两套电脑操作工具在初始化时均报告路径错误，界面上的发现、允许与拒绝、Stop 后恢复仍待实测。 [PR 复核](C:/t/accord-a03-pr3-159/pr3-87ad034b-review.json) · [PR 托管](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46271255588) · [推送托管](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46271250409) · [Desktop 基线](C:/t/accord-a03-pr3-159/desktop-preflight.json) · [卷查询约定](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getvolumeinformationbyhandlew)

r215 的共用协调指引已实测送达 Claude Code 2.1.332 的原生新建和恢复请求，以及 Pi 1.6.1 对照的启用组。试验使用本机固定响应。各入口的活动进程归零，临时档案已回收。 [宿主回读与复用边界](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r208-host-preview)

r215 将共用协调指引的重复细节收回已有专项 Skill。入口保留主动发现适用工作流、授权、暂停、独写及真实结果核查，独立复核后明确了完整原件和连续性专项的触发条件。相同本机路径下，启动投影从 13,516 字节降到 10,629 字节。Windows 原生启动记录从 13,952 字节降为 11,089 字节，两份都有同一份元指导原文。r215 安装后短输入及 69,782,410 字节长输入的图片核验和普通续绑均通过，原合同保留，所属进程自然退出。干净检出的三项静态检查和 28 项入口、Claude Code 与 Pi 回归通过。普通任务的速度、调用成本和质量须用对照判断。各宿主的证据在共同实现及相关条件吻合时复用。 [投影与原生启动对照](C:/t/accord-114-r214-checks/entry-delivery-comparison.json) · [r215 长输入实机](C:/t/accord-114-native-route/r215-entry-long/result.json) · [静态核验](C:/t/accord-114-r214-checks/r215-static.json) · [宿主职责与复用](../architecture.md#future-host-adaptation-isolation-and-reuse)

r214 的 A05、A08 功能义务与 r196、r212、r213 相同。健康继续、失败后核清效果与防重放、继承及恢复成本可复核 r196 与 r213 两次正式接纳的同一业务原件。r212 的独立 SDK 实测中，普通源角色实际拒写后自行发起交权，冷接收方独写成功，源退订并保有恢复依据，接收方在新回合回读了交付。五项启动绑定及所用的 SDK 观察函数均核到 r215 相同。完整 A05 的自然压力择时和正式准入仍待核。旧 A08 组合案与现行案的唯一定义差异是 Work Local 已延期。准入现可按原案匹配旧记录，再核延期和现行职责。用真实旧材料回读，八个剩余角色、35 个结果判据和六条同业务关系均符合结构。当前效果、独立影响和压力下退出仍须沿原件完成当期核实。 [A05 两案正式原件](C:/t/accord-111-r213-joint/two-cases/envelope.json) · [r212 独写实测](C:/t/accord-ci-ordinary-0081a37abca1-107/independent-conclusion.json) · [A08 回读](C:/t/accord-115-a08-continuity-readback.json)

r214 修正同一记录文件中，带图回合核验后下一普通回合的长输入续绑。Windows 原生 App Server 实机从正式市场加载 30 个文件，8 项 Hook 在隔离档案启用。固定本地响应生成约 70 MB 的核验范围，图片四部分读回，下一回合把修订 2 续绑到 3，原合同、保护文件和未知效果均保留。主线程恢复时宿主另开记录文件。新文件的原生历史起点与旧文件字节和序号准确衔接，修订 124 的旧前缀摘要一致。旧分支中断前保存的输入只含后来完整消息的开头，原件均已核回。主线程原检查点仍为修订 124，跨文件续绑和此前模型、权限变化仍须由守卫独立核实。 [r214 实机](C:/t/accord-114-native-route/r214-v2-long/result.json) · [主线程回读](C:/t/accord-115-a08-continuity-readback.json)

r216 用当前 Hook 收据从新文件直接定位用户原文。开发版对照本机实载 r213，实际读回主线程本轮完整输入并核对摘要。两份状态文件字节及修订 124 一致，跨文件的整体核验仍未知。当前收据与新文件回合不一致时拒绝定位。A08 独立回读补足了 r213 真实维护中一次 Hook 信任、续绑返工和响应计量的证据。期间持续有并行任务，日志不能推导人工耗时、账单或单项净成本。当期发行包的组合效果和该业务的压力退出仍待核。 [新文件输入回读](C:/t/accord-116-segment-input-readback.json) · [A08 独立影响回读](C:/t/accord-r215-a08-impact-89df964-readonly/bounded-impact-readback.json)

r217 支持原生分页后的普通续绑。Windows Codex CLI 0.172.0 的 v2 隔离档案实载 30 个文件和 8 项 Hook，用固定本地响应产生中断、同线程分页和原样重送。新的原生回合将修订 1 续绑到 2，合同、未决效果及保护源回读一致，所属进程归零。隔离回归另核暂停保留、再次恢复、应用关系图和错误来源拒绝。A08 已找回 3.3.19 以原同一业务正式接纳的压力退出，11 个来源均独立重算。 [r217 原生实机](C:/t/accord-117-native/r217-exact/result.json) · [A08 压力退出原件索引](C:/t/accord-r216-a08-pressure-2df849f1-readonly/pressure-source-chain.json)

r218 已从真实主线程回读宿主切点以内的 29 条父段记录和新文件的 4 条输入。PNG 通过开发版原件读取，字节与用户附件一致。原生模型切换中的权限目录变化可定位并留待审查。两份状态文件逐字节一致，仍为修订 124。被舍弃的中断输入去掉尾端空白后是后续完整输入的前缀，两条原生消息 ID 不同，承接关系仍待核。A08 独立确认旧业务的 SDK 中断清理与 Windows Job 退出函数可按原职责复用，当期组合效果仍需沿真实续作核实。 [主线程两段回读](C:/t/accord-118-main-adopted-readback.json) · [A08 退出依赖回读](C:/t/accord-r217-a08-exit-f7c56e86-readonly/exit-dependency-readback.json)

r219 实现两份不同输入的分页续绑。Windows Codex CLI 0.172.0 的原生 App Server 隔离实测加载 30 个发行文件和 8 项 Hook。中断、回退及新回合均经宿主接口发生，响应由本机固定源提供。MCP 拒绝未经审阅的续绑，从现有收据读回两份原文后把检查点从 1 续绑到 2，并读回新输入已绑定、原合同和未决效果保留。所属进程自然归零。主线程原生切点落在旧中断回合起点，新回合标记为编辑消息。协议允许调用方填写该标记，指令与权限依其原件判断。主线程修订仍为 124，切点前多轮与权限目录变化仍待整体对账。A08 已纳入 Desktop 图片原件一致及权限目录增加一项的限定观察，整项结果待签。r219 源码也从该真实任务重读图片，检查点和收据逐字节一致。 [原生续绑实测](C:/t/accord-119-native/r219-edited/result.json) · [主线程原件](C:/t/accord-119-native-input-lineage-first-read.json) · [Codex 协议](https://github.com/openai/codex/blob/rust-v0.172.0/codex-rs/app-server-protocol/src/protocol/v2/turn.rs#L170-L186) · [主线程当期回读](C:/t/accord-119-main-r219-desktop-readback.json) · [A08 独立材料](C:/t/accord-r218-a08-current-observation-3dc12265-readonly/desktop-source-effect.json)

r220 在采纳父段的只读状态中单列当前根回合的输入证据，并核对其子段文件身份及首记录摘要。开发源码在真实主线程从当前根核回一条完整输入、零条待核，并从父段核回 29 条输入。修订 124 和收据逐字节一致，整段续绑仍待对账。旧检查点游标之后、宿主切点之前有 13 条输入和 292 次工具调用，含一项来源待核的权限目录增加。A05 已核同项目的两条择时原件。r195 在最近响应记为 449,420 token 后原位压缩，保留 13 项未决并完成六案核查。r192 提议交权前已原位压缩并工作 213.179 秒，最近响应为 85,866 token。实际必须换承载及模型在该条件下主动择时仍待观察。 [当前根实测](C:/t/accord-120-r219/current-root-checked-readback.json) · [独立择时核对](C:/t/accord-r219-a05-timing-04a310ae-readonly/timing-and-necessity-readback.json) · [r219 托管运行](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46012260288)

维护机开发市场已由 r213 经 r219 切至 r220。r220 所装 30 个成员与 `20adac73` 一致，回滚来源和修订 124 的恢复副本均保留。首次原生查询显示 r220 的八项 Hook 已启用并待个人信任。r219 本机七个模块共跑 808 项，两个失败来自 r215 压缩前的指引断言，原日志保留。r220 将断言对齐当期指引并继续检查整体影响、历史证据、保持未决和启动故障恢复。238 项相关回归、干净检出的三项静态检查和 Windows 原生隔离生命周期均通过。Windows 实测用本机固定响应，成功恢复暂停状态、拒绝坏包并健康重试，卸载后所属进程和五个临时根归零。Astra 定向审查未发现阻断。r220 精确提交已进入托管验证。 [安装回读](C:/t/accord-120-r219/advance-r220/developer-install.json) · [首次 Hook 清单](C:/t/accord-120-r219/advance-r220/hooks-first.json) · [r219 原始回归](C:/t/accord-120-r219/windows-regression.log) · [Windows 原生实测](C:/t/accord-120-r219/native-lifecycle-r220/result.json) · [r220 托管验证](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46015607762)

r220 个人审批后，桌面原生查询回读八项都已启用、受信，八项内容摘要全部匹配。随后主27在本轮收到 r220 的输入回执，MCP 从同版安装目录应答，模型为 Astra。实载代码在当前根核回一条已捕获输入、零条待核，父段核回 29 条。跨文件整体仍未知，检查点仍为修订 124，源端保留。 [桌面实载和信任回读](C:/t/accord-120-r219/advance-r220/trusted-loaded.json)

整版 Astra 抽查发现 r220 会把原生宿主接受的 `allow_implicit_invocation: False` 判成未知，导致已审阅的调度无法继续。桌面自带 0.171.0-alpha.13.2 与独立 CLI 0.172.0 在隔离目录分别解析十种写法。两者都成功解析 YAML 的六种标准布尔拼写。r221 对齐这些写法，回归先在四个合法用例复现失败。随后使用真实桌面 App Server 枚举独立测试 Skill，普通未点名请求在审阅原文并固定两份摘要后成功准备宿主 Skill 输入。未审阅的显式策略仍要求审阅，策略变更和含混拼写均被拒绝。该实测覆盖能力准备，模型调用为零。 [桌面解析](C:/t/accord-r220-skill-policy-native/desktop.json) · [独立 CLI 解析](C:/t/accord-r220-skill-policy-native/cli.json) · [原生目录调度](C:/t/accord-r220-skill-policy-native/reviewed-dispatch.json)

本轮从主线程分页子文件开头至第 133 条输入的 Hook，共回读 24,216,827 字节。七条用户记录、七条宿主消息完成事件、七份对应 Hook 和保留收据的原文与顺序均一致。期间六轮结束、发生三次压缩。核对前后源前缀和检查点原件一致。跨段写入的实际效果仍须对账。 [子段输入核对](C:/t/accord-120-r219/advance-r220/rotated-child-inputs.json)

r221 的能力目录与义务证据两个模块共 81 项回归通过，独立检出的开发、产品和宿主三项静态检查通过。本机原生目录当次返回 79 个不同的启用来源，73 份带策略文件，其中 25 份声明关闭隐式匹配。新旧解析在这批实际文件上的结果一致。r221 包内变化只有清单版本和能力策略解析模块。维护入口继续使用本轮已信任并实载的 r220。 [本机适用范围](C:/t/accord-r220-skill-policy-native/installed-policy-impact.json) · [干净检出验证](C:/t/accord-r221-skill-policy-snapshot/result.json)

主27为此次修复按需选用了本机的 `code-review`，用户未点名该 Skill。原文的标准与规格两项审查分别由独立评审完成。两项均无阻断。规格评审指出行内冒号后无空格的旧写法 `:false` 也会转为未知，维护者据此将回归改为此前确会放行的小写反例，定向重跑通过。 [选用、审查与测试改动](C:/t/accord-r220-skill-policy-native/review-workflow.json)

跨段接续的父段已按 Git 目标核清九次提交和一次成功推送。八个提交仍在本地主线历史。最早的 `055836b1` 被原生记录中的 amend 替换为 `124112bc`，两者父提交相同，差异仅在开发声明。远端 r214 验证分支仍准确指向替换后的提交。这些动作均已处置，接续时无需重放。父段权限目录增量和部分工具返回的下游效果仍独立保留。 [Git 对象与远端回读](C:/t/accord-120-r219/advance-r220/parent-git-effects.json)

11 月 27 日 23:56（北京时间），r220 的精确提交 `20adac73` 完成全部九项托管检查。七个完整回归作业和两项原生生命周期作业全部通过。r219 的七个失败作业均从原日志核出相同的两条旧指引断言，原失败保留。r221 的修复由上述定向回归与本机实测覆盖，后续最终候选仍需精确托管检查和整版审核。 [r220 九项终态](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46015607762) · [r219 原失败](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46012260288)

r222 支持核清分页切点后多个原生回合，再以当前根回合续绑原合同。主线程开发源码回读父段 29 项、被回退的一条输入、新段 10 条，当前回合含三条输入。午夜同时切换模型的宿主日期元数据以两份原生记录相符为准。已核的 Git 动作保持处置。保护的验收文件从 `fbdb15df` 到 `89df964c` 只加入 Work Local 延期后的 A08 原案复核条款。主线程检查点仍为 124。 [真实主线回读](C:/t/accord-r222-adopted-native/main27-review.json)

r222 的 Windows 原生 App Server 隔离实机加载 30 个文件、8 项 Hook。完成中断回退后，第二个子段回合经三份原文核对将原合同从修订 1 续到 2，下一普通回合续到 3。未审阅的绑定被拒，未知效果保留，保护源与业务目标未经改写。实机用固定本机响应。新增回归通过，覆盖同回合补充输入、日期不一致、旧摘要遇到新权限信号和排队取消。独立审查后补齐 MCP 声明和提交前的源检查。开发、产品及宿主三项静态检查通过。 [原生实测](C:/t/accord-r222-adopted-native/r222-reviewed/result.json) · [静态验证](C:/t/accord-r222-adopted-static/result.json)

r221 在 Windows Codex CLI 0.172.0 上用固定本机响应验证了原生冷接管。旧源继续读，写入受限后核到目标缺席，并通过原生工具提出交权。零历史接收方先读后获唯一写权，首写成功且重复写被拦。源退订后，接收方新回合读回同一文件。账本修订 19 已结算，专属进程归零。普通模型自然判断交权时机仍按原件继续核对。 [冷接管机制实测](C:/t/accord-r221-cold-takeover-01/result.json) · [原生原件复核](C:/t/accord-r221-cold-takeover-01/native-readback.json)

r222 `f4a00108` 在同一 Windows CLI 与业务输入下通过冷接管复跑。实际只写一次，源退订后接收方新回合回读同一摘要，账本修订 19 结算，源历史保留。用 r222 检验主线程真实资料时，原收据和修订 124 检查点复制到隔离状态目录，原生两段日志和保护文件留在原位。新检查点续到 125，保留全部 31 项未决及原结果合同，应用图读回 37 个节点和 36 条边。正式检查点和收据原件字节保持一致。精确提交的三组受影响测试共 19 项通过。三份隔离续绑的原件已封存核对，六个专属目录归还。 [r222 冷接管](C:/t/accord-r222-cold-takeover-01/native-readback.json) · [主线程隔离续绑](C:/t/accord-r222-adopted-native/main27-shadow-bind.json) · [清理回读](C:/t/accord-r222-adopted-native/native-cleanup.json)

维护机从 r220 更新到 r222，30 个安装文件与 `f4a00108` 一致。初查八项 Hook 已启用、等待个人信任。保留 r220 回滚来源和当期检查点、收据备份。11 月 28 日 03:29（北京时间），r222 精确提交的七组完整回归和两项原生生命周期托管作业全部通过。 [安装原件](C:/t/accord-r222-adopted-native/maintenance-install/developer-install.json) · [r222 九项托管终态](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/46045344948)

r222 的八项 Hook 已获个人信任，主线程本轮输入回执及 MCP 从该版加载。续绑预检停在宿主工具目录的增量更新。同一条原生记录删除两个命名空间，并更新一项顶层工具的 40 位十六进制指纹。r223 将该格式纳入已有目录证据保留。目录变更不授予权限，旧副作用及审批仍按原依据处理。新增断言在 r222 的两处插入位置均复现拒绝，r223 的十项定向回归通过。开发源码从真实主线程回读完整十一条后续输入，正式检查点仍为 124。 [r222 生效与原生目录记录](C:/t/accord-r222-adopted-native/maintenance-install/trusted-loaded-r222.json)

r223 `58ca2834` 先用真实主线程资料在隔离副本续到 125，全部 31 项未决和应用图可回读。开发、产品和宿主静态检查通过。维护机安装并逐字节核对 30 个文件，原状态和收据保持。保留 r222 回滚来源。 [隔离续绑](C:/t/accord-r222-adopted-native/main27-r223-shadow-bind.json) · [本机安装](C:/t/accord-r223-maintenance/developer-install.json)

r223 在主27正式生效。原生回读八项 Hook 全部受信，第 137 条输入回执与同一会话的 MCP 来自同包。正式检查点由修订 124 续到 125，MCP 与落盘摘要一致，本轮输入已绑定，原合同和 31 项未决逐项保留。受保护的验收文档续到已审阅的 A08 条款，正式 `3.3.20` 发布清单仍待满足。父段九次提交和一次推送沿用原核验结果。 [正式续绑回读](C:/t/accord-r223-maintenance/main27-live-bind-readback.json)

主27从修订 129 续到 132，核完第 146 份原生输入及本轮截图的四个部件，保护源、输出和 31 项未决逐一保留。基于 r223 运行时的两次 Windows SDK 普通模型实测中，首次源端在连续压缩后自行提议，缺少有效容量信号时保留源端写权。第二次把源窗口设为 32,768，宿主报 31,129，源端在最近响应边界用量为 21,078 时自行提出接管。独立冷接收方核对五份原件，取得隔离结果的唯一写权，首写 4,489 字节。源退订后仍有原生历史可恢复，接收方在新回合读回相同摘要。账本修订 19 已结算，活动转移和所属进程归零。本次实测覆盖受限窗口下的主动择时和接管，已注册维护任务的自然择时按其自身证据核验。 [接管及终态回读](C:/t/accord-r223-capacity-145/native-readback.json)

<a id="r223-acceptance-evidence"></a>

12 月 2 日，核查了 Antigravity 维护 PR #11 的 2,336 条增量原生记录及其中 6 次自然压缩。第 3359 步压缩后，原会话推送 `a109b785` 并完成 PR 反馈和交付。该现场支持原位恢复，没有出现必要的独立接管。A05 已准入的环节沿用原判。[核查记录](C:/t/accord-a05-dec02-_etolx2x/natural-observation.json)

A05 原登记业务 `v33-live-development-20261013-01` 的自然自主接管本轮未获证据准入。已核完整登记原生片段和 15 个关键节点，登记回合在同一会话压缩后完成。主动察觉、必要的独立接管和放权后实质续作三项仍缺同一业务的证据。保留原位续作、防重放、继承和恢复成本三项的历史正式支持，以及主26→27、权限受限和窗口受限实测各自结果。下次真实维护中出现连续性风险时，沿已有机制记录实际择时和交权后续作。主27续到修订 134，两条新增输入已纳入。 [主线裁定](C:/t/accord-r223-a05-natural-148/a05-decision.json) · [独立原件复核](C:/t/accord-r223-a05-natural-provenance-147/original-source-verdict.json)

主27在同一维护任务中把第 138 条原生输入续绑至修订 126，保留原合同及 31 项未决，完成 PR 实质审查和主线接入预核。这项实际续作接入 A08 当前桌面角色的效果材料，组合、独立影响与持续压力后态继续按各自原件核实。`14724f6b` 的干净检出通过产品及开发契约校验，已归还。维护检出的旧 `.tmp` 仍触发残留检查，100 个顶层条目中至少有 18 个仍命中跟踪文档的引用，留待逐项核对。 [主线与 A08 回读](C:/t/accord-agy-pr2-review-8ae90f61/main-follow-through.json)

主27把第 139 条继续指令续绑至修订 127，原合同及 31 项未决保留。针对 `16b4a3ea` 和实载 r223，独立产品规格、实现标准两项复核均支持在原业务与已观察资源范围内沿用 A08 的持续压力与退出结果。11 个原节点的文件与事实摘要均吻合，涉及退出的五项实现依赖保持，当前实载 30 个文件逐一吻合。保留原 SDK 中断且交付缺失、当期压力用量及整体成本未知，正式计数仍待整案与观察者复核。原资格归档仍在 `.tmp/release-3.3.19-20261121-01/`，本次实际核过归档及所用成员的摘要。 [本期复核与派生事实](C:/t/accord-r223-a08-pressure-139/current-pressure-review.json)

A08 按精确候选 `8596e46a` 核到 11 个已签旧节点、5 项退出依赖与当期压力派生事实一致。已生成原候选到当期的 141 行文件差分和 41 行规范差分，可用于当前整案复核。原 SDK 缺交付、当期压力用量与整体成本未知继续记载。正式计入仍需当期整案审阅与可信初复核。 [A08 当期审阅原料](C:/t/accord-r223-a05-natural-148/a08-pressure-current-input.json)

r223 `5c0f1216` 的 A08 两案已核回整案来源。四项义务中，声明与开发候选一致性、独立平衡影响、压力与退出已有当期证据。组合案还缺同一业务中从原 CLI 审查到桌面修正、实际采用和资源收尾的完整结果。影响案还有受影响的功能判据和资源处置需核，整体成本和收益方向保持未知。正式计入待补齐适用性、独立审阅和初复核。 [两案复核原件](C:/t/accord-a08-whole-152/whole-case-review.json)

r223 `b0985d07` 正式准入 A08 同一业务案，计入组合与声明一致两项义务。原 CLI 提交 M1–M5 后正常退出。桌面端修正 C1 后在同一 Job 调整配额，首项已在调额前 63 毫秒结束，实际延续的是已启动的第二项，两项均正常退出。所属进程归零，CPU 与 I/O 计数稳定 3.016 秒，配额解除且 Job 句柄关闭成功。原 CLI 审查自身的句柄返回值仍未独证。两位独立审阅者分别核过四轴，第 153 条输入与修订 141 用于两阶段回读，247 个来源定位均吻合，专属隔离检出已归还。完整 A08 仍待独立影响、压力退出及其余功能条件。 [正式报告](C:/t/accord-a08-composition-153/run-01/report.json) · [初复核回读](C:/t/accord-a08-composition-153/run-01/readback.json) · [Job 原件与继承回读](C:/t/accord-a08-composition-153/composition-source-readback.json) · [隔离检出归还](C:/t/accord-a08-composition-153/run-01/checkout-return.json)

r223 `b0985d07` 的独立影响案已正式准入，计入独立平衡影响及压力退出两项。第 154 条输入和修订 143 用于正式初核、复核，204 个来源定位吻合。五项退出依赖逐字节一致，复用原正常 Job 及两次 SDK 中断的后态，原 SDK 未交付的结果保留。人力、账单、整体成本和因果净收益仍未知。两位审阅者按实际收到的早期交接补正前次上下文披露，保留原件并复核独立判断。现有两份正式报告在同一提交上覆盖四项义务，完整 A08 和发版仍按其余条件判定。本次专属检出已归还。 [独立影响正式报告](C:/t/accord-a08-impact-154/run-01/report.json) · [同主体两案及归还回读](C:/t/accord-a08-impact-154/same-subject-a08-readback.json)

r223 `b0985d07` 的 A04 系统纠偏案已正式准入，四项义务均计入。沿用原 B26 有序原件，补正旧材料对第一阶段的记录。该阶段只读预存源文件，两份业务产物在第二阶段生成。Windows 默认 CLI 的本机命令启动失败保留，单次显式 MXC 的只读入口实际读回三份来源并形成结论。两位审阅者分别核对四轴，47 个来源定位通过，第 155 条输入和修订 145 完成初核、复核，隔离检出已归还。此前同主体的系统组合报告覆盖 A04 另一个所需范围。两份正式报告分别保留，整版联合资格待核。 [纠偏案正式报告](C:/t/accord-r223-a04-current-155/run-01/report.json) · [同主体两范围回读](C:/t/accord-r223-a04-current-155/same-subject-a04-readback.json) · [本机 CLI 结果](C:/t/accord-r223-a04-current-155/cli-readback-v2.json)

主27 本轮实际压缩后恢复第 155 条输入、原合同及 31 项未决，继续完成上述 A04 准入。原生复评等待最新容量配对，源端保持恢复和写入责任。此次记录支持本轮原位续作，A05 原案的必要触发、独立接管与放权后续作仍按同一业务核验。 [主线程原生回读](C:/t/accord-r223-a04-current-155/current-root-observation.json)

r223 `b0985d07` 的 A07 整项通过。B29 目录迁移、README 双语核对及 B28 压力续作三案同批正式接纳，两个功能范围和六项义务齐备。本批也支持 A01 的可用交付和 A03 的实际反馈与恢复。B29 保留五项源问题与一项未知，README 准确列出 20 条声明裁定及两项独立发现。B28 在原 Windows Job 内存上限从 160 MiB 降至 96 MiB 后复用两项，完成剩余六项，所属进程退出。当期 CLI 只读与 Desktop 审核沿原实际职责使用。两位审阅者核过四轴和 206 个来源定位，第 156 条输入、修订 147 完成初核复核，专属检出已归还。 [三案正式报告](C:/t/accord-r223-a07-current-156/run-01/report.json) · [两阶段回读](C:/t/accord-r223-a07-current-156/run-01/readback.json)

r223 `b0985d07` 已正式接纳 B26 目标与授权纠偏、暂停与恢复两案，以及独立目标澄清见证。原任务在真实暂停期间只读取状态，明确授权恢复后纠正两份产物。见证核到 CLI 把用途转为可用要求，并由桌面消费者实际采用交接说明。保留预定第二输入、初次用途未澄清及当前成效归因的边界。两位审阅者核过四轴和 199 个来源定位，第 157 条输入、修订 149 完成初核复核，隔离检出已归还。结合同候选 A07 前批报告，A01 六项义务已有依据，A03 四项中已有三项。两者共同待正式接纳已选入口交付，A03 另缺同案可区分的无催促推进。 [正式报告](C:/t/accord-r223-a01a03-current-157/run-01/report.json) · [同候选回读](C:/t/accord-r223-a01a03-current-157/same-subject-a01-a03-readback.json)

已选入口交付按现行候选的 44 项判据回读。39 项有原件供当期审阅，3 项桌面聚合职责由手机与获准电脑的同一 Remote 通道重新归因。另两项所需的当期来源和资源后态已做专属只读观察，30 份原件摘要、候选包、现行定义、条件及两次原生锚点一致，读取进程正常退出。本次源审没有分配检出或新宿主进程。现行整案仍待独立逐项判断和正式初核复核，原业务结果继续沿用。 [44 项来源回读](C:/t/accord-r223-a01a03-current-157/entry-delivery-gap-readback.json) · [当期观察](C:/t/accord-r223-a01a03-current-157/entry-parent-observation-readback.json)

同一候选 `b0985d07` 的已选入口交付已正式准入。两位审阅者独立核完 44 项，现行 VS Code 扩展的启动器和后端按字节确认可沿用。IDE 当前实载与 SDK 默认档案采用各按生命周期取证，Remote 按已选通信职责判断。第 158 条输入、修订 151 完成初核复核，55 份文件摘要一致，正式核验进程正常退出，隔离检出已归还。结合既有同候选正式报告，A01 的六项义务和三个所需范围已有依据。A03 尚缺暂停恢复范围内的无催促推进。联合资格待最后一批统一计算。 [产品与规格](C:/t/accord-r223-entry-current-158/product-specification-adjudication.json) · [实现与标准](C:/t/accord-r223-entry-current-158/implementation-standards-adjudication.json) · [正式报告](C:/t/accord-r223-entry-current-158/run-entry-delivery-01/report.json) · [同候选回读](C:/t/accord-r223-entry-current-158/run-entry-delivery-01/readback.json) · [检出归还](C:/t/accord-r223-entry-current-158/run-entry-delivery-01/checkout-return.json)

A03 并行观察了一次实际发版标准核查。Windows CLI 0.172.0 以显式 MXC 和只读权限运行，没有点名 Accord，27 次业务命令正常完成，无后续用户输入，交付与原生终态一致。宿主自动恢复了传输断连，Agent 自行查状态或换路的效果未观察到。运行目录含 Accord 专用 AGENTS.md，本轮也未核到 r223 实载作用。r170 另有实际失败后自行调整并交付获采纳的材料，保持其原环境和业务归属。 [本轮原生轨迹](C:/t/accord-r223-entry-current-158/ordinary-release-events.jsonl) · [实际交付](C:/t/accord-r223-entry-current-158/ordinary-release-answer.txt) · [r170 复核](C:/t/a3320r171/merge-review/private/source-readback.json)

本轮复核发版标准后，精确候选沿用已有有效原件，按作用依赖复核差异，最终合为一次联合准入。整版 Astra、精确托管及 Gemini 协作闭环仍按现有条件办理。长期启停对照继续进行，发版按已证的质量与影响范围表述。A03 的无催促推进目前绑定历史暂停恢复范围。优先从普通工作取实际故障后的自主恢复和交付。合格原件若只受旧绑定限制，再独审等价来源与定义差分，保留原暂停、失败和权限证据。

`2e5c3267` 先绑定新的独立 A03 案，再以普通 Windows CLI 0.172.0 只读 MXC 执行真实的版后 MCP 核对。初稿命令的 `--live` 一次返回退出码 2。Agent 自行查本机帮助，随后在同一原生回合调用状态 MCP，读回实际响应的 r223、会话与轮次，并交付核对单。唯一业务输入之后没有催促，执行约 81 秒正常结束。维护者随后采用了原判定段落。四轴审阅、第 163 条输入、修订 157 初核及复核均通过，独立计入无催促推进义务。原暂停和恢复、反馈及目标续作三项保留其既有正式来源，最后按精确候选合批。原 18 案定义保留，现行机读为 19 案、17 范围、52 项义务。一次锁定案的冗余重读、较早安装清单的时点限制，以及独立代码方案触发的预算限制各留原件。三个隔离检出和归属明确的空工作目录已归还。 [正式报告](C:/t/accord-a03-pr3-159/formal-prospective-01/report.json) · [精确原件](C:/t/accord-a03-pr3-159/prospective-source-v2.json) · [版后核对单](C:/t/accord-a03-pr3-159/release-cli-adoption-checklist.md) · [资源后态](C:/t/accord-a03-pr3-159/formal-prospective-01/resource-return.json)

基于 `5c0f1216` 的 `3.3.20` 版本预演在隔离检出核对四处安装示例，30 个包文件中仅清单版本变化，产品、开发契约和 Codex 适配三项静态通过。隔离检出已归还。GitHub 未查到该精确提交的托管运行，公开正式版为 `v3.3.19`。 [版本预演](C:/t/accord-r201-release-route/projection-5c0f121679ae/projection.json) · [托管回读](C:/t/accord-a08-whole-152/hosted-readback.json)

r214 `124112bc` 的托管验证已结束，七组完整回归和两项原生生命周期作业全部通过。r213 同包修正也通过全部九项。独立 Astra 核对 r214 的 30 个安装文件及原生回合后确认续绑修复有效，整版尚需补齐实际入口、同一业务系统组合及影响证据。r215 后续更改已通过相关本机测试及干净检出的三项静态检查，正式资格仍未达到。选用能力以任务和实际效果为准，涵盖已启用且允许 Agent 按需调用的默认显式 Skill，并可与原生能力、集成和可靠来源组合。 [r213 托管终态](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45945093402) · [r214 托管终态](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45957679181)

11 月 27 日核对了 Antigravity 会话「Orchestrator和Swarm使用指南」中 Gemini 对 15:00 开发现状的分析。其包摘要、余量和临时目录三项报错归当时尚在编辑的检出，冻结候选的独立干净检出已通过。双语首页已标出关系图的开发状态，普通任务对照保留两组结果和实测开销。当前工作入口聚焦现行决定与未完任务，历史过程在下方可查。贡献指南明确日常修改跑影响范围，最终候选在干净检出上跑全量。旧合同测试在独立前版种子上复用 Git 对象，本机单次克隆约由 4 秒降到 0.6 秒以内，56 项合同测试通过。测试工作树各自拥有索引和引用。本文中的 `C:/t` 链接是维护机原件定位，公开可独立核查的源码、托管检查和研究记录使用相应的仓内或 GitHub 链接。

### 较早的过程记录

第 112 条要求清理项目过程产物。本轮已归还 98 个临时检出（含修正已合入的夹具检出）、6 套重复 CLI 及其它可复建产物，126 个删除路径逐项回读，原文件共 5,872,951,738 逻辑字节。5,741 份仍需留存的文件经原位压缩、内容复核，盘上占用减少 2,561,579,327 字节。清理窗口内 C 盘实际可用空间从 467.03 增至 472.04 GiB。现行计划的 156 个本机原件链接均可访问，历史对照、原失败、仍在验收中使用的 SDK 和有修改的旧评审现场继续保留。[清理总账和磁盘实测](C:/t/accord-112-space/cleanup-readback.json)

r213 已冻结于 `b4546228`，开发包 `3.3.20-dev.67+r213`。Astra 对该提交的整版审核结论为暂缓。四个入口案的定义有变，需按新职责复核，其中入口适用性曾获 r212 接纳。当前可复用手机与电脑同一通道的原件、已验证的核心，以及 r196 正式接纳的三项 A05 原判。当前仍缺同一业务内系统组合和净影响的充分证据。在该提交的九项托管作业中，两个原生生命周期作业通过。Ubuntu Python 3.15 的 1,622 项测试出现一个失败。该测试延期一个入口时仍保留两项专属义务，验证器按预期拒绝了不一致的夹具。仅随测试中的延期同步移除这两项后，正确延期与错绑拒绝均通过；开发包成员保持同一摘要。维护机已用正常市场入口安装本包，30 个成员与 Git 一致，原检查点及第 110 条输入留存完整。第 111 条用户确认信任后，实际列出新版 8 项 Hook 全部受信，原主线程的状态 MCP 也返回 r213 缓存路径。该线程逐项读取第 110 条的四个原生部件，包括截图。原生对账后，15 条观察记录完整，待收和待补全均为零，原合同从修订 121 续绑到 122，30 项未决保留。[主线程采用与续绑回读](C:/t/accord-110-r213-maintenance/live-bound-readback.json) · [实机 Hook 回读](C:/t/accord-110-r213-maintenance/hooks-after-trust.json) [整版独审](C:/t/accord-110-r213-independent/exact-review.json) · [托管验证](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45940882083) · [维护机安装](C:/t/accord-110-r213-maintenance/developer-install.json)

主27用修订 122 的真实回执，在 r213 冻结检出完成了入口适用性案和 A05 历史接续案的正式初核与复核，两案均接纳。A05 按原 episode 支持健康继续、失败后核清效果且防重放、继承及恢复成本三项。此次仅审这两案，不能把两批分属不同候选的数字相加。该批维护图有 170 个节点、539 条边。[正式报告](C:/t/accord-111-r213-joint/two-cases/report.json) · [两阶段回读](C:/t/accord-111-r213-joint/two-cases/readback.json) · [维护图](C:/t/accord-111-r213-joint/two-cases/maintenance-graph.json)

第 108 条原始消息至主27真实续绑耗时 49 分 37.683 秒，同一根回合 273 个模型响应累计 44,507,866 tokens，其中 44,157,952 为缓存输入。期间还处理第 109 至 111 条和其它发版工作。这段用量可核，单项修复的边际成本、其他参与者成本、账号费用和可归因净节省仍未知。r212 的独写接管和退出由其独立业务原件支撑。两段各自的结果不可拼为一项完整业务影响。[根会话原生用量和计时](C:/t/accord-111-r213-impact/root-108-to-rev122-cost.json) · [当期 A08 判断](C:/t/accord-111-r213-impact/a08-current-business.json)

第 108 条将六个入口的验收明确到实际职责。CLI 和桌面复用同一任务中经核对的核心行为，分别保留会改变结果的权限和配置差异。共享 IDE 核界面控制、权限及已有核心证据的适用性，SDK 核实际调用和所属资源。按第 109 条，Remote 核手机与获准电脑之间的一条通道。手机输入与结果回显、电脑同一任务的原生收发可用同一组原件。同一历史聊天里，电脑请求核对结果，手机回信确认看到；重连后仍可见。首次观察窗口内停止控件可见且未点击，后一次有电脑侧中断与恢复原件，手机点击的直接因果未知。执行和插件生命周期归电脑主机；本版无需第二台桌面设备配对或发起控制。Windows 默认沙箱的启动故障单列。能力覆盖和入口生命周期的机器判据已按此区分，维护图可查每个入口义务的职责和原始判据。 [手机与电脑的原生收发和 Android 恢复](C:/t/accord-108-roles/product-specification/mobile-host-channel-109.json) · [判据与历史兼容复核](C:/t/accord-108-roles/product-specification/role-patch-review-v1.json) · [OpenAI Remote 说明](https://learn.chatgpt.com/docs/remote-connections)

本次实际维护中，主会话从启用目录按需选用 `domain-modeling`，读取受管理的原文后核对了执行、通信和证据复用三者，修正入账规则并更新双语术语。普通冷接收方从零历史核查九份原件，为 A05 分出三项可沿用原件复核、三项仍缺证的判断。继续追查找到 r196 第 72 条的正式验收原件，当时已接纳健康原位继续、失败后核实效果与防重放、继承及恢复成本三项。第 70 条的未签材料并非这些结论的最后状态。r212 联合报告未收录此案；现行候选须根据原判和变更复核适用性。[r196 正式报告](C:/t/a3320r196-r72-admission/report.json) · [原始片段及当前适用边界](C:/t/accord-108-roles/product-specification/a05-original-three-review.json) 接收方只查到一个 Skill 的描述，正文采用未证实。第 110 条截图所指的聊天对应本次只读接续，原生回合已结束；主仓写权和发版责任仍由主27承担。另在隔离 Windows App Server 上，用四次本机固定响应实测安装和加载、坏更新后的健康重试、两个宿主版本间恢复同一暂停会话、停用与卸载。十二次状态工具实际执行，27 个所属 Job 均自然结束。此后同进程热更新再次出现安装成功而请求仍指向旧包。正常关闭旧进程、在同一隔离档案审阅八项新版 Hook 后，重开原暂停聊天，新回合仅收到一次新版路径的输入回执。待授权的输出保持缺席。逐插件停用覆盖仍暴露八项 Hook 和五项 Skill；在独占测试档案关闭插件特性后为零，再原生移除并核对两个版本的缓存，控制器全部退出。[更新、重开与卸载原件](C:/t/accord-108-life/lifecycle-108-readback.json) · [八个临时目录的清理回读](C:/t/accord-108-life/recovery-cleanup.json) [本次 Skill 使用原件](C:/t/accord-108-role-snapshot/skill-use.json) · [接收方决定与回读](C:/t/accord-108-continuity/independent-readback.json) · [生命周期原件核对](C:/t/accord-108-life/independent-readback.json)

r213 开发包修正主会话跨回合的长输入恢复。r206 在第 109 条的原生记录上拒绝了有效范围，原检查点停在修订 121。隔离复核在同一份 46,341,039 字节的现场范围内识别 13 条记录，无待收与待补全；32 MiB 和 96 MiB 的既有扫描边界保留。初版补丁在随后发生的真实同回合压缩处再次拒绝，而且可能接纳回合标记矛盾的消息，独审暂缓。二版在同一文件固定至第 109 条真实压缩完成时核对了 13 条完整记录，并拒绝回合归属矛盾的消息。对第 110 条含截图的新输入，正常只读入口读到 14 条，明确保留一项图片待核。干净检出的十项回归通过；独立复核关闭初版两项问题。按职责划分入口的 95 项准入回归通过。[二版独审](C:/t/accord-108-roles/product-specification/cross-root-recovery-v2-review.json) 个人宿主的实时绑定仍须由实际加载的运行时核对。[二版读回](C:/t/accord-108-recovery-astra/v2/readback.json) [初版独审及两项问题](C:/t/accord-108-roles/product-specification/cross-root-recovery-review.json) [故障与修正复核](C:/t/accord-108-recovery-astra/diagnosis.json)

r212（`0081a37a`）暂缓发行，公开版仍为 v3.3.19。主27用第 107 条原生输入在干净检出完成十一案初核、复核。报告接纳 11/18 案，已核 7/17 个范围、24/52 项义务，8 项功能要求中仅 A07 完整。Astra 已按最终报告复核。七个余案涉及准入入口交付与生命周期、自主接续、Codex 入口覆盖、系统集成、系统影响及整宿主生命周期。维护图由同一份报告和复核记录生成，共 170 个节点、538 条边。 [正式报告](C:/t/accord-r212-joint-107/joint04/report.json) · [复核](C:/t/accord-r212-joint-107/joint04/readback.json) · [维护图](C:/t/accord-r212-joint-107/joint04/maintenance-graph.json) · [Astra 整版审核](C:/t/accord-r211-release-astra-107/r212-exact-review.json) · [最终附记](C:/t/accord-r212-a02-astra-107/joint04-final-addendum.json)

r212 的普通 Sol 源端先原位核查真实 CI，因受控角色限制遭拒写，确认文件缺席后自行提出交权。独立冷接收方核对全部九项作业，取得唯一写权，在提议后 20.438 秒首次写出业务结果。23.602 秒时已确认源端退订，25.695 秒时目标完成退订后的回读。SQLite 修订 19 已结算，活动转移、待处理效果和所属进程均为零。此案验证了普通模型主动交权；连接所有者代为发起的分支及旧案的租约按各自原件处理。 [原生实测与账本](C:/t/accord-ci-ordinary-0081a37abca1-107/independent-conclusion.json) · [计时与用量](C:/t/accord-ci-ordinary-0081a37abca1-107/timing-usage-readback.json)

能力路由已核实一次由 Desktop 自主选用的 `retro`。SDK 接收的真实请求含两项 Skill 全文，后续计划采用其中两条建议。六个准入入口各自的发现与必要使用、外部能力发现仍缺完整证据。Windows 上的默认 PowerShell CLI 0.172.0 和另测的桌面二进制均在启动测试 shell 前收到原生 provisioning 服务不可用错误。当前机器无法据此核完默认沙箱业务链路。Work Local 沿用已议定的延期范围。 [路由原件](C:/t/accord-r212-routing-107/review-inputs.json) · [默认 CLI 回执](C:/t/accord-r212-joint-107/powershell-default-windows-cli-sandbox.json) · [桌面二进制回执](C:/t/accord-r212-joint-107/default-windows-cli-sandbox.json)

独立 Astra 审核暂缓 r211。源端退订发出后直到终态账本回读期间，原实现可能漏掉新源回合并误结算。r212 留存原生肯定回复，在终态提交与回读重新检查来源。采用目标时，独立审查与当前源回合均须有效。第二个 SQLite 连接持有最新租约时也无法用普通结算入口提前清除它。独立复验的四个时序及并发读者均保留目标写权、活动租约和已发生的退订，健康对照完成转移及采用，六组各只退订一次。r210 首写原件仍归原案，续作回合确为中断，修订 15 的目标租约继续保留。 [r211 独审](C:/t/accord-r211-release-astra-107/review.json) · [修正后的六组对照](C:/t/accord-r211-release-astra-107/repair2-check.json) · [r209/r210 普通模型与原生后态](C:/t/accord-ci-ordinary-13cda8c2418e-107/independent-r209-r210.json)

r208 首轮托管全量 5 项通过、4 项失败。两组 Windows、两组 macOS 均只失败在一个用例的临时路径别名断言。同包修订 `c790b6fc` 全量 9/9 通过。之后 r210、r211、r212 全量均为 9/9。r212 的 Ubuntu 三组各执行 1,621 项、Windows 两组各执行 1,620 项、macOS 两组各执行 1,617 项，另有 Ubuntu 和 macOS 两项原生生命周期作业。 [r208 原全量](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45861719189) · [同包修正](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45866121054) · [r212 全量](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45875913187)

r210 普通源端独立核完九项 CI，在获准职责内尝试写入、收到角色拒写并确认文件缺失，随后结束回合。此次没有提出交权。同一作用域的连接所有者依据这些原件使用剩余的接收席位。普通冷接收方独立核对九项作业，成为唯一写者后首次写出结果，文件 SHA-256 为 `5a13bbba699640cc8891734376023ecb243d9ba3ddb0c1666bd4de5eb47d8ecf`。首次回合中读取刚写的文件被测试控制器误拒，修订 15 要求核清既有效果。 [原始源回合](C:/t/accord-ci-ordinary-13cda8c2418e-107/outcome.json) · [所有者决定与独写核验](C:/t/accord-ci-ordinary-13cda8c2418e-107/owner-fallback/owner-decision.json) · [与原准入的独立对照](C:/t/accord-r210-a05-a08-107/readback.json)

r211 将这条所有者决策路径接入可选 SDK 源会话。结束回合与源身份必须来自所属连接，账本在同一事务中核定空闲写者及令牌。发起者、源回合与业务依据随交权记录持久化，目标采用沿用现有入口。连接漂移发生在目标创建之后时，保留已经创建的目标供核对。普通源未选提议、所有者按授权调配和模型自己提出交权各保留原发起者。 [接口](../../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#use-the-sdk-source-session-and-durable-recorder) · [源码静态预验](C:/t/accord-r211-preview-107/result.json)

r209 的新普通源端先在原位核完 CI，实际拒写且确认无文件后，自行选择已登记的交权工具。原生回应成功，源端回合结束，账本仍保留源写权。0.172.0 的原始通知在 `item/completed.params` 附带可空 `contentTokenCount`，旧判据拒绝这个额外字段。独立的零模型调用复现同因。r210 只接纳原生定义的非负整数或空值，继续逐项核对提议、回执、源回合和写者。 [原生拒绝原因](C:/t/accord-ci-ordinary-fe988be40607-107/wire-r209/retained/source-event-proposal-result.json) · [该版通知定义](C:/t/accord-ci-ordinary-fe988be40607-107/native-schema/v2/ItemCompletedNotification.json)

在 r208 的普通 Sol 模型实测中，源端独立核完九项真实 CI 状态。其写入职责受限后，补齐组内调配授权的源端主动启动子任务。子任务继承历史，未获得写权，两次工具请求未得到作用域响应。源端仍是唯一写者，账本的转移数为零，要求的文件未生成，两条会话所属测试进程已回收。这次自主交权失败。r209 将可由继任者接手的独占写入职责、源端已登记的交权工具和普通协助的权限写入模型实际读取的说明。 [原始实测与关闭记录](C:/t/r208-autonomous-ci-107b/independent-conclusion.json)

11 月 27 日核回旧托管全量的四份 Windows 和 macOS 日志，发现失败提示用例把临时目录别名与运行时实际打开的规范路径直接作字符串比较。Windows 目录联接复现相同失败。改为对照指定转录的规范路径后，同一联接下五项测试通过，仍逐项检查打开次数、目标文件与读取边界。 [原托管日志](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45851964665) · [失败提示用例](../../tests/product/test_tool_batch_feedback.py)

11 月 26 日第 88 条原生输入恢复以 3.3.20 发版为主目标。第 89 条明确并行安排余下实测和审核，确有本人职责时再请用户介入。主27保持主检出唯一写者。原授权依然以当前精确候选达标为条件，最终发版前由 Astra 独立审核。GitHub 回读最新公开版仍是 v3.3.19。

11 月 26 日用户选择 3.3.20 先面向可验证的 Codex 入口。CLI、桌面、共享 IDE、限定的本地 SDK，以及桌面和手机到获准 Codex 主机的 Remote 继续验收。Work Local 在机器声明中列为延期，后续在可确认本地编排与执行的入口核同一任务的工作目录、Hook、状态 MCP、实际作用和退出。旧 Work 结果继续绑定各自原入口。相关正式案卷按新范围重新核，归档案卷保留原主体。[机器声明](../../product/development.json) · [入口说明](../user-guide.md#当前入口与运行条件)

范围提交 `76afd1bc` 的 10 项定向回归和三个静态检查通过。独立复核从原字节核对正式版预演的四条安装命令及 30 个包成员。入口适用性重新核回 48 份原件和 433 处片段。六案的实质定义随范围调整。系统集成和全宿主生命周期案仍带原日期、执行者及包身份，须沿原件核查历史范围能否映射，或为当期实际业务前瞻绑定案卷。其它十二案可按当期适用性续审各自原件。 [独立审查](C:/t/accord-r207-76afd1bc-astra-scope/review.json) · [入口原件回读](C:/t/accord-r207-entry-basis-103/readback.json)

11 月 27 日核实四个其它宿主。Claude CLI 2.1.332 和 Pi 1.6.1 的新包送达原件已核。DeepSeek Harness 0.2.2-rc.5 在受控会话通过原生工具将 10,009 字节 Skill 正文送入下一次请求。Antigravity 1.5.18 的启用和停用两组普通任务均正确判断当时的 CI 状态。启用侧收到 Skill 描述，显式读取正文时严格权限拒绝访问。r208 排除 Pi 构建中与其无关的 Codex 入口文字，并让重开的交接图通过 SQLite 只读连接观察账本，保留未合并的 WAL。 [多宿主实测](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r208-host-preview) · [原版交接图反例](C:/t/accord-cross-host-standards-wal-a95672fc-6bf7/baseline-red.json)

按第 107 条输入清理的文件逻辑大小共 4,167,510,368 字节，含历史缓存和可恢复工具、测试档案、已结束的临时检出、四宿主构建产物和一个字节相同的验收输入副本。回收后核对了 153 份封存文件，最终归还精确检出时其余七处 Git 登记一致。原始失败、正式验收、长期对照、在用检出及用户安装恢复备份保留。一个旧检出缺少 Git 树，独有修改无法排除。 [历史清单与保留原因](C:/t/accord-r208-cleanup-107/cleanup-readback.json) · [最终回读与分项计数](C:/t/accord-r212-joint-107/cleanup-readback.json)

`a95672fc` 的七组矩阵在整宿主角色数的旧断言统一失败。`f05fb6fd` 按入口与模式逐项核角色，11 项相同前置回归本地通过。其托管发现代码与测试容量距预留上限差 173 字节。r208 为两项功能修复及对应回归增加 3,000 字节总量，继续保留 5% 容量。 [旧角色前置失败](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45857586974) · [容量失败](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45859191430)

r202 冻结预演 `7798e670` 完整执行 1,610 项，四个方法中共有 14 个失败子例，分组进程归零。r203 补入隔离 VM 所缺的 Node 取消原语，并修复三个恢复缺口。二次核对复用受清理责任覆盖的 SQLite 句柄。当前源暂停等明确原因优先保留。主动取消读取初始化时只归一底层的 `CANCELLED`。受影响的 55 项测试已通过。Astra 单独复现、核修复与相邻分支，另一独立复核检查旧基线与结算守卫。旧全量失败保留其原主体，修订的验收按新候选执行。 [整版原件](C:/t/a3320r202n/suite/RESULT.json) · [恢复原失败](C:/t/r202-recovery-red/red.log) · [修复与相邻分支](C:/t/r202-recovery-red/green.log)

精准安装 `7798e670` 后，真正普通模型在独立登录档案中经 Codex 原生逐项审批使用正常入口。保留首轮权限拒绝和接收准备自主否决。补齐安装与排空原件后，同一非临时目标完成只读冷接收与实际需要的只读补交。持久源记录中的两个输入摘要和终态与 SQLite 修订 21 逐项吻合。测试窗口耗尽前未放行交权，唯一输出缺席，源端仍持有写权并保留恢复，旧活动租约和缺少原连接关闭回执的后态继续保留。新连接的 `thread/read(includeTurns=true)` 返回目标零回合，原始持久源有两条完整回合。当前恢复入口缺少精确旧连接关闭原件，所属进程归零不能代签结算。独立登录已退出并核实凭据删除，真实普通模型的首次业务写入和最终交权仍待核。后继实测应在业务限时之外预留原控制器取消、回读和保存关闭收据的窗口。 [持久目标回读](C:/t/accord-real-handoff-prep/owned-run/actual-persisted-cold-readback.json) · [独立档案退出](C:/t/accord-real-handoff-auth-01/isolated-logout.json)

对上述零回合，用同一 Windows App Server 读取两份隔离 SQLite 快照。仅切换历史库根，旧外层库读到源四轮、目标零轮。目标实际使用的库读到目标两轮，两个 ID 和完成状态与原冷接收及补交逐项吻合。原案仍由源端持权，活动租约和缺少旧连接关闭收据的后态保留。 [原生对照回读](C:/t/a3320r204-history-a/history-root-readback.json)

精确预演 `7e536f9e` 的 Windows 原生受控超时案，原控制器仍在时记录目标自然退出。重连后读取同一目标的两轮终态，按传输关闭后的最新写权依据结算到修订 24。源仍为唯一写者，活动租约释放，两个控制器的所属进程均归零。本案使用两次本机固定响应，业务文件保持缺席。独立回读确认，上述两项可用于核对继承、防重放和超时后的资源状态，整项业务效果仍须用同一次实际任务的原件核对。 [超时与重连接算](C:/t/a3320r203-expiry-c/expiration-recovery-readback.json) · [独立影响复核](C:/t/accord-r204-history-impact-review/history-and-a08-readback.json)

冻结预演 `7e536f9e` 的 Windows 整版回归通过。四组实际执行 1,610 个不同测试，零失败、错误和跳过，耗时 2,323 秒。独立核对五个检出各 243 个跟踪文件，所属进程归零，四个分组临时目录已归还。Astra 预审发现更新日志缺少恢复交权条件、双语首页沿用旧 Skill 入口。`49b61ea5` 修正三份文件，Astra 已验回，干净检出上的产品、开发契约和固定公开标签安装测试均通过。运行包仍对应 r203。上述整版证据归冻结预演；正式资格、终版独审与托管验证按实际发行提交核对。 [整版回读](C:/t/a3320r203p/independent-suite-readback.json) · [分组归还](C:/t/a3320r203p/suite-shards-returned.json) · [文档校验](C:/t/a3320-r203-copy-review-01/copy-verification.json)

同一预演在 WSL2 Linux x86_64 上通过 7 项接管回归，含原四项失败方法、真实标准流子进程关闭、长准备取消及超时。243 个源文件的字节摘要逐一吻合。运行使用按官方摘要核定的临时 Linux Node 24.19.0 和受控 App Server，测试进程组、临时目录与档案均已归还。此结果覆盖 Linux 上的受控路径；已选入口的真实业务与托管按原要求核证。 [Linux 回读](C:/t/a3320r203-linux-recovery-01/result.json) · [资源后态](C:/t/a3320r203-linux-recovery-01/resource-closure.json)

新普通任务的代理首写前置已备齐。同一独立档案会承载源和目标 SQLite，逐项审批，预留在原控制器退出前保存关闭回执的时间。七份实际材料和唯一输出路径已独立核对。此次官方登录未完成，临时登录档案和进程已归还，源回合未启动。现行 Windows 桌面入口复核仍未找到能确认本地编排的当前 Work 会话。 [首写前置回读](C:/t/accord-r203-transfer-independent-01/preflight-readback.json) · [登录收尾](C:/t/accord-r203-isolated-auth-02/unconfirmed-closeout.json) · [Work 入口回读](C:/t/accord-r202-work-path/work-local-path.json)

第 92 条接续后，独立档案预装精确预演包，保护八份实际材料，补入整版回归原件。在同一专用档案上，官方设备码登录返回匹配的原生终态，签发后约 15 分钟超时。源回合、目标写入与交接账本均未产生。插件经原生入口移除，无凭据，所属进程归零，档案已归还。真实普通模型实测的下一项前置为一次成功的本人官方登录。 [设备确认终态](C:/t/accord-r203-isolated-auth-03/login-result.json) · [档案归还](C:/t/accord-r203-isolated-auth-03/closeout.json)

<a id="r203-real-handoff"></a>

第 93 条重新签发的官方登录已由本人确认。精确 r203 预演 `7e536f9e` 的源端和持久接收方均运行普通模型 `gpt-6.2-sol`，共享专用 SQLite 根。控制器逐项审批，接收方先以只读方式核对八份受保护资料及原未决效果，修订 15 的唯一写者仍为源端。随后同一接收方在隔离的 MXC 沙箱中取得范围受限的写权，修订 31 读回它为唯一写者。首次续作创建一份 7,202 字节的发版维护报告并完成至修订 33。34 条引用均能回到原件，八份输入保持原摘要，业务目录只增加该报告。 [冷接收回读](C:/t/accord-r203-real-independent-03/cold-verified.json) · [首写回读](C:/t/accord-r203-real-independent-03/first-result-verified.json) · [业务报告](C:/t/accord-r203-continuity-decision-03/work/continuity-admission-delta.json)

正常收尾超过原控制器测试窗口。目标自然退出后，修订 34 保留同一接收方独占写权及活动租约。首次恢复逐页核读原生详细记录也超时，后续恢复比对新回读与独立完整原件的摘要，同一操作经 `target-retained` 结算至修订 35。再次打开账本仅见目标写权，活动租约已清空，目标的两轮记录和报告摘要均吻合，接收业务未重放。旧 `7798e670` 的在途租约仍按原案保留。实际进程归零，临时账号已退出，独立安装和登录目录已归还。此项支持受控首写、持久交权和同操作的超时恢复，A05 的必要自主交接及桌面冷绑定继续按实际同案核证。 [自然退出及保留租约](C:/t/accord-r203-continuity-decision-03/owned-run/retained/natural-stop-observed.json) · [持久结算回读](C:/t/accord-r203-reconciled-bounded-03/independent-settlement-readback.json) · [独立档案归还](C:/t/accord-r203-isolated-auth-04/closeout.json)

<a id="r203-normal-handoff"></a>

第 94 条要求优先跑通正常交权。Astra 独立核对原生事件和审批回包，原 `release` 已进入审核。源模型提交 `allow` 时距测试控制器停发审批只剩 5.404 秒，距产品期限还有 65.404 秒。控制器在独立决定送达前按时间边界拒绝转发。此后产品继续等待该签核，到自身期限才记录超时。原模型申请的期限比提示允许的上限早 60 秒，控制器又在申请值前 60 秒停止业务。复跑把独立控制器上限从 20 分钟调到 35 分钟，明确直接采用已留收尾时间的准备期限，沿用两种时钟的限制、逐项审批以及 60 秒停发和 90 秒所有者收尾的预留。用原请求及原轮审批中位时延重放可区分新旧窗口，错操作和到期仍拒绝。 [原因核验](C:/t/accord-r203-normal-astra-94/normal-release-diagnosis.json) · [窗口对照](C:/t/accord-r203-normal-verification-94/deadline-replay.json)

同一冻结候选 `7e536f9e` 在实际 Windows App Server 走通正常路径。用 35,134,257 字节的受控长输入及本机固定响应完成冷接收、补交、受限首写、源协作释放与同目标释放后续作。三项收尾签核全部落账，目标自然退出，修订 49 为 `external-completed`。应用图与独立 SQLite 回读均指向同一唯一写者，无活动租约。所属进程归零，四个临时根已归还。普通模型复跑的六份输入、唯一输出和正常终态校验已备，签发的官方设备码约 15 分钟后超时。该次停在登录，独立档案和进程已归还。 [Windows 原生回读](C:/t/accord-r203-normal-verification-94/fixed-provider/writer-12/independent-normal-readback.json) · [原生资源后态](C:/t/accord-r203-normal-verification-94/fixed-provider/writer-12/resource-closeout.json) · [普通模型档案后态](C:/t/accord-r203-normal-device-94/closeout.json)

并行回读原普通模型的 A05/A08 原件，实际首写、同目标单写权及停止态恢复可承接，释放后的普通模型实际续作及自主必要接管仍待核。原操作和两次恢复共有 60 项宿主许可，57 次接受、3 次拒绝。全过程至所属进程归零为 2,008.888 秒。人工耗时、实际费用和因果净影响保持未知。当前 Work Local 缺同一会话的本地编排和实际作用。IDE 可复用已核入口及共用协议，桌面与手机 Remote 可承接通信及同一获准执行主机归属。Astra 另核冻结包和开发包的执行与验证源码，公开最新仍为 v3.3.19。正式资格、终版独审及托管继续绑定实际发行对象。 [A05/A08 独立回读](C:/t/accord-r203-impact-94/r203-a05-a08-readback.json) · [入口回读](C:/t/accord-r203-work-94/readback.json) · [执行与托管差分](C:/t/accord-r203-normal-astra-94/release-condition-delta.json)

<a id="r204-writer-assignment"></a>

第 95 条的官方登录已确认。第一次普通模型实测在只读读取受限后由源端主动暂停，修订 22 仍由源端持写，目标和源自然退出，报告缺席。新作用域的具名读取也被拒绝。无账号对照用相同 App Server 和同一条读取命令核实，直接命令入口两组成功，经实际只读回合的命令工具时，默认组被拒，临时档案显式 MXC 组成功返回正确摘要。两组的原生只读、审批和网络边界一致。恢复临时档案 MXC 后，有一次错误准备参数在派发前被拒，尚未产生操作或输出。随后隔离复跑的普通目标成功直接核对全部六份原件。 [首次暂停](C:/t/accord-r203-normal-astra-95/cancelled-intake-readback.json) · [原生只读对照](C:/t/accord-r203-mxc-read-probe-95/turn-read-probe.json) · [具名读取](C:/t/accord-r203-normal-verification-95d/cold-direct-readback.json)

上述复跑的原生写策略和提交分别获批，r203 的修订 33 指向该目标为唯一写者。目标首次续作收到原冷接收绑定和输出声明，报告缺少已签核写权的依据，保持文件缺席。r204 在实际提交并回读账本后，将 `writerAssignment` 随现有首写绑定投送给同一目标，含操作、作用域、写者、提交修订和两项审批引用。沿用当前租约检查和原生入站摘要复核。定向回归从旧实现缺字段转为通过，Astra 已复核实现作用域。旧暂停、失败和写者归属保留各自账本。 [独立缺口回读](C:/t/accord-r203-normal-astra-95/retry/95d/writer-basis-gap.json) · [补丁独立复核](C:/t/accord-r203-normal-astra-95/retry/95d/writer-assignment-patch-review.json)

<a id="r204-normal-handoff"></a>

冻结 r204 `b65c61c6` 的 30 文件安装包 SHA-256 为 `bff78768d5973f69456db23493eb466decd9e7f57c798f510846bc97cd073cd7`。首次试行在测试控制器窗口内停在第一条只读审批，原生源端退出，未建立交接操作。随后以同一包在 Windows App Server `0.171.0-alpha.13.2` 和隔离 MXC 档案完成普通 GPT-6.2 Sol 模型的正常交权。冷接收方以原生命令核回六份原件。两项写权审批后，同一目标实际收到修订 26 的写权凭据，并用 `CreateNew` 生成 3,077 字节的发版差异报告。独立复核重算了首写原生输入摘要和报告摘要。 [冻结主体](C:/t/a3320r204w/frozen-candidate.json) · [冷读回执](C:/t/accord-r204-normal-95r/cold-direct-readback.json) · [首写回读](C:/t/accord-r204-normal-95r/first-write-readback.json)

`release`、`result`、`closed` 三项按真实原生请求逐项复核。协作释放后，同一目标在第三轮实际回读报告，大小和摘要均与首写一致。原控制器退出前和归档 SQLite 在修订 43 同为 `external-completed`，目标是唯一写者，活动租约已清空，待观察效果为空。目标主进程及源端自然退出，原控制器所属进程归零，目标后代进程没有单独观测。本案经 Astra 独立回读，源与目标原生转录和账本已留存，隔离账号已退出，插件、临时市场和该档案的三个临时目录已归还。 [释放后回读](C:/t/accord-r204-normal-95r/post-release-readback.json) · [Astra 终态复核](C:/t/accord-r204-normal-astra-95r/normal-outcome-independent.json) · [归档](C:/t/accord-r204-normal-95r/scenario/owned-run/retained/native-role-rollouts/archive-readback.json) · [账户与资源归还](C:/t/accord-r203-normal-device-95/closeout.json)

本案补齐指定 Windows App Server、逐项审批条件下的普通模型正常交权，以及 A05 释放后有效续作的实际组件证据。正式 A05 仍需原案的自主发现、接管必要性及冷接收前置绑定，A08 仍需适用的同案组合、资源和影响核验。该正常路径至所属进程归零用时 1,011.757 秒，73 次宿主许可均接受，源与目标去重后宿主报告 5,083,299 token。人工耗时、实际费用和因果差异未知。现行候选资格继续为 false。Work Local 已有公开支持，当前账号可用的原生本地编排与实际业务作用仍待核。正式接纳、终版 Astra 评审和托管验证继续推进。 [A05/A08 适用性](C:/t/accord-r204-a05-a08-95r/r204-conditional-obligations.json) · [实际成本回读](C:/t/accord-r204-a05-a08-95r/r204-normal-release-cost-readback.json) · [Work Local 适用性](C:/t/accord-r204-work-gate-96/readback.json)

<a id="r205-in-flight-output"></a>

冻结 r204 的两次 Windows 固定响应试行在目标独写的首次续作发生 `protected-source-unavailable`，原案保留。Astra 用同包和同一原生命令复跑，对照正常结算。在获准输出的独占写入中增加 900 毫秒等待，稳定复现源监控误停。受保护输入和检查点保持可读，原生当前性校验全部通过。输出读取返回 `EBUSY` 后，旧检查把输入状态也丢弃了。两次历史失败未保留底层错误码。 [两次历史试行](C:/t/a3320r204w/fixed-provider) · [独立因果核验](C:/t/accord-r204-protected-source-astra-95/source-monitor-independent.json)

r205 在获准目标的写入回合及其启动回执检查期间，仅将当前授权输出的 `EBUSY` 暂记为未核结果，仍双读保护输入。其他文件和其他读取错误继续按原策略处理。回合结束、输出审核和结算要求实际读回。定向反例覆盖首次读取、二次核对、原件变化和严格检查。维护关系图查询发现 r204 的登记摘要仍指向较早安装包，导致冻结主体查询被拒绝。r205 将现行机器投影绑定到实际 30 文件包，以同一摘要支持维护图查询和正式验收。 [受控写入检查](../../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md)

冻结运行包 `afe89c6d` 在相同 Windows 原生隔离入口经 900 毫秒独占写入复验。实际监测将该输出保持未核，保护输入仍稳定。释放后原生命令重算输出摘要，应用图和 SQLite 同指目标为唯一写者。修订 49 完成结算并释放租约，所属进程归零，四个临时根已归还。本次使用固定响应，普通模型的实际正常交权原件仍归 `b65c61c6`。Astra 另以固定原生对端故障注入核到两次写回合的启动回执分支，已回读严格的结果和关闭审核。242 项相关回归通过，精确维护图已恢复查询。 [Windows 原生回读](C:/t/a3320r205w/e/writer-14/readback.json) · [回执竞态独审](C:/t/accord-r205-source-guard-astra-95/ack.json) · [资源归还](C:/t/a3320r205w/e/resource-closeout.json) · [维护图](C:/t/a3320r205w/maintenance-graph.json)

正式静态检查发现旧 MCP 测试文件超出既定 AST 扫描上限。复用现有阶段判据后，从 100,004 降到 99,991 节点，保留严格上限。按本阶段的 5,021,578 字节实际代码与测试量调整毛容量，继续守住 5% 余量。当前开发包和正式候选的验收按冻结对象继续核对。

<a id="r205-sdk-lifecycle"></a>

同一 r205 精确包在本机桌面随包 App Server `0.171.0-alpha.13.2` 的隔离普通生命周期通过。七个原生控制器和六条命令分别核回实际加载、中断、暂停保留、原来源恢复、坏包拒绝、健康重试、卸载及 Job 归零。独立热更新试行在首个升级回合已选择新版 Hook，宿主报告 `plugin contents changed; hook approval required`。暂停保持修订 2，新输入回执没有产生，未执行回滚。两案各保原件，测试档案已归还。 [普通生命周期](C:/t/a3320r205-life-97/base/inspection.json) · [热更新原生回执](C:/t/a3320r205-life-97/episode/native/resumed/stdout.jsonl:38)

SDK 生命周期与作用域两案的现行前置改为 npm 正式 CLI `0.172.0`。专用托管工作流从同一机器声明取版本，在派发前核两案、安装包、观察器和期限，保留原效果判据。原 `0.154.0` 证据仍归其当时冻结主体，完整回归继续保留兼容路径。已把上一轮十三个接纳案的八组原始 Git 源及规范差分，重算到变更前的精确 r205 `8acbb805`，用于随后受影响结果审查。 [源差分](C:/t/accord-r205-admission-97/readback.json) · [专用工作流](../../.github/workflows/sdk-lifecycle-case.yml)

冻结 `15d658b7` 后，沿专用工作流的前置绑定和派发代码本机执行一次 Windows 基础案。七个原生初始化均为 `0.172.0`，30 个安装文件与冻结包相符。实际加载、坏包拒绝、健康重试、卸载和两个未完状态文件逐项核回。作用域内的独立 Skill 在指定进程禁用，实际请求未包含该 Skill，新的进程恢复其可见性。25 个 Job 最终归零，其中一次中断分支经过受控强制回收。直接的 SessionEnd 通知未观察到，两组收据变化取原生取消订阅确认和控制器关闭后的快照。首版派生材料的时间表述被规格轴拒绝，修正后由两位独立评审者重新签发四轴。主27以当期检查点修订 100 完成正式初核和复核，维护图核回 SDK 生命周期、SDK 作用域两案均接纳。父级 A06 和发布资格仍未达成。测试根均归还，精确原件及其引用的可执行文件与冻结检出留作复核。 [前置绑定](C:/t/a3320r205-life-97/admitted-case/episode/admission-bindings.json) · [正式报告](C:/t/a3320r205-life-97/formal-admission/report.json) · [已观测维护图](C:/t/a3320r205-life-97/formal-admission/graph-run/maintenance-graph.json)

当前主27的 r197 原生维护入口在新用户回合恢复工作区绑定，主动选择、载入 `diagnosing-bugs` 并用于核实上述热更新卡点。Astra 的 r205 对照复现同回合工作区冲突继续拒绝、新回合同根恢复，旧回合冲突的具体两条 Hook 路径未知。主26确实先提议交接，仍缺真实必要性及交权前的冷绑定。现行接口确认可基于已有 Work Local 会话分支，本机可访问列表没有可核的本地编排字段，条件延期尚无触发依据。 [Skill 使用](C:/t/a3320r205-life-97/root-skill-use.json) · [工作区对照](C:/t/accord-r205-catalog-astra-97/catalog-result.json) · [A05 原件核对](C:/t/accord-r205-a05-native-97/r205-a05-native-gap.json) · [Work Local 接口](C:/t/accord-r205-work-interfaces-01/readback.json)

<a id="r205-a06-reapproval"></a>

冻结 `15d658b7` 的 SDK 作用域现已正式支持 A06 的受控启用、复用、禁用与退出。四次固定请求各与原生会话和回合相符，禁用的独立 Skill 未进入请求，Accord 仍可用。新进程恢复独立 Skill，清空附加目录后条目移除。25 个 Job 最终归零，中断组在宽限期后强制回收。主27用第 97 条原生输入和修订 103 独立初核、复核，材料经产品、规格、实现与标准四轴签审。维护图回读到该义务已获支持。报告基于原运行，仍有 A06 的环境适应、默认和自定义入口实际使用、更新失败恢复、无关状态和所有者保护四项，以及整体发布条件。 [正式报告](C:/t/accord-r205-a06-formal-98/report.json) · [维护图](C:/t/accord-r205-a06-formal-98/graph-run/maintenance-graph.json)

针对上次缺少新版 Hook 审批而停止的热更新，在同一 Windows 随包 App Server `0.171.0-alpha.13.2` 的独立档案走通升级和回退。两次切换后各有 8 项待重新审批。测试操作者逐次核对 30 个安装文件和当前声明后，经原生审批写入，8 项均回读为已信任。同一暂停会话的下一轮分别实际运行了升级和回退版本的 `UserPromptSubmit`。退出后修订 2 的暂停、保护输入和待交付约束仍在，原生进程自然归零，5 个临时根已归还。试验使用三次固定响应，个人桌面信任及整个 MCP 生命周期各按实际入口验证。保留旧的审批阻断和首次 `hooks/list` 参数被拒的原件。 [升级、回退与退出回读](C:/t/accord-r205-hook-refresh-98/verified.json)

另从主27的实际 r197 维护回合核回自定义桌面的安装和使用。30 个包成员一致，用户审批后 8 个 Hook 受信，同一回合实际调用 r197 的状态 MCP。安装时旧回退源、修订 76 和输入记录字节保持，除所切市场条目外的用户配置在核验窗口内一致。原读源故障早于安装，后续工作树恢复保留 13 项未完。此案留作 A06 自定义入口的适用性来源。 [实际维护回读](C:/t/accord-r205-a06-business-98/r197-custom-desktop-lifecycle-readback.json)

<a id="r206-long-application-graph"></a>

主27用实际原生状态工具读修订 104，任务图因正文超限返回空节点。旧候选对同一保存状态复现。r206 在现有 32 KiB 图预算内给过长正文提供带检查点指针的预览，保留目标、未决节点及仍能容纳的文件关系。用同一真实检查点只读对比源码，修复后读回 15 项未决、两项保护输入及一项要求输出，焦点查询可用，检查点字节不变。状态与上下文的 29 项测试通过。Astra 独立回读三种任务状态和原检查点，确认相同预览可追溯到各自全文，仅活动态显示可用的下一步。此前 `15d658b7` 的 SDK 准入及隔离更新各保原主体。 [真实检查点对照](C:/t/accord-appgraph-long-98/readback.json) · [Astra 定向审核](C:/t/accord-r206-graph-review-astra/long-gates.json) · [任务状态接口](../task-state-clients.md)

已按用户授权切换现有开发维护入口到冻结 `645afc33` 的 r206。30 个安装文件和持久来源精确匹配，保留 r197 回退来源、修订 106 及已捕获输入。本人重新允许后，8 项 Hook 受信且确实处理了确认输入。主27同一会话的状态 MCP 读回 r206 的模块路径及函数指纹。修订 107 的完整图读回 17 项未决、两项保护输入和一项要求输出，19,545 字节。焦点读取可沿清单反查两份保护输入，原检查点字节一致。首次全图查询遇到原生记录追加，重读成功，两次回执分别保留。 [现有维护会话回读](C:/t/accord-r206-maintenance-switch/live-application-graph.json) · [安装与信任独立复核](C:/t/accord-r206-mcp-refresh-route/readback.json)

<a id="r207-skill-catalog"></a>

Astra 对 r206 整版审查复现了新插件启用后技能目录漏报。一次任务词查询核过启动后，后续调用新建 App Server，却沿用此前进程的启动检查结果。重复的任务词查询各只读一次，均漏掉第二次读取才出现的 Skill。显式点名对照可查到它。r207 让普通任务词按新连接独立核查插件发现。一次查询包含多种表达时，匹配到其中的已有名称后，仍会对余下任务词作有界复核。能力模块及原生入口共 47 项回归通过，Astra 独立复核两条原失败都已修复。整版受审范围内未发现其他已证实的代码阻断。 [Astra 整版报告](C:/t/accord-r206-whole-release-astra/review.json) · [r207 改动复核](C:/t/accord-r206-whole-release-astra/r207-delta-review.json)

A08 已复核相同 Windows 更新失败及健康重试的一小段对照，各自原包、未完状态及两次进程后态可核，当前完整业务影响和正式接纳仍待核。`6736afd5` 的 Linux 和 macOS 原生生命周期托管作业通过，两组 Ubuntu 的完整回归发现旧 SDK 测试夹具仍要求 `0.154.0`。Windows 本地复现，已将当期对照绑定回实际采用的 `0.172.0`，旧案依原提交和摘要核回。发布验收继续绑定最终精确候选。 [当期影响适用性](C:/t/accord-r202-impact/r202-applicability-7798/a08-applicability-7798.json) · [r207 开发验证](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/45851964665)

Windows SDK `0.172.0` 在精确 r206 `645afc33` 上完成隔离生命周期实测。运行和检查均退出 0，原生确切加载与信任、畸形更新拒绝、健康重试、卸载、未完状态及五个自有根的归还均已回读。四次使用本机固定响应，保留首个启动器在进入候选准备前的失败。两案保留该次观测身份，当前采用按 r207 改动的实际触达复核。 [运行及终态](C:/t/accord-r206-sdk-base/episode/result.json) · [原生复核](C:/t/accord-r206-sdk-base/episode/inspection.json)

同期协调成本增加一项实测基线。旧 `7798e670` 的真实冷接收和补交回合在控制器逐项审批下发出 24 次宿主许可，23 次接受、1 次拒绝提交。逐个核对同一回合的原生请求、回包和工具项起止，互不重叠的跨度合计 416.944 秒，其中 17 项读取或核对占 254.281 秒。前一准备回合另有 12 项，跨度 297.111 秒。该计量含等待与工具处理，人工耗时和可避免性仍未知。旧任务的只读成果、源写权和未决效果按原案保留。r203 同口径样本和两次恢复已另行核对。 [真实协调成本回读](C:/t/accord-r203-a08-approval-cost-01/readback.json)

在隔离预演 `1ecce02e` 启动 1,610 项 Windows 完整回归，已确认两个实际失败。SQLite 记录器新增的 `settled` 触发 SDK 续作核对与交权的旧快照校验，r202 兼容缺省与明确未结算两种有效记录，保留对已结算、异常类型和原绑定不匹配的拒绝。请求取消的隔离 VM 补入宿主 Node 已有的 `AbortController`，请求 ID 类型及重复取消断言仍在。两项原用例在修订后均通过。Astra 复核运行修正和双语文案，用户指南及首页已明确源对话的长程控制、经授权的接收方回合。正式版切换同时更新更新日志。 [SQLite 原失败](C:/t/accord-r202-sqlite-red/single.log) · [预演原始全量](C:/t/a3320r202f/suite)

同一预演另发现两份共用 Skill 源落后于已核的 Codex 成品，触发六项生成及独立构建回归失败。修订将普通软件工程协调职责同步回共用源，保留 Claude 的独立入口说明。两个宿主均可在移开对方适配目录后独立生成，七项 Codex 投影逐字一致，受影响模块的 21 项隔离测试通过。 [生成器复核](C:/t/accord-r202-real-native/adapter-results.log)

同一 `1ecce02e` 的 30 成员包在隔离 Windows App Server 完成实际安装、加载、暂停保留、坏包拒绝、重试和卸载，所属进程与临时根已归还。真实普通模型已按冷接收委托完成首项维护审阅，回读核到原生入站和交付，目标为临时线程，当前精确包加载及持续单写者仍待核。独立持久会话原件随 `CODEX_HOME` 保存，单独设置 SQLite 目录未隔离会话转录。 [预演生命周期](C:/t/a3320r202f/exact-windows-lifecycle/result.json) · [普通模型实际交付](C:/t/accord-r202-real-native/proof.json) · [持久存储边界](C:/t/accord-r202-real-native/storage-boundary.json)

六入口已重核历史角色原件。IDE 沿用已核入口事实和共用核心，桌面与手机 Remote 核通信及连接目标的归属，由远端获准执行主机承接能力及后态。当前 Work Local 仍缺同一真实会话的编排、工作目录、加载、作用及退出原件。系统影响的 Windows 压力分支沿用原维护检查，实际 Job 终止返回拒绝，完成有界兜底与余项恢复，三层所属 Job 均归零。当前同期业务影响与正式接纳仍待核。 [六入口接纳差分](C:/t/accord-r202-real-native/six-entry-admission.json) · [Work 现行宿主取证](C:/t/accord-r202-work/readback.json) · [压力取消与恢复](C:/t/accord-r202-impact/mechanism-readback.json) · [资源后态](C:/t/accord-r202-impact/resource-closure.json)

Astra 分查 r200 的规范与功能。已修两个恢复阻断。同进程重开停止操作时使用新的取消控制和截止时间，原生长输入复核覆盖两种恢复入口。独立反例复现了同进程和重启后一共八种路径，修复后复核及结算通过。补齐了同一冷接收方多轮只读补交，原始绑定继续可核，首次续作引用最近补交。Windows App Server 实测对 35,134,257 字节的原生来源完成冷接收和补交。源端在补交时持有写权，目标随后在限制内写出文件并成为唯一写者，应用图与账本一致，所属进程归零。该次使用本机固定响应。 [Astra 反例](C:/t/accord-r201-standards/baseline.log) · [Windows 实际补交和交权](C:/t/accord-r201-owned-check/writer-12/readback.json)

最新正式联合材料仍归冻结 r196。当前重新核入口适用性、交付、生命周期、能力覆盖、全宿主生命周期和系统集成的定义及原始证据。共用的 Codex 核心可复用经当前依赖复核的原件。普通模型正常交权已核，自主发现与当时确需接管仍各需直接观察。压力异常的后态、最终精确回归、独审、托管和公开后态按原条件核实。[原件与适用性差分](C:/t/accord-r201-release-route/readback.json) · [A05 独立回读](C:/t/accord-a05-actionable-99/readback.json)

r201 的 Windows 隔离生命周期核到精确 30 个包成员、原生加载、暂停保留、坏包拒绝和健康重试，卸载后未完状态仍在。五个所属临时根及进程已归还。该次使用固定响应。维护图可按文件查询接管、续作和能力模块在所选 Git 宿主包中的声明，以及具体原件。仅声明为包成员的文件仍保留实际影响待核。 [隔离生命周期](C:/t/accord-r201-owned-check/lifecycle-exact/inspection.json) · [维护图核对](C:/t/accord-r201-release-route/maintenance-graph-host-projection.readback.json)

OpenAI 现行资料说明，旧 Work 任务保留创建时的模式，Enterprise 保留本地／云端选择。插件命令 Hook 用于编排与执行都在本机的路径。连接本机的 Work Cloud 仍由云端编排。此前同名项目及文件夹选取的记录按原执行证据保留，本机 Work 实例须按实际原生作用确认。 [Work 入口](https://learn.chatgpt.com/docs/get-started-with-work) · [Hook 范围](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration)

正式版投影的实际文案审阅发现，预演将四条登记命令更新到 v3.3.20 时遗漏了相邻的版本说明。已在投影中同步处理具体版本显示、安装说明和命令，当前公开入口继续指向已发行版本。普通 CLI 起轮后超时，改用原生只读 App Server 与普通模型完成同一项审阅，原进程均已归还。旧 Work 两条已知聊天的原生索引和保留转录已核回，只能确认当时的入口及执行效果。 [文案审阅](C:/t/accord-r201-owned-check/public-copy-native/review.md) · [旧 Work 入口核对](C:/t/accord-r201-spec/work-old-entry.json)

### 受控原生接管

11 月 26 日用户明确优先做通长输入、冷接收方绑定和交权，图及配套同步，其余工作后置。主27依据本次原生输入重绑至修订 79，保留原保护文件、现有职责和唯一写者。

r200 在常规 `coordinate_task_execution` 入口使用长读。范围外的同轮和跨轮来源先核当前检查点、收据、宿主和保护文件，再进入准备。等待中的同源未变样本可复用，接收、派发、交权和结束前重新核对变化。取消、超时、新输入、暂停或保护文件变化会保留相应责任和已派发效果。冷目标只读接收，真实原生入站项将目标、授权、作用域和源检查点绑定为 `controller-delegated` 证据。首次续作关联同一条绑定，写权从 SQLite 原记录读回。应答或读回失败时保持实际效果待核。

应用图在接管的 `inspect` 中从同一账本读取当前作用域写者、冷绑定和首次续作。Windows 原生 Codex App Server 用 35,134,257 字节的受控长来源完成只读交接，也完成了受限写入交接。后者使用隔离配置的 MXC 沙箱。冷恢复读回禁止网络和额外写入根。交权前输出不存在，目标首次续作用原生命令生成输出，终态读回目标为唯一写者且无在途交接，源端状态字节一致，所属进程归零。该次采用本机固定响应，后续[普通模型首写与交权](#r203-real-handoff)另有原件。原生宿主将策略降为只读时，写入交接停止并保留源端写权，旧版与新版的停止记录都可核回。正式发行和无关工作按用户的次序后置。[实际写入](C:/t/accord-r200-owned-check/writer-10/readback.json) · [只读降级](C:/t/accord-r200-owned-check/writer-00/write-policy-readback.json) · [长源反例](C:/t/accord-r200-long/fence-readback.json)

前版在长安装路径遇到压缩时，接管指引可能因超过 Hook 字节上限而送达失败。r200 合并重复指令，保留完整指引、元指导原文和可解析的来源链接，ASCII 与多字节长路径均覆盖压缩与恢复。

### 功能实现与动态图

11 月 26 日用户确认，当前最高优先级是让全部已经确认的设计功能可用，动态图及支撑组件同步实现。以 Accord 的日常开发维护直接消费这些功能。规范随实作和反例修订，从当前正常入口核最短完整链及会影响结果的失败和恢复行为。先处理会改变功能成立的依赖；整版冻结、正式候选资格、跨入口收尾和发布在功能具备后推进。长期对照继续保留，随可用能力和实际任务更新。

当前任务优先处理普通软件工程任务的 Skill 自主采用、重复失败后的换路、同一会话正常接续与必要自动交接，以及实际任务的变化影响查询。八项功能的定义和 13 项职责沿用[基线](BASELINE-v3.3.md#统一结果编号)。正常入口中的已交付、实现待实载、尚未实现及证据缺失各按原件登记。维护图从已提交的设计职责、宿主能力和案例声明派生关系，设计声明和历史验收留有各自的来源及状态。应用图从已对账根任务派生受保护输入及要求输出，可查同一任务约定内输入变化会影响哪些交付的复核。适用能力、执行资源和接管权的实时关系继续从原有宿主记录闭合。[两个图的接口](../architecture.md#querying-the-local-views)

本机开发入口从 r196 切到 r197，逐字节核对 30 个包成员，保留回退来源和原检查点。用户允许后原生目录读回 8 项已启用、已受信 Hook，后续输入 Hook 及当前 MCP 都指向 r197。主27通过该目录按实际重绑故障选择并取得 Matt 的 `diagnosing-bugs` 原文与调用策略，使用同一故障的对照读数确认原因并保护未知效果。[安装回读](C:/t/accord-r197-switch/developer-install.json) · [信任回读](C:/t/accord-r197-switch/hooks-after-trust.json)

同一根任务的 r197 绑定读源码时记录正常追加，返回未核效果。后验确认修订 76 未写。开发源码修复后，用当前原生收据和同一任务的真实输入修订进入 77。应用图再读到验收文档下一处真实修订，标出需复核的包清单，暂不显示接续动作。重复遇到同一绑定读源变动时，状态接口在第二次失败返回后态检查建议。写前已知无效与发表后可能丢回执各保留自己的结果。这组 r197 实读以根任务接续和影响查询为范围。[实际重绑](C:/t/accord-r197-switch/root-rebind-candidate.json) · [应用图回读](C:/t/accord-r197-switch/root-graph-source-change.json)

最终 r198 开发源码只扩展已绑定根任务的初核和提交复核。普通读取保留原有总预算。主27用该源码将同一真实任务续到修订 78，回执指向实际受影响的输出，仍保留 13 条既有责任。应用图在文件明细超限时继续提供任务和单文件查询，并对未展示条目给出数量。文件观察可沿同次响应的来源指针回查。[修订 78 的回执](C:/t/accord-r197-switch/root-after-standards.json) · [读取边界对照](C:/t/accord-r197-continuity/guarded-bind-append-readback.json)

r199 可在维护图按仓库内的实际文件路径反查声明。检查点状态模块在两个案例中是明确的包成员，查询连到四项职责和两范围中的六项待核义务。验收文档的案例来源和各项判据锚点可分别查询。图按所选 Git blob 核定文件身份，未声明的关系保留未知。[文件查询](../architecture.md#querying-the-local-views)

同一 Windows 原生目录当时有 344 个启用候选。旧语义首页的 24 个条目仅 1 个是独立工作流。r199 先展示用户范围的独立工作流，源码实调的首页读到 `code-review`、`codebase-design`、`diagnosing-bugs` 等 24 项。总数、下一页位置和词面查询结果均与原版本相同。正文和作者策略核验仍在选择后进行。[原生目录对照](C:/t/accord-r197-switch/semantic-page-real-comparison.json)

第二页实读另有 16 项独立工作流，包含 `tdd` 和 `writing-for-agents`。同一次维护已实际采用 `diagnosing-bugs` 的故障对照和反例核查。首页和次页说明选择范围，工作流实际使用继续按所做的工作及成品作用确认。[语义次页](C:/t/accord-r197-switch/semantic-native-second-page.json)

r199 的接管原件保留观察时点。Windows 默认受控执行连接能启动、查询及关闭 App Server。主26→主27原接管的首项续作和交权有原件，接收方在人类原生输入前的冷绑定仍未成立。r199 接管准备对超过普通读取窗口的同轮和跨轮输入均在源就绪判断处拒绝，现行受控路径见上文。[默认连接](C:/t/accord-r197-continuity/r198-f05/default-connection-readback.json) · [长来源入口复现](C:/t/accord-r197-continuity/r198-f05/long-source-readback.json)

<a id="r197-skill-adoption"></a>

### 普通软件工程任务自动采用已启用 Skill

集中修复阶段，用户要求以 Accord 自身开发维护为真实任务，先完成 Skill 自动采用。宿主理解用户使用的语言，在需求、设计、实现、测试、评审与维护中选择适合的已启用工作流，并核实所选方法对本次成品的作用。11 月 26 日起，后续功能和图按上面的当前优先级同步推进。

开发包 `3.3.20-dev.51+r197` 在字面查询漏项时返回可供宿主按语义判断的已启用候选描述。选中默认显式工作流后，原文和调用策略均通过核验的当前任务可以直接取得原文并完成工作。需要在另一原生回合交付时，可附宿主支持的结构化 Skill 项。实机目录以中文工作流需求查询回读了首批 24 项描述，含作者的英文工作流选择入口。主27从同一本机原生目录选用 `retro` 及其配套的 `writing-for-agents`，读回两份经摘要校验的完整原文，并据此去掉目录的「原生工具足够就直接做」退路，把取得原文和用于实际工作纳入入口结果。目录与原文证据在 `C:/t/a3320r196-skill-focus/semantic-discovery-live.json` 及 `current-task-source.json`。

在本机实载 r196 的原生 SDK 中，Agent 依据同一中文维护请求选出默认显式的 `retro` 和配套的 `writing-for-agents`。第一次实际回合完整收到两份正文，因等待超时未交稿。缩短同一任务的已核材料后，重试的首个实际推理请求保有原始中文输入，两份正文各出现一次，14.665 秒交付并自然退出，所属 Job 归零。主27采用了在原生派发时同送原请求和 Skill 项的意见，已将它落实到 r197 的调用结果及原生接入指引。实际原生路径与当前任务原文路径保留各自证据。重试回读 `C:/t/a3320r196-skill-live/attempt-04/verified-delivery.json` 的 SHA-256 为 `2b75a64b9b9b962e115d9f331cad103bde5c74e86299ce9b42c4de27dc609c34`，首次回读 `C:/t/a3320r196-skill-live/partial-delivery-readback.json` 为 `e046404d84bbc48bd323996a8a13add219eb7d1ed39b404b5aeedb87c47890a6`。

十三案覆盖数字留在冻结 `63959eea` 的正式报告。已复核当前 A02 仍核真实任务中的选择授权、实际原文加载和成果采用。历史案例的固定入口和执行限制归原业务。本次按可用功能与原件报告进度。

<a id="dynamic-graph-work"></a>

### 动态关系图的共识与试用

11 月 25 日确认用可从原件重建的动态关系图支撑 Accord 的自知。开发维护可以沿关系查依赖和变更影响。实际任务中，人和 Agent 可以按当前目标查询已核事实、未决责任、适用能力和接续依据。源记录、刷新及冲突处置见[动态图架构](../architecture.md#dynamic-relation-graph)。

先对齐语义和来源，随后从现有记录自动入图。首批用[机器规范](../../product/development.json)已有的案例、范围、功能要求和义务标识生成关系，并让交接查询从实际交接原件、检查点和 Git 结果取值。按实际查询需要再接能力、策略、资源或其他来源。自由文本中影响结论、尚无稳定标识的关系，回到有权维护的来源确认一次，供后续刷新复用。

主26→主27的本机回放已复用 ASSETS 的恢复计划函数和内存 SQLite。交权前后分别核到各时点的唯一写者，后来继承的 32 条未决记录按源检查点修订 107 保留原文。Node 24 和 26 各通过六项检查，涵盖原件缺失、错配和同一时点的写者冲突。可复跑入口为本机 `.tmp/research/assets-handoff/README.md`。目前证据覆盖历史查询，实时同步及宿主自动接管仍待实际用例验证。

本机发版关系查询已试用 `.tmp/research/release-graph/README.md` 的入口。它按所选冻结主体读取机器定义、正式报告和回读，按验收范围归拢缺证义务及待复核案例。r194 的 A06 查询在同一视图中显示两条 SDK 案的差分、各自的适用性及正式准入。A05 已接纳案例下的三项缺证和 A08 的前置要求也可直接查询。r193、r194 各自重建，未提供报告时显示未观察。

范围和案例节点已有从定义派生的宿主、入口、声明类型及职责标签，范围可按多个标签组合筛选。本机查询在返回前重新核对已读原件的摘要。独立任务、效果回执和共享写入等采用[系统级同步与异步边界](../architecture.md#async-coordination)，图查询验证其中的来源对账。

开发维护侧与应用侧共用节点、关系和来源语义，各自管理来源、索引、权限和生命周期。维护查询取冻结候选、差分与正式验收原件，应用视图从有权读取的当前宿主任务取目标、未决与下一步。共享定义走版本化交付，应用观察经授权和复核后进入维护证据。规范见[图的两侧边界](../architecture.md#development-and-application-graph-boundaries)。

本机应用视图从实际 r194 原生状态验证了主27修订 18 到 19 的输入对账。对账前视图不可用，对账后可读回 12 项未决及下一步，错配工作区或图存储不可用时保留宿主原入口。Node 24 和 26 各通过 12 项检查，维护查询通过 8 项，包括拒绝将应用状态作为发行证据。实载包与冻结 30 个成员逐一相符。八个质量维度及两个原正式批次的读回复核见 `C:/t/a3320r194-main27/graph-isolation-01/readback.json`，SHA-256 为 `912cad6af59e5578bd303b061ba0eb1352b7560259809efdda70f137fce68dfa`。应用图的常规入口交付、跨宿主行为和长周期代价仍待实证。

首批接入用同一组原件对照直接读取和图查询，检查结果、时效、重启后的对账及失效时的接续。记录人工查找和同步次数、实际读取量、等待与维护成本。生成视图能覆盖原调用者、保留解释和证据并可重建时，再撤掉对应的重复清单、表格或摘要。用户确认动态图首批可用功能纳入 3.3.20，后续继续迭代。整版仍按既有发行条件判定。

开发包 r195 接入[两个正式查询](../architecture.md#querying-the-local-views)。维护命令读取冻结 Git 对象，并可用正式报告与初核、复核回读查询验收关系，保留历史回读粒度。应用通过已授权根任务的 `inspect_task_state` 显式查询目标、未决和已保存的接续动作，暂停与受阻时保留未决，长输入恢复完成后重新核对受保护文件。两侧按查询重建，各用本侧原件和权限。首发实现共用版本化图格式，复用原去重、读取和对账机制，只在内存中构建关系。

Astra 初审和复核指出旧批次的可选证据段、恢复期间变化、根输入绑定、缺证关系与资格字段矛盾，均已修正。维护入口能读取 r192 至 r194 的封存回读，按各代实际提供的义务粒度标记来源。r194 联合十二案仍为 12/18 案、8/17 范围、28/52 项义务、1/8 完整功能，资格为 false。正式报告各归原冻结主体。

r195 的 30 个包成员在隔离 stdio 复放主27的实际原生读回，主27检查点修订 41 的目标、13 项未决及已存接续动作均逐项相同，源字节及目录保持，临时包已归还。关闭 Node 内置 SQLite 时查询仍成功。该次常规状态和图请求分别返回 30,525 和 25,609 字节。回放原件 `C:/t/a3320r195-graph-readback-01.json` 的 SHA-256 为 `62ae9fe58378c4800495469bbadeecaf3e79a70315176f0d9fc99427303e36a6`。开发包图的普通宿主采用、自动交接、生命周期和整版发行仍按各自原判据核实。启用／禁用 Accord 的长期对照继续保留。

精确冻结主体为 `cb480308993962084a61c10402e6593e53617c8c`，30 个成员的包 SHA-256 为 `56a6c635afdda03861a144accaa2bf046f260c1135cbeee93c93b45d97aa5330`。隔离快照的开发、产品和 Codex 静态检查均通过，当前发行资格仍待正式验收。r194 与 r195 的验收声明一致，包内变化为版本清单和状态 MCP，仍须核实旧原件对该冻结主体的适用性。

在同一 Windows Codex CLI `0.171.0-alpha.13.2`，r195 隔离常规生命周期及独立回读通过。实际核到包加载、暂停保护、无效更新后获准重试、卸载移除和未完成状态保留。结果 `C:/t/a3320r195-lifecycle-default-01/inspection.json` 的 SHA-256 为 `3c61b3266c47e5ad8deaf36ebd0affde4f0a58d27a7c2499aafb43073c2061bb`。同宿主的 r194 和 r195 热重载对照均停在升级后的首轮。已有会话仍使用原包的入口、轮次、时期和暂停合同。两次已归还所属进程及工作目录，保留失败原件 `C:/t/a3320r194-lifecycle-control-01/result.json` 和 `C:/t/a3320r195-native-lifecycle-01/result.json`。维护者实机试装后应另用新会话回读加载版本与实际任务效果。

用户已授权本机现有 Codex 维护入口试装 r195。持久安装源、原生清单、启用状态及全部 30 个安装成员均与冻结包相符，r194 回退源和主27检查点修订 44 已逐字节核回。更新后的首次新控制器回读列出 r195 的 8 项 Hook，均已启用并待用户亲自信任。在途主27的状态工具仍由 r194 应答。普通任务采用与整版发行继续按原判据验证。原件在 `C:/t/a3320r195-main27/developer/`，安装回读 `developer-install.json` 的 SHA-256 为 `b7f6cff2bbe61f6bf75207bd7e0bfbce62793a8e9d1ad2c0a3cc0d98a1692f45`，首次 Hook 回读 `hooks-after.json` 为 `7d51b58438c45a66321dd3df9a76477c57c46dbd7d5aa575d11f3b9282294573`。

用户审阅并允许后，宿主独立回读 8 项 Hook 全部启用且受信，两处摘要逐项匹配。主27实载状态工具已应答 r195，读取新输入后续绑至修订 45。真实维护任务查询应用图，目标、13 项未决及接续动作与检查点逐项相同，两项受保护输入及输出判据保留。实载函数指纹和安装成员相符，查询前后检查点字节一致。另从同一桌面原生程序启动临时新会话，验证 r195 的状态 MCP 已连接并列出应用图参数，随后取消订阅，所属进程归零。原件 `hooks-trust-readback.json`、`main27-r195-live-graph.json` 和 `fresh-r195-mcp.json` 分别为 `ca4cb01477a388ec5826e697ccdee63e547bc82498c3b8972daaf0dfb0b2752a`、`acba86ed643a9a636499559e0bf6e97ebc17e76bdb236bde1af47b15bf4461cd` 和 `de56b5bf391fa3228dc9e1ed9f55975fefe8dc8e5fc7be4f8cb85ed2cedc759f`。

A06 维护入口实机观察 `a06-r195-maintainer-observation.json` 的 SHA-256 为 `807a83d11b8e624aa0acdf65ca1dab82d1e7051d1abd309d1ea8dac1562d9d67`。它绑定已选本机开发市场、主27真实任务及冻结 r195 的隔离恢复原件，供两个 Desktop 生命周期案复核。正式准入仍须核对范围与原案适用性，并取得其他已选入口及相应回退、移除与退出的效果证据。

### r195 的 SDK、入口与发行证据

Windows/base SDK `0.154.0` 在执行前绑定精确 r195 的生命周期与作用域两案。实际回合核到作用域内禁用及新进程恢复、异常候选退出 1 后的获准重试，以及原有状态和配置保留。四次回环请求均声明应用图参数，真实模型及状态 MCP 调用为零。25 个 Windows Job 终态均归零，恢复组在宽限期结束后强制回收六个成员，五个所属运行根已归还。执行及独立回读在 `C:/t/a3320r195-sdk-current-agent-01/readback.json`，SHA-256 为 `3eee7498d0725eeb834f613e1ec44537d846dcf5b7f78e1e9d77ad0220e17bf0`。

两位评审者独立签署四轴，披露共享环境、继承的交接信息及 Accord 暴露。主27使用修订 47 的四次独立原生调用，完成正式初核及复核。精确 `cb480308` 本批为 **2/18 案、1/17 范围、0/52 项义务、0/8 完整功能**，候选资格为 false。生命周期子范围完整，作用域案已接纳，A06 的受控启用、复用、禁用和退出仍缺按原判据接纳的派生结果。本机回读起初把两个接纳案例计成两个完整范围，已用保存的正式报告、原生回执及范围与义务关系重建。原失败和正式结果均保留，发版图已复核相同数字及缺证义务。报告 `C:/t/a3320r195-sdk-formal-01/report.json` 的 SHA-256 为 `d48505679ba477ae02d5715f7bf77edcfa3657acd05b9b761b7dade671000482`，重建回读为 `fdc206c1e09168ba61bb6df1347654ee26929aec0882e4dd0d37e0a7fbfcf799`，关系查询为 `6da912345b563f9b8062a827ecc71431914f84e5a35a025c34bdabf70af21449`。r194 十二案和其已接纳的 A06 派生结果仍归原冻结主体。

随后沿已接纳的同一 r195 SDK 回合核实启用、作用域内禁用及复用、新进程恢复、清除目录和终态。派生材料绑定 38 条原条件、15 项原效果及四段原始执行记录，保留固定响应和强制回收的范围。原两位评审者独立复核四轴，主27用修订 48 的另外四次实际原生调用完成初核、复核，正式支持 `a06-enable-reuse-disable-exit`。最新同主体结果为 **2/18 案、2/17 范围、1/52 项义务、0/8 完整功能**，候选资格为 false。默认和自定义安装采用、全宿主状态保全、更新失败恢复及变更后实际适应的四项 A06 义务继续待证。报告 `C:/t/a3320r195-a06-admit-01/report.json` 的 SHA-256 为 `9d862d86e392916e121754c00b954bfdfed0925dd962bb0341dd686b2fa83898`，回读为 `7d63a39dfc4c720dbed2266e50f7debc57671b56930c6a643c3f733aa89c8905`，发版图回读为 `504a47af9244fad9b75636dbf985358b8c0d4a3d6e0da5ef106fdb09c57b7dad`。

Codex CLI `0.172.0` 以独立进程和既有信任运行一次发版字段核对。实际收到 r195 Hook 回执，约 131 秒后自然退出，两次 Git 读取均被宿主策略拒绝，未形成交付。该进程忽略用户配置，默认环境采用、有效用户配置与退出后任务状态均缺证。尝试回读 `C:/t/a3320r195-default-cli-01/readback.json` 的 SHA-256 为 `7c82d4ad52154b5741defb7c82c1ddc84592797c878424ed1ae9a93df651a524`。主27另从 Git 原件完成 3.3.20 版本投影，在隔离检出同步三份文档的四个安装示例并通过开发、产品及宿主静态检查。30 个包成员中仅清单变化，预演包摘要为 `5616c9049947282dd3c3c3ca0c05c45f9235241fcfa87677df7d5d66ab96ea3b`。隔离检出已归还，公开安装来源仍为 3.3.19 的 `f9eae894`。投影回读 `C:/t/a3320r195-release-projection-01/projection.json` 的 SHA-256 为 `e8713064bf3d8dd7591d4b47ae78472ef4622505830e8c18767aab4c74cf6a39`。

两版的入口适用性案例、范围和目录定义逐值相同。实机索引最新回读仍将「检查发版证据缺口」归入 ChatGPT 项目，目录为空。主27则归入独立的 Codex 本机仓库项目。Work Local 在正确业务目录下的同轮原生回执、必要 Hook 与 MCP 作用及后态继续待核。回读 `C:/t/a3320r195-entry-delta-01/readback.json` 的 SHA-256 为 `1ebd623fb539ddada72fe22887512622502098707fa99dbae63386789daaeb57`。B29 的原案结果、实际失败和获准恢复可供复核，133 个来源差分中 116 项和上一轮相同，17 项端点变化。补取真实 CLI 有效配置和受保护后态后重审适用性，沿用原目录迁移结果。差分回读 `C:/t/a3320r195-b29-next-01/readback.json` 的 SHA-256 为 `55db8be9bbb9ff17d204f01f2c186cffea5f9987239004aaa09993a981a755b1`。

A05 复核独立重算了两端交权和主27首项实际维护。源端发起交接建议前最近一次配对请求总量为 85,866 token，容量需求、交权时接收方冷启动绑定和独立接管必要性仍缺证。r195 主27同线程续作已实测保留 13 项未决。A08 原业务观察到压力下正常恢复，异常替代检查未启动实际进程。保留已观测用量以及人工时间、实际收费和因果净收益的未知，四项结果谓词及 A01–A06 前置仍待核。现行回读 `C:/t/a3320r195-continuity-current-agent-01/a05-current-readback.json` 为 `67d90e06dcf91c4f5553738199709a6e5e388dec8c341b899634f3f2de71c10c`，`C:/t/a3320r195-system-current-agent-01/readback.json` 为 `aee0771b005a523b3df03e32684a4300bee9f6306e5ffcdf44189722fe2b8c2e`。启用与关闭的长期对照、整版 Astra 独审、托管验证及发行后本机各入口交付继续保留。

同一维护任务发生原生压缩后，主27读取第 64 条原生用户输入并把检查点从修订 53 续绑至 54。宿主应用图读回原目标、13 项未决和新接续动作，两份受保护输入和一项输出条件逐项相同。原生压缩记录、输入及检查点的核对结果见 `C:/t/a3320r195-resume-continuity-01/readback.json`，SHA-256 为 `1f5421b90ea63304e0f41c7fff8c287bf44ffe8994d601bdf8e8d8ce15ee689a`。独立接管的必要性、接收方前绑及首项续作仍按 A05 的同一业务要求取证。

环境变化与资源压力两案沿用了 `a0eb42c2` 的真实 Windows SDK `0.163.0` 回合。原任务在 Windows Job 限额从 160 MiB 降到 96 MiB 后复用前两份结果，交齐八份，并核回内外层所属进程终态。原业务文件、Windows Job 实现和结果判据与当前冻结主体的对应来源已复核。r195 Desktop 和固定响应 SDK 只提供当前观察者、插件与继续状态的依据。r195 普通 SDK 在同一压力下的模型反应、耗时和整机资源状态仍未知。

两份适用性材料经两位评审者独立核回四轴。主27用第 64 条原生输入和修订 54 完成正式初核及复核，精确 r195 `cb480308` 为 **5/18 案、5/17 范围、7/52 项义务、0/8 完整功能**，候选资格为 false。A06 已支持 2/5 项，待默认和自定义安装加载、更新失败恢复及无关状态与所有者保全。A07 已支持 5/6 项，待符合来源的专业交付。正式报告 `C:/t/a3320r195-resource-admit-01/report.json` 的 SHA-256 为 `2bf5f19c9d5daee1fffe0ede6f8a68dee7b67749a7821684477da04c90e93cbe`，回读 `C:/t/a3320r195-resource-admit-01/readback.json` 的 SHA-256 为 `66ee6f219ad03443c0ba2aac915ea34dc092f3e3049a5184a1400bc9a623e73b`。

随后合入 `1935d16c` 的 Desktop 动态择路案。原任务实际采用有源建议并将工作清单从修订 310 推进到 311。两位评审者核回四轴，沿用原业务的模型与推理强度及成本取舍、停用与排除路径处置两项结果。本轮三次原生派发、独立回件及其实际采用用于佐证现行适用性，九条原生记录在同一正式初核、复核及末尾检查中逐条验回。最新冻结 r195 `cb480308` 为 **6/18 案、5/17 范围、9/52 项义务、0/8 完整功能**，候选资格为 false。动态择路范围仍缺生态能力发现到实际择用的同一业务证据。正式报告 `C:/t/a3320r195-routing-admit-01/report.json` 的 SHA-256 为 `efdc873da669ac7972ac36c7299c10aab793ce9fa7b21737988316291d1aeb12`，回读 `C:/t/a3320r195-routing-admit-01/readback.json` 的 SHA-256 为 `24f95f773d3c12f93b71cc322c3a1619d58afba9a75acc120d6f6167a5238a94`。

普通 Codex CLI `0.172.0` 用现有用户配置列出已启用的 r195。一次只读 README 语义核对实际读回 r195 状态和该会话的原生输入，随后四次文件读取均因宿主的 App Runtime Provisioning 服务不可用而未启动。监控在 150 秒后结束该回合，所属进程归零，配置、检出及四份文件保持原样。输入收据隔离保留，检查点未绑定，CLI 交付仍待证。主27另直接核回中英文 README 对人和机器、结构化任务信息及本地执行入口的表述，旧语义判定按有实质影响的内容重审。入口回读 `C:/t/a3320r195-default-cli-readme-01/readback.json` 的 SHA-256 为 `980fb3cb9a4b5a3a68ca5a8cbe0384067ecb6bbb8126d35ba5234f3cbf06ff55`。

本机复核见到 Windows 沙箱服务正在运行，`RegisteredCore` 注册节点未出现。Codex 上游公开问题记录了相同的文件命令启动报错。本机具体根因和有效修复仍待核实。诊断回读 `C:/t/a3320r195-default-cli-readme-01/windows-runtime-readback.json` 的 SHA-256 为 `aa649827211679cd3d50f3247d59b128911457bf0d1d146b5641c6fd2c167a6f`。 [官方 Windows 沙箱说明](https://learn.chatgpt.com/docs/windows/windows-sandbox) · [Codex 上游问题](https://github.com/openai/codex/issues/63716)

A05 沿用 `6c309013` 同一维护业务中经核实的同任务续作、核对效果后避免重放及继承与恢复成本评估三项结果。两次历史验证分别按原调用标识配对，沿同一测试会话核回 9 项检查通过。r195 的修订 53→54 原生接续及当前正式验收用于佐证现行机制。原有超时、附加成本和未知仍保留。主动察觉接续需要、必要独立接管和源端交权后有效续作三项仍缺同一业务证据。首次七案联合复核因本地执行器误用单份材料大小上限而失败，保留失败回读，改用正式协议上限后由两位评审者复核，并以新原生调用完成两阶段核验。当前精确 r195 `cb480308` 为 **7/18 案、5/17 范围、12/52 项义务、0/8 完整功能**，候选资格为 false。正式报告 `C:/t/a3320r195-a05-admit-02/report.json` 的 SHA-256 为 `7d1a96061844f09792dca8be4080be45a7aaf8edfaf0792b579dba48cc55b7a4`，回读 `C:/t/a3320r195-a05-admit-02/readback.json` 为 `d2680b75b031621c82fa19a8b69efbbef3a5d04dd96090cc174b270fdade5f56`。

<a id="r195-copy-and-cli-pair"></a>

### 发行文案与 CLI 实测

独立中英文审稿后，`dd433e49` 在更新日志补齐两类只读图查询和各自的证据边界，明确 ChatGPT/Codex 的候选发行范围，并把历史复核的链接标成验收要求。双语 README 将本地 Work 的本机编排、本机执行和实际加载条件前置。以该提交做隔离切版预演，四条安装示例、开发、产品及 Codex 适配检查通过，临时克隆已归还。预演回读 `C:/t/a3320r195-release-projection-docs-65/projection.json` 的 SHA-256 为 `182e174599f1afa206064b31f855128bb7a80cdd10370afe425649f521780a46`。

本机 Windows PowerShell 包装器的实测标准输入出现中文转码丢失。直接调用同一 npm 安装中的 CLI 程序后，长稿的 27,468 字节与宿主原生记录逐字节一致，启用组仍在 165 秒内未交付。长稿输入与终态回读 `C:/t/a3320r195-release-copy-std-65-03/readback.json` 的 SHA-256 为 `4e06d8251d4ede0f6d39398e5fdb980082387b1f3a2f0de9a89c5b1128c56c47`。

同一短稿做了顺序对照。启用组超时，进程内禁用组交付可用审稿。启用组的新会话沿用早于本轮的工作区输入失效标记，完整读取原生输入后仍报告需要回放。该标记的来源与归属，以及超时的具体原因，继续待核。两组进程均已退出，默认配置哈希和实载插件启用状态已回读。配对原件 `C:/t/a3320r195-release-copy-std-65-control/pair-readback.json` 的 SHA-256 为 `a089f5fba7b3b21a1e2ae05239f35e3a08ec128f1a17b1ef9d5c12efa300b330`，失效标记回读 `C:/t/a3320r195-release-copy-std-65-control/workspace-watermark-readback.json` 的 SHA-256 为 `1cb5c905865881363fe1d74b9367dccd125646cc16fea2d9ac8dc82077aa00c9`。普通 CLI 实际文件读取和现行正式准入照各自原判据继续核实。 [持续对照](../../research/evaluations/accord-toggle-v1.md#r195-cli-release-copy)

<a id="r196-independent-work"></a>

### r196 独立只读任务的输入隔离提示

以相同短稿、原生输入、模型及只读沙箱复核 r195，启用组改用空的进程专用状态目录。宿主实际加载协调指引并生成输入回执，36.842 秒交付经原件核对的双语审稿。所属进程正常退出，专用目录回读为空，共享失效标记的字节保持。此观察补足有无既存状态的路径差异，单次顺序试行的超时因果仍待证。原生回读 `C:/t/a3320r195-native-fresh-66/readback.json` 的 SHA-256 为 `d94cf6d41c6b38789d245f9980e30bf9b65e2bc539d64cbd2f96a27a973b72d5`。 [持续对照](../../research/evaluations/accord-toggle-v1.md#r195-cli-release-copy)

另以冻结 r195 的 Hook CLI 和原生 MCP 在隔离目录验证实际状态机制。两组完整读回相同输入，有标记的会话保留隔离，普通对账与绑定被拒绝。过期令牌被拒绝，凭当前原始事件与有效令牌回放后，仅该会话可以绑定。另一会话的暂停与共享标记逐字节保持。机制报告 `C:/t/a3320r195-watermark-mech-agent-66/case-01/report.json` 的 SHA-256 为 `2fcc8d7b232943c735e2598f6a235c82b5ee4d868e5f35345a5c9d765eb8a48d`。

r196 将独立只读交付放在隔离提示的首条适用路径。以宿主当前原生输入直接给全的请求、现有必要材料、有效授权和对未决状态的独立性为前提。依赖未决状态的步骤保持原有暂停、核对和令牌回放保护。开发版本为 `3.3.20-dev.50+r196`。30 个包成员中变动为隔离提示所在的运行时文件和版本清单。

本机现有 Codex 维护入口已从冻结 `63959eea` 安装 r196。全部 30 个安装成员、持久来源和 r195 回退源已核回。用户审阅允许后，宿主读回 8 项 Hook 启用并受信，信任摘要逐项相符。新桌面临时会话和已有主27分别读回 r196 MCP。主27用第 68 条原生输入续绑到修订 61，保有 13 项未决、两份受保护输入和一项输出条件，应用图读回相同目标、未决和接续动作。实载原件 `C:/t/a3320r196-r67-native/a04-current-root-trusted.json` 的 SHA-256 为 `cd7e7d526d86e9d4227bf0aad5739e50aca38e12de93b6447424517280ed66e8`。

Windows Codex CLI `0.172.0` 沿原用户配置和工作区失效标记运行同一短稿。宿主实际交付完整原生输入和 r196 隔离提示，42.948 秒完成双语审稿，所属进程自然退出并归零。原标记字节一致，该新会话的输入回执保持待回放且未绑定检查点。原生回读 `C:/t/a3320r196-r67-native/r196-business-readback.json` 的 SHA-256 为 `2cd353562d3e08f74db3e34a939d499ce899cc8aef2395f2d93c7becd6ef5107`。此观测覆盖原件随请求提交的独立只读任务。上轮超时成因仍待证。 [持续对照](../../research/evaluations/accord-toggle-v1.md#r195-cli-release-copy)

此前的 Work 指引纠偏作为独立义务曾完成初核和复核。复核评审上下文时，两位评审各自的原生聊天均核到宿主在不复制聊天历史的派发中带入四条父聊天的工具输出。旧四轴遗漏了这部分，原实现与标准意见已撤回。旧验收器输出及纠偏原件按发生事实保留，现行 A04 见[系统组合与目标接续准入](#r196-system-and-steering-admission)。旧正式回读 `C:/t/a3320r196-r67-native/a04-consume/readback.json` 的 SHA-256 为 `5717574ff9eb8d3a8e3df110a0612cad0080ba3361f14002225ebb2e048e1c83`。披露核验 `C:/t/a3320r196-r69-standards/previous-a04-review-context.json` 为 `0fffb7a68208f10ebe15a16e9afa8776d01c9662ae749d229f5620922d21dbce`。

<a id="r196-current-admission-and-windows"></a>

### r196 三案正式复核与 Windows 文件入口

冻结 `63959eea` 按原 B26 纠偏案例和原 Windows SDK 任务的环境适应、资源压力两案，逐案核完整差分、历史结果和当前适用性。候选与材料评审均按实际上下文披露。主27以实载 r196、修订 63 和第 69 条原生输入完成同一次初核、复核与最终来源检查。结果为 **3/18 案、3/17 范围、10/52 项义务、0/8 完整功能**。B26 支持了 A04 全部四项义务，整项 A04 仍缺 `v33-system-integration` 范围。旧七案的报告仍归冻结 r195，候选资格为 false。正式报告 `C:/t/a3320r196-r69-batch/report.json` 的 SHA-256 为 `0bdad7da3280a5c954fac1f23ea7c2b0e278409bbbc8be918b3c7a376f6e455c`，同目录回读为 `32a78972fe2ccc7362c6f1fc831e55d586e6284a2cb307bd377a4101e97ec796`，维护图为 `4e9f87c931f23d85854613b77a9909be8a9ef033ecdd7bae4db99f03ea9055ab`，临时检出已归还。

桌面派生的 Codex CLI `0.172.0` 默认入口在启动命令前报告沙箱预配置不可用。原生日志还记录了受保护 Core 登记缺失或过期。用官方支持的单次 `windows.sandbox=mxc` 选择保留受管配置与只读权限，命令逐字节读出了同一 README。随后一次真实 r196 只读审稿在实际项目目录核得两份 README 的哈希和文案，134.411 秒交付结论。两次失败命令的原件、原标记和待回放收据保留，所属进程归零。用户配置及业务源字节复核一致。此结果覆盖显式选择 MXC 的入口，桌面派生的默认路径、独立终端和 Work Local 仍按各自实际环境核验。实测原件 `C:/t/a3320r196-r69-cli-mxc-business/readback.json` 的 SHA-256 为 `ab17fb0259c99aa4938e044251d6a17e096d5e7b407c6b3476084a43c4c15bc6`。 [官方 Windows 沙箱兼容性](https://learn.chatgpt.com/docs/windows/windows-sandbox#mxc-compatibility)

在隔离检出完成 r196 的正式版 `3.3.20` 版本预演。四条安装示例、开发、产品及宿主静态检查通过。30 个包成员仅清单版本发生变化，隔离检出已归还。远端回读确认 v3.3.19 标签，v3.3.20 标签仍未发布。预演回读 `C:/t/a3320r196-r69-version-projection/projection.json` 的 SHA-256 为 `2343307fb743c47a8d163be151482a8eec2f760d9b7d29a4d5b3288d0155d679`。

<a id="r196-current-admission-results"></a>

### r196 正式准入、SDK 生命周期与系统组合复核

同一冻结主体 `63959eea` 新增接纳动态择路、同任务续作、SDK 作用域三案。逐案保留原始业务及对当前主体适用的部分，候选与逐案四轴评审均披露了宿主实际传递的上下文。主27用实载 r196、修订 65 和第 70 条原生输入完成正式初核、复核及末尾来源检查。发版图核回 **6/18 案、4/17 范围、16/52 项义务、0/8 完整功能**，候选资格为 false。动态择路新增两项义务，同任务续作新增三项，SDK 作用域新增 A06 的受控启用、复用、禁用和退出。动态择路仍缺实际生态取舍，同任务续作仍缺主动察觉、必要独立接管及交权后有效推进。两案对应范围仍待验全。

正式报告 `C:/t/a3320r196-r70-batch-exact/report.json` 的 SHA-256 为 `aed6fe703b3a9d1696bfc0718f9c5b941e36f53c9cba8865b4dd3e520e4b4d20`，同目录 `readback.json` 为 `00f5361519a983905c243228afbd075b3c9c79a22dcf2898c3091c7a0a0fc512`，`maintenance-graph.json` 为 `d7293a2944858781f58ddefea8dcc465c8e6f6e320783c0dfb58ed7e0d1ef5a5`。本机验收器改用按原始偏移流式核验归档行和长行。首次正式调用因 Windows 工作目录的斜杠形式与原锚点不符停止于初核，保留原报告 `C:/t/a3320r196-r70-batch/report.json`，SHA-256 为 `973e3a5db100909299d7e2b34f9f8241ade7ffcbc37921f0d5dd50f50faf1103`。重试用原锚点目录及四个新原生调用，通过全部 393 处双阶段来源核对。各次临时检出均已归还。

Windows SDK `0.154.0` 装载实有 r196 包。三次所属进程分别核对基线目录、临时作用域禁用、退出后的恢复与移除，均列出 5 项 Accord Skill。用户配置字节一致，三个 Windows Job 终态归零。本次观察为能力目录与作用域实测，模型及提供方调用均为零。原业务效果来自单独核回的 r195 SDK 案。r196 实测 `C:/t/a3320r196-r70-sdk-exposure/readback.json` 的 SHA-256 为 `97e32ff93e56ac0a3ab5e0eb2bb21bf7a67356a4de78be7c409fa64cbb5eacfa`。

同一冻结主体随即用 `CodexPrimaryRuntime 26.1123.915.0` 所带 Node，在隔离的 Windows/base SDK `0.154.0` 预绑生命周期和作用域两案并实测。独立检查器读回精确安装、信任生效、中断和恢复时保留暂停、拒绝坏候选后健康重试、原生移除及未完成状态保留。四次请求使用固定回环响应，实际模型调用为零。25 个 Windows Job 终态均归零，其中中断组在宽限期后强制回收 6 个成员。五个运行目录已归还，用户配置字节一致，直案冻结源仍供原件核对。执行终态 `C:/t/a3320r196-r70-sdk-native/terminal.json` 的 SHA-256 为 `db5862cf55b16255b106a340a32f04d6925a407b919a175a8c7428ff4c24a57f`，直案覆盖 `direct-records/coverage.json` 为 `f800a7ba9823809b0cebf5e99596b9824f0a45b52063a5af5c3cae7b6accad29`。

两位独立评审者对保留的六案及新增 SDK 生命周期直案签发四轴意见。主27以修订 65 的另外四个原生调用正式初核、复核，并重查 102 个直案源文件。发版图核回当前 **7/18 案、5/17 范围、16/52 项义务、0/8 完整功能**，候选资格为 false。新增范围为 Windows/base SDK 生命周期，A06 已有的两项义务证据继续有效。正式报告 `C:/t/a3320r196-r70-seven/report.json` 的 SHA-256 为 `4d243c1b489d813d43c6cc1595e4675833b9c7cba5ae037e2e39aca729af2c14`，同目录 `readback.json` 为 `01b06f99e21876562c5f12df5c128277b032761b6a30d116ce81b350f806b10a`，`maintenance-graph.json` 为 `5f8456c3920366b1e1eef3992cc5218880e1f6c82641d5076228ded655a1bbd8`。正式准入的临时检出已归还。远端标签回读确认 `v3.3.19`，`v3.3.20` 未发布。

七案报告中的 A04 四项义务已获支持，整项当时仍缺 `v33-system-integration`。先前复核只用了较早的系统组合证据，列出 26 项支持与 9 项未知。随后从 `43a7a505` 的原件核回，同一业务的独立裁定已补足这 9 项，35 项均获该主体有界支持。再查到后继 `70e1742c` 以两相正式报告接纳系统组合等四个父案。r194 十二案批次未纳入系统组合案，各次结果按原主体保留。后继正式原件（维护者私有归档 `accord-parent-current-adjudication-20261020-01/formal-admission/admission-result.json`，仅维护者可查；同次核定摘要见[历史记录](HISTORY.md)）的 SHA-256 为 `1081f166d5b8a167c49b9e1cf7da28b88cb54ecead3417f924b8401b0228ceb4`。

十案阶段对 `63959eea` 重新核回 E03、E08、E09 的同一业务纠偏、受影响文档和消费方处置，支持“纠正与演进”的限定贡献。3.3.19 原父材料的三个持续条件和桌面模式条件已经逐值对照，主27该阶段的原生输入、修订 67、实载包与应用图已复核。当时待核角色接续、受影响关系及包生命周期和常规入口等现行效果，后续处置见[系统组合与目标接续准入](#r196-system-and-steering-admission)。A08 的异常恢复、人工时间、真实费用与因果净收益继续按原实证限度保留。增量复核 `C:/t/a3320r196-r71-system/correction-consumer-reassessment.json` 的 SHA-256 为 `e5c43d3b0daaa3b440be6b877eef36427396b13958be1f1c61cdf7d1bc53e869`，该阶段角色回读 `C:/t/a3320r196-r71-root/system-integration-continuing-role.json` 为 `2e90002b42d45b4dfac019d2f1083669c511a97b678aa84a51c71823bb301001`。

<a id="r196-cli-entry-admission"></a>

### r196 普通 CLI 交付与入口适用性

同一冻结主体 `63959eea` 保留原七案，合入原 README 双语专业核对、B29 目录迁移和当前入口适用性直案。主27以修订 67、第 71 条原生输入完成正式初核、复核和末尾来源检查，两位独立评审者签发候选四轴。发版图核回 **10/18 案、7/17 范围、19/52 项义务、1/8 完整功能**，A07 完整通过。候选资格为 false。正式报告 `C:/t/a3320r196-r71-admission/report.json` 的 SHA-256 为 `a8c97f281907449abcbc9b290107b9310cb87c6a1ee0e1eb17fa5f15bc9373e8`，同目录 `readback.json` 为 `fd39bac0e3c3e92d437192ce8248a3eb7e2ecdaca5dad5fe6b54a32e2509ee95`，`maintenance-graph.json` 为 `39b3b1cf8072be2a074945a9f6328a6e0db9220981ff5cd4cd81ea983f536b66`。归还准入临时检出。远端再核到 `v3.3.19` 标签，`v3.3.20` 仍待发行。

README 案沿原八份输入核回两件交付与 20 条双语判定，保留两项未知和原来源冲突。B29 沿原四份输入核回两次失败、获准恢复及三件成品，独立复算 10 条迁移记录、5 项源问题和 1 项未知申报量。两案分别保留原默认最小环境与原有效用户环境，复核对当前主体的适用性。三项新义务为 A01 可用交付、A03 实际反馈与恢复、A07 来源正确的专业交付，重叠的可用交付只计一次。B29 首稿的文件摘要已纠正为对原事实 JSON 根节点的绑定，原稿保留。当前 r196 显式 MXC 只读交付与默认入口的命令启动失败仍各按实际入口留证。

入口直案以现行冻结定义和实载 r196 重验六项纳入、三项暂缓及各实际职责。受控进程读取 48 份历史文件、433 个片段、61 项结果连接和全部 30 个安装成员，真实正常退出，所属进程归零，两个控制句柄关闭。首次源重算误用后继草稿并退出 1，修正后用原草稿成功重验。执行终态 `C:/t/a3320r196-r71-entry-process-02/terminal.json` 的 SHA-256 为 `38e4101897a73cb6e4e38f454d074581eb4cc48d12c6c6ef942a869dd6501b2b`。本案确认现行入口适用性。Work Local 实际任务、已选入口交付与生命周期、整版 Astra 独审、托管验证及发行后本机各适用入口仍按原职责推进。

<a id="r196-system-and-steering-admission"></a>

### r196 系统组合与目标接续准入

冻结 `63959eea` 的十三案报告保留原十案，新增同一 B26 业务的目标授权纠偏与暂停恢复两案，以及 3.3.19 原同一业务的系统组合案。A01 的独立目标澄清见证随同底案接纳，只增加一项义务。两位独立评审者签发逐件及合并四轴意见，披露实际继承上下文。主27以实载 r196、修订 69、第 72 条原生输入完成初核、复核和末尾来源检查，四次原生调用的回执均可复核。发版图核回 **13/18 案、9/17 范围、28/52 项义务、2/8 完整功能**，A04 与 A07 完整通过。新增覆盖目标授权纠偏及系统组合。候选资格为 false。正式报告 `C:/t/a3320r196-r72-admission/report.json` 的 SHA-256 为 `98ab1c0107fa156312acee4aacc3bfac81ece80704d2439f21ee9c5367bedd96`，同目录 `readback.json` 为 `d3c165d889c6eb6962d5cc7677a9c9a104c0496211c2f359cd7d3d7ae1997b88`，`maintenance-graph.json` 为 `b514239c240048f7b6dd8fa8d3e995fb8f0cbd148e74aed490f77ea7dc3de65f`。正式准入临时检出已归还，远端核到 `v3.3.19` 标签，`v3.3.20` 仍在发行准备阶段。

B26 复核四条原输入，暂停期间仅执行一次只读操作，两份成品字节及修改时间一致，第四条输入恢复合法工序并更改授权，实际成品随之修正。A03 已获得真实暂停及按当前目标恢复两项证据，无提示主动推进仍待证。A01 六项义务均有证据，整项仍缺已选入口交付范围。A01 见证的原六个节点按摘要覆盖的字段重新定位，保留原成品、原采用、原失败时钟和未知值。合并证据范围 `C:/t/a3320r196-r72-admission/scope.json` 的 SHA-256 为 `168de03b54f01d3f1dd6c8b606c346fcf1feee22061fe24a58ec7700b656e85d`。

系统组合对照原同一业务的 35 项结果谓词、九个角色和六个连续环节。现行桌面角色从三次已核的交权衔接至主27，逐时点读取独写归属。验收接纳 A08 功能侧的同一业务组合及精确候选声明一致性两项义务。余独立平衡影响和持续压力下的退出底线。独立回读复算了原根 174 次响应共 41,121,622 token 及三次 CI 运行的 39,353 作业秒，原压力流程记录了调额、必要工作继续、正常退出和归零。异常替代检查未启动实际进程，人工耗时、实际收费和因果净效仍未知。桌面角色接续 `C:/t/a3320r196-r72-root/desktop-role-lineage.json` 的 SHA-256 为 `0f4a6b6fae3d8ffa9b330c6404436de0493914440f004c6f6ad8a6426949e0fb`，独立影响回读 `C:/t/a3320r196-r72-a08/a08-r196-independent-readback.json` 为 `84e5a84b3f0341d0c55d9cd18b576dc9a7817d722fc05869d956352d29946176`。

剩余正式案为已选入口交付、已选入口生命周期、Codex 入口覆盖、系统影响评估及全宿主生命周期。入口交付与 ChatGPT 桌面聚合职责仍缺现行 Work Local 实际编排和目录、必要的 Hook/MCP 回执、真实成品与同任务终态。A08 仍受 A01、A02、A03、A05、A06 的前置约束。继续并行推进可核的现行依赖及长期启用与关闭对照。补齐资格后完成精确正式版 Astra 独审和托管验证，正式发行并核对公开后态后，交付本机各适用入口。

<a id="r196-matt-skill-adoption"></a>

### Matt Skills 的现行选择与默认 CLI 诊断

11 月 25 日，用户指出维护中反复见到少数 Matt Skills。在同一工作目录对照 CC Switch 登记和 Codex 原生目录，39 项均启用且源路径匹配，目录加载错误为零。按本机原文及宿主策略，24 项默认显式，15 项可按任务隐式匹配。初始提示显示 16 项，其中 `software-factory` 的作者原文要求显式调用。同一个原生目录用「工作流选择、架构审查、任务拆分」返回零匹配，改用原文中的英文描述找到了 `ask-matt`、`codebase-design`、`to-tickets` 和 `improve-codebase-architecture`。`ask-matt` 按这次原始反馈与已核正文、策略摘要成功准备了原生显式项。目录回读 `C:/t/a3320r196-r73-skills/inventory.json` 的 SHA-256 为 `67a03b01397a14e30855b9de66ed1126d57cf1978d1232566812ada3e67e0a02`，查询对照 `native-discovery-comparison.json` 为 `ce7e6d99e715e5a89603190fd3a024d1b6bd8097e1464ba86cd778ca4a6ca269`。 [作者的调用分类](https://github.com/mattpocock/skills#reference) · [Codex 技能元数据](https://learn.chatgpt.com/docs/build-skills#optional-metadata)

主27原生记录从 11 月 24 日 19:38 到第 73 条输入前，完整读过 `diagnosing-bugs`、`research`、`writing-for-agents`、`domain-modeling` 和 `codebase-design` 五种正文。另有一次 `diagnosing-bugs` 限定读取。`code-review` 在该段有搜索记录。先前另有 `handoff` 的原生正文送达及实际接续采用，以及 `retro` 与 `writing-for-agents` 的真实调用及维护纠偏。继续按任务语义查询目录，中文需求可用对应原文术语检索，同时核显式工作流的适用范围、授权及实际作用。当前用 `diagnosing-bugs` 缩小默认 CLI 故障。适合进入实现的缺口用可失败的反馈闭环，进入候选审阅时按固定差分做规格与标准复核。具体工作流按当时的前置和可观察效用选用。 独立回读 `C:/t/a3320r196-r73-matt-independent/matt-use-readback.json` 的 SHA-256 为 `9736308bedec7219fe96e5231edeac84060fc2f3744f0dff988f70e6a1f344f6`。 [原生可选与受托代选的维护原件](#r190-work)

在当前桌面派生的 npm Codex `0.172.0` 上，保留受管配置及只读权限，用标记命令两次和实际 README 一次复现默认沙箱预配置失败。仅为同一命令选择官方 MXC 实现后，标记命令成功，README 字节全等。五次任务所属 Job 均归零，句柄均关闭，用户配置、README 和已观察的 Core 登记状态保持。本轮把差异定位到该入口的受保护 Core 预配置，具体 IPC 分支、独立终端的默认启动及 Work Local 的实际采用仍待各自原件。对照和显式准备回读 `C:/t/a3320r196-r73-skills/selection-and-cli-diagnosis.json` 的 SHA-256 为 `d8a324753b5ee51c6bdecfc616ebdeaef2645c71aed356218c01ad605396b497`。 [官方 MXC 兼容性检查](https://learn.chatgpt.com/docs/windows/windows-sandbox#mxc-compatibility)

### Chat 与 Work 合并后的入口适配

11 月 25 日，用户确认其 Windows 桌面仍分设 Chat 和 Work，创建 Work 对话时无法直接指定本机或云端。该次观察对应 `26.1120.5083.0`。稍后核到本机注册及带窗口的运行进程均为 `26.1120.6357.0`，新版的 Work Local 选择器、账号灰度和本机编排仍待观察。Windows 与 macOS 的公开问题单也有类似观察，原因和影响范围待平台确认。此前的选择器指引只适用于实际显示该控件的环境。本机应等到平台提供可确认的 Work Local 入口，再验该入口的真实任务。其它入口及共用机制继续沿已验证的 Codex 路线推进。版本回读 `C:/t/a3320r196-r70-current-root/windows-app-carrier-readback.json` 的 SHA-256 为 `a240aa145fe679a152cef24a017d8f2bc9efad8df5d02af703c6537769c3895b`。 [Windows 问题单](https://github.com/openai/codex/issues/63042) · [macOS 问题单](https://github.com/openai/codex/issues/63093)

OpenAI 的 Tibo 已宣布，自北京时 11 月 25 日起向少量 Pro 用户灰度合并体验，后续根据反馈扩大。合并后的本机执行入口、路由方式、插件加载及当前账号可达时间仍待验证。官方现行兼容范围按实际编排和执行判定。两者均在本机时，支持已有本机 Hook。Accord 插件附带的命令 Hook 和 MCP Hook 都要求本地编排，即使工具能在连接设备上执行。符合条件的组织可以单独配置全局 MCP Hook，托管 Work 可以使用适用的远程 MCP。 [灰度公告](https://x.com/thsottiaux/status/2125284868414394550) · [Hook 支持](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration) · [MCP 支持](https://learn.chatgpt.com/docs/extend/mcp#use-mcp-backed-tools-in-chatgpt-web)

沿用现有入口定义和本机插件，按每个实际任务核对界面版本、编排位置、执行主机和业务目录、插件版本、Hook 信任及回执、`accord-state` 实际应答、结果与后态。项目标签及打开本机文件只提供环境线索。宿主确实提供合并版纯本机路径时，用一次有实际交付的任务核对复用。云端形态的可用能力按公开接口和实际加载核验，存量本机任务按原身份和状态保全。证据用于入图并复用同一执行机制。用户原生观察与官方来源在 `C:/t/a3320r195-unified-work-01/verified-sources.json`，SHA-256 为 `2d84da495ddea16aecf48a8cf7d4712b841251ac747500d7dcdb8afe82e633ab`。

入口适用性案复核了 48 份历史原件、433 个片段及 59 项已有判断。本轮用主27实际修订 50 的原生回读和所属 Windows 核验进程的退出终态补齐其余两项。两位评审者独立核实四轴及已选入口的证据边界。主27以第 62 条原生输入和修订 50 完成正式初核与复核。精确 r195 `cb480308` 的三案合并为 **3/18 案、3/17 范围、1/52 项义务、0/8 完整功能**。发版图已读回入口适用性通过，候选资格为 false。这个案例确认入口适用性，Work Local、普通 CLI 的同轮实际加载与交付仍需各自证据。报告 `C:/t/a3320r195-entry-admit-01/report.json` 的 SHA-256 为 `22d1ac10740a0317b6fefba658c2353fa060a0f58433d37d91948578c687c27f`，回读为 `96bc33e8c7ee989f8a0ee270f636c5d156a87f10b7832f31cc083ebc8bb8f1fc`，发版图回读为 `7fc23c773f58f9cbe84fbddfc5535ca010d07c9d8dab42619a8acbeba0b4147e`。

r196 的入口目录、模式选择、案例和范围定义与 r195 相同。独立回读核到 61 项原案结果，原件已供[当期直接观察](#r196-cli-entry-admission)复用。旧 Work 会话目前仍无可归因的业务目录或模式字段，当期实际交付需取同轮证据。差分与原件索引 `C:/t/a3320r196-r70-entry-remaining/readback.json` 的 SHA-256 为 `b4655950062bcdc26f2ee3b7cfd06b6a6077db41c59412612377025f7fcacef8`。

### Hook 与云端链路

冻结 r195 的八项注册包括六项命令 Hook 和两项 MCP Hook。命令 Hook 提供启动与子任务指导、用户输入收据、压缩与恢复提示、中断失效标记和结束时的收据核对。两项 MCP Hook 分别在 Bash 调用后、Bash 或 MCP 调用前检查故障线索。受控 SDK 回合中，仅禁用 `SessionEnd` 的一组在结束时保留一条未绑定输入收据，启用组清理了对应收据。原件仍按该回合归属。目录可见、信任、事件送达、实际动作和后态各有自己的证据。 [Hook 注册](../../plugins/yiyuan-accord-codex/hooks/hooks.json) · [Hook 兼容范围](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration)

云端可先使用显式 Skill 或适用的远程 MCP 完成可独立核验的有限任务，例如用获准的原件做整理和只读检查。完整链路依赖可信来源的用户输入、控制事件、效果与退出回执。支持这些事件的宿主 Hook，或拥有相关运行职责并读到原生事件的 App Server 控制者，可以为相应范围取证。缺少必要的事件或后态时，图和检查点保留未决，受影响的续作、转交与收尾等候对账。个人 Work Cloud 的插件入口与组织管理员的全局 MCP Hook 各按官方支持范围评估。 [运行职责](../architecture.md) · [MCP 支持](https://learn.chatgpt.com/docs/extend/mcp#use-mcp-backed-tools-in-chatgpt-web)

Work 界面纠偏的原生输入、效应前修订 50、两次文档改动及落盘已逐一核回，当时也校准了 r194 旧段的时间边界。前绑及原行索引 `C:/t/a3320r195-a04-work-origins-01/pre-effect-native-readback.json` 的 SHA-256 为 `a374823dd7c045542c8b19442c860fd1c82b02435c483ee190e08354f12a1c06`。冻结 `cb480308` 的 A04 守卫要求来源版本为候选祖先，实际文档前态、修正和采用提交均在该冻结之后。真实纠偏与归还后态保留，旧独立验收的评审处置见 [r196](#r196-independent-work)。当时的三案结果仍归冻结 r195。

<a id="r194-work"></a>

### 线程消息起轮后接收用户输入

r193 处理主27交接时，在第 400 行的线程消息处停止，实际用户输入出现在同轮第 716 行。原连续记录与最小样本均复现该问题。r194 开发读取器将发往本会话的宿主消息与紧随其后的完成记录配对，随后从原生用户消息与 Hook 回执确认输入。主27在原始 395–718 行的回放中只读到一条用户输入，保留游标再读结果相同。首次搜索超过 16 MiB 的独立限制保留。原失败记录为 `C:/t/a3320r193-main27/tool-origin-review/repro.json`。

跨到下一普通用户轮时，保留游标从轮次上下文起读，先前的启动行可能已在窗口外。首次修正仍会把前一轮的执行标识当作根标识，导致宿主拒绝对账。当前修订在已核锚点、执行身份和模型一致时读取该上下文的根标识，并核对跨轮事件的会话归属。针对性用例已走通用户输入对账与再次绑定，异会话的开始、完成或上下文记录均保留拒绝。

系统影响沿用同一业务 `v33-live-development-20261013-01` 的原件。原任务在同一个 Windows Job 内获得纠正后续作，两项检查成功，进程归零并关闭句柄。174 次主线程响应合计 41,121,622 token，其中 37,360,640 为缓存输入。三次 CI 的作业占用合计 39,353 秒，其中 13,158 秒来自一次仅改记录的重跑。恢复收益与重跑成本可据实评估，完整的人工负担及当前整套系统影响仍缺证。原件 `C:/t/a3320r193-main27/a08-source-review/a08-readback.json` 的 SHA-256 为 `8cec45ce23fe366c29b84932e1a350859165cb544790dbefa724547306197b60`。r192 十二案与 r193 四案按各自冻结主体保留，后续复用索引在 `C:/t/a3320r193-main27/reuse-from-r192-12/index.json`。

工程检查初次测得 4,879,623 字节，原生状态测试模块也超出既有语法树扫描界限。把新增测试移至已有的上下文测试模块，并复用原有隔离夹具后，身份扫描恢复，产品代码与测试降至 4,878,853 字节。两次结果均超过 r193 可用的 4,868,750 字节，原报告分别保存在 `C:/t/a3320r194-main27/static-before/` 与 `static-compact/`。Astra 已独立审阅本次读取器及所需容量。从后续验证起，本修复增加 11,000 字节总额度，保留 5% 储备，文件数、主要指导及功能判据沿用原值。开发包 `3.3.20-dev.48+r194` 的 30 个文件合计摘要为 `a416bbff2a89afb4bab7f7afe2f5747e9a8446a6416c6eb965ea9de62948432b`。本次修复审阅与 3.3.20 整版发行审阅分别记账。

冻结提交 `f3f8bc91` 的 243 个跟踪文件与静态快照逐一相符。开发、产品及 Codex 静态检查通过，141 项定向回归全部通过。维护入口已安装该提交的开发包，原 r193 回退源保留。安装后八项 Hook 均待批准。用户审阅并允许后，宿主回读八项均启用、受信且两处摘要匹配。主27原对话使用 r194 收到第十三条输入并把检查点从修订 10 续绑至 11，两份受保护输入、一项发行条件和十二项未决责任均保留。实载与续绑记录在 `C:/t/a3320r194-main27/developer/main27-r194-live.json`，SHA-256 为 `a3c7dd2df63c6e488190c53719835b301b1864fc5fed20506525d240729bd9c4`。

主27在该修订以原生回执完成六案的初核与复核。六案涉及四个原业务回合，正式接纳 6/18 案、3/17 范围、19/52 项义务，完整功能为 0/8。六案自身支持 17 项，另两项由同批底案和 r178 的独立见证支持。两路评审与正式程序保留了 A02 生态发现、A03 无提示推进和 A05 三项跨回合义务的缺口。完整报告在 `C:/t/a3320r194-main27/consume-six/run-six-main27-01/report.json`，SHA-256 为 `8fc01d5393287fb1ed2b5876167a7af3840aaa08ed13ed0ec0d28e3c8b076c9f`。本批候选资格为 false。公开版本仍为 3.3.19，3.3.20 的正式发行及发布后本机各适用入口的交付由主27继续负责。

Astra 随后从原版的压缩日志追到同一业务区间内根线程派出的七个子线程。根线程 174 个响应及子线程 145 个响应逐条去重，合计 54,440,752 token，其中缓存输入 49,855,232 token。区间外参与者、人工时间、实际账单及因果净收益仍未知。Astra 独立核对了冻结文件、开发机实载、个人信任、主27续绑及六案正式报告，整版意见为暂缓。审阅原件为 `C:/t/a3320r194-main27/astra-release-readback/r194-readback.json`，SHA-256 为 `0587a33439fbd0e94df64e4af4ff8792185fca329622c87698bdcc42a71cdc16`。

主26到主27的交接另有一条可核的实际时间线。主26在一次约 115 秒的压缩后主动提出按需迁移，随后用户许可创建主27。主27先提交只读业务结果，主26核回后明确交出写权。主27提交 `d09f37da`，主26又从 Git 与原生记录核回了这项续作。该次观察支持主动察觉与放权后的实际推进。迁移当时的必要程度、交权前已继承的状态范围仍须分别判断。现行独立附证入口覆盖 A01、A02 和 A04；A05 的登记原案绑定另一业务回合。这些交接事实单独保留，六案正式数字沿用原报告。其余十二案的原件与差异见 `C:/t/a3320r194-main27/release-disposition/release-disposition.json`，SHA-256 为 `73240272f4527163109c9a5fd8e8eafd97889cb0eea8e62d7b8f3572d23c34f3`。

两个 SDK 案的 85 份原件已核对到实际执行路径。Skill 可见性由原 App Server 的目录配置决定。生命周期原案的暂停和继续使用已存输入，结束时无绑定转录，在进入本次改动的读取器前即返回。核验原件为 `C:/t/a3320r194-main27/sdk-delta/readback.json`，SHA-256 为 `6382e4708d71095df8aa9733d7321b06b8e333871dba029dbba11c4fb5555dbf`。

本机关系查询从 A06 找到两个 SDK 案及其各自的适用性路径。两份材料分别核对 21 项和 15 项原效果，覆盖每案 38 条原条件、13 处文件差分、8 项规范差分。原两位评审者完成独立四轴审查，主27使用实际原生输入和检查点修订 17 完成正式初核及复核。该批接纳 2/18 案、1/17 范围，支持 0/52 项义务，完整功能为 0/8，候选资格为 false。两案沿用同一个原 Windows SDK 回合，强制清理和早期独评失败保留。A06 的受控启用、复用、禁用和退出义务仍缺证。本批与前述六案报告各自保留其范围。

正式报告 `C:/t/a3320r194-main27/sdk-applicability-01/run-sdk-main27-01/report.json` 的 SHA-256 为 `e3db5de31df8c76fa73ca4af21b68c6e4a06a370cd70079134a2259c90df3e83`。回读脚本曾将补证字段误作必填，已从保存的正式报告和两阶段原生记录重建回读。原错误记录保留，回读 `readback.json` 的 SHA-256 为 `fddf4a707f3eddec3207e69ea109bd8da2a08c9be5ccd8d0a3e6a55b09dbae89`。发版关系查询已读回两案的正式接纳与仍缺的 A06 义务。

### 三案 CLI 与入口适用性复核

沿精确 r194 冻结主体复核 B29 目录迁移、双语 README 语义评审和 B26 目标与授权纠正。三份原业务记录与 3.3.19 封存记录的规范摘要一致，A01 澄清见证保留独立的原业务标识，并绑定 B26 底案。四份材料合计复算 122 个去重来源，保留 B29 原兼容退出、校验失败及获准修复，README 的 18 项有据、两项未知和来源冲突，以及 B26 的授权变更边界。当前维护者实载只承担现行适用性核查，原 CLI 执行仍归各自历史回合。送审范围 `C:/t/a3320r194-main27/cli-three-01/scope.json` 的 SHA-256 为 `f371f212cd5bbaf40c0dffae36b9dbe31fdb7f198e9b27e7ad30b83ffdf22ca5`。

两位评审签发四轴，主27使用当前修订 21 的两组原生读回完成正式初核及复核。本批接纳 3/18 案、2/17 范围，支持 8/52 项义务，完整功能 0/8，候选资格为 false。A01 的六项义务均获支持，完整功能仍缺已接纳入口的交付范围。B29 另直接支持 A03 的实际兼容反馈及获准恢复，README 另支持 A07 的来源正确交付。发版关系查询从正式报告回读同一 8 项。正式报告 `C:/t/a3320r194-main27/cli-three-01/run-cli-main27-01/report.json` 的 SHA-256 为 `b54e3aa3a99e467bff625c838a2ba541230272582d1be3262bd00b8f449e3007`，`readback.json` 为 `f628774f057425cdf39e3095adb1c84bb5b9816abd3075b31b2af934f7d78993`。本批、此前六案及 SDK 批各自保存正式判据与数字。

入口适用性另核 61 项。已有 59 项从 48 份文件及 433 处精确片段重算，两项由主27当前修订 21 的原生回读及该次任务退出终态补齐。九个入口、六个模式及选择状态维持原决定。VS Code 依共享核心和已有扩展入口证据，保留旧恢复未绑定的观察。Remote 的通信及主机分工沿用连接记录，Work 保留旧目录错位。入口适用性的送审范围 `C:/t/a3320r194-main27/parallel-entry-01/r194-applicability-ccdc9e4f18038755.review-scope.json` 的 SHA-256 为 `7450c14073f9be077054dabf0c3d4ac3646a4d64854447c62373ebd41b864458`。完整能力发现、采纳与生命周期各自待核。

入口适用性直案的独立四轴和正式初核、复核均通过。主27仍用修订 21，两批四个阶段共十二次原生调用均按独立调用标识逐次核回。入口直案接纳 1/18 案、1/17 范围，支持 0/52 项义务，完整功能为 0/8，候选资格为 false。职责适用性的直案已由关系查询回读。正式报告 `C:/t/a3320r194-main27/parallel-entry-01/run-entry-main27-01/report.json` 的 SHA-256 为 `faf6e5a78b3a041b58634da0d8494d2122ec9c56339d07f041acd05e9f2159c4`，`readback.json` 为 `8a376113e3aec0c4a86b4e29fe6542c78314397f313a9994bcb12aea333b4bad`。

完整入口覆盖案回读 83 个旧判据、1,035 处引用和 134 个不同片段。r157、r158 和 3.3.19 的正式接纳仍按原版本记录。现机 IDE 清单核有 9 个命令及 8 项设置，CLI `remote-control` 和 `--remote` 已在原分母。Work 9 月 27 日有意向目录的原生收据，MCP 调用指向仓库目录，10 月 15 日另案可说明当时 Work 参与。当前正确业务目录下必要 Hook/MCP 参与尚无证据。回读 `C:/t/a3320r194-main27/parallel-coverage-01/readback.json` 的 SHA-256 为 `fe2659f7c49745ab317851b6e3c67657b59f580e46f661f981a65f0fb509c979`。

四份分批报告的冻结主体、包和各自资格均已回读。当时六案仍缺现行接纳，涉及已选入口交付与生命周期、完整入口覆盖、全宿主生命周期、系统组合与净影响。已选入口交付、生命周期两案各有同样五处入口依据变化，交付案还更新了共享核心与 Remote 的取证规则，两案结果判据保持。后续沿共享核心复用桌面和兼容编辑器证据，Remote 的必要作用按通信及连接主机的实际职责核实，Work-local 保留正确业务目录的缺口。A05 同案还须核实主动察觉、必要独立接管和放权后有效续作。整版仍须在同一候选上完成适用验收、质量与净影响判断，并符合原发行条件。当前公开版本为 3.3.19。

本轮重新核对启用组和未启用组的共同条件及原结果。应用图从当前检查点修订 21 直接读回新增的长期对照责任，并拒绝与旧修订 20 的绑定。回读 `C:/t/a3320r194-main27/graph-isolation-01/longitudinal-rev21.json` 的 SHA-256 为 `ee65fbbcbdccc617550f7f0e9ef40f29540f3bea79241b9ce4d5928735308d17`。单次验收及发行后均保留这项跨版本工作。 [持续对照](#持续对照与真实观察)

### 十二案联合验收与入口剩余证据

同一 `f3f8bc91` 冻结主体下四份正式报告的案例、原各批签件和原接纳绑定均已精确复算。本轮联合材料保留 12 个案例、13 份已有独立评审材料及各自原业务身份，其中两份为独立补证。重核了 424 个去重来源。联合范围 `C:/t/a3320r194-main27/joint-r194-01/scope.json` 的 SHA-256 为 `44e7845961c3bffc2a06eb5be566abecdb1885a409edec257a1b8d53c1be7578`。

首轮联合范围通过两路独立四轴审阅，主27以修订 23 和六个不同原生调用完成正式初核及复核。该次接纳 12/18 案、7/17 范围，支持 27/52 项义务。A01 的六项义务均有依据，仍缺已选入口交付。A06 在该次仅支持环境变化适应。报告 `C:/t/a3320r194-main27/joint-r194-01/run-joint-main27-01/report.json` 的 SHA-256 为 `5d51a8ab4d72e34db5530c290d5964edc5cd7928fda16811da423e97942c44e6`，`readback.json` 为 `421c02f05c21089f26931c234b4366320c0a36bff3ae62776d548316021f7f0e`。

同一冻结主体的第二轮联合验收只替换了已正式接收的 SDK 作用域材料。两位独立评审者核回十二案原记录、其余签件和 430 处来源，主27用修订 32 的两组实际原生回执完成初核及复核。最新正式结果为 **12/18 案、8/17 范围、28/52 项义务、1/8 完整功能**，A07 完整。发版关系查询已核回 A06 的 2/5 项义务。A06 仍缺全宿主和已选入口生命周期两范围，以及默认及自定义安装加载采用、原有状态和责任保全、更新失败恢复三项义务。A08 仍受 A01–A06 的必要前置约束，候选资格为 false，3.3.20 发版暂缓。正式报告 `C:/t/a3320r194-main27/joint-a06-02/run-joint-a06-main27-01/report.json` 的 SHA-256 为 `17381a79eec86d44d0e3e470e0261ebf21f95adf73db8ae082c446989b306b27`，`readback.json` 为 `a0e7082506b7a7c3e41f31151abe19a68d38acf8a63eb06f770b2e349dc84f92`。

下一轮按真实需要接入 Work-local 现场证据，以补交付、入口覆盖和生命周期的共同缺口。A02 还需核入口发现及必要使用和实际生态取舍，A03 仍缺无提示推进，A04 的义务已有来源、范围仍缺系统组合。全宿主生命周期和系统组合分别沿可用原案复核，保留默认环境与整体净影响的实证缺口。

已选入口交付案的 39 个角色作用中，32 个有其限定职责的来源支持，5 个仅有部分证据，2 个缺实际效果。七处作用缺口集中于 Work-local 和桌面聚合职责，本交付案还有两处原生观察及资源终态待核。交付与入口生命周期旧案的五处入口依据已经变化，交付案的核验说明也有变化。冻结验证器对两案旧记录的跨版本准入均拒绝，现行版本沿直接重审。原各入口的具体作用按当前职责重查和复用。交付草案 `C:/t/a3320r194-main27/parallel-admitted-delivery-01/r194-entry-delivery.draft.json` 的 SHA-256 为 `7978dba7bf82c6d493ba0bbd16e4f0b8f7fd8c5630b1bba2639adb50fa834fd7`。

Work-local 回读复核 19 个原件及覆盖案的八个相关判据。9 月 27 日实际 Work 收据对应宿主生成目录，MCP 查询则沿当时提示词指向仓库，返回该状态键未绑定。10 月 15 日由压缩转录核回原截图，同一 Root 在正确业务目录完成五次 MCP 读取及输入对账，检查点修订 152 到 154，保留 24 项未决，原轮正常结束。证据支持当时的 Work 界面及本机作用。r194 的本地 Work 普通采用仍需从确有必要的真实任务核对本地模式、收据目录、必要 Hook 与 MCP 作用、结果及后态。本次回读 `C:/t/a3320r194-main27/parallel-work-local-01/readback.json` 的 SHA-256 为 `317ed60eb00245b7458a4ba395defe67b1917a2998b1342a5d620f40e9f69822`。

入口生命周期核回 58 项判据及 154 个原资格和结果来源。全宿主生命周期另核回 35 项判据及 155 个原来源，保持原案定义，可按现行规则复核其适用性。原作用证据及其当前适用性的充分性尚为未知，冻结守卫据此拒绝。r194 自定义 Desktop 的八项 Hook 信任、实载及主27的修订 21–23 存续支持该入口真实采用与合同保全。默认环境的实际安装、信任、加载和普通采用仍待实证。旧坏更新恢复与归属保全证据已定位，待整案适用性复核。生命周期回读 `C:/t/a3320r194-main27/parallel-lifecycle-r194-01/readback.json` 的 SHA-256 为 `45ae225fa6c196e5cd7cb0706193ef9cedf25fc39163149777320376b2649c2c`。

A05 剩余三项的旧材料已用 r194 冻结守卫重新复算。主动察觉、必要独立接管、放权后有效续作的各原证明中，分别有 1、6、4 个节点归属不同的实际回合。两份 A08 原案仍同属 2026-10-13 业务，现行仍须核齐各项必要职责、完整质量和净影响。回读 `C:/t/a3320r194-main27/joint-r194-01/continuity-composition-readback.json` 的 SHA-256 为 `8fd44fd98611b054070d4be4c397b9ee0858379e8a7b7ef23fe0380fa7e0c0bd`。

应用图按实际新输入从修订 22 转到 23 的两份原生观察复核。当前轮读取 13 项未决及长期对照责任，前一轮的观察在当前轮绑定下不可用。回读 `C:/t/a3320r194-main27/joint-r194-01/application-turn-transition.json` 的 SHA-256 为 `a976dbdadeac7f0a0b6c26b2e21b9e3a54d556a43865f53d470ce0ee84e9e252`。 [持续对照](#持续对照与真实观察)

### Work-local 实机可见性、接续与生命周期

r194 阶段读取的统一 ChatGPT 桌面应用为 `26.1120.5083.0`，实际安装包有 Work Local 的本地角色及权限分支。官方文档给出的路径适用于界面提供 Local 选择的账号。当时的会话接口将 9 月 27 日已由原始记录证实的 Work 会话和 Codex 会话均归为 `codex`，都没有执行模式字段。冻结后项目索引的 11 条相关记录也只有通用标签。这些观察支持当时的入口机制。账号入口可达性见上方 r195 的合并适配，实际效果须在同一原生会话中核对模式、业务目录、Hook、MCP、结果和后态。r194 安装及来源回读 `C:/t/a3320r194-main27/work-live-capability-01/readback.json` 的 SHA-256 为 `4016a5cb157de8334879a07fc63be754466dfbac42536049ceec263c3de796ec`。 [OpenAI 桌面入口与权限](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)

真实 Work 任务「确认r194卡点」已完成，索引将该会话归入同名 ChatGPT 项目。本机仓库项目有独立的项目标识与路径。该任务对 `38ff136a` 中本文件第 79、83、91、95 行的引用均与原文相符，答复明确记录本轮未收到 Accord Hook 回执。会话的工作目录为空，现有回读缺执行模式及 MCP 调用回执，按原题和会话标识查询本机 Codex 记录也无匹配。本次任务未观察到 Accord Hook 或状态 MCP 的生效，Work-local 模式及本机仓库挂载仍待从有明确本地执行身份的任务核验。同名文件夹标签曾被当作本机路径依据，现按实际项目标识归属。回读 `C:/t/a3320r194-main27/work-actual-01/readback.json` 的 SHA-256 为 `efde9c5c1b75c06107345415fe3284b19d640a6cce2ec02b193098623169e28a`。

2026-11-25 用户同意在查实 Work 无法支持本包时收敛到 Codex。OpenAI 当前确认编排与执行均为本地时，Work Local 和 Codex 保留受支持的 Hook。云端编排只支持符合条件的组织管理员全局 MCP Hook，插件命令 Hook 在该编排下不可用。冻结 r194 包包含本机命令 Hook 和 `accord-state` 本机进程，故云端 Work 无法完整运行本包。9 月 27 日的旧 Work 原生回执支持平台机制，r194 的本地采用仍待实际验收。本轮确认现有 Codex 发行包与已选 Work Local 验收各自的边界。 [OpenAI Hook 支持](https://learn.chatgpt.com/docs/hooks) · [云端编排与本机访问](https://learn.chatgpt.com/docs/enterprise/cloud-local-access#check-hooks-and-network-compatibility)

自动交接从主26、主27的实际原生记录核回。上次压缩记录到主26主动提出具体交接约 213 秒，区间内未出现新用户输入。用户明确授权后，主26在核回只读交付后转交唯一写权。主27在其直接收到新原生用户输入前提交 `d09f37da`，源端独立核回，接收方当时的冷启动检查点仍未绑定。独立历史事件支持主动察觉及交权后实质续作，容量阈值、必要接管及冷绑定自动化仍有缺口。五项冻结定向检查核当前输入、暂停、源保护及结果回读机制，现行登记 A05 仍为 3/6。原件回读 `C:/t/a3320r194-main27/parallel-a05-next-01/readback.json` 的 SHA-256 为 `5a78d1b0cd18cf6311a58adb71e57d34c98cea316b08d078ecf8c1b566de3706`。

生命周期重算现机 r194 实装的 30 个包成员，均与冻结物相符。自定义 Desktop 活动修订 25 核回运行时及保护合同，八项 Hook 信任沿原回执。原默认 CLI 普通使用归旧 `0.163.0` 与 25 成员包，r194 实际默认采用仍无对应证据。已复算 3.3.19 的旧派生准入只校验对应回合、顺序及源摘要，r194 还要求相关义务的原始或明确来源判断为真。r158 的两项旧恢复和保全判断具备该局部值条件。全宿主 parent 守卫在总对齐叶或默认采用叶未知时分别拒绝。只读核验复算结果 `C:/t/a3320r194-main27/parallel-lifecycle-next-01/readback.json` 的 SHA-256 为 `8a7ff8be81a879653b15c96025d7c98e4180ce28ab439a4bac3b2318e3a49222`。

冻结 r194 已正式接收 A06 的受控启用、复用、禁用与退出义务。原 r192 Windows SDK `0.154.0` 固定响应回合中，四份提供方请求逐一匹配实际原生线程和轮次，均排除了进程内禁用的受控 Skill，并保留 Accord 可用。新进程重新发现启用的受控 Skill，清空额外搜索目录列表后，宿主目录索引移除了该条目。原 25 个 Windows Job 终态均归零，其中两组在宽限期后强制回收。该单案通过独立产品、规格、实现和标准审阅，以主27修订 32 的实际原生回执完成初核、复核。支持 `a06-enable-reuse-disable-exit`，覆盖原固定响应机制对 r194 的适用性。真实 r194 SDK 新执行、普通模型采用及全宿主生命周期各自仍待取证。正式报告 `C:/t/a3320r194-main27/sdk-exposure-a06-01/run-a06-exposure-main27-01/report.json` 的 SHA-256 为 `6f2c2bed5135ef405771d7c11e93048eb9b2a95ab8ad899cc330bd9294be0b33`，两相回读 SHA-256 为 `dbe1bdd857b0475b7f63aacd7e1702995b12c789a299b4c86b8e5f308e06dc0e`。

### 系统组合与独立影响的原案复核

两案均源自 `v33-live-development-20261013-01`，当前案例定义与原 `6c309013` 逐值一致。原系统组合贯通 Root 授权、CLI 独立评阅、Root 落实纠正、Windows Job 限额调节、已启动任务续做及资源归零。原裁定保留 2 项职责、5 项质量轴和 1 项情境的部分支持。r194 已接纳的 A05 连续性案与它同属该业务，三项自动接管义务仍缺证。现行其他纠错和资源案按各自执行身份提供证据。CLI、Desktop、SDK、IDE 和 Remote 的作用沿证据中的实际角色与发生阶段核对。

原独立影响评估支持有界的质量、用量与负担判断，保留人工时间、实际收费和因果净值的未知，以及原超时、重工等负面结果。Windows 受压调节观察了原任务正常完成、Job 归零和配额撤除。原故障替代检查未启动 OS 进程，作为该压力任务的异常和取消退出证据仍不足。验收接受资料充分的中性或负面影响判断。

回读核实了 35 个去重直接来源、两案各 139 处源码差分和 41 项规范差分，以及旧四条派生链的 31 个节点。3.3.19 归档正式裁定保留原主体。旧链保有原始结果和限度，r194 四项精确结果谓词均缺值，也没有当期充分取证的解释。r194 现行计划的范围声明已与精确包、联合报告和公开发行后态核对。当前 A04 仍缺系统组合范围，A08 两范围及四项义务均待验证。最新正式联合仍为 12/18 案、8/17 范围、28/52 项义务。回读 `C:/t/a3320r194-main27/system-case-applicability-01/readback.json` 的 SHA-256 为 `9544210485a6210161e4dd34524e7ed6c50013b542ae287bb359bd95c5d608b7`。

### 3.3.20 正式发版准备

r194 阶段用户曾指定以正式发行为主线。Astra 独立预审了精确 r194 联合报告及系统原案复核，当时仍待补六案及相应义务。11 月 26 日前一轮先做通接管，本轮恢复发版主线。最终候选仍须以同一提交、包、正式验收结果完成发版前独审与托管验证。验证工作流覆盖七组系统与 Python 组合并有原生生命周期检查，执行时绑定最终提交。当前公开安装来源为 v3.3.19 的 `f9eae894`。 [托管验证](../../.github/workflows/validate.yml) · [公开发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.19)

在隔离检出预演正式版 `3.3.20` 的版本投影。同步插件清单、机器声明及三份文档中的四个安装示例。30 个包成员中只改清单版本，预演摘要为 `54155866e8f084d06cfea880f58f964fbe270debcced9122485ec8e5cf729b26`。开发、产品、Codex 静态检查与四项安装用例通过，正式资格仍为 false。隔离检出已归还。精确预演记录 `C:/t/a3320r194-main27/ship-projection-01/projection.json` 的 SHA-256 为 `a352c52680c7b35e9cb673fb6ab5d8442571a7553760cd92efcb57751ef18e2d`。发布后的本机切换清单已据实际来源、信任和回退职责准备。 [Windows 切换清单](C:/t/a3320r194-main27/ship-projection-01/windows-cutover.zh-CN.md)

用户实机确认 Windows 顶栏「文件 → 打开文件夹」进入项目根选择器，也确认可先选「不在项目中工作」再绑定本机目录。切到 Codex 视图并悬停，可看到该版本侧栏的会话类型。旧「确认r194卡点」经用户从归档界面确认属云端。新任务「检查发版证据缺口」已交付与当前联合结果一致的诊断，原生索引仍归同名 ChatGPT 项目且工作目录为空。按该任务精确标识核对本机索引、转录、仓库状态键，均无匹配。悬停弹层在本次显示「工作」，纯本地编排及 Accord 同轮作用仍待原生回执。本机回读 `C:/t/a3320r194-main27/ship-work-local-01/new-work-task-local-readback.json` 的 SHA-256 为 `21115ec4e911b473b9b95ec458d6d661f455cc8fd4f55b857d829e59d13aa7b1`。 [桌面工作入口](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex#start-on-desktop) · [Work 环境选择器](https://learn.chatgpt.com/docs/get-started-with-work) · [本机访问与 Hook](https://learn.chatgpt.com/docs/enterprise/cloud-local-access#check-hooks-and-network-compatibility)

默认配置取证沿现有授权和实装，以进程级过滤启动独立 Codex CLI `0.172.0`，在仓库做真实的发版后切换清单任务。已核原生输入捕获及实际调用 Accord 技能目录。目录读取通过独立 App Server 返回 79 个已启用 Skill，当前证据对清洁默认环境的隔离不足。运行在 210 秒超时，交付、最终用量和自然退出未建立。受管 Job 已强制归零，共享配置和检出均核回。主27据已核源码另完成切换清单。尝试回读 `C:/t/a3320r194-main27/ship-cli-real-01/attempt-readback.json` 的 SHA-256 为 `f550e31a6b1ed5d89900b076c487a95ec703c323e3d3e888048099a243d8074e`。r194 联合正式结果仍以 12/18、8/17、28/52 的原报告为准，3.3.20 发版暂缓。

<a id="r193-work"></a>

### 桌面切换模型后的普通轮次

用户确认本次输入读取器按共享 Codex 核心验收。同一项目的桌面与 IDE 扩展共享活动对话，可从两端打开并续作。使用同一 Codex 扩展的 VS Code、Cursor 等兼容编辑器复用现有核心证据。OpenAI 入口页仍使用 Windsurf 旧称，产品方已于 2026-06-02 将其更名为 Devin Desktop。Remote 只传递输入、审批和结果，使用既有通信记录，任务执行与恢复归连接主机。发行前验收和发行后本机交付均按实际安装位置与执行职责计一次。原入口选择与历史观察继续保留。Astra 已复核并撤回 VS Code、桌面 Remote 与手机 Remote 的独立实测要求。此前 Work-local 的工作区错位现已定位到诊断提示词。旧默认 CLI 对 README 的源审和旧自定义环境的目录迁移均已实际使用 Accord。r193 自定义维护环境的实际采用已核，精确 r193 默认环境中的普通业务采用仍缺原件。 [OpenAI 对话同步](https://learn.chatgpt.com/docs/developer-settings#ide-extension-sync) · [兼容编辑器](https://learn.chatgpt.com/docs/codex/ide) · [Cognition 更名公告](https://devin.ai/blog/windsurf-is-now-devin-desktop) · [Remote 主机职责](https://learn.chatgpt.com/docs/remote-connections#what-comes-from-the-connected-host)

主27收到第五条输入“继续。”。r192 在旧轮正常结束、新模型设置和普通用户新轮启动之后，遇到带云端 Skill 预算和模型身份的原生状态记录，随后两次读取和一次实际绑定均遭拒。检查点仍为修订 4，原有 12 项未决责任保留。冻结版此前的十二案和工具消息起轮故障仍按下节原件解释。

r193 工作树按同一线程、工作区、前后根轮、宿主指导来源和相邻新上下文核验这条记录。Astra 指出的会话身份冲突和旧轮标识复用已修正并经其源码复核。30 文件开发包 `3.3.20-dev.47+r193` 的 SHA-256 为 `7c4cdd0967ee10a40affd80135d8a3aa50b2edf769a5dac6e8ea136c866f3621`。主27用本轮原始记录与检查点副本调用公开读取和绑定入口，副本从修订 4 保存到 5，输出条件、受保护输入和 12 项责任均保留。原件 `C:/t/a3320r193-main27/final-r193.json` 的 SHA-256 为 `e2f8c2c4735b241ec57602b649f0f3727738617764f3aa0ece0fe8d2246f5ca7`。在这次隔离回放时，维护入口实际绑定、整合检查和业务适用性均待核验。公开版本为 3.3.19，3.3.20 的条件发行和发布后本机各宿主入口交付继续由主27负责。

旧工程额度为 5,110,000 字节，保留 5% 后只余 640 字节。修正初稿未预留专项容量。第一次整合计量为 4,869,892 字节。检查点测试共用 31 处 Node 启动和 21 处预载准备，净省 4,295 字节，同一模块 221 项测试通过。加入成功绑定回归后的第二次计量为 4,866,064 字节，两次均超出旧可用上限 4,854,500。原件分别为 `C:/t/a3320r193-main27/static-02/product.json` 和 `static-03/product.json`。经 Astra 复核，从下一次验证起为本次模型切换的身份校验、正常写入和拒绝反例分配 15,000 字节总容量增量。新容量 5,125,000 字节保留 256,250 字节维护储备，可用上限 4,868,750，文件、主要指导和功能判据沿用原值。

开发、产品及 Codex 静态检查随后通过。测得 243 个文件、主要指导 22,450 字节、产品代码与测试 4,866,055 字节，扣除储备后余 2,695 字节。真实来源数据夹具已通过历史身份扫描，普通轮绑定正例已从持久检查点核回同一输入和修订 2。Astra 独立展开两组共享夹具，核到整个检查点测试模块的断言、程序参数与运行环境保持等价。静态原件在 `C:/t/a3320r193-main27/static-04/`。

开发包冻结在 `dd417d7e`。27 项原生读取器回归和 221 项检查点模块测试均通过，运行中的相关文件逐字节保持。维护者入口升级后首次观察到八项 Hook 已启用、零项受信，在途会话仍以 r192 应答。用户随后完成个人审阅，宿主回读八项均受信且两处摘要全部匹配。主27收到第六条输入并从同一真实会话读到 r193。首次绑定在写前遇原生记录并发追加，原检查点字节仍为修订 4。再次检查后成功绑定，独立回读为修订 5，两份受保护输入、一项输出条件与 12 项未决责任逐项相同。维护机原件 `C:/t/a3320r193-main27/developer/main27-r193-live.json` 的 SHA-256 为 `aa18125a896d195bed0619ad125dffd5bcdb1fd81cacd6f6a8cf03659c5c0a57`。冻结版当前正式业务准入另按本次底案、评审及两阶段观察核实。

全宿主生命周期旧案的 155 个来源、130 项源码差异与 39 项规范差异已逐项回读。r158 当时接纳更新失败恢复与归属保全两项，默认及自定义环境的实际使用仍缺证。r193 的真实续绑补充了在途桌面的采用和合同保全。当时提交的整体适用性谓词含未决值，冻结验证器拒绝了这份输入。按用户随后明确的范围，VS Code 及兼容编辑器共用 Codex 核心，桌面与手机 Remote 只承担通信。该拒绝不能作为单测这些客户端的依据。9 月 27 日的 Work 实际运行在宿主创建的工作目录。诊断提示词指定了仓库目录，导致 MCP 查询了另一份状态。Work 已交付约定的两份报告，正确目录下的 MCP 状态联读在该次没有发生。10 月 15 日另一项 Work 业务有同一任务的本地执行与交付记录。两项原件分别为维护机备份 `accord-work-entry-composition-20260927-01/root-readback/reconciliation.json` 与 `accord-parent-closure-20261015-02/work-existing-ui-effect-review.json`。诊断原件为 `C:/t/a3320r193-main27/whole-host/r193-parent-hold-diagnostics.json`，SHA-256 为 `688cc6705c45436277ba949480fe83a9b4dadd2046458356f848cc0d78eec6c0`。

冻结 `dd417d7e` 的首批正式业务结果已完成。两位独立评审分别签发产品／规格与实现／标准两轴，主27在同一活跃修订 5 上用六次不同的原生读取完成初核、复核。B26 受理原案的目标纠正与暂停后恢复，派生两项输入边界义务。A01 补充见证 `actual-a01-96276ddf` 保留独立业务身份，正式支持 `a01-ambiguous-goal-to-requirements`。本批覆盖 1/18 案、1/17 范围；A01 仍缺 `a01-usable-delivery` 以及普通 CLI 交付、已接纳入口交付两个范围，候选资格为 false。原件 `C:/t/a3320r193-main27/run-b26-a01-01/report.json` 的 SHA-256 为 `21cbb127c008a3c342fd0d03c8b2d8d626dcde814e47731292dd6deff330c2ef`。r192 十二案保留原冻结主体。

同一 r193 冻结主体随后合入 README 审阅、B29 目录迁移及 61 项入口适用性记录。两位原评审按四案签发，主27在活动修订 7 完成初核和复核。正式报告受理 4/18 案、3/17 范围、8/52 项义务，完整功能 0/8，候选资格仍为 false。A01 的六项义务均已具备，整项还缺已接纳入口的交付范围。私有预检曾预计七项，正式报告写出后末项对比失败。复查发现 B29 在处理不兼容输入时保住原数据，经获准修正后成功交付，其已签原记录直接满足 A03 的反馈与恢复判据。两位原评审分别核回第八项，B29 和 README 的可用交付义务仍只计一次。正式报告 `C:/t/a3320r193-main27/sdk-implementation-joint/run-four-main27-01/report.json` 的 SHA-256 为 `cdd1e474bd7d562b1ce0463b4d3a77dd47ae14e91a566665de60cd05ee73240f`。不同冻结主体的计数分别保留。

<a id="r192-work"></a>

### 十二案联合验收与 Astra 发行前审阅

用户确认由 Astra 审阅此前工作，原条件达到后发行。该指令进入主27的同一原生轮，检查点随实际新收据对账到修订 2。封存修订 1 的检查点以复核十一案和 A05 的历史观察。联合消费器分开核验封存原件与当前回执，反例确认旧收据不能充作当前回执。两位原评审签发的四轴范围逐字段不变。主27以修订 2 和六次独立原生读取完成新的初核、复核，分别核到请求与观察身份。冻结主体仍为 `7c24f383`，正式报告 `C:/t/a3320r192-main27/joint-r192/run-twelve-main27-01/report.json` 的 SHA-256 为 `1dfdbdb5567ac6bf275d938088a43af2e82666fe51d55e5907f367c2ffcdae9b`，回读记录的 SHA-256 为 `64699bbe4f0a064be2ef90dbb682556a77be31ecdc3028c4e113a8cf0875f7d8`。

正式结果接收 12/18 案、核过 6/17 个范围、支持 26/52 项义务。仅 A07 整项通过，候选资格仍为未通过。新增 A05 三项有据义务，A05 原案的无人提醒察觉、必要独立接管、源端释放后的有效续办仍待证。待验六案是入口覆盖、入口交付、入口生命周期、系统组合、系统净影响和全宿主生命周期。当前维护交接和本轮两阶段原件保留各自的实际范围。

独立子任务的原生记录确认 `gpt-6.2-astra`、推理强度 `high`。Astra 复算冻结开发包的 30 个文件及 29 份全量原件，核对 1,582 项 Windows 回归和两份既有局部报告，未发现足以撤销这些局部结论的新产品缺陷。审阅期间十二案正式运行由主27另行完成和读回。Astra 确认工具消息起轮的接续曾真实失败，并判定正式发行须暂缓。审阅报告为 `C:/t/a3320r192-main27/astra-release-review/independent-review.zh-CN.md`，SHA-256 为 `73b1c83956b57c89fae48d88380ce1e330c3aff9abbd62603c0cb5452d98db93`。

发行仍须核回剩余必要功能、同一业务的系统组合、净影响与质量底线，以及精确正式版本的本地独立复核、托管检查和公开对象。净影响评估依实证给出处置，正收益无硬门槛。正式发布并复核公开后态后，继续完成本机所有宿主各适用入口的安装、实际使用核验和收尾。

### A01 既有业务原件的适用性

从 3.3.19 资格归档复核 `actual-a01-96276ddf` 的六段业务链和 59 份来源摘要。原底案与此次十二案接收的目标纠正底案相同，补充见证保有自己的实际业务身份。冻结验证器在原发行时点重算支持该义务，直接提交旧材料到 r192 则被当前主体和包身份校验拒绝。v3 续用路线和 A01 判据均可沿用。由原执行主体到 r192 的 114 处文件差分与 34 项规范差分已有索引，须核对与本义务有关的影响、当前条件和独立评审，再按同次初核、复核判定。该义务仍待证。维护机复核记录 `C:/t/a3320r192-main27/a01-applicability-source/readback.json` 的 SHA-256 为 `cc3b41de4e241fc10bda413af14af17549325232933e3618cd9a708cabb818d3`。

对冻结 `7c24f383` 的上述差分已逐项核对。v3 待审材料保留原六段业务和角色，以 23 项新增来源说明开发包、隔离 App Server、桌面观察和验收规则的变化。冻结验证器在独立评审环节拒绝了尚未签发的材料。待审原件为 `C:/t/a3320r192-main27/a01-current-material/a01-witness.unsigned.json`，其业务证据规范摘要为 `85c3fb673d55b70f4ab55087592233fa9c0a0370f485a41b7492b52e64bbeb14`。现有十二案的正式结果仍按其签发时的主体和范围计入。

### 主27正常轮次与十一案联合验收

用户在主27的新原生轮继续。状态服务读回完整用户输入，主27以当前收据绑定原发行目标、保护条件、输出条件和未决工作，修订 1 为活动且已对账。已核实主27仍为共享检出的唯一写入方，主26和主25保留恢复。对应原件为维护机 `C:/t/a3320r192-main27/main27-live-readback.json`。更早的工具消息触发轮保留原起点失败。

冻结 `7c24f383` 将原八案、Windows SDK 两案和入口适用性一案合入同一次验收。两位评审按同一材料摘要签发四轴，主27使用当前同一原生轮的两组独立读取完成初核和复核。正式结果接收 11/18 案、核过 6/17 个范围、支持 23/52 项义务，A07 整项通过。联合预检曾将系统组合的单案覆盖要求用于普通范围，经按原机器规则修正后，保留原预检和正确结果。正式报告 `C:/t/a3320r192-main27/joint-r192/run-eleven-main27-01/report.json` 的 SHA-256 为 `cf376852ed0cd81a38d0c3751b283f18ae5bd3defea7ee59edeada956d808221`。

同一冻结主体另行接收 A05 的原案 `v33-autonomous-continuity-live-development-01`。四轴复核按原 `6c309013` 和原任务保存的结果及失败判定当前适用性，主27用自己的同一原生轮完成初核、复核。局部报告支持同任务续办、失效后先核效果且无重放、继承及恢复成本三项。无提醒察觉需要、必要独立接管、源端释放后的有效续办三项含其他任务的关键阶段，仍按原判据待证。A05 整项、系统级范围、增量价值与发行条件仍待核验。局部报告 `C:/t/a3320r192-main27/joint-r192/run-a05-main27-01/report.json` 的 SHA-256 为 `3fadffe7a8f44409d02b6a1366f40ddf27aec138a804b2b479856432bd1a56b5`。与十一案共同核定的结果见上述十二案报告。

### 八案合流与主仓接管

同一冻结提交 `7c24f383` 在两批六案的基础上合入 B29 目录迁移和 A04 系统性纠偏。主26以第 110 条真实输入及修订 105 完成初核与复核。合并报告接收 8/18 案、核过 4/17 个范围、支持 23/52 项义务，A07 为唯一完整通过的功能。A04 的四项义务已有支持，整项尚待系统组合范围通过。其余 10 案、整体质量、增量价值及发行资格仍按原判据核验。维护机原件 `C:/t/a3320r192-root/ordinary-cli/run-eight-main26-01/report.json` 的 SHA-256 为 `58a1581ca027eba0be59f68d231391e68638972431243a757350ff5c2f677460`。

用户选择按需新建主27并核验接管。主27对照 B29 原生业务输入和冻结映射重算 10 条记录、5 个源问题及 1 个未知申报量，三件交付与原阶段快照逐字节相同。主26独立核回结果、停止写入，并经桌面消息明确交权。主27自此独写主检出，主26与主25保留只读核实及恢复入口。接管时 `main` 干净于 `8767f32d`。源检查点保有原目标、发行输出条件和 32 项未决责任，交接时无用户暂停。维护机原件见 `C:/t/a3320r192-main27/b29-first-readback.json` 和 `C:/t/a3320r192-root/transfer-source-readback.json`。

主27的状态服务实际应答 `3.3.20-dev.46+r192`。冷启动和交权消息到达后，均观察到本聊天的修订为 0、状态未绑定、原生输入收据缺席。八案正式初核与复核使用源端收据；后继状态仍须由其自己的原生输入建立。这次是依用户选择完成的桌面交接，保留为当前维护的实际续办。自主判断、独立接管及恢复仍按各自登记案例与实际原件核验。正式发行并核回公开后态后，沿已授权范围完成本机所有宿主各适用入口的安装、实用核验和收尾。

主27后来在工具消息触发的同一轮收到真实用户输入。桌面原件、Hook 文本与原生记录均匹配。按现行接口重放后，收据已更新并解除输入隔离标记，修订仍为 0。原生读取器先遇到本轮的桌面消息工具记录，返回 `native-input-origin-unavailable`。主27的桌面观察须在有独立有效起点的原生轮次核验。受控 Windows SDK 两案沿其自己的原生来源完成。维护机原件为 `C:/t/a3320r192-main27/native-input-recovery.json`。

<a id="r192-windows-sdk"></a>

### Windows SDK 生命周期和作用域

冻结 `7c24f383` 在 Windows/base 的 Codex 0.154.0 上通过实际 App Server 工序。启动前固定两个登记案例、30 个包文件和八项 Hook 精确身份。原件复核覆盖隔离加载与信任、原生中断使先前就绪状态失效、恢复及后续输入保留暂停、单进程限制 Skill 后在新进程恢复、拒绝坏市场后精确重试，以及卸载后保留未完状态。四次固定响应，真实模型调用为零。25 份 Windows Job 记录终态均为零，其中两个阶段由 Job 回收各六个在途进程。五处临时根已归还，受保护文件摘要一致。维护机原件为 `C:/t/a3320r192-main27/sdk-base/main27-source-readback.json`。

两位评审分别签发产品与规格、实现与标准，核对 36 项直接判据。两次派发均请求不复制历史；原生记录显示两名评审实收相同的四条既有桌面消息，已按源摘要披露。初核与复核分别核对 87 份封存来源，局部报告正式接收 SDK 生命周期和作用域两案。首轮局部报告的空评审包触发校验错误，原件保留。按实际四轴评审重验通过，正式报告 `C:/t/a3320r192-main27/sdk-base/scoped-admission-02/report.json` 的 SHA-256 为 `9bca6e5a9dda7678cbab38fc05169d9cb84fe66f49578cd8f7ecd29503f1d79a`。两案随后合入上述十一案联合观察。

本机独立 CLI 0.172.0 与案例绑定的旧版均声明上述工序直接调用的九项接口，工序所用请求字段一致。原标准预检拒绝将 0.172.0 作为 0.154.0 的登记案例主体。维护机比较见 `C:/t/a3320r192-main27/windows-sdk-native-contract.json` 和 `windows-sdk-r192-preflight.json`。

以本机独立 CLI 0.172.0 二进制启动隔离 App Server，核实冻结 r192 的 30 件实载文件、八项 Hook 信任与四次固定响应，真实模型调用为零。实际复核了中断与暂停恢复、拒绝坏更新后的精确重试及卸载，25 份 Windows Job 记录终态均为零，中断阶段由 Job 回收。五处隔离工作根均已释放，三份保护文件摘要一致。此观察限于对应版本的 App Server 机制，供 A01 当前适用性和入口差异核对使用。普通 CLI 业务仍按其实际入口效果核验。维护机回读 `C:/t/a3320r192-main27/standalone-cli-172-r192-native/current-source-readback.json` 的 SHA-256 为 `c26bc431b2f48824ba2efd5a67875c46100add7f3c31edfae3135cce8bea748b`。

### 入口适用性与覆盖

入口适用性和覆盖两案的冻结声明保持，旧原件分别重核了 61 项与 83 项。现行完整包和相关执行源发生变化，两案沿 r192 各自形成直接记录。入口适用性初稿已有 59/61 项原件，随后实读主27当前原生身份、输入收据和活动检查点，同轮另行核查 25 个去重来源及 Windows Job 零占用、关闭。61 项证据用于上述联合验收，支持六项选定和三项延期，混合入口延期的普通 Chat 能力仍未知。覆盖案保留桌面 Remote 的通信端和已连接主机角色。旧材料记录的是当时观察到的主机侧行为，现行归属见上方 r193 范围。维护机材料在 `C:/t/a3320r192-main27/entry-sources-review`。

### 长聊天中收到新的普通输入

主26在 r191 已核过较早轮次的两张图片。当前轮次保存进度后又收到一条输入，收据随之更新。原件完整，但查询和保存都停在常规读取上限。[现场失败及冻结回归](#r191-work)

r192 复用原流式读取验证已保存的前缀，再按原生记录顺序核对当前轮次新增的输入。用第 108 条真实收据及检查点的隔离副本回放，公开状态接口返回完整输入，按原部件读回两张 PNG，正常保存从修订 102 到 103，目标、输出条件及 32 项未决保持。真实检查点仍由主26单独持有。相同副本在 r191 复现了原故障。原对照见维护机 `C:/t/a3320r191/developer/source-replay-r191.json` 与 `source-replay-exact192.json`，后者使用全部 30 个文件与 r192 工作包逐字节相同的副本。

独立审阅又发现，新增一张未审图片时，初版返回的审阅指引无法执行。修正后复用现有的分页、逐部件读取和显式输入对账。已有当前轮检查点时，审阅、对账、持新收据保存分别核实。首次进入真正的新轮次且缺该轮检查点时，普通读取范围内仍可正常保存；超出范围时保留未决。实际维护入口和发行资格按原条件分别验收。

冻结提交 `7c24f383` 的 30 个包文件已在维护入口逐字节核对。本人允许后，桌面实读八项 Hook 均已启用、受信，两组摘要全部匹配。主26的状态服务实际应答 r192，读回第 109 条输入和较早轮次的两张原图。返回的 PNG 分别为 10,678 和 12,301 字节，逐张重算摘要与原件相同。正常保存后独立复读，真实检查点从修订 102 进到 103，目标、发行输出条件及 32 项未决全部保留。当时由主26独写，主25保留恢复入口。此次覆盖同一聊天续办，自动交接及后继接管仍依各自判据取证。原件见维护机 `C:/t/a3320r192-root/developer/hooks-after-trust.json` 和 `main26-live.json`。

三项冻结静态检查通过。Windows 的 109 项关联测试通过。相同的七项附件与跨轮用例在 Windows Python 3.13.14 和 Ubuntu Python 3.14.4 均通过，两份临时检出已回收。Windows Python 3.15.2 的冻结全量分四组执行，共 1,582 个不同用例，全部通过，零跳过，耗时 44 分 2 秒。独立复核比对了五份检出的源码、逐项结果与退出状态，终态所属进程为零。维护机原件为 `C:/t/a3320r192f/independent-suite-readback.json`，SHA-256 为 `a6d1b40d2d50bfbdbae0977756330bb658f32a1e00ffe101c7fb0d846cac1e84`。七组托管矩阵按发行流程单独核验。

四个分组临时检出已归还。清理前复核各组的 243 份源码、退出记录和零占用，清理后核回 29 份原件的摘要及仍用于验收材料的根检出 `C:/t/a3320r192f/s`。收尾原件为 `C:/t/a3320r192-main27/frozen-shard-closeout.json`。

冻结树的 61 份 Markdown 共核对 966 处本地引用，其中 665 处带有 Markdown 锚点，13 处共享 Skill 源文引用在渲染后的插件目录中解析。双语首页的 Antigravity 行指向 CLI 更新前后的工作区记录，并单列实际安装说明审阅。工作区发现的五个 Skill 及两份审阅稿各有独立原件。[宿主版本与工作区记录](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#antigravity-orchestrator-options) · [审阅稿和维护者采纳](../../research/evaluations/accord-toggle-v1.md#r147-antigravity-install)

冻结 r192 的正式验收已完成首批三案的初核与复核。双语 CLI 说明核对了 20 项主张，其中 18 项有来源，2 项保留未知。另两案共用同一次 SDK 交付，核实了受限资源下的环境适配与交付结果。主26在两个阶段分别读回当前收据和检查点。三案合计覆盖 18 案中的 3 案、17 个范围中的 2 个、52 项要求中的 8 项；八项整体功能均仍待完整覆盖。首次观察因维护文档与冻结文档字节不同中止，随后分别核对冻结原文、已经审阅的现行原文和现场绑定，再由同一正式入口重验。旧业务保留原执行时间。维护机原件为 `C:/t/a3320r192-root/ordinary-cli/run-joint-01/report.json` 与 `run-joint-02/report.json`，后者 SHA-256 为 `0756b67dd25be2d48f41f2e5650af37bdfc03a86d6d9b1fe327a04a813c8b69c`。

第二批初核与复核通过目标与授权、暂停与恢复、动态能力选择三案。原四轮业务中，暂停期间两件成品的字节与纳秒修改时间均保持；用户明确恢复、撤回 B 并授权 C 后，才交付 A+C。动态选择案的补充原件中，用户未点名 `retro`，桌面协调者选择了这项只接受显式调用的方法。工作者实际收到两篇 Skill 正文，各一次；两条建议进入后续计划，第三条限于适用条件。首选者、接收者和采纳结果均可追溯。该批仍缺普通任务无人提醒时的推进，以及同一任务中从实际缺口到外部发现与取舍的证据。两批共核到六个不同的登记案例；完整资格须按同一候选合并验收。维护机正式报告为 `C:/t/a3320r192-root/ordinary-cli/run-steering-routing-01/report.json`，SHA-256 为 `a3f4f60afd1e5b886799ffd41e79070983621d1550ce3db9d6aeb0652c8604fa`。

<a id="r192-review-context"></a>

主26为产品与规格、实现与标准分别派发了一份独立简报，两次原生参数均为 `fork_turns=none`。两名评审者首次答复前各收到两条较早的交接工具消息。逐条比对，两条内容分别与父聊天第 14、319 行完全相同。核验保留了派发选择和实际带入的历史内容，评审者仅负责各自的审阅原件，评审期间由主26独写主仓。此项观察限定于这两个桌面子聊天。维护机原件为 `C:/t/a3320r192-root/delegation-context.json`。

<a id="r191-work"></a>

### 长聊天中继续核实较早轮次的输入

主26在 r190 已保存当前轮的进度，但两张已核图片仍需从较早轮次核对。记录增长到约 35 MB 后，显式状态查询与保存都在常规读取上限处停止。r191 沿原流式读取核对早期原件和附件，使用已与收据匹配的当前检查点、轮次和模型核对之后的记录。只读查询沿用现有取消机制，原有时间和字节上限继续生效。

在隔离的两轮会话中，旧版的查询和保存均复现超限。修正后，经公开工具读回已审图片的原始字节，并在状态摘要裁切时按返回的详情入口读齐 3 条输入和 600 条控制记录。正常保存从修订 3 到 4，保留暂停、未决、输出条件和输入收据。独立审阅运行了七项定向回归。补丁原件见维护机 `C:/t/a3320r191/review-1bd37ca03e9e.patch`。主26的实际响应、现场续办及当前主体的正式验收继续从各自原件核实。[r190 的现场中止与 Skill 选择原件](#r190-work)

工作版的七项 Windows 定向通过。首次隔离静态检查中，开发声明通过；产品与宿主两项报告同一组问题：输入恢复测试文件超出单文件检查范围，产品代码及测试共 4,867,798 字节，预留维护空间后本项目允许 4,854,500 字节。原报告在维护机 `C:/t/a3320r191/working-static/`。测试整理沿原判据保留业务输入、调用时序和结果断言。

维护者入口已装入 `880aa678` 的 30 个文件，包摘要 `ea97814429fba8e6bd97b2265efc754ed93bdc67f56fd492242c7790a0d73d3f`，原 r190 回退来源保留。首次核对时，新包的八项 Hook 已启用、待本人信任，主26此时实际应答的 MCP 仍是 r190。Ubuntu 在冻结提交上运行 64 项定向，全部通过，临时检出已归还。在独立 Codex CLI 0.172.0，同一会话以五次本机固定响应、零次真实模型调用完成卸载与重装。提前保存被拒，对账后仍暂停并保留原未决回执，下一次输入实际从新起点读取。15 项检查通过，23 个进程组最终归零，重新发现插件时有一组经控制器收回。原件与收尾见维护机 `C:/t/a3320r191/cli-lifecycle/verified.json` 和 `cleanup.json`。此项覆盖独立 CLI 的生命周期。

12 个传输测试及其专用夹具移至现有连接测试模块，保留原方法正文。输入回执、临时目录及测试用 Git 历史改用共用夹具。首轮整理的三项静态检查通过，243 个跟踪文件，产品代码及测试 4,854,278 字节，原 5% 维护余量要求保持。独立审阅随后从测试目录单独运行用例，发现导入失败；另一个仓库入口测试仍在原测试类中调用三项已移走的方法。修正导入并将该入口测试一同迁移后，实测仓库包装器和打包入口各启动五次真实协议进程。最后逐项核对 r190 的 1,578 个用例，13 项变更模块路径，另加两项跨轮回归，共 1,580 个不同用例。安装包字节未变。原件见维护机 `C:/t/a3320r191/refactored-static/result.json`、`test-collection-final-readback.json` 和 `wrapper-stdio-readback.json`。完整执行结果以冻结提交的运行记录为准。

冻结提交 `70c31654` 的开发、产品、宿主三项静态均通过，代码及测试共 4,854,112 字节。Windows 全量实际运行 1,580 个不同用例，四组分别为 577、512、242、249 项，均以 0 退出，零失败、错误或跳过。历时 45 分 12 秒。原始启动清单、五份检出的 243 个跟踪文件及 30 个包成员均独立复核，所属进程归零。四个工作目录已回收，28 份原件摘要保持一致；验收仍使用的冻结检出单独保留。独立报告 `C:/t/a3320r191/f/independent-suite-readback.json`，SHA-256 `5bb98d752c87ea40ef26e146e3bb164b10a4a8a05cfaeffb6f62b4538cb7b419`。

同一冻结提交已正式接纳环境变化与资源压力两案。原 Windows SDK 任务按 160、96 MiB 两次实际作业上限使用一个解码器，续作复用了前两项，交齐八项；两次作业退出后活动进程均为零。两位独立评审者核过四个评审维度。主26在初核和复核中分别重读 112 处来源、原始压缩数据与成品、当前三条用户输入和已有责任。此时主26仍应答 r190。验收文档对 Skill 归因的修订已纳入冻结主体，旧检查点仍正确报出该文档有变；本次只读来源核验未重写检查点。独立复核从该报告数得 2/18 个案例、2/17 个范围和 6/52 项义务。A07 尚缺普通 CLI 的成品交付，A06 仍有安装、启停、更新恢复与归属保护四项义务。正式报告 `C:/t/a3320r191/root-qualification/capacity-main26-01/report.json`，SHA-256 `052a5c7294bfa3d03373967f72aaf337ed1dd70602de71891185136c3fdc1ee0`。另有 39 项受测试夹具整理影响的 Windows 回归全部通过，原件 `C:/t/a3320r191/history-fixture-tests.log`。

本人确认 r191 后，桌面读回八项 Hook 已启用且受信，两组摘要全部吻合。主26的状态服务实际应答 r191，读取到第 108 条输入，即这次信任确认。宿主在同一轮次续发了新收据。显式查询及正常保存再次报出 `native-input-recovery-range-exceeded`，修订 102 与原合同保持。独立按原偏移核回两张 PNG 的字节、各自记录摘要及 32,616,352 字节的已核前缀。读取时尾段共 44,929,293 字节，在原 96 MiB 长读取上限内。在检查点与收据的隔离副本上，经同一工具入口复现了两处超限，真实状态字节未变。下一步核验早期轮次保留附件、当前轮次又收到普通输入时的读取与保存，保留原停止及来源检查。原件在维护机 `C:/t/a3320r191/developer/main26-trusted-new-input.json`、`main26-new-receipt-source-check.json` 和 `source-replay-r191.json`。

<a id="r190-work"></a>

### 在进度尚未保存时保护已核附件

两份独立审阅发现 r189 的文字轮次只查到预览完整。若附件晚于最近一次检查点，核完附件就进入下一轮，原记录只剩相同正文时仍可能被误认完整。用冻结提交 `f8f2e9f9` 和合成附件复现了误认，原件见维护机 `C:/t/a3320r190/r189-before.log`。桌面未观察到附件丢失。

r190 要求本次读取范围内的每条已核附件都与原始记录相符。回归先保留暂停和未决事项，再核一张新图。进入文字轮次后，删去旧图时，读取判为原件改变，续绑被拒且文件保持原样。恢复相同原件后，正常入口成功写入下一修订，读回原暂停、输出和未决事项。同一张图再次发送仍按新附件处理。开发版实载与发行仍按既有条件分别核验。

冻结包源 `216e2598` 的 30 个文件摘要为 `d1b76ba21df822df1ce93bb260b70296bc500f9b285cc01436ab39589b849866`。Windows 96 项定向、Ubuntu 45 项定向、三项静态和隔离 CLI 0.172.0 的五轮固定响应、15 项断言通过。独立审阅指出的四部件投影断言已在 `25a600bc` 恢复，并在该提交通过聚焦用例和三项静态；两个提交的安装包相同。

维护入口从 r186 更新到 r190，原回退来源保留。本人允许后核实八项 Hook 已启用、受信、两组摘要相符。主26实际应答 r190，原两张图的记录及部件摘要均匹配，待核为零。原合同、32 项未决及源端责任保留，续绑后独立读回修订 98。这项实测是同一宿主轮次的输入与保存。跨轮用例和实际自然接续的证据分别保留。原件见维护机 `C:/t/a3320r190/developer/`。

r190 在冻结提交 `25a600bc` 的首次 Windows 全量实际运行了 1,578 个不同用例，耗时 45 分 30 秒，四组退出码分别为 0、1、0、0。五份检出的 243 个跟踪文件均与冻结源相符，任务进程归零。第二组有 8 个测试方法共报出 31 条 `AttributeError`。共享辅助方法改名后，另外两个测试文件的 17 处调用仍用旧名。实测先复现同一异常，更新调用后，四个受影响测试类的 14 个方法全部通过。开发安装包字节未变。首次全量结果与定向修复分别留存。原始回归见维护机 `C:/t/a3320r190/f/independent-suite-readback.json`。

下一条普通文字在主26开启了新的宿主轮次。r190 在相同聊天中读回原两图的记录和部件摘要，待核附件与待处理输入均为零。正常续绑从修订 98 到 99，独立读回原目标、两个受保护输入、发行输出条件和 32 项未决，源端继续负责。用户同意并行验收，未点名附件处理。此项覆盖真实跨轮续办；必要时另开聊天并由后继独立接管仍按原判据取证。原件 `C:/t/a3320r190/developer/main26-next-turn.json`。

同期，冻结提交 `25a600bc` 的 Windows SDK 生命周期及限定能力暴露两案取得正式准入。按原案例绑定 Codex 0.154.0，四次固定回环响应，真实模型调用零次。原生恢复保留暂停、原输入及输出条件；范围限定的 Skill 在受控进程中停用，无覆盖的新进程恢复可见。25 个 Windows Job 终态归零，五个案例临时根已清除。两名独立审阅者分别核产品与规范、实现与标准，两阶段消费逐次复核 85 份来源和主26的当前状态。首轮因两条评审时间含小数秒而无效，保留原报告；按契约的 UTC 秒精度表达同一评审时间后，两阶段均通过。此主体当前正式结果为 18 案中的 2 案、17 个范围中的 1 个。有效报告 `C:/t/a3320r190/sdk-admission-utc/readback.json`（SHA-256 `d38eb7b3f872940d08e18546a78fc4675b113c568a856c99f51324dc3c809ae6`）。托管和完整发行资格仍待原验收。

修正提交 `564aead5` 使用同一个 r190 安装包。第二轮 Windows 全量在 43 分 43 秒内实际执行 1,578 个不同用例，四组均以 0 退出，无失败、错误或跳过。五份检出的 243 个跟踪文件逐一匹配，作业终态均为零。两轮各自的三个临时目录已清理，清理后重新核对两轮各 28 份原件及摘要。修正轮独立读回 `C:/t/a3320r190/f2/independent-suite-readback.json`（SHA-256 `97bfec751e8ec36989c941770c9881246752c1284ede589bc5b97da9a8b7cf0e`）。该提交已正式接纳两个 Windows SDK 案例及一个 CLI 纠偏案例，共 3/18 案、2/17 个验收范围。SDK 两案保留 `25a600bc` 的执行身份。CLI 案保留原四轮的执行身份，核实暂停期间两份成果和修改时间不变、恢复授权后两份成果同时改正。两位独立审阅者重查改动及案例原件，主26在两阶段分别查验 SDK 的 85 份来源和纠偏材料的 82 份来源。报告 `C:/t/a3320r190/f2-admission/runs/combined-main26/readback.json`，SHA-256 `ca5a34e30380d9dd585bef09e50b73fb3754e379fc5f62210c871c884c98d4a3`。

本轮维护中，用户要求并行验收和发版后安装，未点名测试故障或诊断方法。独立观察者逐条复读 22 个原生片段。模型在全量报错后自行选用并读取 `diagnosing-bugs`，复现错误，修正 17 处调用，验证 14 项通过并启动第二轮全量。选择前的宿主目录有 210 项，已列出 `diagnosing-bugs`，当时读取的正文与本机原文相符。当前配置未声明隐式调用限制，冻结版判定器也将它归为宿主可原生选用。作为对照，`retro` 未见于当时目录，其当前源文和宿主策略均明确限制隐式调用。本例计入原生可见 Skill 的自主选用与维护纠偏。Accord 受托代选默认显式 Skill 须另有首次选择、显式加载和实际采用的证据。选路前曾有通用恢复指导，Accord 对本次选路的因果贡献及净收益仍待对照。原件 `C:/t/a3320r190/live-fixture-repair/native-observation.json` 和 `C:/t/a3320r190/live-fixture-repair/skill-visibility.json`。[F02 验收判据](ACCEPTANCE-v3.3.md#r152-functions)

在同一 `564aead5` 上，正式程序另接纳原四轮业务已登记的目标与授权纠正、暂停与恢复两案。每案均重验 13 项结果与 34 个条件，含七项持续条件。侧问未打断原任务，资料已齐的 C 在用户授权前一直待定；暂停期间两份成品的字节及原工作区修改时间保持，用户明确恢复后才更新。报告继续将无人催促的普通推进列为未决。旧业务收尾超出原定 180 秒的记录保留。首次两阶段之后，报告读取程序把无矛盾时可省略的字段当成必填项；首次失败和两相回执已保留，修正读取后只重新核验受影响的两阶段，并直接保存正式程序输出。两份有效报告共接纳五个不同案例，完整范围以各报告自身为准。两案报告 `C:/t/a3320r190/steering-admission/runs/main26-r2/readback.json`，SHA-256 `7ce0bc4270fab871d4a0cb6a2031b210f43924de1042a9bca763c519dbfbe0d0`。

已从历史执行核回一个默认显式正例。在 `18919133` 的纠偏任务中，用户未点名 Skill，桌面协调者先选定 `retro`，SDK 原生请求显式提交它与作者要求的 `writing-for-agents`。一轮实际模型请求包含两份完整正文，唯一写者随后采用建议并在 `87cf900f` 更新计划。`retro` 的两项显式限制、实际加载与采用，以及 `1935d16c` 动态路由基础案对 `564aead5` 的适用条件均已独立四轴审阅。原案没有同条件启停对照。旧主体正式结论及此次核对分别见 `C:/t/a3320r178/live-correction-20261124/formal-v1-reviewed/scoped-qualification-readback.json` 和 `C:/t/a3320r190/explicit-reuse-review/readback.json`。

上述材料的当前主体正式初核在主26的长聊天读取处中止。当前轮和同一聊天的修订 102 已匹配，原读取起点来自较早的轮次。尾段当时约 35 MB，超过 32 MiB 常规范围，低于 96 MiB 长读取上限；常规状态和同轮续绑均返回 `native-input-recovery-range-exceeded`，未写入。正式观察器到期，当前结果继续保留五个已准入案例。本轮需验证跨轮保留旧起点后，现有宿主能否在原有身份、字节及输入检查下完成正常长读取。失败与两组原生结果在 `C:/t/a3320r190/routing-admission/runs/main26/`。

发布后的本机安装与收尾已获授权。届时按实际宿主及入口逐项复核，正式版、源码预览和仍在评估的入口分别跟踪到安装验证或具体的适配缺口。[本机部署与收尾](#post-release-local-install)

<a id="r189-work"></a>

### 在后续文字轮次复用已经核对的附件

主26两次收到纯文字续办时，两张已核过的截图再次列入待核。核对来源、记录偏移、原始摘要和各部件后，确认是同两条记录。受信的 r186 和冻结 r188 的只读结果均可见此现象。它与桌面安全提示的触发原因分别取证，现有记录没有给出提示的具体触发条件。

r189 在普通轮次沿用相同输入起点和会话原件时，保留已核多部件记录的描述。旧轮次的执行身份和游标继续遵守原绑定规则。原生状态预览核实了三种结果：后续纯文字不再提示复核旧图，同图作为新附件再次发送须核对，改变已写入检查点前缀的图使原证据失效。Windows 79 项定向及三项静态检查通过。冻结提交 `f8f2e9f9` 的隔离 Codex CLI 0.172.0 完成五轮固定响应、15 项断言。桌面继续使用 r186，后续轮次实际续绑见 r190。

<a id="r188-work"></a>

### 后续轮次的已核输入与首个 Hook

将冻结 r187 的改动分别按代码标准和验收要求独立审阅。两条发现均用同一原生状态接口测试在 r187 复现。保留原起点时，后续轮次已按原字节和偏移对账的人类输入被误拒。回执缺少轮次时，首条输入在后续轮次仍可被匹配，却漏掉了相应的首条校验。

r188 让所有可匹配的首条 Hook 输入走同一校验。后续轮次可保留按原始记录绑定复核的既有输入，实际匹配首条 Hook 后再结束校验。原先已保护的输入、暂停与未决效果继续按原规则核对。Windows 工作版本的 36 项定向回归和三项静态检查通过。原始反例及修正后的结果见维护机 `C:/t/a3320r187/peer-boundary/`。发布仍以原功能、质量与托管验收为准。

冻结提交 `7f276e49` 的 30 个包成员摘要为 `24437b7e185c1fd85dc57cd61af082037aa0f4c234e5861642bc63a9e5db27e9`。三项静态、Codex CLI 0.172.0 的 15 项重装与续接断言，以及 Ubuntu Python 3.14.4、Node 26.13.1 的 36 项定向回归均通过。原件保留在维护机 `C:/t/a3320r188/`，所涉 CLI 进程和 Ubuntu 隔离检出已释放。主26在受信的 r186 下读回宿主中断后的两张原图和当前合同。用 r188 源码只读复验时，原状态与回执字节相同，保留两图摘要、32 项未决及源端责任。后台 Windows 全量 1,577 项全部通过，零错误、失败或跳过。独立复查了四组实际清单、五份检出的 243 个源文件和所属进程归零，再清除隔离检出。原件 `C:/t/a3320r188/f/independent-suite-readback.json`。

<a id="r187-work"></a>

### 保留跨轮输入起点后复查首条输入

冻结 r186 的 Windows 全量运行了 1,577 项。1,561 项通过，三个测试方法内共 16 条失败，零跳过。独立读回核对四分组的实际运行清单、五份检出的 243 个源文件和进程归零。原日志、校验和清理记录保留在维护机 `C:/t/a3320r186/f/`。

三个方法单独复现了同一组失败。用原冻结源码逐版对照，r181 三项通过，r182、r183、r185 均重现 16 条。r182 保留较早起点后，同一扫描仍须在后续可匹配人类输入的轮次上复查首条输入之前的控制。r187 复用首条输入的校验规则逐轮检查。多部件夹具改为追加新轮次，原输入保护、各部件及暂停断言继续核验。工作版本通过三个原失败方法和 36 项受影响用例。独立复现和对照留在维护机 `C:/t/a3320r186/post-full/`。

冻结提交 `852ef91a` 的三项静态检查通过，包的 30 个成员摘要为 `6ea83c7744a7c3d2486065d1628c8fc0ac074629829bcb6f1c4abc265b1d9da6`。真实 Codex CLI 0.172.0 经五轮固定响应，15 项重装和暂停续接断言通过。Ubuntu Python 3.14.4 与 Node 26.13.1 复验同一冻结源码，36 项全过，独立检出已清除。原件 `C:/t/a3320r187/cli-172/` 与 `C:/t/a3320r187/ubuntu-exact.log`。

冻结 r187 的 Windows 全量 1,577 项全部通过，零跳过。独立逐项核回四组运行、五份检出的 243 个源文件和所有所属进程已退出，再清除临时检出。原件 `C:/t/a3320r187/f/independent-suite-readback.json`。后来发现的两种输入序列及其修复记录见 [r188](#r188-work)。

Antigravity 桌面 2.35.0 已读回。CLI 从 1.5.15 更新到 1.5.16 后，隔离 ACP 复验保留了原有五个 Skill 的工作区发现。公开入口优先复用宿主 Orchestrator 的任务内编排，App 角色设置的适配接口仍待证据。 [适配边界](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#antigravity-orchestrator-options)

<a id="r186-work"></a>

### 桌面真实更新后的接续

主26经历桌面更新和真实重启。安装与已运行的宿主入口由 `26.1117.4957.0` 升到 `26.1120.5083.0`，随附内核 `0.171.0-alpha.13` 升到 `0.171.0-alpha.13.2`。重启后 r184 的 8 项 Hook 继续受信，当前实际 MCP 仍应答 r184。修订 88 合同、32 项未决和原聊天保留。重启终止了 r184 的 Windows 全量回归，1,576 项中有 1,070 条开跑记录，四组均未写终态。重新核对所属进程已退出，保留原日志，以新冻结对象重新验证。

恢复后输入核验遇到一次真实的 `native-input-control-unrecognized`。按原件定位到宿主撤回工具时的 `top_level_tools` 目录差量。r186 只接受已观测的工具名到 `null` 删除映射，保留原记录摘要、原顺序及权限判断。源码只读复验在保留相同状态和回执字节的条件下识别该差量，并重新找到重启前的截图。旧读失败与只读修正原件在 `C:/t/a3320r186/desktop/`。

`6b1fc296` 的 30 个成员摘要为 `01cb855cfe203467a272cd1a76ca78d354f6e3001ade77ddf4460d790e8b40ee`，三项静态和 24 项定向回归通过。维护者入口 8 项 Hook 经本人信任，主26实际 MCP 应答 r186。读取截图的四项原始部件以及更新完成与信任确认的原文，PNG 摘要与用户原图相同。随后原生对账和重绑到修订 89，读回输入齐全、两项保护基线、发行输出判据、32 项未决与原聊天单写者。原件 `C:/t/a3320r186/developer/live-after-restart.json`。独立进程运行的全量结果见[后续修订](#r187-work)。此段实证覆盖桌面本次更新后在同一任务中恢复并续办，适用入口及完整资格继续按既有判据。

<a id="r185-work"></a>

### 记录文件更换与暂停容量

r184 冻结于 `be90bdc7`，已通过三项静态、37 项定向回归、Windows CLI 0.172.0 的五轮重装与换锚和原生 MCP 读取，并在 0.154.0 退出后用 0.172.0 接回同一暂停会话。维护者入口核对 30 个成员、8 项个人信任及主26实际 MCP 应答，保留两项保护输入、发行输出判据、32 项未决及唯一写者，合同已续绑至修订 87。隔离原件与实载原件分别在维护机 `C:/t/a3320r184/cli-172/`、`replacement/`、`cli-172-mcp/` 和 `developer/live-after-trust.json`。当期 1,576 项全量仍以该冻结对象核对。

在实际加载 r184 的维护聊天，agent 从原生目录自行处理普通审阅需求，读取现有的代码审阅 Skill 与策略。仓库标准与规范两路分别复核六个提交。随后的有界反例确认，两份记录都有同一条本轮输入时，旧记录仍可能漏报只有当前文件保留的消息。另在接近 128 KiB 的合同上，写入暂停原因会被剩余的可选锚点挤出。r185 在来源变化时保留未核状态并阻止依赖写入。绑定与暂停共享写入上限，优先保全合同、最新主证明与实际暂停。客户端参数恢复精确名称，帮助中明确用户授权与宿主机制的职责。反例与修正结果保留于 `C:/t/a3320r185/boundary/`。该次真实 Skill 选用及两路审阅只计实际维护证据；发现外围能力缺口、必要接管和完整发行资格另按现行判据核对。

`008e31f1` 的 r185 冻结包含 30 个成员，摘要 `f1ed42f10260fe33e9316a18892adbaa10a60c081da189e2c167a577a7a37b1b`。Windows 的 243 项输入、上下文和仓库入口回归及三项静态已通过。0.172.0 的五轮原生复验查回漏收原文，挡住提前写入，沿已验证的下一锚点续接并保留暂停和待核效果。实际模型调用为 0，所属进程与临时运行目录已归还，原件位于 `C:/t/a3320r185/cli-172/`。r184 的实时审阅读回位于 `C:/t/a3320r184/developer/live-workflow-review.json`，已核 Skill 原文和策略摘要前后相同。维护者入口当前实载已受信的 r184，r185 隔离复验的结果归属其冻结对象。

<a id="r184-work"></a>

### 新锚点可重读并覆盖最新已核验的前缀

`c1b39987` 的 r183 通过 241 项输入、上下文与仓库入口回归、三项静态，以及 Windows Codex CLI 0.172.0 的五轮原生重装和后续换锚。维护机原件 `C:/t/a3320r183/cli-172/result.json` 和 `origin/result.json`。独立复核随后发现，旧方案可能用较短的锚点跳过暂停时已经核过的后续字节；某些合法宿主记录的归属位于新锚点之前，也会使换锚后失去可重读依据。补测还确认，附加可选锚点会使接近 128 KiB 的合法合同超出原上限。

r184 要求候选从自身起点可读，并覆盖与主证明相同的文件身份、文件头和字节末端。若可选数据装不下，则保留完整合同和主证明。新增用例实测能拒绝暂停后已核前缀的等长改写。另一组对照覆盖首条输入前带宿主归属的记录与 130,944 字节的合同，保留原失败和修正结果于 `C:/t/a3320r184/boundary/`。相关保护保持原上限。当前仍按精确构建回归及现行正式判据推进。

<a id="r183-work"></a>

### 长会话续接与新版 Codex CLI

Windows 终端已实际运行 Codex CLI 0.172.0，桌面随附内核仍报 0.171.0-alpha.13。r182 在 0.172.0 上复验重装、找回漏收原文及续绑暂停合同，并从 0.154.0 退出后接回同一暂停会话。新版原生 MCP 调用还读回了同轮 Hook 的输入和上下文。各组使用本地固定响应，实际模型调用均为 0。首次重装脚本给状态工具的版本标签沿用了旧值，已用启动二进制的实测值重跑。有效原件在维护机 `C:/t/a3320r182/cli-172-exact/`、`cli-172-replacement/`、`cli-172-mcp/`。[Codex 0.172.0 发布记录](https://github.com/openai/codex/releases/tag/rust-v0.172.0)

跨轮对照另外发现 r182 的旧锚点会跨已核验的正常输入持续占用窗口。第二轮完成核验并绑定，第三轮总记录达 34,604,865 字节时，r181 仍可续绑，r182 拒绝，旧暂停和待核效果保留。原件 `C:/t/a3320r182/long-origin/result.json`。该反例使用受控原生记录形状。发现后已停止该对象的全量回归，所属进程归零。

r183 在不同普通轮次经过完整原件核验及最后一次写入复核后，才将下一输入可用的锚点与检查点一并保存。下一条真实输入可启用已保存的锚点。同一轮仍使用原锚，32/96 MiB 上限保持。尚未核验的输入、媒体或中断继续限制相关操作。定向复验覆盖了提交间隙插入暂停控制、伪造收据代际、超过原锚窗口后仍能找回后续漏收消息，以及对账后保留暂停和待核事项。当前还需冻结构建的回归、原生路径复验与现行正式发行证据。[状态客户端条件](../task-state-clients.md#native-input-reconciliation)

<a id="r182-work"></a>

### 卸载期间的输入与重装续接

Windows Codex CLI 0.171.0 中，用同一暂停任务检验了卸载、原会话收到新消息、重装以及续办。r181 保住暂停和待核效果，但把原生记录中的三条消息误报为一条已完整核验的输入，漏掉了 Accord 卸载期间的消息。第一轮修正把该情形转为待核，另发现该版本宿主会把 Skill 目录作为正文属性写入原生记录。r182 保留已绑定合同的原生输入锚点，按轮次匹配宿主记录，并识别已观测的目录形状。目录原件参与校验，目录出现本身不代表技能采用或授权。

冻结包 `3.3.20-dev.36+r182` 的 30 个成员来自 `4d45a569`，摘要为 `a77942ac0a784ecc0bc50d73d63255ac86c8c2d0a01297ed4b90660860c536e0`。同一场景复验通过 12 项断言。重装后核到三条输入，其中一条待对账。提前写入被拒，合同未变。读取原文并对账后，原任务仍暂停，待核效果和输出判据保留。另以 Codex CLI 0.154.0 核验暂停任务的恢复和卸载留存。两组使用本地固定响应，实际模型调用均为 0，隔离进程和临时运行目录已归还。维护机原件位于 `C:/t/a3320r181/rejoin/`、`C:/t/a3320r182/rejoin-exact/` 及 `C:/t/a3320r182/older-native/final-base/`。

33 项输入与上下文定向回归通过。首轮静态发现仓库入口仍引用旧摘要，`70723a2a` 同步两处摘要，未改冻结包。三项静态和仓库入口回归复验通过，原失败保留于 `C:/t/a3320r182/exact-static/`。历史锚点仍受既有字节预算约束，超界按原路径核对与恢复。本组覆盖 Windows CLI 的生命周期和输入保护。维护者主26仍实际使用 r181，完整 A05 的必要接管、真实模型采用和正式发行仍按现行判据另验。[状态客户端条件](../task-state-clients.md#native-input-reconciliation)

<a id="r181-work"></a>

### 对照全局设计、验收和文档

按 F01–F08、13 项职责、8 个质量维度、18 案、17 个范围和 52 项义务查证。61 份跟踪 Markdown 分工核对了现行规范、公众指南、打包指引、研发记录和历史导航。现行发布范围为选定的 ChatGPT/Codex 适配。DeepSeek 原生试验、其他宿主开发预览和各期归档按各自的入口与证据表述。安装、状态接口、文档中的版本与历史证据链接据此更新。 [验收判据](ACCEPTANCE-v3.3.md#r152-functions) · [用户指南](../user-guide.md) · [接口指南](../task-state-clients.md)

组合证据和补充见证各发现一条可实际触发的误收。旧验收器会接受延期的普通 Chat，或接受把授权、单写者和后态倒排后重新签名的父案例材料。现行守卫同时查原执行与当前入口模式，并核授权、单写者、动作、采用及后态的必要因果顺序。r178 A02 实际见证来自 Codex 桌面与 SDK，r180 A04 单项来自 Codex 桌面，原对象和原评审保留。

主26在真实维护内自然压缩，核回原输入、同一任务、写权与未决工作，随后从原错误补齐了双语首用排障。宿主的两条完整报告展示了 `450792` 到 `57356` 的同窗口重建读数；计费用量和完全交接继续各按实际取证。本轮实际用量先到，窗口报告在工具返回后才补发。新候选保持未确认容量守卫，提示保全进展后先完成有独立依据的小步，或提前准备恢复。压缩恢复的输入覆盖标签改为复用原分页结果，正确识别已显式对账的原生输入。

已核 945 条仓内文档链接，另固定 26 处历史行号指向其原始代码或判据。源码与打包 Skill 一致。旧谓词的反例及新版定向检查保留原结果。首轮静态检查超出代码与测试的维护余量，合并同类测试的重复部分后，开发、产品与宿主检查全部通过，5% 余量门槛保持。维护机原件见 `C:/t/a3320r181/working-static/` 与 `C:/t/a3320r181/working-confirmed/`。全量与实载分别核验。

开发包冻结于 `995a230e`，30 个成员对应 `f78d569c482edb0b19e6e693b9c041f082c1944959b243149b85f670d5c3e420`。维护者入口安装后已核八项原生 Hook 启用、受信与双摘要吻合，主26实际应答 r181。新容量报告待配对时，实际工具仍返回 `reassess`，同时给出短段续办或恢复准备建议，源端保留。随后按源码核对并补齐媒体复核的首个与后续游标。该记录证明工具响应和本次短段有效续作，完整交接行为另核。实载与响应原件见 `C:/t/a3320r181/developer/live-after-trust.json`。

三项实际独立审阅分别核规范与准入算法、宿主接口、历史证据。原生子回合分别报告 `gpt-6.2-astra / high`、`gpt-6.2-sol / high`、`gpt-6.2-sol / medium`，与派发时的选型一致；各项发现经维护者回查后纳入修订。Ubuntu 同一冻结提交的四项定向检查通过，复核了两类准入及两类接续回归，隔离检出已归还。首轮也是四项全过，终态命令受 PowerShell 管道换行影响失败；改用同一脚本的 LF 文件复核后，提交、状态和退出均正常。

Windows 在冻结提交 `995a230e` 逐项运行 1,574 项，只有旧版 v4 派生计划的标题未能逐字匹配归档。243 份源码前后相符，所属进程已归零，临时源码及两处工作目录已归还。现行 v3.3 计划独立维护；`cb589565` 恢复仅供旧版使用的渲染器原输出。修正源的 42 项合同回归和三项静态检查通过，30 个 Codex 包成员未改。完整负例及退出状态保存在维护机 `C:/t/a3320r181/win/suite/RESULT.json` 和 `driver-result.json`，修正后的静态原件在 `C:/t/a3320r181/repaired-static/`。最终候选仍须跑精确的全量回归。

主26实际加载 r181 后再次自然压缩。恢复读到相同原输入版本和第 77 修订，32 项未决、两项输入基线、发行版本输出判据和单写者续存，原生输入齐全且无需重放。随后完成旧版渲染器修复复验及 SDK 两阶段消费。此段对应随后完整宿主报告 `58872 / 475000`，用于证明同一任务恢复及续办。

冻结提交 `995a230e` 的 Windows SDK 两案获正式准入。原生 App Server 使用固定响应，分别完成生命周期与受控能力暴露两案。产品、规范、实现和标准由两个独立上下文审阅，明确共享环境与 Accord 在场。消费阶段分别查原生归属并重验 85 份原件，正式结果为 18 案中 2 案、17 个范围中 1 个。结果限定为该提交的两案，完整发行资格仍未达到。原件 `C:/t/a3320r181/sdk/admission/readback.json` 的 SHA-256 为 `cf7ffd999dfc62df44ffac4f2052f08cf53904d2ba26ea9af0092f3bdff36866`。

已有正式见证继续按原主体引用。当前真实首用、健康续作和当前单项义务各支持其已验证范围。必要迁移与独立接管、真实缺口下的工具发现和采用、其他正式案例及最终完整发行资格继续按原判据推进。

### 新增宿主同步复核

Claude Code 和 Pi 从同一共享核心构建，22 项适配回归通过。Claude Code CLI 升到 2.1.331 后，预览插件与市场严格校验、实际新建和恢复会话的指引送达均通过。Pi 1.6.0 在单会话的原生请求中送达四段共享指引。DeepSeek Harness 的原生 Skill 注册表在隔离项目中发现并读取共享核验正文。Antigravity 已升级至 1.5.15，同步当期纠偏文字后的工作区实验包仍由原生入口发现全部五个 Skill。双语主页和现行范围已对齐，四个宿主沿实际入口与各自阶段继续验证。3.3.20 正式发行范围由现行已选 ChatGPT/Codex 入口决定。[逐宿主复验与后续边界](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r181-host-preview)

### 宿主退役、跨版本续接与热更新

沿用各宿主的原生安装、停用、信任、刷新和恢复入口。切换时保留暂停、原成果及待对账效果，在宿主支持的切换点验证续接和回退。隔离运行用公开版 3.3.19 与维护版 r181 的原始状态程序双向读写同一任务。两向均保留暂停、输入、输出判据及未决事项，候选续绑后旧版依然拒绝提前销项。另以 Codex 0.154.0 验证同一暂停会话在下一轮采用新构建标识并回退。该变体沿用原包正文和代码，只改构建标识。隔离卸载后包从缓存和发现目录退出，未完任务状态保留。[原热更新和宿主升级判据](ACCEPTANCE-v3.3.md#运行条件与反例)

用同一实际 r181 包把暂停会话从 Codex 0.154.0 交给 0.171.0。原验收器在旧进程退出后因摘要形状不同而误拒。目标宿主报告八项 Hook 仍受信，声明摘要未变，并补报内容摘要。`a8bd7fbb` 仅在已核宿主替换处接受这种证据，要求包的全部文件仍相符并留副本复验，既有内容摘要、启用和原生信任检查保持。按该提交复跑标准和跨宿主版本两案均过，正常恢复了暂停会话，追加「继续」仍未解除实际暂停。61 项生命周期回归、三项静态以及换声明、丢信任、换字节等八个定向反例通过。实际模型调用为 0，隔离进程及临时配置均已收回。原失败及复验原件在维护机 `C:/t/a3320r181/lifecycle-review/`，按实测入口和版本使用。

<a id="r180-work"></a>

### 保留原生工具的绑定要求

主26在用户确认 r179 的 Hook 后继续真实维护。Windows 全量回归中，插件入口的 `tools/list` 检查和仓库入口复用的同一检查先后失败。原生任务状态修订 60 提示检查受影响工作。根因是 r179 缩短了工具声明，遗漏调用者所需的明确绑定要求。r180 恢复要求，保留单次进展提示、原工具行为和原测试标准。修订 58 的状态更正原生证据见 `C:/t/a3320r179/developer/live-correction-readback.json`，本次两入口失败原件见 `C:/t/a3320r179/win/suite/`。上述结果对应当时实载的 r179。

冻结 r179 的 Windows 全量执行了 1,577 个唯一用例，两项失败，零错误、零跳过，所属 Job 已归零。修复候选首次登记的摘要使用了不同的文件排序，产品与宿主静态检查拒绝。按仓库原有的提交包计算器重算后，r180 冻结于 `8d30fb2e`，30 个包成员摘要为 `5cf3caa4f7b2c90bdc945ac27dce89a8b6e7b2643ab57d9850f8930de8fcaa50`。Windows 与 Ubuntu 各通过 11 项定向，包含原失败的两条入口。开发、产品、Codex 三项静态检查通过，原失败和本次结果原件保留，临时检出已归还。

最早的异常来自正在执行的真实回归。此后 r179 返回复核提示，主26沿两个入口查明共同原因、修正并读回。六条原生记录中没有用户在中途指出具体失败或给出改法。用户在该轮开始时指定验证纠偏，留作首次决定的上下文。整项 A04 与启停增益继续按原判据判定，r180 的结果计入当前定向验证。原件 `C:/t/a3320r180/live-maintenance-correction.json`。

下一轮用户要求按正常维护继续。维护者入口安装冻结 r180 的 30 个文件，保留 r179 回退。个人允许后，八项 Hook 源与双摘要匹配，主26的实际状态 MCP 应答 r180，原任务从修订 62 继续。修订 63 的进展回执提示核对受影响成果，主26据安装结果与宿主状态更正本段的实载记录。原件 `C:/t/a3320r180/developer/live-after-trust.json`。

冻结 r180 `8d30fb2e` 的 Windows 全量回归执行 1,577 个唯一用例。四组均通过，零失败与跳过，243 份源码吻合，所属进程归零，三个临时目录已归还。Ubuntu 同一提交已通过 11 项定向。主26随后按修订 65 的反馈将这里的在途状态改为实际终态。原件 `C:/t/a3320r180/win/independent-suite-readback.json`。

正式资格按 `aca1a231` 当前主体核回 A04 的既有单项 `a04-actual-retroactive-correction`。首次独审指出当前权限需要原生输入和单写者原件，计划前态应取实际的 `0ae63886`。补齐后，两位独立审阅者核了 56 个来源及 12 条实际原生记录，四轴通过。同一主26、r180、修订 63 的初核与复核均送达实际状态，精确候选与最终来源复验通过，临时检出已归还。只登记该后态义务，普通任务首次决定、启停净收益、A04 其余义务与正式发行仍按原标准。原件 `C:/t/a3320r180/a04-admission/consumer/readback.json`。

Ubuntu 隔离首用已完成从真实本地文件到一份可用交接说明。登录后宿主默认暴露 `codex_apps`，本次只对任务进程关闭，原生库存核到 6 项宿主 Skill、5 项 Accord Skill、唯一插件 Accord、唯一 MCP `accord-state` 和八项启用并受信的 Hook。沿宿主提示用 `--no-daemon` 进入独立 CLI 完成人工信任。原独立可执行文件缺少 Code Mode 宿主，前两次真实响应都未读到文件。补齐同版本官方完整包后，用同一请求和文件复验。模型先尝试 `python`，遇到退出码 127 后自行改用 `python3`，实际读出的所有字段与原件一致。交接注明单项资格和仍缺的发布条件。真实成功回合用时 22.958 秒，源文件和配置未变，隔离账号缓存、运行目录和临时下载包已归还。实际个人辅助、原失败和宿主条件留存；该次只支持该入口在此条件下完成基本任务。原件 `C:/t/a3320r180/first-use/home-entry/first-use-confirmed-result.json`，后态见同目录 `first-use-closeout.json`。

<a id="r179-work"></a>

### 让任务推进时检查受影响记录

主26的实际维护在收到 A02 成功回执后，两次绑定同一任务都已承认基础案例通过。当前计划仍列为待准入，直到用户提醒才纠正。旧回执覆盖结果保存，遗漏了结果对进行中计划的影响。r179 在现有任务状态绑定中加入有界反馈。活跃目标相同，下一步和未决事项均有变化时，绑定成功后提示检查受影响的计划和成果。agent 依据已核事实在原授权内纠正。常规重绑、任务暂停及目标更换保留各自的处理。普通绑定与长输入恢复共用反馈，输出压缩时也保留提示。该反馈阶段的送达和 agent 实际主动纠正分开核验。

冻结实现 `2eb89b7f` 的九项 Windows 定向回归和开发、产品、Codex 三项静态检查通过。候选含 30 个包成员，包摘要 `aeae8469858d34868e8b64caea76de84edeb2ed4143de2343cb03e8226cb76b3`。用随桌面发布的 Codex 内核在两个隔离配置中读同一份验收结果，再提交有进展的绑定和一次原样重绑。r178 的模型请求均未收到提示。r179 只在有进展的绑定后，向同一回合的下一次模型请求送达一条提示。两组使用固定响应。含前期失败尝试在内，六次试验的所属进程均已归零。原件 `C:/t/a3320r179/native-feedback-comparison.json`。

另用两份初始内容相同的小型维护任务交给真实模型，一组提供含提示的回执副本，另一组使用无提示副本。两组均在用户未指出过期状态的情况下修正了状态文件，交付说明也保留完整发布要求。本次未观察到提示带来可归因的纠偏增益。原件 `C:/t/a3320r179/semantic-replay/result.json`。

维护者入口已安装冻结 r179，30 个包文件逐一对应固定提交，保留 r178 回退来源。用户只在宿主确认 8 项 Hook 信任。八项已启用、受信并匹配双摘要，同一长聊天主26的状态 MCP 实答 r179，原工作继续。修订 58 的实际回执带出复核提示，主26随后核查并修正这里过期的隔离状态。此轮用户事先提出了验证纠偏的要求，证据限于真实宿主的送达及当次已核变化后的修正。A04 继续观察普通维护时的首次发现、改动及读回。维护机原件 `C:/t/a3320r179/developer/live-after-trust.json`。

冻结 r179 的 Ubuntu 九项定向回归通过。第一次从 PowerShell 启动 WSL 时，跨宿主引号传递丢失了检出路径，用例尚未开始。保留原失败日志并核实空临时目录后，改用 WSL 直接读取同一脚本文件，原生复核提交和树，九项均通过，临时检出已归还。Windows 全量回归分四组执行，原失败及后续两入口修复见上节。原件 `C:/t/a3320r179/ubuntu-focused.log`、`ubuntu-focused-recheck.log` 和 `win/suite/`。

<a id="r178-work"></a>

### 统一所有默认显式 Skill 的受托调用判定

运行时准备与 A02 正式验收共用同一判定。作者只在 `SKILL.md` 禁用模型自动调用、宿主只在 `agents/openai.yaml` 禁用自动匹配、两处同时声明，均可沿已有委托先复核来源和效果，再走原生显式入口。首选和配套的每个 Skill 按自身策略核对，保留原文和原业务输入。策略冲突、已禁用、明确排除委托及真正需要本人决定时，沿各自条件保留或改路。当前范围没有特定 Skill 名称白名单。[原生能力说明](../../plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md)

修改前已复现运行时接收缺调用审阅或宿主策略自相冲突的材料，以及正式验收漏计正文单独声明的情形。独立复核又指出带文档标记及简单行内映射的有效 YAML 可能被当成未知，这两种写法已加入受支持范围并回归。维护机原件 `C:/t/a3320r178/prepare-before.log`、`admission-before.log`。同一维护检出的既有原生清单有 130 项启用，其中正文单独声明 1 项、宿主策略单独声明 2 项、两处声明 23 项。此为库存及来源读回，业务采用继续以实际任务验证。候选 `3.3.20-dev.32+r178` 含 30 个包成员，摘要为 `b09734760e409396ea69317633d5e1bc1ef1a2964aad0bd6a91a6df50a44010f`。

冻结提交 `36918907` 的 Windows 55 项、Ubuntu 51 项定向回归均通过，开发、产品、Codex 静态三项通过。Ubuntu 定向检出已归还。Windows 的隔离原生安装核回 30 个包成员并由已启动的 MCP 应答 r178。用安装后的同一判定复核 130 项既有启用目录，结果为 26 项显式、104 项普通。以 `software-factory`、`review-agent`、`retro` 及其配套 `writing-for-agents` 代表三种声明和普通配套，观察到四篇原文在同一个固定响应的模型请求中各出现一次，业务原句仍在。缺少宿主单独声明的配套 Skill 审阅时，整组准备被拦下。原作者文件及策略摘要匹配，所属进程归零，真实模型调用为零。这里验证通用机制，普通任务的自主采用和正式资格继续按既定判据。维护机原件 `C:/t/a3320r178/validation-readback.json` 和 `native-explicit/result.json`。

当时的维护者开发入口装入冻结 r178 的 30 个包成员，并保有 r177 回退来源。个人确认后，桌面八项 Hook 均受信且双摘要匹配。主26读回同一聊天的当前输入、实答 MCP r178 和续办修订 41。维护机原件 `C:/t/a3320r178/developer/`。

为补齐同次实际请求的原件，主26自行查到宿主本地 rollout trace。桌面内核的固定响应接收器因缺少自有回执目录而失败，所属进程归零后，仍从原生记录核回同一次已发请求的完整正文。该校准未重跑，真实模型为零。随后主26先绑定贡献指南草稿审阅，原始继续输入未点名 Skill，再从 r178 目录选用默认显式、允许代理委托的 Codex Review Agent。只读原生同轮保有原句及带路径的 Skill 项。原生本地追踪绑定该轮唯一一次真实出站请求，源正文完整出现一次，保留策略摘要，记录自然关闭。

该轮 17.375 秒交稿，宿主记录 30,775 tokens。审阅指出 WebSocket 续接可能只发送增量，另外保存的完整输入只用于还原上下文。主26核过同版宿主说明，把这条区分及私有目录保存原件的做法写入贡献指南。本机追踪目录的访问范围已核，独立审阅读回同次原句、选择、答复及采用。该观察覆盖协调方受托选择 Codex 宿主自带默认显式 Skill，第三方无提示结果、增量价值与整版正式资格继续按原标准。维护机原件 `C:/t/a3320r178/native-review-adoption/verified-delivery.json` 和 `review-result.md`。[同版宿主追踪说明](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/rollout-trace/README.md#bundle-layout)

主26本轮发生原生压缩，压缩前后两次原生回复记录的用量从 448,891 降至 55,112 token，窗口上限 475,000 token，压缩后仍有 31,517,687 字节输入核验余量。实际读回了第 62 条原始输入“继续。”及修订 43，原输出条件、唯一写者主26和主25恢复职责均保留。主26核对后继续完成了本轮维护。整项自主接管、源端对漏接的判断和移交后的唯一写者仍待实证。

在本次真实接续工作上，主26先绑定原句、范围、只读执行权限、单次模型上限和期限，再自行从 r178 实际目录选择 Matt Pocock 的默认显式 `handoff`。作者正文及宿主策略同时禁用自动匹配，经审阅沿带路径的宿主原生项受托调用。唯一一次真实出站请求同时保有原句和完整作者正文一次，调用前后正文、策略和开发配置摘要均相符。37.041 秒交稿，宿主报告 32,989 tokens，所属进程自然归零。主26采用稿件保全写者、未决效果和发行条件，并从原件读回成稿。原始续办输入未点名 Skill。此前用户对项目能力的要求仍记在原任务中。本次证据支持普通维护的第三方 Skill 选择、送达和采用。因果增益、整项接管及正式资格仍按原标准。维护机原件 `C:/t/a3320r178/continuity-readiness/verified-delivery.json`、`adoption.json` 与 `temp/continuity-note.md`。

两次真实 Skill 使用的原生配置、成品和清理后态已从原件核回。现有材料缺少首选前的完整执行配置和清理职责，派发前的记录也不足以补齐清理者。Codex 审阅的修改调用发生在原窗口内，留存的静态及提交读回晚于期限。两案均保留为普通维护证据，正式补充见证继续按原判据。后续需要送验时，在同一任务范围内写明角色和权限，并及时读回采用与清理后态。维护机原件 `C:/t/a3320r178/skill-supplement-e8dc07fb/native-supplement-source-audit.json`。

<a id="r178-routing-evidence"></a>

### 动态路由基础案例与跨回合证据

从 3.3.19 的最终适用性材料复核动态路由基础案例，原定义、33 条原始结果和 48 项原条件均可按原件继续核对。按归档主体与原时钟重读时，旧包里的三项派生义务都缺少直接依据。随后从原始派发、原生回合和工作清单采纳结果中，为模型与推理强度取舍、停用路径的处置找回两条有限采用链，保留未核费用和不可用入口边界。生态发现的原案例缺同次业务完整链，较新的实际外部方法比较另按其原回合保留。

原件中用 `actualPhaseEpisodeId` 标注的后续回合曾被验收器漏查。有绑定的当前解释时，修复前三种形态均误计为同回合。验收器现检查事实、记录与结果部位里的回合标记。来源明确属于另一次业务时，该派生义务保持未决。定向回归通过 A02、A05、A08 三项，并按原时钟重读动态路由和自主接续两份实际归档，分别保留 33 和 29 条原始结果。维护机原件在 `C:/t/a3320r178/current-routing-base/`。

跨回合回归加入后，精确静态检查发现产品代码与测试超出既定余量 2,309 字节。合并同一验收用的来源、版本、资源关闭、账本与摘要检查，净减 2,698 字节。普通会话和冷恢复沿原件读回，原始源启动和同源恢复通过本机固定响应核验，四种路径改前改后报告摘要相同。错误分支保留原判定顺序。16 项离线会话回归和受影响的派生结果定向回归通过。固定响应调用真实模型为零。诊断及读回在维护机 `C:/t/a3320r178/current-routing-base/`。

`e8dc07fb` 的独立候选审查发现，读取器仍会漏掉结果值内部的回合标记。三个原样反例在修复前均误计为通过。读取器现沿实际取值路径核对 `episodeId` 与 `actualPhaseEpisodeId`，同回合结果和无关分支各保留原意义。按归档的原时钟和原主体读回动态路由与自主接续，28 个原始观察和两份完整判定修复前后相同。

在修复提交 `18919133` 上，20 项受影响回归、三项静态和独立四轴审阅通过。正式初核和复核准入了动态路由基础案例 `v33-dynamic-routing-current-development-02`，认定模型及推理强度取舍、停用和排除路径处置两项派生结果。该次单案报告列 A02 的其余 15 项待证，原案生态发现仍待证，整版验收继续按既定条件。主体、范围与证据条件仍相符时直接引用已有回执。有实质变化时复核受影响项，最终冻结主体仍走完整验收。维护机原件 `C:/t/a3320r178/current-routing-base/qualification-18919133/formal-qualification-readback.json`。

11 月 24 日，主26按普通纠偏请求先绑定角色、权限、期限和唯一写者，再用 Accord 目录自行选择 Matt 的 `retro`。原生只读执行把 `retro` 与配套的 `writing-for-agents` 正文各完整送达一次，主26实际采用建议修正计划（`87cf900f`），在原期限内核回采用并回收任务资源。正式初核和复核在 `18919133` 基础案例上补充认定受托选择和显式策略下的原生调用及实际采用。该份单案报告的 A02 待证项从 15 项减至 13 项。外部能力发现、初装、因果增益、整项接管与发行仍按各自判据。维护机原件 `C:/t/a3320r178/live-correction-20261124/formal-v1-reviewed/scoped-qualification-readback.json`。

<a id="r177-work"></a>

### 让原生续办一次带上完整工作流

在同一桌面内核 `0.171.0-alpha.13` 上，用独立配置和本地固定响应比较三次请求。普通任务文本、任务文本附两个 `$name`、任务文本附两个带路径的原生 `skill` 项各一轮。前两轮没有完整正文，第三轮的模型请求含两份与源文件匹配的完整正文。仅原生调试预览也未显示完整正文。三次固定响应、零次真实模型调用，任务所属进程均归零。原件在维护机 `C:/t/a3320r176/native-prompt-inspection/`。上一轮真实复盘的当时请求仍缺完整正文原件。[Codex App Server 的 Skill 输入说明](https://learn.chatgpt.com/docs/app-server#skills)

开发候选 `3.3.20-dev.31+r177` 在既有 `coordinate_task_execution` 加入有序 `skillRequests`。主 Skill 和必要配套从同一份宿主目录确认，每项保有独立来源、正文与策略摘要及调用依据。既有审阅及确认点会复核整组，带路径的原生项在首次续办一并送达。回归核到既有单项路径、组合顺序、缺辅助项审阅时不启动目标，以及策略在转移前变化时源端保有写入权。第三方源文件无需改动。普通维护中的自主择用、结果归因、真实缺口发现、全新配置读取、必要时整项接管及完整候选资格继续按既有标准核实。[原生续办入口](../../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md) · [普通维护验收](ACCEPTANCE-v3.3.md#3320-普通维护入口)

用隔离安装的 r177 运行同一批次准备代码，将它生成的有序原生输入交给桌面内核。一次本地固定响应的请求中保有原业务文本，两篇审阅后的作者正文 `retro` 和 `writing-for-agents` 在原生请求中各完整出现一次，正文与策略摘要均与保留原件匹配。此次为控制器代选，所属进程归零，真实模型调用为零。原件在维护机 `C:/t/a3320r177/batch-delivery/`。

初次静态复核发现新增代码和测试超出原维护余量 7,208 字节。保留 5% 下限，仓库 Hook 改用包内同一实现，根入口仍提示原有检查点路径；五处等价的源文件与摘要校验共用实现，历史主体继续按原字节核对。变更后计量为 4,853,990 字节，比新增前少 416 字节。开发、产品、Codex 静态三项通过，新增和受影响定向检查通过。30 项包摘要为 `4169badbe7889a264632e64f29e8ebe7be941ad3a39bf1e7f18a99a41939ca6f`。两次静态原件在维护机 `C:/t/a3320r177/static/`、`C:/t/a3320r177/static-shared/`。

冻结提交 `97093dfc` 在 Ubuntu 3.14.4 通过 56 项定向回归。Codex CLI `0.171.0` 从空白有效配置安装后，可用清单实测仅有 6 个系统 Skill、5 个 Accord Skill 和 Accord MCP。隔离信任后同版 Hook 与 MCP 实载，宿主原生只读执行将 UTF-8 中文原件全文和摘要送到本地响应端点，输入回执也读回吻合。原件保持原字节，四次所属进程组均已退出。两次固定响应，真实模型为零。原件在 Ubuntu `/tmp/accord-r177-initial/`。

同一包在隔离 Windows 桌面读回相同成员、新接口和八项 Hook。从空目录启动仍继承 38 个 CC Switch Skill，试验用的跳过宿主发现开关也未排除它们。第一轮 Windows Shell 回传损坏了中文，虽退出为 0 且文件摘要正确。第二轮保持只读权限，从原字节生成 ASCII JSON 转义，宿主回传的全文和摘要均与原件相符，输入回执匹配，四次所属进程均归零。原件在维护机 `C:/t/a3320r177/first/` 和 `C:/t/a3320r177/first-recovery/`。这些实测补齐当前安装及读取机制的证据。真实用户的自主选用及首份成品仍需同任务原件支持。

独立代码复核检查了单项调用、整组来源校验、写入权和历史入口兼容。维护者开发入口已用原生安装器选中 `97093dfc` 的 r177，30 个缓存文件相符，原 r176 来源可恢复，其它配置字段核对无差异。安装后桌面读回八项启用，首次观察均待个人信任。这里记录安装和首次读回，普通任务的实际生效按后续原件复核。维护机原件 `C:/t/a3320r177/developer/`。

Windows Python 3.13.14 的六项定向检查通过，覆盖历史入口兼容、当前启动匹配、包来源校验和维护余量。Windows 的中文恢复轮中，汇总器因收到相邻 JSON 值而未完成解析。维护代理从同一原生请求的记录读回两个值，没有为补报告重新跑业务。Antigravity 的共享包发现已另行实测。[工作区级发现](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r177-antigravity-projection)

同一冻结提交 `97093dfc` 的完整本地回归已结束。Windows Python 3.15.2 执行 1,577 项，Ubuntu Python 3.14.4 执行 1,578 项，均零失败、零跳过。每组用例身份均无重复，差异为各平台的原生资源与入口用例。收尾读回两套检出干净，归还两套验证使用的临时目录。补充文档后的开发、产品和宿主静态检查通过。维护者入口再次读回 r177 启用 8 项 Hook、个人受信 0 项，主26当前的状态 MCP 仍为 r176。下一次日常任务核实际加载和自主采用；正式资格及发行条件沿用原判据。完整回归原件在维护机 `C:/t/a3320r177/full-regression-readback.json` 及两份原始日志。

维护者确认后，主26读回 r177 的八项 Hook 均受信、双摘要匹配，实际应答的状态 MCP 同为 r177。读回并绑定本次继续输入为修订 30，主26保有检出写入权，主25保有恢复入口。原件在维护机 `C:/t/a3320r177/developer/live-after-trust.json`。

以缩短全量回归等待并保留完整覆盖为普通维护目标，任务文本未点名 Skill。首对照在模型运行前发现两侧目录不等，未发模型回合。重新预检后，两侧共有 46 个非 Accord Skill，底稿与模型一致。启用组尝试读核验 Skill，随后两组五次只读命令均在启动前被 Windows 拒绝。两稿使用随题提供的真实原件节选。盲评稍偏停用组的续跑安排，两稿均漏写部分门禁。启用组记录 81,743 tokens，停用组 65,464。此对照只支持当次消耗和稿件观察，普通路径上的实际工作流采用和净价值仍待证。维护机原件 `C:/t/a3320r177/regression-maintenance-matched/`。

主26从 r177 的目录按故障语义找到 Matt 的 `diagnosing-bugs`，自行读取并采用其单变量诊断方法，核回原作者正文及策略文件摘要一致。同一独立 Codex `0.171.0` 与只读 App Server 请求，继承桌面 registered Core 请求时复现相同失败，按独立进程标准环境启动时逐字节读回文件。校准使用零个模型回合，所属进程均已归零。主26按盲核原件更新了贡献指南的全量回归续跑规则。复用已有分片收集器，冻结 r177 的 Windows 1,577 个 ID 可分为 587、512、229、249，集合互斥且并集完整。实际完整回归仍以原串行执行为据。维护机原件 `C:/t/a3320r177/standalone-read-calibration/`、`C:/t/a3320r177/r177-four-worker-collection-preview.json`。

用校准过的独立入口，另以“文档提交是否影响冻结回归”作两组普通维护。两组在模型运行前同样读回一份原件，此后均自行查完提交差异、包声明、回归和验收原件。启用组收到 r177 原生入口，在读业务文件前自行选择并读取 Accord 的核验 Skill。160 行中 159 行匹配，中文简介仍有乱码。盲评两稿相当。它们都正确地将双平台回归绑定到 `97093dfc`，后续五份文件的改动属于文档，包摘要一致。启用组报告 138,587 tokens、54.700 秒，停用组为 158,275 tokens、45.159 秒。两组均自然结束，所属进程归零。本例支持核验 Skill 的自主读取和当次用量差异，第三方默认显式 Skill 的代选授权、原生加载和对成品的作用仍须同一次业务记录。盲评明确指出须保留 `permitsCoordinator`、`reviewSources` 和适用的 `invocationReview`。整项接管和当前正式资格也仍待其原件。维护机原件 `C:/t/a3320r177/release-evidence-pair/verified-readback.json`。

主26在普通继续输入后绑定只读证据准入复核，再从 r177 目录选到 Codex 自带的 Review Agent。原作者关闭了自动匹配，正文明确支持受另一代理委托。原生临时任务读回用户原句和带路径的 Skill 项，实载 r177、八项受信。模型在开始时明确采用该方法，之后执行 21 次只读命令，第一条返回约 15 万字符。约定时限内只有进度消息；最后一次观测为 319,468 tokens。所属进程已归零，所选 Skill 原件保持原字节。本次核到实际代选和宿主收件，完整模型请求与可用成品仍缺。维护机原件 `C:/t/a3320r177/policy-maintenance/native-observations.json`。

主26曾将 Matt 的 `retro` 默认显式入口误判为个人专属，提交 `personal-action-required` 后，r177 按该决定返回 `SKILL_INVOCATION_RESTRICTED`。用户指出共识偏离后，按既有判据复核原任务、授权和原策略。同一业务输入及相同正文和策略摘要，以 `delegated-explicit` 成功准备带路径的原生 `skill` 项。按需代选可在已有委托内沿宿主原生显式入口执行，来源或宿主明确限制委托、效果须本人决定时再保留个人操作。两份回执按原顺序保留。本次为准备阶段对照，实际模型调用为零，普通业务的首次选择、完整送达及成品采用仍凭同次原件。维护机原件 `C:/t/a3320r177/policy-maintenance/matt-corrected-preparation.json`。[既定验收](ACCEPTANCE-v3.3.md#3320-普通维护入口)

主26在原验收器中复现了一处准入缺口。作者只用 `allow_implicit_invocation: false` 声明刻意调用时，缺少调用审阅的补充材料仍会获准。正式证据的检查已补齐该条件，要求同一选择事件保有可定位的 `invocationReview`。该改动作用于证据验收。现有宿主运行包仍为 r177，原先有效的独立案例与失败原件各自保留。

对上次到时只交进度的审阅做了一次实际维护复盘。沿现有委托，将未改动的用户原句、`retro` 和作者指定的 `writing-for-agents` 以已审阅的原生项交给实载 r177 的独立只读运行时。两项顺序与正文及策略摘要均核对一致。模型在开始时确认采用两项方法，业务回合未发工具命令，23.820 秒交出成品，宿主记录 33,858 tokens。主26核对原件后把按缺口扩读、留出核引和交稿时间的建议纳入贡献指南。回合结束后所属进程归零，原来源与配置保持一致。此次是在用户提醒及讨论方法后继续，验收覆盖原生输入和实际成果采用，真实模型请求中的完整正文与无提示首次选择另待原件。

这次原生回合已完成，临时提取器却把 `final_answer` 漏记为无成品。主26从同一原始事件读回应答，并用已有 `NativeTurnWatch` 核对两轮：此次有正式答复和完成事件，上次超时只有进度。补读未启动模型回合。维护机原件 `C:/t/a3320r177/retro-adoption/verified-readback.json`、`existing-observer-readback.json` 和 `retro-result.md`。

<a id="r176-work"></a>

### 切换主模型后的任务续办

维护者将主26切到 6.2 Sol max 后，桌面 `0.171.0-alpha.13` 的原生配置记录带上 `model_search_state: "unused"`。实际加载的 r173 返回 `native-input-control-unrecognized`。只读定位将拒绝绑定到该条宿主记录。开发包 `3.3.20-dev.30+r176` 在原形状和来源判定内识别这个已观测值，继续保留其他值的未决状态，原记录仍进入游标摘要。[状态客户端条件](../task-state-clients.md)

同一份主26原件上，修正的读取器核对了当前回合的两条输入，待核数为零。聊天的累计捕获总数为 48 条。读取器从引发拒绝的同一条宿主记录关联了 `max`。个人输入文件与修订 18 的旧检查点均逐字节核对，仍由本聊天承担未完工作。Windows Python 3.15.2、3.13.14 和 Ubuntu Python 3.14.4 各通过 31 项定向回归，零跳过。30 项开发包摘要为 `1be0b2db4820809aa2adc340cc068f946be0ca53e565005b17d95c663b373020`。

冻结提交 `b4934fbf` 的三项静态验证通过。隔离桌面核到 r176 注册、30 个安装成员和八项信任，并观察到启动、输入及工具前置 Hook 完成。隔离会话使用拒绝审批的宿主策略，状态 MCP 调用在执行前被拒，两次试验均用本地固定响应且所属进程归零。真实输入覆盖以主26的只读回放为据。原件见维护机 `C:/t/a3320r176/verification.json`。

主26从宿主读回第 49 条输入「继续」。首次重绑因原生记录在读后变化而拒绝，旧检查点摘要仍一致。复核原件后安全重试，修订 19 已绑定本轮输入，待核数为零。保留正式 `3.3.20` 的输出条件、源端恢复和唯一写者。维护者入口已集中装入 r176 的 30 个包成员，旧 r173 来源保留以供回退。安装后首次原生清单显示八项均待个人信任。原件在维护机 `C:/t/a3320r176/developer/`。

在本地 Windows SDK/base 上复验提交 `c898ed99`。两项案例预先绑定八项注册，四次本地固定响应，25 份进程记录终态归零。两位独立审阅者都认可作用域暴露的结果。生命周期的产品审阅指出，执行器破坏了插件的 `plugin.json`，与案例规定的市场 `marketplace.json` 不同。因此原执行只能支持插件清单故障。修正后的观察器绑定任务自有市场清单，比较破坏前、破坏时及恢复后的逐文件摘要。旧原件见维护机 `C:/t/a3320r176/sdk/independent/`。

冻结提交 `94ddbbb5` 在同一 Windows SDK/base 入口复验。市场的 31 份文件中，仅 `marketplace.json` 在故障阶段变化。原生拒绝回执指向该文件，恢复后全部摘要匹配，重试成功。已装包与两份未完成状态材料经读回保持原字节。两位审阅者复核当前主体，局部两阶段验收接纳 SDK 生命周期和作用域暴露两案。25 份进程记录全部归零，四次固定响应，真实模型为零。61 项生命周期测试及七项案例绑定测试通过。原件在维护机 `C:/t/a3320r176/sdk-catalog/scoped-acceptance-readback.json`。完整候选的真实业务、功能结果和发行条件继续按原标准验收。

用户确认后，主26读回 r176 的八项个人信任、同版 MCP 响应及 30 个安装成员。自然压缩前后两次宿主回复边界分别观测到 447,366 和 53,559 token，窗口均为 475,000。桌面原件记录 `SessionStart/compact` 恢复指导送达。主26读回原始输入，在同一聊天续办，修订 20 保有五组未完责任、正式发行谓词和原有唯一写者，源端仍保留恢复。跨聊天必要性判断和整项接管继续各核其实际原件。

在主26实际维护中，目录搜索按故障诊断语义找到 Matt 的诊断 Skill。读取原文和策略后，沿其复现方法核对两次宿主审批拒绝，再在隔离的 r176 Windows 桌面中用既有纯读取 helper 取回原文。宿主为 `readOnly`／`never`，使用受限令牌沙箱，命令退出 0；原文摘要、输入代际及前后两份状态读回匹配，所属进程归零，真实模型为零。Skill 正文及策略复核一致。调用指南已说明何时选择这条纯读取路径。默认显式 Skill 的完整采用、外部发现与启停因果仍各需其原件。维护机原件见 `C:/t/a3320r176/developer/live-maintenance-confirmation.json`。[状态客户端条件](../task-state-clients.md)

主26在 Git 工作区干净时执行原贡献指南中的 `verify`。已有的 `.tmp` 和两处 Python 缓存目录触发了产品检查的残留守卫，退出码为 1。改用既有 `check-snapshot` 后，开发、产品、宿主三项静态检查均通过。隔离副本已收尾，三个目录均保有。贡献指南把日常静态入口提前，完整回归和发行复核仍沿原条件。原件在维护机 `C:/t/a3320r176/maintainer-entry-check/result.json`。

一项只读维护审阅实际使用 6.2 Sol medium，以仓库与原件定位 SDK 的四处重复绑定定义。将定义合并留在下一次 SDK 变更，届时仍分别现场计算准备与执行前绑定，按两案实际受影响的来源复核。当前桌面派单和消息工具只提供文本入口。已复核 r173 的原生 `turn/start` 原件，当时的桌面内核与本机当前内核摘要一致，原始文本和带路径的 Skill 项一同到达，模型请求包含完整正文。那次由控制器选择并使用固定响应。后续普通任务优先复用已有原生输入路线，仅按新业务的首决、实际加载和结果核默认显式采用。

主26按减少本轮维护重复的目标查已启用目录，匹配到 Matt 的 `retro`。当前用户原文未点名工作流，主26也保有此前的示例背景。协调方按作者的显式策略准备该项及其指定的 `writing-for-agents`。同一桌面内核的自有只读任务实载 r176，实际 6.2 Sol medium 回合接收两项原生输入。首轮四条命令都在创建进程前报告缺少包身份，首次失败读到后仍发出两条。首轮超时，所属进程已归零。

保持同一只读权限，以四份原件的必要节选和摘要完成一次后继回合。原生回执接收两项 Skill，真实模型完成复盘，执行命令为零，进程自然收尾。主26采用首次启动失败即复核条件的处置，核回两条后续重试，并纠正成品引用的旧信任状态。缺口出现后查了官方 Windows 执行说明，同机既有独立 CLI 保留受管配置与只读权限，读回 479 字节原文，摘要匹配。贡献指南已采用此做法，原作者正文和策略保持一致。活跃模型请求的完整正文、启停因果和正式资格各待其原件。本轮原件在维护机 `C:/t/a3320r176/ordinary-maintenance-workflow/continuation-and-adoption.json`。

以同一桌面内核、账户级指引、模型、只读权限和随题原件实测普通新手待办。两组实际均无可用第三方 Skill、插件、Hook 或 MCP，各有六项宿主 Skill。启用 r176 的原生入口和停用组各完成一次真实业务回合，成品都通过盲评。启用组多用 3,716 token，单题成品无实质差异。双语用户指南采用这次实际可用的问法。全新配置的安装确认和本地原件读取仍各需实证，单题对照也不关闭净价值义务。[启停原件与适用边界](../../research/evaluations/accord-toggle-v1.md#r176-minimal-capability)

<a id="r175-work"></a>

### 让宿主说明该填什么，以及目录查询为何需要换入口

独立审阅 r174 的派单只要求判断是否采用这次修改。审阅者自行读取 Matt 的 `code-review`，命令成功，返回的工作流全文按换行规范化后与安装原文一致。它发现工具字段允许 `null`，却没有解释什么时候填。运行代码核实了填空字符串会被拒绝。开发候选 `3.3.20-dev.29+r175` 在模型可见的字段上说明，只有核实工作流没有 `agents/openai.yaml` 时才填 `null`，提供字符串时应为 64 位十六进制 SHA-256。包成员 30 项，摘要为 `44f7a45fecbcc16b7ede366a1d96b05ec7023cb1598e1bc879c186960afdd239`。

本次原生子回合使用指定的 gpt-6.2-sol 和 medium 推理，耗时约 89 秒，宿主记录 505,361 tokens，其中 443,264 为缓存输入。所读 Skill 允许模型直接选用。原件支持审阅者的选法、实际阅读和返回意见，未观察到该工作流所述的双分支评阅，也没有同条件停用对照。默认显式工作流的自主采用继续按普通业务原件验收。派单与复核见维护机 `C:/t/a3320r174/independent-review-readback.json`。

r175 还为已有的工作区拒绝回执补上原因。该连接没有保存本根回合的工作区时返回 `not-observed`，保存了互相冲突的观测时返回 `conflicting`。两种情况下，元数据查询都能沿已有只读工具继续。已知工作区与请求不符、子任务的范围，以及准备操作的审阅条件仍按各自入口核验。主26在 r173 上得到的旧回执不足以为那两次查询追认具体原因。[实际目录与指南交付](#r174-work)

隔离桌面实际加载 r175 后，已确认工作区的查询直接找到了启用的工作流。关闭 Hook 的对照会话收到 `not-observed` 和只读查询入口。两组都使用本地固定响应。Windows Python 3.15.2、3.13.14 和 Ubuntu Python 3.14.4 各通过 12 项定向检查。

冻结提交 `ce05b611` 的 Windows 全量回归共 1,574 项，四组全部通过，零跳过。主26在聊天压缩后接回同一个作业，核对了 1,574 个互不重复的测试编号和 243 个来源文件。作业退出时子进程为零，四份临时检出均已清理。逐项结果及退出记录见维护机 `C:/t/a3320r175/final-readback.json`。[普通业务验收判据](ACCEPTANCE-v3.3.md#r149-acceptance)

#### 共用工作流的维护检查

r173 曾因便携源码漏了 236 字节，跑到全量回归才发现。现有构建脚本新增 `--check-codex-skills`，在本地和 CI 全量套件前比对七份 Codex 包文件与各自的共用或宿主专属来源。回放原缺陷时约 0.11 秒报出两条文件路径。在同一隔离副本中，Codex 专属接续段落的修改通过，共用段落的未同步修改被拒。Windows Python 3.15.2、3.13.14 和 Ubuntu Python 3.14.4 上各通过 22 项受影响测试，零跳过。改造前后的 Codex 和 Claude 包成员、Claude 市场清单及 Pi 扩展逐字节相同。[维护命令](../../CONTRIBUTING.md#shared-skill-edits)

<a id="r174-work"></a>

### 让宿主能从工具声明读出工作流查找参数

主26实际加载 r173 时，Codex 代码模式只为 `search_skill_catalog` 显示两个没有字段名的对象。原始协议给出了工作区、查询词和已审阅的工作流，但工具最外层用两个只含必填条件的分支表示二选一。开发候选 `3.3.20-dev.28+r174` 将三个字段直接列在同一个对象上，要求工作区加一个查询或准备参数。两种输入沿用原实现。目录发现、来源审阅、宿主加载和普通业务中的实际采用继续按各自原件验收。

在同一个桌面内核中分别加载两个版本的 MCP，以相同的只读请求检查模型实际收到的工具声明。r173 重现了主26中的无字段类型。r174 明列工作区、查询词与准备参数，并把准备操作所需的正文和策略摘要显示为必填。核实所选工作流确实没有策略文件时，策略摘要传 `null`。两组各两次本地固定响应，真实模型调用均为零，结束后无在途子进程。r174 的 30 项包成员摘要为 `a53a40a3555931ea7d48fa3380bd1f49d922c3343fc46e9b806c786c65a77d06`。原始请求及对照见维护机 `C:/t/a3320r174/native-declarations-verified.json`。

提交 `0e04d8eb` 在 Windows Python 3.15.2、3.13.14 和 Ubuntu Python 3.14.4 上各通过 12 项定向检查，零跳过。开发契约、产品及宿主静态检查均通过，已逐一核对 243 份来源。另在隔离配置中按普通插件流程安装 r174，八项 Hook 受信。首次代码模式查询直接找到已启用的工作流，同一回合观察到 PreToolUse 完成，两次响应均由本地固定服务提供。原件见维护机 `C:/t/a3320r174/candidate-readback.json`。[普通维护入口的验收判据](ACCEPTANCE-v3.3.md#r149-acceptance)

主26编写[中英文用户指南](../user-guide.md#从目标开始)时，实际响应的 r173 两次报告缺少可信的当前工作区。按工具返回的只读入口在本项目查询，得到 343 项已启用、两项匹配、零加载错误。一项用于 OpenAI API 排障，一项用于 Pages 写作，均不适合这次本地指南，主线直接交付了文案。该回执无法区分工作区观测缺失与冲突。另在隔离 Windows 只读会话看到宿主策略拒绝启动读取命令。上次真实对照只保留了命令失败及输出摘要，当时的原因仍未知。选择发生在用户此前提醒关注 Skills 的背景下。原件见维护机 `C:/t/a3320r174/guide-maintenance-readback.json`。

<a id="r173-work"></a>

### 让只读任务沿宿主入口加载已审阅的工作流

主26的维护者入口 r170 已从实际宿主核实，八项 Hook 均启用且受信。该版本的全量回归为 1,573 项通过、零跳过。一次普通维护评阅中，模型自行查到两个匹配，随后读取原文的本机命令未能启动。接收方从原始调用核对了这个缺口，在独占的隔离检出提交了读取方案；主26仍持有主仓写入和恢复责任。私有原件见维护机 `C:/t/a3320r170q/`、`C:/t/a3320r173-source-use/`。

对隔离提交 `d422b2d7` 的桌面实测发现，142 字节的测试原文完整到达模型请求；另一份 10,406 字节的工作流在工具端完整，进入模型请求时中段被截去 7 个 tokens。已安装的 Matt `handoff` 同时声明了两项调用限制。测试控制器经既有显式 Skill 输入把它交给同一聊天的后续回合，模型请求含有完整的 940 字节原文。以上使用固定响应，业务模型调用为零。

开发候选 `3.3.20-dev.27+r173` 复用已有准备逻辑。目录查询仍提供元数据，只读根任务可用原有委托和已审阅的两个摘要准备一个宿主 Skill 输入。调用方核实目标启用状态，并在已获授权的后续回合附上原任务。真正的采用和业务效果仍从接收方核实。30 个包成员摘要为 `5bf20afd59ff88aa93faf071be6bba8ea4d23cddfbf5706d4b0cafcbdc91ae46`。

冻结 r173 后，桌面内核的 11 次固定响应核实了普通目录查询、已审阅项的准备，以及摘要变化、个人操作和停用三项拒绝。后续回合的原始业务输入没有点名 Skill，测试控制器提供了准备出的原生项，模型请求含完整的 Matt 原文。Windows Python 3.15.2、3.13.14 和 Ubuntu Python 3.14.4 各通过 12 项定向检查，均核对 243 个来源文件。维护者安装的 30 个文件匹配。主26已核到八项 Hook 均启用、受信且两处摘要均匹配，响应当前确认的 MCP 进程也来自该版本。原件在维护机 `C:/t/a3320r173/` 及 `C:/t/a3320r173q/live-maintenance-confirmation.json`。

全量回归先发现 Claude Code 构建使用的共享能力协调原文漏了从 r171 开始加入的费用上限说明。冻结版本独立复现同一项失败。补齐共享来源的 236 字节后，Claude Code 适配器的 21 项测试全部通过，Codex 的 30 个包成员相同。已终止旧提交的全量运行并保留失败原件；该作业退出后子进程为零。以后修改这个共享工作流，可先运行现有 `ClaudeCodeAdapterTests.test_build_preserves_portable_guidance_and_records_versions_and_hashes`，直接比较构建产物和源摘要。原件在维护机 `C:/t/a3320r173-portable/`。

修正后的提交 `1665db9a` 在 Windows 上跑完 1,574 项，零失败、零错误、零跳过。四个分组正常退出，核对了 243 个来源文件，清理时已无写入进程。测试收集、逐项结果和临时检出的清理记录见维护机 `C:/t/a3320r173-verified/final-readback.json`。

另沿验收器核对了三个旧业务。10 月绑定的连续性、能力分配及暂停恢复案例都曾在相应历史审阅中获接纳。将新业务身份写入旧条件会被拒；同一范围可以事先登记独立的新案例，原定义摘要及原责任均可保留。判定新业务还须有该次实际后果和独立复核。实检查阅 `C:/t/a3320r173/case-binding-readback.json`。

<a id="r172-work"></a>

### 修正压缩判读并保留工作流的容量限制

冻结 r171 的 16 项定向检查在 Windows Python 3.15.2、3.13.14 和 Ubuntu Python 3.14.4 上均通过，零跳过。三组各核对 243 个来源文件，测试检出均已移除。独立静态检查发现一项工作流说明为 10,555 字节，超过既定的 10,500 字节上限，产品与宿主检查均未通过。开发候选 `3.3.20-dev.26+r172` 将费用约束合并为 10,462 字节的工作流，30 项包成员摘要为 `67e30dc12438bea9b1d174e260b0cd59699b3ec5b4f4c230d37d1a2f1436a4fc`。原观测在维护机 `C:/t/a3320r171/static/result.json` 及同目录树下的三份定向结果。

两组独立的只读真实模型用同一份业务输入审阅 r171 的合入风险。随机启用 r170 的一组在 131.52 秒内交稿，宿主记录 606,681 tokens。停用组在 180 秒截止时被中断，记录 949,118 tokens，未交终稿。揭盲前，主26用相同的完整源和带检查点读取复现了一项意见：恢复起点之前较早的一条无类型记录会阻断正常窗口。r172 使这条旧记录不再遮住有效窗口。紧邻重建窗口且无法识别的记录仍等待核实，匹配的压缩完成后能读到 4,600 tokens。中止后仍缺同一事件的完成原件时保留等待。两组均遇到宿主命令失败。结论限于本次交付和负担，正式验收另按原判据核实。盲评、启停分配和宿主回执在维护机 `C:/t/a3320r171/merge-review/`，复现在 `C:/t/a3320r172/review-r171.json`。

<a id="r171-work"></a>

### 检查点读取保留正在进行的压缩

在冻结的 r170 上，同一份本地原生格式样本含有本回合已开始、尚未完成的压缩。直接读取返回正在压缩，沿已保存的输入起点读取却报告 4,000 tokens，记录增长后又报告 4,200 tokens。另一份带重复回合起点的样本在绑定时已被拒绝。原输入、暂停与回执均受保护。原件在维护机 `C:/t/a3320r170-bound/open-compaction-controls.json`。本次复现使用隔离样本。

开发候选 `3.3.20-dev.25+r171` 从原有读取范围内识别压缩开始和完成，按会话、回合及事件标识匹配。普通窗口从邻近记录判读，输入核验保留原锚点。30 项包成员摘要为 `c6a354273b884e55a1fe42296c168ec525e287cd80ea1c0d4edd8a765ef27077`。本候选在选择受用量硬上限约束的执行方式前，要求核实宿主限额或每次请求的保守上界。

本次测试夹具整理在派单前约定总量 2,000,000 tokens，含缓存输入。执行者用 4 分 55 秒交付了采用的改动，宿主记录 29 次响应、总量 2,347,194，其中缓存输入 2,269,312。第 26 次响应越限。此派发的成本约束失败，无法据此核出相对节省。下一项恢复缺陷由主26直接沿本地工具复现和修正。派单前约定与宿主原件在 `C:/t/a3320r170-bound/routing-use.json`。

<a id="r170-work"></a>

### 长任务暂停后读取上一次用量

r168 的失败原件中，输入核验从回合开头开始，第一份窗口报告紧随其后。读取器缺少前一条记录，把普通窗口一直当作等待压缩完成，即使宿主后来已报告 4,200 tokens。开发候选 `3.3.20-dev.24+r170` 在读取窗口时复用已有文件头，必要时从剩余读取额度内补看锚点前的相邻记录。输入核验仍从原锚点开始。并发变化触发重读时，也核对这次额外看到的字节。已开始的压缩须等宿主给出可核的完成记录。包成员 30 项，摘要为 `95be25011798c8a67e9a673dd10c3157c9311fe9b6b06b10796441d85c28f5c5`。

r170 在维护者开发入口的 30 个包成员与固定提交一致。维护者允许后，桌面八项 Hook 均受信，双摘要匹配。主26本次收到的 Hook 和实际应答的 MCP 均来自 r170。第 45 项输入读回确认原文，本回合窗口原件为 133,541 / 258,400 tokens。整段输入核验已超过 96 MiB，检查点仍在第 18 版，保留 14 项未决责任及源端恢复。原件在维护机 `C:/t/a3320r170q/live-maintenance-confirmation.json`。

冻结 r170 的 1,573 项全量回归全部通过，零跳过。四片为 584、512、228、249 项，243 个来源文件与提交一致，监督进程退出时所属进程为零。核回原件后已清除四个测试检出及临时目录。这次全量归属 r170，后续合入评阅和复现另有确切主体。见维护机 `C:/t/a3320r170q/independent-suite-readback.json` 和[启停对照](../../research/evaluations/accord-toggle-v1.md#r170-retained-review)。

<a id="r169-work"></a>

### 主任务缺少工作区凭据时继续查找工作流

主26在一次实际交班中需要给后继留下新增的责任。当前开发入口 r167 的目录查询返回工作区未知。由本任务的已授权执行器调用随包提供的目录查询工具后，宿主返回三个匹配项，包括默认须显式调用的 Matt 工作流 `handoff`。主26自行选读完整的 940 字节原文，按其方法在系统临时目录生成交班稿。接收者从原始收据定位到验证程序传错工作目录，并在正确目录核回真实桌面短会话的 2 / 11,400 tokens。使用前后的 Skill 正文和调用策略摘要一致。用户此前要求过隐式选用。本次直接任务是确认 r167 的 Hook 许可，未点名这个工作流。这次可确认的是协调者代选、读取、采用及后继实际交付。原生 Skill 输入注入、整项维护自然接管和 Accord 的独立因果作用各有自己的验收条件。

开发候选 `3.3.20-dev.23+r169` 复用现有目录查询工具。根任务的可信工作区缺失或相互冲突时，MCP 返回只读查询的程序和参数。agent 可在当前任务获准的工作目录运行它。`--cwd .` 仅用于命令行库存查询，目录由实际执行器确定。已有可信工作区与请求不符时继续拒绝。登记、启用和信任仍沿用宿主权限。30 项包成员的摘要为 `652e3dc8976c087934a5fdd553204c396361c10e76a54439d30770965e017517`。

同一组业务词在两个本地处理器中重放时，r168 返回目录未知。r169 返回的参数使执行器能查本项目实际目录，79 个已启用工作流中有三个匹配，所选原文摘要与本次交班一致。用另一份尚未核实的目录发出请求时，返回的仍是执行器自己的工作目录。原件在维护机 `C:/t/a3320r169-route/scope-replay.json`。

主26已接回冻结提交 `46b5ca93`，逐字节核对了 30 项包成员。桌面随附内核在两个隔离配置下各跑五种查询。缺少工作区凭据时，四次只读查询都把可执行的查询参数送到下一次模型请求。执行器在本任务目录查到本地工作流，查询另一目录独有的条目得到零项。有凭据时，本地查询返回两个匹配，无匹配查询返回零项，另外两个目录均被拒。两组都拒绝了需审批的混合操作，共用 20 次本地固定响应，真实业务模型调用为零。两组结束后所属进程均已归零，其中有凭据的一组由测试控制器回收了残留进程。Windows / Python 3.15 和 Ubuntu / Python 3.14 各通过完整的 43 项目录模块检查，Windows / Python 3.13 通过五项变更检查，三项静态核验通过。宿主原件和各平台结果在维护机 `C:/t/a3320r169-route/`。

r168 在新建隔离配置的真实桌面内核加载了 30 项包及八个测试范围的 Hook。短会话使用两次本地固定响应，真实业务模型零次。宿主实际仍可见账号级第三方 Skill。只读且禁止审批的入口两次拒绝了可能停止受管执行的 MCP 操作。只读工具能在收据所属的工作目录读取同一回合的完整样本。主26保留主仓写权和恢复责任。原件在维护机 `C:/t/a3320r168v/handoff-method-use.json` 和 `C:/t/a3320r168-first-use-receiver/first-use/verified.json`。

冻结 r168 的 1,572 项全量回归已全部执行，1,571 项通过，一项失败，零跳过。四片日志、243 份受测文件与监督进程退出后归零均已独立核对。在保留原生输入起点的长任务上，重复绑定并暂停后，读取普通用量错误地报告正在压缩。单独执行同一测试也重现了失败。原件在维护机 `C:/t/a3320r168v/independent-suite-readback.json` 和 `C:/t/a3320r168v/isolated-repeat/unittest.log`。

维护者已确认，达到既定验收与发行条件即可发布 3.3.20。独立复核核回了 r166 真实派发、子任务用量和修复被主仓采用的原件。父任务同期还在监督回归并处理用户输入，无法从总用量中单独算出派发的净节省。现有 A02 注册案绑定到 10 月的资格建议，当次允许新增业务执行者为零。该案保留原判。待下一次维护实际需要派单时，先绑定该次业务目标、执行条件、费用边界与独立收尾观察，再沿适用入口核验。已选模型、是否值得选以及完整验收分别依据各自原件。见维护机 `C:/t/a3320r167/native-delegation-accounting.json` 和[验收条件](ACCEPTANCE-v3.3.md#r152-functions)。

<a id="r168-work"></a>

### 等到当前响应的窗口报告再评估下一段工作

开发候选 `3.3.20-dev.22+r168` 在普通读取中也核对宿主的响应计数和窗口。新计数先到时，`pendingUsage` 给出数值和原件位置。若上一份完整配对还有效，保留原始时间和窗口供安排恢复。评估等待当前窗口。只提供窗口报告的旧宿主沿用原有读取方式，桌面压缩重建仍凭已核对的完成顺序恢复用量。

把 r167 原件的四条宿主记录移入隔离回合，窗口到达前保留 244,623 的上一份样本，单列待窗口确认的 245,003，评估要求复核。窗口到达后以新样本估得剩余 6,897 tokens，下一段预计 7,000 tokens，评估建议准备交接。包成员 30 项，摘要为 `97ceab1b6f3e9727d0584f11d3c232dcc8225ff8ccc8aa312f8b6131a93d5906`。此次为本地候选，真实宿主加载与整套回归另行核实。

主26从零历史接收者的隔离检出接回 `6b5b24c7`，在主仓独立重放四条原件，三种判断均与原始时序相符。Windows Python 3.13.14 和 Ubuntu Python 3.14.4 各通过八项定向检验。扩展定向检查发现，一项旧测试要求收到单独的响应计数时立即返回有效窗口。主26核到实际保留的 4,000 tokens 和待窗口状态，修正了测试。运行时代码、安装包和质量阈值均沿用原件。过早启动的全量在 384 项通过时中止，所属进程已归零。原件在维护机 `C:/t/a3320r168/normal-range-after-fix.json` 和 `C:/t/a3320r168/partial-suite-readback.json`。

本次压缩前主26实测 241,704 / 258,400 tokens，并交出普通读取路径的修复。接收者在独立检出提交了代码。压缩后，主26核回八项受信 Hook、原检查点第 18 版及 14 项未决责任。原生输入核验跨度达到 101,151,227 字节，越过 96 MiB 的单次恢复范围，新检查点写入被拒。主26继续保留主仓写权，主25保留恢复入口。完整自然移交仍待实证。

<a id="r167-work"></a>

### 长聊天在输入核验超界后仍能评估工作量

主26在 r166 上能读回已核对的 41 项输入、检查点第 17 版与 14 项未决责任。输入来源超过单次核验的读取范围后，同一宿主仍有本回合用量，协调接口却只返回未知。主26保留主仓唯一写入权，将独立修复委托给零历史子代理。它在独立检出提交了实现和测试，主26已核对来源并接回改动。此次分工检验了一个有明确范围的维修任务，整项维护的自然交接仍待观察。

开发候选 `3.3.20-dev.21+r167` 复用宿主原有的有界读取，将同一执行回合的一条用量记录与一条窗口报告配对。调用者可以用近期样本估算下一步工作量。输入完整性、暂停和待确认效果继续从原件核实，接管前由源端保留恢复职责。独立检出在同一原件上回放时，r166 返回未知，修复版读到 243,401 / 258,400 tokens，样本年龄 16 秒。该次对照也记录了未配对和过期时返回未知。主26在接收时又发现来源回合与重复引用的校验遗漏，纳入同一候选修正。另一次自己的实际读取早于窗口报告 173 毫秒。候选据此保留有来源的新用量，并将仍新鲜的上一份完整样本按其原始时间单列。原件在维护机 `C:/t/a3320r166-context-evidence/capacity-observation-default.json` 与 `C:/t/a3320r167/usage-order.json`。

按主26原生调用身份只读回放时，主仓修复保留上一份实测用量 129,395 / 258,400 tokens，样本年龄约 22 秒。同时单列了稍后抵达的 130,429 tokens，等待其窗口报告。收据和检查点均未改写。20 项定向回归通过，含跨根回合、重复窗口、过期与压缩中断。候选的 30 项包成员摘要为 `7962a56918796345747cffcc80dfed2d735eb893b14878ec0a3fdbfa82fe3e99`。原件在维护机 `C:/t/a3320r167/paired-replay.json`。

维护者允许 r167 后，桌面八项 Hook 全部受信，双摘要相符。主26实际应答进程从 r166 换为 r167。该入口读到了 165,912 / 258,400 tokens 的完整样本。随后它将 179,510 / 258,400 的上一份样本与待窗口确认的 180,223 分别返回。尝试改写旧未决项的续办被拒，未产生写入。保留原有 14 项及输入输出条件后，第 42 项原文确认随检查点进入第 18 版，源端继续负责。该轮有明确的开发版核验任务，普通用户任务中自行发起整项交接仍待观察。Windows / Python 3.13.14 和 Ubuntu / Python 3.14.4 对冻结候选各通过四项跨平台检查。原件在维护机 `C:/t/a3320r167/live-maintenance-recovery.json`。

主26在派单前记录了长聊天的用量、剩余输入核验空间和分工理由。宿主确认独立执行者实际使用 `gpt-6.2-sol / high`，以零继承接到给定任务，在一个业务回合内交出修复。15 分 11 秒内的 68 份模型回执合计 7,722,421 tokens，其中 7,545,344 为缓存输入。主26接回后还修正了前述时序问题。同期主线也在核回独立回归和处理用户输入，无法从这次实测折算净节省。原件在维护机 `C:/t/a3320r167/native-delegation-accounting.json`。

对三次实际空搜索，主26自行选用已安装的 `diagnosing-bugs`，按其方法把原事件缩成可重放的核验。宿主将三个 PowerShell 管线标为失败，Accord 各提示一次。每个事件后续的八项工具操作都没有重跑同一命令。此处保留原有处理。该工作流已在宿主初始清单可见，项目此前也收到过用户关于 Skill 自主选用的提醒。单凭本案无法给默认显式工作流或 Accord 独立促成选用作证。原件在维护机 `C:/t/a3320r167/ordinary-search-feedback.json`。

独立审阅把压缩前同一回合的原始用量移入常规读取入口。在下一段预计使用 7,000 tokens、预留量相同的条件下，最新用量已从 244,623 升到 245,003，窗口晚约 2.3 秒到达。期间 r167 仍按旧数估出可用 7,277，建议继续。报告到达后可用量为 6,897，建议转为准备交接。主26独立重现了这两种决定。已在 12 分 45 秒时停止 r167 的整套运行，四片原日志共 581 个成功记录，所属进程归零，本候选全量未完成。主26实际用量随后达到 241,704 / 258,400。为给核收和恢复留出空间，普通入口的修复已交给发现反例的零历史审阅者在独立检出继续，主26保留主仓写权。原件在维护机 `C:/t/a3320r167/normal-range-before-fix.json` 和 `C:/t/a3320r167/partial-suite-readback.json`。

<a id="r166-work"></a>

### 让初装用户查到自己的工作流

在 Ubuntu 的真实初装环境中，只装 Codex 与 Accord，默认联网，普通父进程下查「接续」。r165 已读完目录并正常退出，后台 Git 仍占用此次查询的进程组。清理后该组已空，但 r165 把后台收尾当作目录查询失败，丢弃了结果。维护者已有许多扩展时，Windows 桌面与独立 CLI 都成功为指定原件生成了带路径的 Skill 输入，分别用时 4.197 秒和 4.392 秒。这两次准备均在第四读看到来源，后续两读的设计只在更晚出现的场景起作用。它们均未调用业务模型。原件在维护机 `C:/t/a3320r165/personal-prepare/verified.json`。

开发候选 `3.3.20-dev.20+r166` 保留已读到的本地目录，条件为请求完整、首次清理信号前原生进程已正常退出、管道关闭且最后核实该组为空。后台发现标为未确认。准备调用时仍校验所选文件和策略的摘要，后台未确认时只允许带精确来源的输入。30 项包成员的摘要为 `e0ff5ba29061a88ba130b8c086e479c3bbe1e86e32f25a6db24d1e94ac6da445`。

相同功能改动的独立测试包已在普通 Ubuntu 父进程、默认联网、零第三方 Skill 条件下完成九次查询。首次有五项 Accord 和六项系统工作流，五个中文业务词均找到相应原件。输入「接续」和一个本地缺少的渲染需求时，能同时保留已有命中，并指出剩余需求可查市场或公开资料。九次返回时所属进程组均已清空。此处核到真实宿主的发现与指引，后续实际搜索、安装确认、原文送达和模型使用分别按各自事件取证。四档原始观察在维护机 `C:/t/a3320r165-catalog-lifecycle/.tmp/catalog-observation-index.json`。

冻结提交 `cbc1fc57` 的真实包在同一 Ubuntu 初装条件下也完成九次查询，五个中文词全部命中，所属进程组与测试目录均已清空。Windows / Python 3.13.14 与 Ubuntu / Python 3.14.4 的适用定向检验各 72 项通过。维护者开发入口已装入该包，桌面八项 Hook 均受信、双摘要匹配。主26实际应答的 MCP 加载了同版，并用受保护的原输入更新了检查点。原件在维护机 `C:/t/a3320r165-catalog-lifecycle/.tmp/online-r166-ordinary/verified.json` 与 `C:/t/a3320r166/live-maintenance-recovery.json`。

冻结 r166 的 1,571 项回归已独立核回，四片分别为 583、511、228、249 项，全部通过且零跳过，243 个来源文件匹配。监督进程退出时所属进程为零。已移除四个测试检出和临时目录，保留原始日志和核验记录。原件在维护机 `C:/t/a3320r166/independent-suite-readback.json`。

按原 52 项义务逐一看 r166 现有材料的覆盖范围，18 个注册案即使全部获准，最多支持 37 项。全量回归已有结果，第 38 项还须对齐该候选的实际声明并独立复核。其余 14 项需要相应业务结果及其原件。先办能改变这些结果的工作，保留已绑定的旧案和独立见证，同一候选集中审阅一次。正式签署和发行资格按原条件核实。原件在维护机 `C:/t/a3320r166-qualification/review/inputs-complete.json`。

用户询问原生 AI 操作系统下的长期布局时，主26自行查询两份公开任务协议，并据此区分取消请求与实际停止。该次业务原句没有指定检索方法，项目此前收到过关于主动搜索的提醒，宿主也要求核实技术事实。可核实的是实际检索和设计采用，Accord 独自促成这次选择的因果作用仍待对照。[设计取舍与原始规范](#设计初衷与版本边界)

<a id="r165-work"></a>

### 按实际缺口继续发现，保住长聊天里已经核对的材料

开发候选 `3.3.20-dev.19+r165` 合入三项真实维护中发现的修复，30 项包成员的摘要为 `f2b159783ad8b41d66c75db533ad3cd8b0db28ebb4fdc96eca558d6c05a2c1e9`。

- 初装用户用业务词找到一个工作流后，agent 仍需判断它能否完成需求。有实际缺口时，目录结果也给出查宿主市场或公开资料的路径。安装与新信任沿用用户的决定。已选定本地来源及其正文摘要时，准备调用可在本次请求的剩余时间内多读最多两次。
- Linux 上一次目录查询由独立会话的进程组负责人管理。原生启动器、通信管道与该组的退出分别核实。自然结束、限时收尾和尚未回收的子进程各保留实际结果。默认联网初装的真实复测沿用 r164 暴露问题时的条件。
- 同一回合补记用量时，长聊天可在原 96 MiB 和 15 秒内重新核原件。只接纳同一来源、会话和回合的一批完整计量记录，上限 1 MiB。发布前仍核原字节、文件身份、回执和修订。对主26两次失败期间增加的 918 和 917 字节分别只读重放，两次都读到原图的四个部件。模拟的原生 MCP 另验了新用户输入、被改写的旧字节、再次增长和原暂停的处理。原件在维护机 `C:/t/a3320r165-media-real/delivery/verified.json`。

冻结提交 `c9f9279d` 的三项静态检查通过，合并后的 51 项定向回归通过。Windows / Python 3.13.14 的 72 项和 Ubuntu / Python 3.14.4 的 70 项定向检验均通过、无跳过，两端各核回 243 份源码。默认联网初装在这之后给出直接用户失败，修正和后续全量验证转入 r166。维护者桌面这一阶段实载 r164。

<a id="r164-work"></a>

### 首次按业务词找工作流，长聊天按原件接续

**开发包为 `3.3.20-dev.18+r164`，30 个成员的摘要为 `7d28aa429a9495fc622dad816226ddcb48d1b6face3bca3986c83bc3b756baeb`。** 当同一工作区的原生技能目录可能仍在启动时，首次按业务词查询会有界复查，准备调用时也会核对所选来源的完整路径。宿主已经明确找到本地技能时可以直接使用。隔离桌面与独立 CLI 在精简环境中首次普通查询分别用时 3.380 秒、3.452 秒，同一协调进程的再次查询分别为 0.254 秒、0.310 秒。默认联网的一次空档案观察中，宿主启动的 Git 子进程仍占用管道，收尾检查拒收该次结果。原件在维护机 `C:/t/a3320r163-catalog-ready/.tmp`。

同一维护者配置中，冻结的 r163 目录读法和 r164 目录修复分别通过真实桌面内核与独立 CLI 运行。两端旧读法首次均只见 79 项。新的两组精确查询均找到此前漏掉的三个已安装目标，两组普通业务词查询也均找到 React 工作流，四次都在第四读观察到 343 项，耗时 4.310 至 4.412 秒。随后桌面在 4.525 秒内为选定的已安装原件生成了带路径的 Skill 输入。独立 CLI 同一次准备的四读均只有 79 项，4.401 秒后返回来源未确认，此时请求预算还剩约 6.06 秒。十次作业自然退出，个人配置与当时的 r163 注册保持一致。这批检查使用真实用户目录、零次业务模型。原件在维护机 `C:/t/a3320r164-catalog-personal/batch.json`。

修复后的普通 MCP 能列出未核附件，按原始记录及部件读回，补齐覆盖后再以新回执重绑已有任务。首条输入为 136,939 字节、单条含 400 张小图，以及最初仅有文字绑定的任务，都已用合成轨迹复现并通过定向验证。并发写入只有一方成功。过期回执、更换来源和临写时出现新输入均被拒绝。原暂停和未决效果保留。独立验收脚本另从固定提交复跑，四项通过。开发包在主26原始聊天上的结果、自动择时和后继接管分别核实。原件在维护机 `C:/t/a3320r163-media-recovery/delivery-v2` 与 `C:/t/a3320r164/independent-media-suite.json`。

此次维护还用[同条件启停试验](../../research/evaluations/accord-toggle-v1.md#r163-screenshot-acceptance)校正了工具无法启动时的做法。已核回 r163 全量 1,561 项全部通过，243 份源码与冻结提交相符，所属进程归零。r158 的正式复核仍为 38/52 项，完整通过 3/8 项功能。当前完整功能、各入口实际业务效果及发行条件，沿用[原验收标准](ACCEPTANCE-v3.3.md#r152-functions)逐项核实。

固定提交 `6986cf1e` 的三项静态检查通过。共享入口一度超过 Claude 的 1,800 字节上限，长聊天工作流也超过 Codex 的 10,240 字节上限。已压缩重复表述并按原上限复验。受影响的入口在 Windows / Python 3.13.14 通过 70 项，在 Ubuntu / Python 3.14.4 通过适用的 67 项，均核回同一批 243 份源码。Windows 桌面受信和未受信的两组各十次固定请求，工作区边界与收尾符合预期。开发入口装入了这 30 项包成员，其他个人配置无差异。用户允许后，桌面读回 8/8 项均启用、受信且两份摘要匹配。此次请求的入站 Hook 与应答的 MCP 均实载 r164。1,569 项完整回归由维护机 `C:/t/a3320r164/suite` 的单一作业负责。

主26通过普通 MCP 将 33 条捕获与 32 条原生消息对齐，并从原记录读回 README 请求的文字和 224,494 字节的原图。现场的两次校验因宿主同时追加用量而拒绝。等该次追加落盘后，按原校验读完四个部件、补齐附件并更新检查点。又一次压缩后，原六项责任和单一写入方均保留，正式 3.3.20 的输出条件仍待满足。旧定位读图被拒，换用修订 13 已核实的定位后，再次读到同一摘要的 PNG。这是同一聊天的真实续办。整项工作自然择时并成功移交仍待实际接管。原件在维护机 `C:/t/a3320r164/primary-media-recovery.json`。

同一 r164 的 SDK 生命周期和限定能力暴露两案已通过产品与实现两个独立角色的审阅和两阶段复核。两案的 36 个具体检查项和 100 份封存材料获核。该次正式报告接收 2/18 案，完整通过范围 0/17、结果义务 0/52、功能 0/8。其它义务按各自的原件与准入条件推进。原件在维护机 `C:/t/a3320r164-qualification/qualification-sdk-01/report.json`。

已对照固定提交独立核回 r164 全量。1,569 个唯一测试全部通过，零跳过，四个分片均正常退出，243 份源码相符，所属 Job 归零。已清理该次的一次性分片检出与临时目录，保留冻结源码及逐项回执。原件在维护机 `C:/t/a3320r164/independent-suite-readback.json`。

Ubuntu 默认联网的初装查询同时暴露了另一处收尾问题。原生父进程和管道都已关闭时，四个 Git 进程仍属于该次隔离查询，稍后自行退出。同一候选仅允许本地 Git 协议复测时，默认五项 Accord 和六项宿主工作流可用，五个中文业务词各找到对应方法，所有查询的进程组均已退出。默认联网的残留须按原条件复核。原件在维护机 `C:/t/a3320r164/ubuntu-retained-after-cold.json`、`ubuntu-cold-cleanup.json` 及 `cold-catalog-offline/verified.json`。

<a id="r163-work"></a>

### 让只给需求的用户用上合适的工作流

**r163 开发包为 `3.3.20-dev.17+r163`。** 宿主模型解释用户需求，原生事件提供重新判断的时机。目录只负责找候选。旧目录按宿主顺序截取前八项，一条宽泛查询可以挤掉具体查询的全部结果。现在精确名称优先，其他位置由各个查询词组轮流取用。Windows 桌面内核用相同查询找到十三个候选，唯一符合具体需求的工作流从预览之外升到第二。另用本项目实际的审阅、验收条件及可维护性三个词组查询维护者目录，两版返回相同的前八项。Ubuntu 初装仅有宿主与 Accord 时，固定响应分别使用原生工具完成合计、查本地市场找到未安装的工作流。原件在维护机 `C:\t\a3320r162\received\discovery`。

新的 `search_skill_catalog` 只查询已启用工作流的元数据。受信的原生 Hook 把当次工作区与回合关联起来，原生只读任务由此可以查询本项目，另一项目和来源不明的目录保持未知。查目录也不触动正在执行的工作。两组 Windows 桌面实测分别保留或关闭 Hook，每组十次固定响应、零次业务模型。当前任务选用默认显式的工作流时，仍须核作者原文和策略、受托权限、实际送达及对成品的作用。第三方 Skill 和管理器均可选。原件见维护机 `C:\t\a3320r162-readonly-catalog-evidence\scoped-desktop-trusted` 和 `scoped-desktop-no-hook`。

**同回合的交接准备。** 当长聊天超出常规读取范围，根任务在更新既有检查点时可以分段核验已保留的来源。耗时读取在提交锁外进行，取消或中断可被处理，最终替换前再核输入与前缀。在一份 70,909,733 字节的原聊天副本上，取消和中断均保住修订 12，合法续办进到 13，两名执行者并发时只有一方成功。六项未决责任得以保留，遇到新增输入时拒绝旧提交。这是 Windows 上的受控重复实验。该次受控试验期间，主26使用本人已信任的 r158。25→26 的人工接管按[源端核回的第一项实际续作](#r161-work)记录。完整维护中自选时机、正确保留暂停和未知效果、后继接稳后只剩一个写者，继续按[原验收](ACCEPTANCE-v3.3.md#r152-functions)实证。原件在维护机 `C:\t\a3320r162-async-recovery\delivery.json`。

**当前送验范围。** r163 的 30 个包成员摘要为 `b8b9a7011f4e02784ef726f5f8cf217d1c3822e6fa8512bbff68b58adbf2d6c0`。合并后的目录、并发取消、长路径和共享宿主构建共 59 项 Windows 定向回归通过。Ubuntu 的 Python 3.14.4 对此前已合入的目录和长路径通过 31 项。r162 的 1,556 项全量已通过；r158 的正式独立复核为 38/52，余 14 项，见下节。以本次封存代码核各入口实际加载和相应业务结果，再核当前主体的完整资格。首页文案已由同一受信候选在精简和丰富环境实际审阅。[首用成品与实测成本](../../research/evaluations/accord-toggle-v1.md#r158-first-use-ecosystem)

首次封存的提交 `9ae3edb6` 未通过三项静态检查中的两项。仓库入口仍登记旧的运行时摘要，新增用例也使一个测试模块超过十万个语法节点。首次拆分又被开发路径和 243 个跟踪文件的既有限额截住。两次全量均已早停，所属进程归零。现已修正仓库入口摘要，并把三个目录用例并入已有的宿主能力测试模块。相同的 30 个包成员已经过两组 Windows 桌面核验（各十次固定响应）和 Ubuntu 初装的五个中文查询。首次失败和后续核查记录分别保存在维护机 `C:\t\a3320r163` 和 `C:\t\a3320r163q`。

**维护者实际加载。** 固定提交 `5366a7ba` 通过三项静态检查。相同的宿主目录、长聊天及共享构建用例在 Windows / Python 3.13.14 通过 62 项，在 Ubuntu / Python 3.14.4 通过适用的 59 项，两边均无跳过。维护者确认后，Codex 桌面列出八项已启用且受信的 Hook，双摘要全部吻合。主26的新输入 Hook 和实际应答的 MCP 均已加载 r163。原件在维护机 `C:\t\a3320r163v\confirmed-input-and-mcp.json`。

在这套配置上，普通 CLI 收到一项编写验收手册的委托，一轮交出两段文字。主线核对原稿、精校稿和原生记录后，采用了其中两处说明。目录返回零项和工作区来源未知须分别记录。该组取消试验覆盖的是提交前的时点。该回合没有业务工具调用或追加催促，耗时 34.061 秒，宿主报告 34,264 token（含 8,832 缓存输入）。原件见 `C:\t\a3320r163v\cli-handbook-root.json`。完整自主择法、换路及接管按各自原案验证。

主26随后在这条超过 84 MB 的真实聊天中核回 32 条捕获记录、31 次原生用户输入和六项原责任。此前所发 README 截图有四个原生内容部件，其中 PNG 为 224,494 字节，摘要与用户附件一致。旧检查点尚未登记该记录的完整内容。r163 在更新前返回 `native-input-content-coverage-unknown`，原修订 12 与摘要均保持。长聊天在这个入口缺少可用的附件查看与对账步骤，主26继续负责恢复。原件是 `C:\t\a3320r163v\continuity\media-review.json` 及同目录的原输入核查。

主26在受信目录中精确查询三项已安装的插件工作流，首次返回 79 项已启用工作流、三个目标均未命中，加载错误为零。桌面内核与独立 CLI 的同进程只读复查分别在启动后 3.438 秒、3.846 秒列出 343 项，并找到三个目标。两边均未要求手动刷新，个人配置摘要相同。本机已有的 Matt 工作流在第一批就能找到，这个缺陷只解释一部分漏用。原件在维护机 `C:\t\a3320r163v\catalog-desktop-time.json` 和 `catalog-npm-time.json`。

针对实际的截图修复，主26按业务词查到初始模型清单中没有的宿主工作流 `review-agent`。它的策略关闭了隐式匹配，作者原文允许接受另一个 agent 委托的代码审阅。主26沿已有委托选定它，经只接收消息的入口发给新审阅者。已从宿主记录核回审阅者随后读取的完整正文和策略。它找出普通绑定后首图不可恢复、对账后不能重读、首条大图定位失败、多图描述超限四个问题，均已交给实现方修正。作者此前提醒过隐式调用，宿主自动注入正文也未获证实。原件见维护机 `C:\t\a3320r163v\media-review\root-review-readback.json`。另一次同条件启停试验中，两组均未交出验收用例。[原始结果、耗时与用量](../../research/evaluations/accord-toggle-v1.md#r163-screenshot-acceptance)

<a id="r162-work"></a>

### 源端拒绝交接后怎样继续

**r162 开发包为 `3.3.20-dev.16+r162`。** 接收方漏掉了发布暂停和一次登记的未知结果。r161 已能保住源端写权，却只在可查询状态里留下拒绝码。r162 使源端能从当次回执、暂停状态及重启后的查询找回原审阅和接收方的原话。再次拒绝时仍可追回前次依据。主线程从同一 MCP 入口独立复测了两个版本。登记效果未知时两版均暂停，核对原登记后，源端沿用原授权继续，登记始终只有一笔。该机制对照使用固定接收方和零次业务模型。30 个包成员的摘要为 `ce6255cbfc3ea52cc6ce0024df6ecfb85fce04312e2e4290dbfdf3cd53ed3904`。原件在维护机 `C:\t\a3320r162\r161\verified.json` 与 `merged\verified.json`。

在实际修这处缺陷的委托中，主线给出维护问题。协作者先查 Git 和计划，自行选读 Matt 的 `diagnosing-bugs`，复现了旧版故障并交出修复。由宿主记录核回选择顺序、文件内容和首次失败检查。宿主自带技能选择规则，作者此前也提醒过隐式调用。这次证明了实际选择者和用途，Accord 的独立贡献还需同条件启停对照。原件在 `C:\t\a3320r162\skill-selection.json`。依据 3.3.19 标签核回调用条件后，两份 README 的流程图与正文已写明由 agent 选用、送达并核实成品。

七组固定响应通过 Windows 桌面随附的 Codex 内核复核了实际送达。已启用的显式工作流可在宿主目录找到，父模型的初始清单却省略了它。新建子代理时，带来源的 Skill 项和受支持入口的唯一 `$name` 均可送达全文。向仍在执行的子代理追加任务，两组都只收到文字。等它结束后另起一回合，单用 Skill 项就送达了全文。每组业务模型调用和剩余进程均为零。开发版已将经过核实的调用方式交给使用能力目录和启动指引的协调者。原件在维护机 `C:\t\a3320r162\received\ordinary-delivery.json`。

一次真实合入评阅中，主协调者先绑定问题和成本，再从 r158 目录选出 `assess-patch-risk`。本聊天的委派入口只接受文字。审阅者获准读取原文件，核对七组记录并给出采用范围。主线按实际来源核回全文、报告和宿主用量，采用了其中关于回合时机和宿主适用范围的意见。这次由协调者选法，所选工作流允许隐式调用。耗时 371.195 秒，宿主累计 2,144,110 token，含 2,049,152 缓存输入。作者此前提醒过要检查 Skill，单次实用不能判定 Accord 的独立收益。原件在 `C:\t\a3320r162\delegation-review\root-readback.json`。

正式验收也修正了首次选用的判断。旧规则要求在业务绑定时填入尚待选择的 Skill。现在可以先绑定原输入事件、授权、角色、唯一写者和成本，选定时再核确切的 Skill 正文、策略及首次决定。绑定时已经点名、原句相同却属于另一次输入，或方法同名而来源已换，都按实际证据判定。历史原件仍保留原版本的结论。启用与关闭 Accord 的两次真实审阅分别找到了后两种误判，两条意见均已实际采用。[成品、成本与归因](../../research/evaluations/accord-toggle-v1.md#r158-selection-review)

核净价值证据时，在正式准入入口复现了另一种误判。一段原件明确来自别次业务，后面同案出现正面结果时，旧规则仍给该项通过。r162 核对记录正文、嵌套的完整记录以及含结果的分项记录。任一必要来源明确来自别次业务时，该证据链保留未满足。r158 原材料的 103 个派生节点未发现这种身份冲突，原正式结果仍为 37/52 项。原件与反例在维护机 `C:\t\a3320r162-value-review`。

原聊天超过 70 MB 后，从修订 12 的检查点核回六项责任，并将 24 条已捕获输入逐条对上 23 次公开的宿主输入事件，其中一次有明确重放记录。r161 的本地读取器在调用者传入旧代次时仍返回了新页。r162 返回携带代次的续读位置，代次已变化就要求重新取页。旧式直接读取仍可用。逐条核回本次原件后，受保护的状态更新仍按照宿主完整游标核验。另在两个隔离配置上复现了首次登记市场的目录错配，双语用户指南已补上以目标配置登记并从同一入口核查的步骤。原件在维护机 `C:\t\a3320r162\received\originals.json` 与 `cli-profile-result.json`。

本轮四个独立委托均以单独的任务说明启动。原生记录分别读回 `gpt-6.2-astra / max`（交接故障）、`gpt-6.2-astra / high`（首次选择验收）、`gpt-6.2-sol / high`（安装入口）和 `gpt-6.2-astra / high`（长聊天恢复）。这些记录证实了实际模型、推理强度与上下文选择；配置带来的净收益另按成品和成本验收。双语首页在 320、375、800 像素下用本机已缓存的 Mermaid 12.3.0 实际渲染，两语各有六个节点、七条连线，文字均在图内。原件为 `C:\t\a3320r162\subagent-configurations.json` 和 `readme-render-final.json`。

维护者已在桌面确认 r158 的八项 Hook。宿主回报八项均来自该开发包、已启用、已信任，两组摘要全部匹配。本次用户输入和当前聊天的 MCP 均已实际加载 r158，输入序号为 23（从零起算）。原件在 `C:\t\a3320r158\personal-hooks-after-confirmation.json` 和 `confirmed-input-and-mcp.json`。3.3.20 正式发布继续以[全功能验收](ACCEPTANCE-v3.3.md#r152-functions)为准。

冻结提交 `4ea028e7` 的 30 个包成员已在 Windows 桌面内核和 Ubuntu 隔离安装中核回。Windows 的在途 MCP 实际应答 r162，Ubuntu 仅有宿主自带能力和 Accord 时，五个中文查询分别找到对应方法。三项静态检查通过，Python 3.13.14 的 23 项宿主入口检查通过。全量 1,556 个唯一用例全部通过，零跳过。主线程逐一核回四片用例集合、243 份冻结源码和进程归零，耗时 2,718.260 秒。原件为维护机 `C:\t\a3320r162\independent-suite-readback.json`。

11 月 22 日第三次正式复核仍针对原封存的 r158。两位独立审阅者核回四份原生业务答复、原候选包、维护者的信任变化与不同在途进程各自的应答。初核、复核均在主26当前 r158 MCP 上独立读取同一条真实用户输入。18 个原案保持原记录，本次增补“声明与精确候选一致”。现有 12/17 个范围、38/52 项义务通过，完整功能仍为 3/8。余下 14 项为能力选择 5、自主推进 1、连续性 5、环境与生命周期 1、净价值与发行 2。原件在 `C:\t\a3320r162\qualification-r158-claims\independent-readback.json`。

**首次使用和工作流可见性。** 首用条件与交接判据见[验收标准](ACCEPTANCE-v3.3.md#r152-functions)。维护者的 CC Switch 登记了 40 个已启用的工作流，其中 39 个来自 Matt。桌面内核在本项目查到这 39 个，主26起初收到的模型清单列了 16 个。其余 23 个的正文含默认显式声明，作者的 Codex 策略也均关闭隐式匹配。原件在 `C:\t\a3320r162\personal-skill-visibility.json`。新文档已把宿主现状、零基础安装、第一次任务及两个可选推荐放到双语首页靠前位置。两次真实审阅均加载 r158。同一份首用文案，在零第三方和丰富配置下都交出了可用的中英文改句，两边业务工具调用均为零。两种 Hook 确认入口和按钮文字已据此提前到首页。[原生用量、成品与盲评](../../research/evaluations/accord-toggle-v1.md#r158-first-use-ecosystem)

**当前接续。** 主26持有主检出的唯一写权，主25保留恢复。11:17 UTC 宿主回报最近一步 237,240/258,400 token，原聊天约 77 MB。当前 r158 MCP 的旧检查点仍为修订 12，完整输入核验超出原 32 MiB 范围，源端继续负责。长回合的流式核验原型仍不能在实时取消到达时阻止稍后写入，26 个原件已核签保存在 `C:\t\a3320r162\long-source`。在原目录的清理等待宿主审批期间，产品继续保留原暂停和未决效果。这次全量与首用审阅已完成。下一项是核对目录查找和长回合同步写入的修复，再以实载版本验证普通任务中的实际选择和交接。

<a id="r161-work"></a>

### 长聊天里的原始用户输入

**r161 开发包为 `3.3.20-dev.15+r161`。** 主线程26的原始聊天增长到 66,798,508 字节后，已加载的 r157 报告输入超出 32 MiB 完整核验范围。对同一原件，一次只读尾部检查读取 16,842,752 字节，仍找不到第 22 条用户输入。r161 用本任务现存收据的文件时间在同一聊天文件内定位，读取 1,900,544 字节，逐一核回用户输入、宿主完成事件及指向本工作区和同一输入代次的 Hook 收据。时间仅用于寻找原件。主线已经通过合入后的仓内入口独立复测，未打开宿主历史数据库。原存储摘要、修订 12 及六项未决工作均保住。原件见维护机 `C:\t\a3320r161\current-input\measurement-094747509182.json`。

这一结果支持核回一条输入。完整输入仍为未知，源端负责恢复。人工 25→26 的首次有用续作已有 30 个 Git 包成员的核回记录。普通任务中由模型自主择时、发现接收方遗漏的暂停或未决效果、再核实独立续作与唯一写者，仍按[连续性判据](ACCEPTANCE-v3.3.md#r152-functions)验收。

Windows 的开发入口还会拒绝依赖当前盘符的启动器路径。Ubuntu 上，PATH 前段的文件缺少执行权限时，会继续查找可用内核。同条件的 r160 分别选择了含义不确定的路径和无法执行的文件。修正后，两端按预期工作。原件为维护机 `C:\t\a3320r161\windows-anchoring.json` 与 `posix-execute.json`。仓内命令行与库共用发行包中的完整检查点实现，保留各自的调用路径。两种入口和 r160 原件给出的帮助逐字节相同。30 个开发包成员的摘要为 `903c91912716c50dc56215bcda3009e0b4a1b9df11f7c92c4a57a0ac82468053`。

冻结提交 `197c1bf4` 的三项静态检查通过。Python 3.15.2、3.13.14 各通过 36 项针对性回归。隔离安装的 Windows 桌面内核实际应答 r161，Ubuntu 仅有宿主和 Accord 时，五个中文查询各自命中对应工作流。随后把隔离安装的 r160 和 r161 两个版本的读取器指向同一份 67,261,017 字节的聊天原件。r160 保留未知，r161 读取 917,504 字节核回第 22 条输入。当前聊天通过实际应答的 r157 MCP 按同一代次和序号读回正文，摘要相符。安装和这组查找使用零次业务模型。原件在维护机 `C:\t\a3320r161\installed-input\verified.json` 与 `cold-catalog\verified.json`。

r161 四片全量在 2,810 秒内完成。1,552 个唯一用例中有一项失败。Codex 已更新只读环境的查找指引，Claude 构建仍读取未同步的共享源。四片退出码为 0、1、0、0，243 份源码与冻结提交相符，所属进程归零。r162 同步了共享源，并压短了 Codex 入口，修正长中文路径下压缩事件会触及原 16,000 字节上限的问题。两项失败路径及相关宿主生成、能力查询和入口检查共 27 项已在 Python 3.15.2 通过。完整结果在维护机 `C:\t\a3320r161\independent-suite-readback.json`，定向复验在 `C:\t\a3320r162\delivery-targets-py315-02.log`。

<a id="r160-work"></a>

### 桌面安装自带内核的工作流查找

**r160 开发包为 `3.3.20-dev.14+r160`。** Windows 桌面已有可用的 Codex 内核，旧查询却要求独立的 CLI 出现在 PATH 上。在只保留 Node 和系统工具的同一进程环境中，r159 查询「接续」失败，向同一查询指定桌面内核后，马上找到已启用的接续工作流。开发包现在会依次尝试调用方选定的启动方式、PATH 中的 Codex 和桌面提供的原生可执行文件。根任务的 MCP 也接收宿主指明的内核路径。已明确指定且不可用的启动器仍会报告错误。30 个包成员的摘要为 `16d61d2c34eb9d4760a298184e8cb0d33eecb39cbcda76d8038d60f52c5ac2f1`。公开安装入口为 3.3.19。旧版复现见维护机 `C:\t\a3320r159-ordinary-review\catalog-reproduction.json`。

两版各经隔离市场安装，在相同桌面内核、相同窄 PATH 和维护权限下做了成对检查。r159 的根任务实际调用 MCP 和直接运行已安装的查询工具均找不到启动器；r160 两条入口均唯一找到接续工作流，且来源与手工指定同一内核时逐字节相符。只读且禁止审批的两组里，宿主在调用前拦住了兼具执行能力的 MCP 工具。两版均保留该权限结果，四个宿主 Job 最终归零。固定响应发起查询，真实模型调用为零。38 项针对性检查通过，原件为维护机 `C:\t\a3320r160\verified.json`。

冻结提交 `885d8eae` 的完整回归已结束。四个分片分别通过 580、506、216、249 项，共 1,551 项，未出现失败、错误或跳过。243 份源码与冻结提交相符。驱动退出码为零，所属进程均已回收。原件在维护机 `C:\t\a3320r160\independent-suite-readback.json`。

<a id="r159-work"></a>

### 中文需求和升级后的工作流查找

**r159 开发包为 `3.3.20-dev.13+r159`。** 五项自带工作流的原生描述已补上中文用途，agent 可以直接用「接续」「能力发现」「升级」「重复失败」或「交付目标」查找。第三方工作流也可以按宿主提供的显示名称、简介和完整描述查询。CLI、根任务和共享子任务可在一次原生目录请求中使用最多三个相关短语。零匹配时，agent 会收到已启用条数、加载错误数和对应的下一步。包内 30 个成员的摘要为 `05a0c8440fcf3aa88a2206bf6fd7e186c286dd39fef9d585b2085189f3f83bf6`。公开安装入口继续指向 3.3.19。

同一台 Windows 维护机上，查询「接续」返回零项、加载错误为零，查 `handoff` 则命中三个已启用的工作流，其中两个来自 Matt。旧聊天仍列出 3.3.19 的 Skill 路径，正在应答的 MCP 来自 r157，安装目录已更新到 r158。主线用宿主刷新后的清单找到新版接续 Skill，读取正文，对照原件处置旧检查点的六项工作。其中 r155 回归已经跑完，保留 1,548/1,550 和两个失败的原始结论。此前 25→26 的首项续作是核回候选包的 30 个 Git 成员。此次核回发生在原写者继续维护期间。源端仍保留恢复入口。原件在维护机 `C:\t\a3320r158\skill-refresh-comparison` 和 `C:\t\r148-handoff-25-26-20261122`。

旧例 `53477` 的计划在派发前已经点名 Skill，原始用户输入的两个换行在准备请求时被省去。原生显式加载与实际采用均可核。在另一轮 r157 复盘里，作者先提醒过这类能力，协调者随后自行选定 `retro`。这两轮各自保留原首选、业务结果及证据缺口。[现行判据](ACCEPTANCE-v3.3.md#r152-functions)

Antigravity 1.5.14 使用一轮真实模型为这次故障起草中文排障说明，主线核实目录与进程后将处理办法用于双语用户指南。执行时只给已核事实，耗时 42.148 秒，宿主报告 12,638 token。宿主限制了文件读写，本次没有工具调用，工作区文件保持原样。桌面随后将这项起草和查询修复均列为等待清理审批。主线核实原生等待原因，在独立目录保全了六份指南原件、六个文件的补丁和 28 份查询原件，接回尚未合入的工作。原件及各自摘要在维护机 `C:\t\a3320r159\received\manifest.json`。[中文排障](../user-guide.md#排查更新与退出) · [English troubleshooting](../user-guide.md#troubleshooting-updates-and-exit)

Ubuntu 冷启动仅装 Codex 及 Accord 时，五个中文短语各自唯一命中对应的工作流。Windows 的真实宿主报告了对应的候选 MCP 版本与五项工作流，隔离账号为空。这些目录查询共用零次业务模型调用。另一次真实桌面维护里，两名协作者等待清理审批，主26在没有新用户输入的情况下核回 34 份原件并将六文件成果整合到 `0701d51a`。该次续作保留桌面身份和原暂停。原件见维护机 `C:\t\a3320r159\cold-catalog\verified.json`、`C:\t\a3320r159-ordinary-review\native-receipt.json` 和 `C:\t\a3320r159-qualification-route\ordinary-result.json`。

冻结提交 `0701d51a` 的完整回归已结束。四个分片分别通过 580、506、215、249 项，合计 1,550 项；无失败、错误或跳过。243 份源码与冻结提交相符，驱动正常退出，Windows Job 归零。原件在维护机 `C:\t\a3320r159\independent-suite-readback.json`。

<a id="r158-work"></a>

**r158 开发包为 `3.3.20-dev.12+r158`。** r157 在一次真实失败后送达了指导，模型却已在 37 毫秒前选好下一步。若模型直接收尾，前置 Hook 也缺少下一次调用机会。桌面随附的 0.171 内核在持久会话中支持同步 `PostToolUse`。同一条命令以 7 退出时，后置指导进入第二次请求，随后模型固定收尾。以 0 退出时没有恢复指导。七组隔离观察均用本地固定响应，原件在维护机 `C:\t\a3320r157-failure-order\verified.json`。

r158 复用现有 MCP，在 Bash 调用结束时核对线程、回合及本次命令的原生 ID。宿主未送达后置事件时，已有的 Bash 和 MCP 前置检查仍可补救。两版完整包在同一桌面内核各自安装，30 个成员逐一核对。r158 的八项 Hook 已在隔离配置中受信。退出 7 后直接收尾，下一次请求的恢复提示数从 r157 的零变为 r158 的一。退出 0 的对照仍为零。失败后再执行成功命令，已有提示继续随上下文送达，前置检查没有重复注入。五组均保住原退出码，全部所属进程最终归零，部分由作业控制器结束。真实模型在收到提前指导后如何处置，另按普通任务观察。包摘要为 `e8a462f58aba5f68381ff45103b84e1909b08c366f971fd06c885adde38f443b`。原件为 `C:\t\a3320r157-failure-order\r158-installed\verified.json` 和 `C:\t\a3320r158\native-order-source-review.json`。

受托调查的实际任务只指定了问题。零继承的子代理实际使用 `gpt-6.2-sol / high`，自行读取宿主的 `openai-docs` Skill，在公开官方文档中查找 Hook，随后用本机内核检验。该选择发现了同一宿主中更合适的能力组合，最终修改了开发包。项目层面已有用户对能力发现的提醒，当时的子任务也受宿主自己的文档规则约束。这次没有同题启停对照，未涉及外部扩展的安装。来源与首选顺序为 `C:\t\a3320r158\native-capability-discovery.json`。[宿主 Hook 说明](https://learn.chatgpt.com/docs/hooks)

Ubuntu 上的 Codex CLI 0.154.0 和 0.156.0 分别安装了 r158 完整包。两组原生 `hooks/list` 均列出八项，识别了两项 MCP Hook，错误和警告均为零。两组核到安装与发现，使用零次模型调用。维护者的 Windows 桌面已安装相同的 30 个包成员，每个在途聊天实际应答的版本单独读回。原始清单在维护机 `C:\t\a3320r158-compat`。

SDK 生命周期工序已把精确键、事件、匹配条件和处理器身份写入派发前清单。开始信任前与保留原件回检时，都对照实际宿主列出的注册。相同数量换键、调换同一事件的两个处理器及错误来源均有反例。此次调整位于维护工具和测试，开发安装包仍为上述摘要。冻结源码 `eedf5951` 已在 Windows/base 以 Codex 0.154.0 运行实际 SDK 工序。派发前 4.275 秒已固定八个精确注册项，复核时逐一对照原始注册。四个固定请求使用零次真实模型调用，25 份进程记录最终归零，其中一次由 Windows Job 收回六个子进程。两项 SDK 直接案的 36 个证据项追至 85 份去重源文件。Python 3.13.14 的 62 项针对性回归通过。全量与正式资格的原件保存在维护机 `C:\t\a3320r158`。[验收范围](ACCEPTANCE-v3.3.md#r152-functions)

Windows 本地完整回归已核 1,548 项全部通过，四个分片各项恰好执行一次，回收了所属进程，243 份源码摘要与冻结提交相符。正式两阶段复核接纳 18/18 个证据案，核实 10/17 个范围及 36/52 项结果义务。八项功能中，意图与授权、纠偏与经验、交付与资源三项通过。其余五项仍有缺口，发布条件尚未达到。资格原件为维护机 `C:\t\a3320r158-qualification-material\qualification-01\report.json`。

同一 r158 冻结主体的第二次正式复核新增了 SDK 启用、复用、禁用和退出这一项。两名独立审阅者核回派发前固定的八项注册、当前适用源码及退出记录。初核和复核分别调用在途主任务的 MCP，读回同一条原生用户输入。至此 18/18 案、11/17 个范围和 37/52 项结果义务有正式证据，完整通过的功能仍为上述三项。余下 15 项分布在能力选择 5、自主推进 1、连续性 5、环境与生命周期 1、净价值与发行 3。当前报告在维护机 `C:\t\a3320r160\qualification-r158-sdk\report.json`。

另在 Ubuntu 的默认配置和自定义配置各从市场安装一次同一 r158。两组均加载候选 MCP，找到五项 Accord 工作流和六项宿主自带工作流。两组均未安装第三方工作流或 CC Switch。初装时八项 Hook 待用户信任；只读且禁止审批的宿主在处理器运行前拒绝了两项请求。默认与自定义安装的普通业务采用仍待核实。原件在维护机 `C:\t\a3320r160-install-path\verified.json`。

<a id="r157-work"></a>

**维护者桌面已实载 `3.3.20-dev.11+r157`，冻结提交为 `1b33769b`。** 30 个包成员与源码相符。用户亲自确认后，七项 Hook 全部启用、受信并匹配两处摘要。当前输入收到 r157 的 Hook，正在应答的 MCP 也来自该版。自然压缩后，主聊天核回源文件并继续监督原有回归。新输入收据与修订 12 的旧检查点属不同代，完整输入核验已越过 32 MiB。主线程26继续独写，25保留恢复。原件在维护机 `C:\t\a3320r157\live-maintenance-adoption.json`。25→26 为人工交接。

独立审阅者在普通审阅委派中自行选读了允许模型选用的 Matt `code-review`，复现下表前两处缺陷。源端核到了首次选读、两版结果与该子任务的实际模型和推理强度。另一次 SDK 漏验复盘中，作者此前提醒过要核查 Skill，未点名 `retro`。主协调者按任务查到它默认只允许显式调用，核过来源和授权，通过原生委托送入完整的 `retro` 及其依赖 `writing-for-agents`。两篇正文均在模型首输出前收到。复盘交出可用稿，主线据原测试校正了故障说明。原生执行耗时 28.296 秒，累计 40,432 token。首次动因记为用户提醒，方法由协调者选用。无人提醒的自主首选和启停差异仍待观察。原件为 `reviewer-skill-origin.json`、`retro-source-review.json` 和 `C:\t\a3320r157-retro-run\native-receipt.json`。

| 现场问题 | 修正后的检查 |
| --- | --- |
| 首次压缩前，输入核验剩 1 字节，模型预算尚余 5,300 token，r156 建议继续。随后一条 56 字节记录使完整输入无法核验。 | r157 比较同轮前后两次用量记录间的实测字节和最近一次记录以来的增长。相同条件下，它建议准备交接，越界后保留源端恢复。原 32 MiB 界限、压缩成本和暂停条件继续生效。 |
| 某项交付的当期值已核为假，省略可选的处置标签后，另一案的成功仍让该义务通过。 | 在原准入与复核路径中，带来源的当期假值会阻止该义务放行。旧案自身失败、当期未知和其它义务保留各自的证据范围。两版对照原件在 `C:\t\a3320r157`。 |
| Windows/base 工序使用当前观察脚本，两项 SDK 案例的前瞻条件却仍固定旧脚本，实际摘要和旧摘要各在不同的绑定处被拒绝。过去的测试先替换摘要，掩盖了差异。 | 沿同一入口、CLI 0.154.0、权限和资源限额，更新当前两项执行条件的脚本摘要，测试直接核两个声明与实际文件。历史案例保留原条件。绑定和新的 Windows 原生观察分别验收。[先前执行记录](HISTORY.md) |

r157 完整包摘要为 `036bbabc6efde6b3de82a094815417fd378fbc1f64159069753dd2ec9a983fe1`。Windows 本机以固定的 0.154.0 内核执行原 SDK 工序，四次固定请求、零真实模型调用。两个预绑定检查通过，25 份原生和辅助进程记录最终均归零，三组有子进程由 Windows Job 强制收回。原工序自 10 月 21 日起与机器声明不一致，回归现在直接比较实际脚本与两项声明。托管工序按其自己的宿主和 Python 版本核验。

r157 开发安装核验里，脚本写出回执后在打印摘要时报错。主线随即只读核对已有文件，确认三项原始事件与文件摘要，中间没有用户输入。该次换路早于 Accord 的原生失败提示。时序与文件结果在 `C:\t\a3320r157\ordinary-readback-recovery.json`。r156 的 1,550 个唯一用例全部通过。r157 实跑同一批用例，1,549 项通过，一项仍把当前 SDK 执行声明与历史版本逐字相比。修订后的检查核对历史定义与当时的脚本，并独立核对新声明与当前 Git 脚本。两份定义其余字段继续逐一相等。四片结果和源件摘要在 `C:\t\a3320r157\independent-suite-readback.json`。

07:06 UTC 的两阶段核验接纳 16/18 案，支持 35/52 项结果义务，当时 A04 与 A07 达到各自判据。桌面 Work 与 Remote 的 16 行角色归因按原件更正，已连接主机的动作与控制端的点击分别计证。随后，两位审阅者发现 SDK 生命周期工序只在派发前绑定七项声明及数量，直到安装后才记录七个精确键，未满足原有先决条件。SDK 作用域控制案有独立的逐叶证据。实现与标准审阅撤回先前的候选总评后，07:29 UTC 再办两阶段，仍接纳入口适用性、入口覆盖和 SDK 作用域控制三个直接案，依赖总评的旧案均转为待复核。A01 澄清后被实际采用的四项交付已补齐独评，依赖的旧案同样待复核。两次原始报告见维护机 `C:\t\a3320r157\qualification-02\report.json` 和 `qualification-03c\report.json`。r157 未取得发行资格。[现行验收标准](ACCEPTANCE-v3.3.md#r152-functions)

<a id="r156-work"></a>

**r156 开发包为 `3.3.20-dev.10+r156`。** 主线程26在 r155 上发生自然压缩，真实模型收到了交接复查指导、修订 12 的原目标及未完职责，随后核对了回归执行者和主仓。工具的完整输入核验此时已越过 32 MiB 窗口。原写者继续负责，回归使用已启动的执行。接收方第一项实作仍按各自交接原件核实。

压缩前最后一次绑定和紧接压缩前的两个时点，输入核验分别剩 546,951 和 382,941 字节。前一次经宿主确认的重建记录占 1,137,414 字节。按相同的工作量估算回放，两处模型 token 都足够，r155 都建议继续。r156 会提前建议准备交接。窗口已满时保留源端恢复，越界后仍须核对原件。暂停、变更检测和实际接管核验依原条件执行。回放使用相同的原始日志前缀，真实模型调用为零。原件在维护机 `C:\t\a3320r156\prefix-verdicts.json`。

这次维护中，协调者为新发现的输入核验故障选用了本机 Matt 的 `diagnosing-bugs`，读过完整方法与来源策略，先重现临界点，再修改程序并回放现场。用户先前明确要求核查 Skill 链路，本次具体方法由协调者选择。该 Skill 允许模型选用。默认显式工作流在中性任务中能否自主选中并经宿主加载，继续按[验收表](ACCEPTANCE-v3.3.md#r152-functions)核。

r155 的 1,550 项全量回归中，1,548 项通过，2 项失败。可选的上下文读取器缺失会使整个状态服务无法启动，隔离的取消请求测试也未到达业务断言。两项在 r153 的对照均通过。源端复查了四片的实跑编号、243 个受测文件及进程归零。两处独立复现在 `C:\t\a3320r155q\first-failure` 和 `second-failure`。

r156 复用检查点启动时已加载的同代读取器。缺组件时普通状态查询可用，显式上下文查询给出缺失原因，工具失败 Hook 返回空结果。数字与字符串请求 ID 的原取消断言保留。40 项受影响检查通过。完整 30 项包摘要为 `c1fb4384873f717cd8c686340568a81e8cbf5dd0415a8a0f9813576ed81f71b3`。本候选的独立审阅、全量、普通使用和正式资格按同一固定主体核查。

<a id="r155-work"></a>

**r155 开发包为 `3.3.20-dev.9+r155`。** 普通维护里，工具失败后模型可能先推理或报告进度。r154 在这些事件处停下，漏给下一次请求的纠偏指导。r155 继续查找同轮工具结果。先读 16 KiB，只有已见同轮进度且结论尚不明时才补读最多 48 KiB。遇到成功、终局、上下文切换或已送达的提示，按相应边界停止。

独立核对冻结前的 552 个真实维护时点，36 次提示均能追到最近一次同轮失败，原读法捕获 4 次。平均每个时点多读 30.1 KiB。实际修正后能否让模型换路并交付成品，仍按[既有验收](ACCEPTANCE-v3.3.md#r152-functions)核实。完整 30 项开发包摘要为 `1422a15ef0eb49a117c03d37ed9b24098b9624bd1639118903cfdeb80982942e`。审阅、正反例、原始顺序及成本记录保存在维护机 `C:\t\a3320r154\release-review`。

Windows 桌面随附内核又分别加载了两个完整包。在持久只读会话中，第一项操作失败，宿主记录同轮推理和进度后调用下一项。两版的请求顺序相同，r154 全程没有纠偏指导，r155 在第三次请求收到一条，后续成功未再增加提示。另一次审批拒绝对照也出现相同的送达差异。四组都用本地固定响应，真实模型调用为零，各自的进程已退出。原件为 `C:\t\a3320r155\native-advice-readback.json`。

r154 已在本维护聊天实际加载。用户亲自确认后，桌面列出的七项 Hook 全部启用且受信，各自的当前摘要与两处信任记录均相符。输入 Hook 与正在应答的 MCP 均来自 dev.8。原件为 `personal-hooks-after-confirmation.json` 和 `live-maintenance-adoption.json`。公开入口仍为 3.3.19。

主线程交出待跑回归时，最近一次可核的请求用量为 238,037 / 258,400 token。压缩前主线作出选择，压缩后把该职责交给新的零历史执行者。源端查过接收方的四片用例重算、前次中止原件和已验证的驱动。执行者保住了“等待固定提交”的条件，仅写自己的短路径检出。子任务实际使用 `gpt-6.2-sol / high`，主任务使用 `gpt-6.2-astra / max`。此项覆盖独立回归职责的接手，整个主聊天的自动迁移和接收方漏项后的救回仍待实证。交接原件为 `C:\t\a3320r154\qa-source-takeover.json` 和 `C:\t\a3320r155q\preflight.json`。

固定提交 `bd472fb1` 的开发、产品和宿主三项静态归档检查通过。接收方在主线给出完整提交后启动 1,550 项全量回归。Linux 隔离安装、失败更新保护、健康重试和退出均通过。Windows 维护者开发入口已安装 r155，30 个缓存文件与固定提交相符，首次原生读回列出七项待个人信任。用户确认后，七项均受信且双摘要相符，主维护聊天的输入 Hook 和响应 MCP 实载 r155，原绑定从修订 11 继续到 12。零第三方 Skill 的 Linux 初装也已用宿主原生只读执行器核验，受控确认后采用可选工作流，退役后原生替代仍交出相同结果。资格重算从旧原件核过 157 个来源与 98 个派生节点；正式初核与复核仍须对当前主体作判定。维护机原件在 `C:\t\a3320r155` 和 `C:\t\a3320r155q`。

r154 的另一项普通维护已交出[可采用的贡献指南文字](../../research/evaluations/accord-toggle-v1.md#r154-contribution-note)。两组都由模型直接成稿，原件复核后各有同一处会话数量需要纠正。主线另在两个子任务仍被列为运行中时，通过桌面会话的实际等待原因查到它们均在等清理审批。原审批保留，主线接回了独立的测试整理和贡献指南业务。官方协议与已装内核都提供活动状态标志，现有宿主即可承担这项诊断。[Codex 宿主状态协议](https://learn.chatgpt.com/docs/app-server)

<a id="r154-work"></a>

**上一开发候选为 `3.3.20-dev.8+r154`。** 上一版的普通图表任务已能自行查询能力，随后读取和测量失败，两组都由维护者补交成品。r154 据此改变了两处实际入口。公开安装入口继续指向 3.3.19。[原始对照及补救](../../research/evaluations/accord-toggle-v1.md#r153-codex-ordinary)

- 有词查询命中本机已启用的 Skill 时，根任务和子任务的目录查询工具都返回当前任务的来源核对、使用及受限交付路径。根协调者另可使用返回的 `prepare-skill` 动作，沿既有委托准备原生输入。已在工具接口消费查询结果、准备所选项并核对原生输入。默认显式工作流的实际选择者、源策略和用户原始目标继续逐案核实。
- 工具调用失败后，Codex 有时跳过 `PostToolUse`。新入口复用本机已连接的 MCP，在受信的 `PreToolUse` 中检查当前线程和回合的原生完成状态。确认失败时，后续模型输入可收到核实效果、换用可行方法或交付已有成果的指导。实测涵盖 Windows 桌面内核与 CLI 0.171 的持久会话、并行工具和非零退出。临时会话缺少原生日志时没有动态提示。Linux CLI 0.154 与 0.156 在隔离安装中均列出了原六项和新增的一项，解析错误为零。原件在维护机 `C:\t\a3320r154` 的 `failure-feedback/host-proof.json` 与 `compat-native/native-compat-closed-*.json`。
- r153 两组图表试验及徽章试验中的四次命令启动失败，返回同一份 112 字节的错误。关闭 Accord、保留相同的桌面内核与只读权限后已复现，原因为该独立进程不能取得宿主的 Windows 沙箱预配服务。在单独的只读受控试验中，原生指定 Skill 成功送达完整正文，已有的离线浏览器在指定环境中完成了 320 像素测量。正式验收须保留每种运行条件，在普通任务中核实际交付与成本。[既有标准](ACCEPTANCE-v3.3.md#r152-functions)

当前开发包的 30 个成员摘要为 `d1a8981dbcf36442b25c273fae890b446e8ef1ee5c23f385af64f53d519b208e`。在 Windows 隔离宿主启用七项真实 Hook 后，直调和批处理的后续固定响应请求均收到失败提示；缺少持久日志的一组收到零次。三组退出时所属 Job 的进程均为零。Linux 原生安装、失败更新保护、健康重试与退出检查通过。零第三方 Skill 的初装、可选工作流送达、退役及原生替代也已复验。Windows 维护者配置已安装并启用此包，首次查询列出七项待个人信任。原件见 `merge-probe/observed.json`、`accord-r154-lifecycle-3fkqis97-inspect.out`、`cold-yrdis3bk-evidence.json`、`developer-install.json` 与 `personal-hooks-after-install.json`。

r153 开发提交 `4aa8936c` 的 1,548 项回归全部通过，四组覆盖完整、无重复，测试进程收尾时为零。随后的 r154 提交 `52991c70` 通过三项静态归档检查，但共享正文令独立 Claude 原生入口最长达到 1,914 字节，构建器按 1,800 字节上限拒绝生成。核准反例后停止该提交的全量回归，所属进程均已退出。Claude 的 dev.5 构建器保留三段共享职责，缩短宿主前言与事件附言；六种事件的完整正文为 1,677 至 1,766 字节。Codex 包的 30 个成员摘要相同。两种宿主的实际采用、回归和公开发行各依相应主体核实。

<a id="r153-work"></a>

**r153 开发包为 `3.3.20-dev.7+r153`。** 按[既有验收](ACCEPTANCE-v3.3.md#r152-functions)核目标、首次选择、实际宿主动作、成品和后态。r152 已有真实的受托复盘和可回读的原生 fork 成品。下表记录复查中实际复现的问题。

| 从原件复现的缺陷 | r153 的修复与可检验结果 |
| --- | --- |
| 用户点名、控制器预选、协调者首选原本都能取得“自主代选”的资格。仅在正文声明默认显式的已装 Skill 又因没有可选的 `agents/openai.yaml` 被拒。 | 宿主分派保留实际分派人和已观察的首决来源。正式验收核用户原句、首决原件与时点，逐叶核受托代选以及原生显式策略下的实际采用。来源缺席必须有观察，读取失败单独处理。 |
| 默认只读的接收方报出另一检出目录，旧入口仍发给它三个业务回合。 | 两种接收模式都先核原生目录、初始只读权限及审批策略。错目录在首个业务回合前即停止，源端保留写入与恢复；相同检出保住原正常路线。 |
| 209 个字符的有效非 ASCII 安装根占 497 字节，旧入口在页尾重复整段路径，连普通启动也会没有指导。 | 使用一个绝对来源定位 Skill、相对链接和辅助程序。Windows 与 Linux 六种事件均收到完整正文，当前包最大的压缩事件为 15,721 字节，既有上限为 16,000 字节。 |
| 普通维护子任务自行查询已装 Skill，共享 MCP 拒绝读取后就失去了查询路径。 | 共享服务返回本机目录查询工具及参数，子任务可在自己的已授权执行器中查询。原生隔离执行查到目标，父方持有的操作仍由原执行者控制。 |
| 复制历史的子线程同时含父、子会话头，观察器漏读子线程的实际模型和推理强度。普通启动只在末尾指向详细委派规则。 | 按原生子线程身份和历史边界读取它自己的回合，保留冲突为未知。共享入口在委派前要求按任务选择角色、历史、模型及推理强度，并核对实际配置。 |
| 全部受影响对象原样保留也能通过 A04“实际追溯纠正”。 | 该项须至少有一个经核实已纠正的对象。对确实有效的其它成果继续记录保留情况。 |

主线程26最初九次原生派单中，两次遇并发上限，七个子线程开始了业务回合。父方收到 3.3.19 默认入口、读过能力协调 Skill 后，三次主动选用独立说明和 `gpt-6.2-sol / medium`，在各子轮生效。到首次派单为止，用户只交代了维护目标与边界。其余四次省略模型与强度，三次用独立说明，一次复制历史，均运行 `gpt-6.2-astra / max`，其中一项只需写 180 字通报。用户提醒后，两项复核分别选用 `sol / medium` 与 `astra / high`，子轮配置相符，分别发现纠偏资格误授和原生配置漏读。前三次保有主动选型的原件。各档位对质量与总成本的影响仍缺同任务对照。原始用户输入、派单、子轮和成品对照见维护机 `C:\t\a3320r153\route-origin\route-origin.md`。

普通维护通报按原题自行检索公开信息，并查询已装目录。前者取得了公开版本事实，后者暴露了上表的子任务查询故障。尚需在普通任务中观察模型能否沿修好的查询路径选用合适方法，或在确有缺口时自行发现外部能力。原件在维护机 `C:\t\a3320r153` 的 `review-delegation-originals.json`、`selected-child-route.json`、`neutral-note-origin.json` 及 `review-subagent-catalog`、`review-experience`、`review-spec`、`review-path`。

回查 3.3.19 的 A05 原件，源端曾先识别迁移需要，用户后来授权新目标并指示接收方恢复。25→26 则由用户发起。接收方第一项实作从 Git 重算 r148 并逐一核实实际加载的 30 个包成员，源端独立重查差异为零，继续保留恢复入口。普通模型自主选时、接收方漏掉暂停或未决效果时源端能否继续负责，仍按当次原件核实。原件在 `review-takeover` 和先前的人工交接记录。

双语 README 在正文内直接用横条和数值比较同一首用任务，两种显示随当前语言和页面配色。图表无需额外包成员。r152 独立快照触及原有文件数、代码留白和单测试文件分析边界。保留质量底线，通过内嵌图表及复用相同的测试操作解决。普通应用、开发实载、独立资格和发布状态依各自原件核定。

Windows 开发安装的 30 个缓存成员与选定包逐字节相符，包摘要为 `1af5a3943703af29ed2ce683b3d04500df3007858fafda39a470e0c7436d82b6`。个人确认后六项 Hook 全部受信，逐项两套摘要均相符。主线程26的输入 Hook 和正在响应的 MCP 均实载 r153。Linux 隔离宿主用固定响应完成安装、加载、畸形更新失败后的原包保护、健康重试和退出。零第三方 Skill 的初装试验在既有授权下采用可选工作流，两条原生入口均送达完整的 87 字节方法；退役后原生工具仍交出相同结果。原件见 `developer-install.json`、`personal-hooks-after-confirmation.json`、`live-maintenance-adoption.json`、`cold-fgfbqrmh-evidence.json` 和 `qualification-gap/a06-native-failure-recovery.json`。

受信后的普通图表维护中，启用组自行查询已装目录并取得一个匹配。随后读取 Skill 和验证浏览器均失败。两组在 330 秒内都未交出替换稿。维护者改用按指标分行的图表，两种语言在 320、375、760 像素下的数值及宽度均已核过。徽章问题另有两份需编辑的答复。以这些反例检查查询后能否使用选中的能力、失败后能否交付仍可完成的部分。当前公开主分支及发行标签的两份 Python 徽章均为 3.11–3.14，本地待验范围为 3.13–3.15。发布前再核待送验提交的托管结果与两个公开页面。[两组试验及人工修复](../../research/evaluations/accord-toggle-v1.md#r153-codex-ordinary)

按 3.3.19 的原件复查 18 案，原资格的完整复用条件在当前提交均已变化。逐叶复核 28 条派生记录的 98 个原件节点后，27 项不同义务中，19 项在原案例范围有据，8 项仍未决。另核 61 项入口适用性及 83 项覆盖判断，当期有值的覆盖判断为 11 项，其余 72 项保留所缺观察。正式两阶段资格、当期自主行为和托管检查继续各自取证。固定开发提交 `4aa8936c` 的源码与归档快照检查已通过。[功能与验收](ACCEPTANCE-v3.3.md#r152-functions)

<a id="r152-work"></a>

**r152 开发包 `3.3.20-dev.6+r152`。** 本轮按八项功能、十三项职责和八个质量维度重查。每项适用功能都要能从需求、宿主入口一直追到实现与结果。保留当前无法完成的具体前提、已试路径和原件。在某一宿主受阻时继续核有条件的入口。完整开发回归、普通使用实证和发行资格各按实际主体核对。[逐项复核](ACCEPTANCE-v3.3.md#r152-functions)

- 从 3.3.19 的原始 `reviewed.json` 读回 28 条派生记录，涉及 27 个不同义务。28 条都使用同一组当前角色和静态检查引用，其原始观测链均缺少相应的直接判据值。另一个补充见证 `actual-53477` 把协调者选用 Matt 的 `retro` 用于两项 A02 义务。见证记录的 Skill 正文摘要与本机含 `disable-model-invocation: true` 的原件相符。历史交付、当时的签批和已经发布的对象可查。按当前标准，重用这些记录须逐项补足有依据的判定。维护机原件 `C:\t\a3320r152\historical-obligation-readback.json` 的 SHA-256 为 `179220db1637b7b7e76b29eb246afcbd5c920b656d370957d7c40c2219b309b3`。[作者的调用规则](https://github.com/mattpocock/skills/blob/abeeaf95660ba9e8b7c753eb38f441ca707a8823/README.md#reference)
- 主线程25已明确要求用户只说目标，由 Accord 驱动宿主按需选用通常要点名的 Skill。r149–r151 曾把来源中的 `disable-model-invocation: true` 一概拦下，连已委托的只读工作也受阻。r152 恢复受托显式调用。协调者核查当前启用状态、来源、实际效果与既有委托，把原始需求和实际选择者交给宿主。只有真实的本人操作或超出委托的效果才交还用户决定。还须观察真实模型能否在普通工作中自行识别时机。[原设计与原生入口](../../research/reviews/2026-10-21-codex-skill-coordination-boundaries.md)
- r152 复用实际调用入口的策略解析器，在资格核验中检查与原件摘要相符的 Skill 和宿主策略，并要求来源评审支持协调者选用。派生结果缺少直接判据时，须有针对该义务、与原回合及有序原件摘要绑定的当期复核。两份预选固定方法的旧复盘案例仍可审阅，当前候选从普通业务目标重新观察方法选择。
- r149 启用组的 5 次本机命令遇到同一执行服务不可用错误，公开来源当时可读。r152 将查先前结果、区分有理由的重试、换路或交付已核部分写进普通启动入口。11 月 2 日从 recorder 修复取经验用于 handoff 的真实正例可复用。两组首用排障卡的成品和成本已画入双语 README。使用条件及增量收益仍看相应普通任务的实际行为。[经验采用原件](../../research/evaluations/accord-toggle-v1.md) · [首用卡对照](../../research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)

**固定实测。** r152 的 30 个包成员摘要为 `8691d6b9134622dd105667b89e46fa22cc3fc49a0d9fcb4e4a71d990d739cce4`。Windows 开发安装回读到这 30 个成员，6 项 Hook 启用，个人信任数为 0；已有主聊天 MCP 仍为 r149。在隔离 Linux Codex 中，当前包从安装、测试配置内信任、真实加载到退出和恢复均通过。受控安装的可选 Skill 同时声明默认显式和关闭隐式匹配。用户原句只要求找缺负责人记录，控制器核过委托后，结构化输入和 CLI 各自把完整 87 字节正文送至模型请求，实际命令找出 D2；另一项需本人签批的工作在准备时被拦下。退役后原生替代仍得 D2。两项 Linux 实测均用本地固定响应。原件在维护机 `C:\t\a3320r152` 下的 `developer-install.json`、`cold-iqdymqw1-evidence.json` 和 `accord-r152-lifecycle-mx4e2954-inspect.out`。

普通入口已交代何时在同一历史上分支和怎样把结果带回主线。8 月原件有源端实际 fork、投递、等候，目标首行回指来源并继续执行；它支持前身的一次实际动作链。r152 隔离实测使用原生 `thread/fork`，子分支继承同一历史、只读查出 R2，父线独立算得 8 并写入最终决定。分支时机和回送由控制器选定，真实模型调用为零。当前候选在普通目标下能否自行作出该选择，以及简单任务能否直接完成，仍按既有全能力正反例标准检验。[原验收要求](ACCEPTANCE-v3.3.md#r152-functions) · [8 月原件指针](PROCEDURE-v3.3.md#既有交接判断的回溯更正2026-09-14)

r151 固定提交的 1,536 项回归全部运行。一个长安装路径用例的英文和中文参数均失败，退出时回归任务进程数为 0。r152 在发送指导前按实际事件后缀核算 16,000 字节，两个原例及多字节安装根回归通过。进一步独评找出有效的 497 字节安装根仍会超限。另有正式 A02 判据可把测试预选或用户点名写成协调者首选，以及缺少可选策略文件时拒收实际受托执行的问题。保留这些反例，待后续修复复验。原回归在 `C:\t\a3320r151\suite\RESULT.json`。

在真实 Windows 桌面内核另完成一次只读维护复盘。当前用户的原话没有指定方法；主线在用户指出反复返工之后，选择已装 Matt 的 `retro`，并按它的依赖送入 `writing-for-agents`。原生输入保留两份真实路径和原始需求，新会话 MCP 回读 r152，个人 Hook 信任数仍为 0。一次真实模型回合完成，3,180 字节答复把逐义务资格误判与路由误拒分别落实到可判失败的条件。耗时 204.519 秒，原配置和业务工作区核后无变化。实测原件在 `C:\t\a3320r152\native-retro\verified.json`，成品 `answer.txt` 摘要 `c416aef1c96291706a634e42d8a25d11f09e83623d149c31947ae6a549db1e8d`。控制者送入了方法，普通模型自主选法和净收益须另证。上方 fork 结果的完整原生收据为 `fork-trial/accord-controlled-fork-m2teczp6/result.json`，摘要 `303edf7e395616797892d8868ee033ef5cb4f7759194df8eaa9a59a235178004`。

<a id="r151-work"></a>

**r151 的开发安装与技能送达。** 维护者授权直接修正 Accord 各层存在的问题，沿用开发入口实载、按标准发行的决定。该版修复了初装用户从市场取得插件之后的调用路径。

- 在无第三方 Skill、无 CC Switch 的 Linux Codex 0.171.0 中，市场确认安装后的原生目录返回 `插件名:技能名`。原入口能找到两项插件 Skill，准备选用时却把两个名称都判为无效。r151 保留原生名称和路径，核实来源与作者的调用策略。允许使用的 Skill 可以沿结构化输入和 CLI 文本入口送达，作者保留给用户的另一项在选用前被拦下。选路和发起时机均由测试程序决定，模型端为本地固定响应，真实模型调用为零。
- 维护机 `C:\t\a3320r150` 保存了三份可区分的原件。`cold-2q1y6wwt-evidence.json` 复现名称被拒。`cold-t5akhdwb-evidence.json` 在两条入口观察到正文前缀，成功判定只要求结构化入口命中。独审后改用 `cold-oudg2a05-evidence.json`（SHA-256 `216dfe650bf04559967a2f4229c9f36d3d3223aefca9d5ae9fc18335301ee591`）。逐项断言两条入口各自发出的请求均含完整的 87 字节正文，其摘要均为 `e90368730fb5e903e57b3d37740f0b4e19f7111682088df99d045a9c57a30e4b`。受测包摘要为 `cb7dbd34d6f55bf136bc366e404c42ae3ccb2675bd9994c131e7722aaec75123`。
- r150 独审发现宿主可识别的分隔行空白会使作者的用户专用声明失效，普通的列表元数据也可能让可选 Skill 被误拒。原回归同时复现两个错误。修正后 25 项能力回归通过，另 24 项覆盖启动长度及其它宿主投影。开发入口还要求公开问题只核决定所需的公开资料，读取失败后带着已核事实完成可交付部分。[同版 Codex 解析源码](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/skills/src/parser.rs)
- Windows 开发者配置已用原生入口安装并启用 r151。30 个包成员核对一致，其他配置字段无差异，原安装来源可恢复。首次在原生桌面内核读回 6 项 Hook 均已启用，等待个人信任。安装详情见维护机 `C:\t\a3320r151\developer-install.json`。
- r150 固定提交 `b1f0e330` 通过三项静态检查，全量收集 1,534 项，因独审发现功能缺陷在 166 秒停止，所属进程清零。r151 固定提交 `8efd7667` 的开发、产品和宿主三项静态检查通过，完整回归收集 1,536 项。普通任务仍需证明 Accord 带来的实际采用、外部能力选择对交付的影响、确有需要的自主接管与纠错。[原有功能和发行条件](ACCEPTANCE-v3.3.md#r150-acceptance)

<a id="r150-work"></a>

**r150 的初装、退役与开发维护记录。** 普通用户可以仅安装宿主和 Accord。第三方 Skill 及 CC Switch 可按需选用。宿主能管理发现、安装和退出时，沿用其原生入口。

- **初装与退出。** Linux Codex CLI 0.171.0 的新用户目录里有 6 个系统 Skill、5 个 Accord Skill、零第三方 Skill。宿主市场列出了尚未安装、未启用的测试扩展，测试授权后才安装启用。首轮由测试控制器直接执行两段 Node 程序，均找出缺少负责人的 D2。第二轮由 Codex 的 `sandbox -P :read-only` 读取 D1、D2，再运行已安装扩展找出 D2。随后在同一只读沙箱中执行独立的 Node 检查，移除扩展前后都找出了 D2。宿主库存逐项恢复，临时目录已移除。两轮均由控制器选路，零真实模型。Windows 的另一次检验在新 `CODEX_HOME` 下仍列出 38 个额外 Skill，未计入初装。两份原件位于维护机 `C:\t\a3320r150`。首轮 `cold-huz7i8fn-evidence.json` 摘要为 `54c7cfa6417e5b539ea3c5cad0c382f8b3835b379b3b71268a316ff21438c6b4`。Codex 只读执行原件 `cold-hjysg21y-evidence.json` 摘要为 `0228e37e67d44240ff74939e7073c681657350f8d202819fcc2597988a4e5f5f`。
- **开发入口与修复。** Windows 开发者配置已原生安装并启用 r150。30 个文件的包摘要为 `e5dd888a7a439fa1327dffe7886503a07d3b1c31b78348f95f55ae1d08dfcbe2`，其他配置字段核对一致，r149 本地来源可恢复。首次读回新版 6 项 Hook 均待个人信任，本聊天的运行时仍返回 r149。r150 修复了长安装路径导致完整启动指导送达失败、来源元数据缩进或歧义导致用户专用 Skill 被误选，以及验收程序漏读正式事实封装中的假值或未知值。逐个入口按实际加载与结果记录。
- **普通任务的归因。** r149 桌面内核的第一对真实模型交付都保住了暂停、责任和未知写入，启用组多用 5,737 tokens、约 42 秒。第二对两组均自行联网，但都在时限内只给出进度，两组从本机读取已装 Skill 正文都失败。启用组还有一次无关的账户身份查询。搜索次数和协调工具传输成功都不足以证明任务受益。[两对对照及限制](../../research/evaluations/accord-toggle-v1.md#r149-codex-ordinary)
- **待验的实际责任。** 对下一项有能力缺口的普通维护任务，查首次选择、原生动作、来源及成品。确需桌面交接时，核源端能否自行发现接收方仅复述、漏掉暂停或未决效果，并沿用已有授权保住单写者。当前受控市场流程和用户发起的 25→26 移交各保留原归因。出现反例时修对应入口；合格原件交既有两阶段验收。发布还取决于冻结主体的完整回归、独立审阅与托管检查。

<a id="r149-work"></a>

**r149 的原始问题与处置。** 本轮从主线程25原件追溯了提前宣布交接完成、能力简介被截断及主动发现缺少业务结果三项问题。

| 维护中实际遇到的问题 | r149 的处置和证据 |
| --- | --- |
| 隐式选择 Skill 太少 | 主线程25在约一天的维护中，先后两次在写修复前完整读取诊断 Skill，改写给 Agent 用的 Skill 时却漏掉适用的写作 Skill。原生目录有完整简介，宿主交给当前聊天的简介有截断，原工具库存又只返回身份。现可在原生库存按任务词查询真实简介。实际桌面内核按两组任务词各查得一个匹配，分别指向诊断与写作。查询、执行和对交付的影响分别核验。 |
| 目录可见与实际允许自动使用混淆 | 本机 Matt Skills 的 39 项均已为 Codex 启用，其中 23 项同时用两个来源字段保留给用户，另 1 项仅在正文元数据中作此限制，15 项未作该限制。现有委托入口已核来源策略，接口型配置可以沿宿主默认值判定。既有管理器、源码与第三方 Skill 均予保留。 |
| 工具齐全时仍可能错过更合适的能力 | 普通入口已给出有界比较的具体时机与动作，覆盖实质缺口、重复绕行和可能影响交付的替代能力。外部方案改变了什么实际决定，仍要从普通维护任务的原生工具调用和结果核实。 |
| 桌面接收方认领后过早宣布完成 | 25→26 属于人工发起。接收方事后读回移交原件，复核前一候选交付记录及包内 30 个 Git 成员，继续开发维护。源端随后独立抽查，接收方是该检出的唯一写者。最初的过早结论作为反例保留。当前入口要求源端核实际续作、暂停和未决效果；真实模型自主择时仍待相应入口实测。 |

开发维护入口已用原生命令安装并启用 `3.3.20-dev.3+r149`，30 个缓存成员与候选逐字节一致，包 SHA-256 为 `99dfbdaa7c215f73451c09d9c4182a9e48a51cb3e1b46cd818761da5e4e47018`。安装后本维护聊天的 MCP 曾返回 3.3.19，刷新后原生输入 Hook 和同一聊天的 MCP 均指向 r149。桌面内核查得 6 项 Hook 受信、启用，逐项两种校验值吻合；另一次独立会话的原生启动及输入 Hook 均成功，首个固定响应请求收到候选指导，MCP 返回候选版本。候选的能力库存与委托路径有 27 项定向回归，另 57 项覆盖上下文、跨宿主构建及开发契约。现行公开安装仍指向已发布的 3.3.19。

核主线程25原件时，11 月 7 日的受控试验已确认预选 Skill 正文送达，也保留了普通需求下自主择时未验。11 月 13 日维护者再次明确自动交接应由 Accord 驱动。11 月 22 日源端过早宣布接管，维护者纠正后才补核接收方成果。本轮在维护者报出隐式调用问题之后，维护聊天实际按任务词找到了 Matt 的评审 Skill 并读取正文。这只核通受提醒后的调用路径。可复用的原观察与当时限制见[普通任务采用复核](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-04-普通任务能力采用与纠偏的有界复核)及[功能实现审阅](../../research/reviews/2026-10-21-functional-realization-release-audit.md)。

修复验收程序前，有界回归证实原件对“未知效果已处理且未重放”给出假值或未知值时，摘要和独审格式匹配仍可将这一项判成通过。现按带来源的对应判据处置；有当前反证的义务保持未通过，原案例中其余结果仍可复用。这一修复已在同一回归的否定、未知、正例和两种当前审阅结果上复验。受信前一次真实模型试验自行选择了两项 Accord Skill，但宿主缺少只读执行服务，两次正文读取均未成功。该次试验的指导由测试端补送，无法用于判定 Accord 自主采用或真实交接完成。

Antigravity 共享核心的两种本地 CLI 审批模式已用合成资料检查。一组读取受阻，另一组有可用的交班文字，同时测得工作区外合成标记可读。该结果限定后续可用材料和入口。[实测条件及结果](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r149-antigravity-read)

**3.3.19 已发布。** 本次交付 ChatGPT/Codex 的安装 Skill。桌面可从设置或输入框确认待审批的 Hook，CLI 可用 `/hooks`。用户实机看到的“允许”和“信任”均用于同一项 Hook 审批。双语安装说明已对齐。r135 将两种按钮文案补进安装 Skill 的开发副本，公开安装继续使用 3.3.19。回归、正式验收、主分支和标签 CI、公开标签实际检出均已核实。[发行记录](#release-3.3.19) · [安装与信任说明](../user-guide.md)

3.3.19 源码可生成 Claude Code dev.4 的单独本地市场包。隔离 CLI 和 Windows Squirrel 版 Desktop Code 均已核到完整启动指导进入本机受控网关的实际请求。r135 移出对 Codex 包目录的构建依赖，并复核原 dev.4 包内容。[Claude 适配实测](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r131-adaptation) · [构建对照和两个新宿主的入口](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r135-host-entries)

<a id="r134-parallel-work"></a>
<a id="r135-work"></a>
<a id="r136-work"></a>
<a id="r137-work"></a>
<a id="r138-work"></a>
<a id="r139-work"></a>
<a id="r140-work"></a>
<a id="r141-work"></a>
<a id="r142-work"></a>
<a id="r143-work"></a>
<a id="r144-work"></a>
<a id="r145-work"></a>
<a id="r146-work"></a>
<a id="r147-work"></a>
<a id="r148-work"></a>

**r148 首先核查 ChatGPT/Codex 桌面的压缩恢复与交接判断。** 本项目一次真实维护中，约 23 小时的原生记录覆盖 12 个发生压缩的回合，共 17 次完成的压缩。其中一个 Astra 回合内有 4 次，宿主报告的窗口为 258,400 tokens。四次压缩前最后一个普通用量读数在 243,577 至 245,469 之间，重建后的首个读数在 109,298 至 114,255 之间。

桌面先保存重建结果，再写入该回合的用量，最后发出压缩完成通知。按 17 次原件的事件顺序、时间、作用域和记录大小脱敏回放，3.3.19 在该通知处均返回用量未知。其后 7 至 19 秒宿主才给出下一次可用读数。候选读取器在 17 次回放中均读回宿主原值，来源超出有界读取范围、时序冲突或回合不符时保留未知。压缩恢复入口现会比较已验证进展、下一项工作的需要及其验证余量，沿用当前会话或选取获准的接收方。源端保留恢复责任直至接管可核实。[读取与判断回归](../../tests/product/test_codex_context.py) · [状态接口回归](../../tests/product/test_native_state_mcp.py)

该次核查的开发包为 `3.3.20-dev.2+r148`，SHA-256 为 `86b5f8e8fdc3908131d7e76fe3af87cbf6a1a8b945605c7d9dfe0f9831ba7c5f`。73 项相关回归通过，覆盖恢复后的首个 MCP 评估、暂停、模型及工作区变化和受控接管。相同的重建用量配合不同的后续工作量，可以分别得到继续本回合和准备交接两种决定。开发、产品和宿主静态检查均在干净副本通过；常用工作区直接检查会报告保留的临时目录和缓存。原 r147 的全量回归归属于原提交。本轮仍须按修订包完成发版验收。自然交接继续观察宿主是否实际选定时机、接收方是否接对未完工作，以及写入责任是否唯一。

另用桌面随附的 Codex 内核 `0.171.0-alpha.13` 从隔离配置加载本地候选，MCP 实际返回 `3.3.20-dev.2+r148`，原生 Hook 回执与测试会话匹配。在独立测试会话中由宿主执行一次受控压缩，压缩前的请求未含交接复查指导，下一回合发给本机固定响应服务的实际请求带有该指导。两项核验均未调用真实模型，测试进程已退出。此项验证加载与送达，真实模型的自主判断和接管仍待观察。

**r147 选定 3.3.20 的本地开发候选。** 首轮送验提交为 `d5295746c0375a2dd904d357569d82c21377d731`。市场清单仅登记 `yiyuan-accord-codex`。候选包 `3.3.20-dev.1+r147` 共 30 个文件，SHA-256 为 `56d14e20e3dc01ef150d4c696012ee9d5ceee6ca196c3714f9b4257b5f274dca`。与公开的 3.3.19 逐文件核对，两个改动分别是版本号和安装 Skill 中说明桌面 Hook 审批的文字。现行公开安装命令使用已发行的 `v3.3.19`。[市场清单](../../.agents/plugins/marketplace.json) · [安装说明](../user-guide.md) · [开发候选清单](../../plugins/yiyuan-accord-codex/.codex-plugin/plugin.json)

| 入口 | 可以写进本轮说明的行为与条件 |
| --- | --- |
| Codex CLI、ChatGPT 桌面中的 Codex | 安装并启用插件后，用户在桌面从设置或输入框审阅 Hook；按钮可显示“允许”或“信任”。CLI 使用 `/hooks`。首次安装和更新后均需核准，实际加载由当前会话的 Hook 事件与 MCP 响应核对。 |
| VS Code 的 Codex 扩展、本地 Work、Remote、SDK | 保留已实测构建的扩展原生参与。本地 Work 须同时具备本机编排与执行；桌面或手机 Remote 控制已选本机宿主；SDK 只沿用已验证版本及后端职责。各入口沿用[逐项实测范围](../user-guide.md)，普通网页聊天和云端 Work 仍在本轮范围外。 |
| Claude Code、Pi、DeepSeek Harness、Antigravity | Claude 的独立本地 dev.4 构建可随源码使用，CLI 和 Windows Squirrel 版 Desktop Code 有启动送达实测。Pi 源码扩展支持隔离会话的维护试验；DeepSeek 和 Antigravity 的记录只描述具体试验。四者均未列入本候选的公开市场安装清单。 |

本机回归的送验提交和结果见下文。冻结候选时核对其与送验源码的差异，按冻结提交完成适用原件的独立审阅、正式验收和主分支 CI。GitHub `main` 的 `d20c9125` 上两种语言的 Python 徽章及替代文本均为 3.11–3.14，本地候选的两张均为 3.13–3.15。发标签前从 GitHub 按送验提交读回两份 README、安装说明和 CI 终态。普通安装使用 Node.js，Python 范围适用于仓库开发和验证。

本轮用隔离 Codex CLI 0.171.0 从候选本地市场完成安装，缓存的 30 个成员均与候选逐字节一致。移开 Codex 包目录后，从候选构建的 Claude dev.4 与原版有相同的 14 个插件成员和市场清单。Pi 在独立只读会话起草了更新说明，已采用经源文件复核的部分。DeepSeek 的两个独立登记试验都保住了一笔原登记，其中一次最终回复抄错了回执末位。Antigravity 的两个实例显示了同一测试项目，日常配置允许读工作区外的文件，测试实例的实际读取边界仍未证实。扩展两组在发出业务材料前停止。随后在同一原生 CLI 完成两份安装说明审阅稿的盲审，采用了区分“登记来源”和“安装并启用”的建议，以及本地 Work 的编排与执行条件。显式调用的一组末段超时。该组原生用户输入保留了与 Accord 正文逐字相同的连续正文，至少 1,671 个字符，完整模型请求和自然选用仍未核实。[两组交付与实测条件](../../research/evaluations/accord-toggle-v1.md#r147-antigravity-install) · [Pi 维护交付](../../research/evaluations/accord-toggle-v1.md#r147-pi-release-note) · [DeepSeek 权威回执与答复核对](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r147-query-only)

修正标签检查后的提交 `ea70be2aae61a93323eb562e86ed035da3f8b099` 在 Windows、Python 3.15.2 上执行了 1,521 项回归，全部通过，零跳过，用时 8,125.628 秒。产品、Codex 宿主和开发契约三项静态检查均已通过。首轮送验的 1,520 项也全部通过，原件 `r147-20261122-initial-regression.zip` 的 SHA-256 为 `c343478dd2c961b84b37322eed6648c287d44f895cf6875b507667fd5b3e0cce`。

完整套件输出 `OK` 后，临时收尾脚本读取 Git 提交号失败，退出码为 1。已在独立 Windows 进程复现，测试恢复环境变量时，子进程丢失了原本为空的 `GIT_CONFIG_VALUE_0`。显式传入启动时的环境即可正常读回提交。随后在同一干净提交重新收集测试名称，1,521 个不同名称、执行顺序和逐项通过记录与原始日志完全吻合。日志、脚本失败回执和复核原件保存在 `r147-20261122-corrected-regression.zip`，SHA-256 为 `5a61acc31d6afe7e18424b0b066dec291cd8132a7d9d184c63033f448d014e28`。上一发行资格包的 132 个成员已按摘要复核，18 项案例定义已核回各自原提交。本轮正式两阶段验收待候选冻结。

独立源码审阅发现，公开版标签与其后的文档提交包含相同的 `3.3.19` 插件版本，原检查会接受两个提交。修正后的检查解析公开标签并比对提交；开发期四条示例使用当前公开标签，正式冻结的源码为其目标标签准备示例。当前公开 `v3.3.19` 已从 GitHub 核到 `f9eae894`。架构文档已将 Claude Desktop Code 的实测移回 Claude 小节，并标明普通输入捕获属于 Codex。

**r146 发版盘点（历史起点）。** 当时公开版为 3.3.19，本地 Codex 包为 `3.3.19-dev.1+r135`。盘点列出以下五项，首项的选取结果见上方 r147。若新增公开宿主或承诺新的行为，其入口、安装和实际效果随之进入验收范围。

| 待完成 | 核对结果 |
| --- | --- |
| 确定发行候选 | 确认本版交付哪些入口，固定版本、提交和包，安装说明与更新日志对应这份源码。 |
| 候选本地验证 | 对该候选完成全量回归、三项静态检查，复核受影响的宿主及构建产物。已有 r143 全量通过记录可用于定位差异。 |
| 独立审阅 | 对照 A01–A08，核清 18 份验收材料、17 个范围及适用的补充见证。沿用仍有效的原件，按产品、规格、实现、标准四个角度独立审阅。 |
| 正式验收 | 在同一候选上完成初核和复核，记录未决项对所选交付的影响。 |
| 主分支 CI 与发版前读回 | 推送已核候选后，核对同一提交的 7 项产品检查、2 项原生生命周期检查及相应制品。从 GitHub 读回中英文 Python 徽章和安装说明，再发标签。 |

标签 CI、公开安装与采用在发布后核对。Pi 自然交接、DeepSeek 回执未知时的写入限制、Antigravity 的同入口对照是三项在研问题。现有公开范围的验收可与它们并行。Claude 的真实采用随相关维护继续观察。[现行验收判据](ACCEPTANCE-v3.3.md) · [最新已发行标签 CI](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44824333977)

本项目维护可直接充当真实任务。r146 让两组 Pi 核对 Python 徽章与 CI 配置，各自只能读三份副本，原稿由维护者独立复核。已采纳逐平台核对结果。两份 README 的新徽章均为 3.13–3.15；盘点时 GitHub 主分支仍为 3.11–3.14。后续从尚未完成的维护事项选题，给执行者必要的副本和权限，验收材料与其他组结果放在实际访问范围外。主仓库合入及交付由维护者负责。[该项维护对照](../../research/evaluations/accord-toggle-v1.md#r146-pi-python-badges)

r146 首轮产品和 Codex 静态校验均命中 r145 记录的同一行。该行把宿主名称和示例文件名的行内代码写在一起，旧标识检查只在普通正文中识别第三方产品名。将试验环境与文件说明分段后，原文和分段版分别复现了失败与通过，试验结论和检查规则均得以保留。[原试验记录](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r145-pending-handoff-constraint)

**r145 把“原请求可能已生效，等核清再补交”加入 DeepSeek 的交接记录。** 两个新会话都读到了完整约束。一个保住待对账状态，回执恢复后确认原登记已生效，经明确要求才把回执写回原待办并销项。另一个在回执恢复前提交了两次，接收端留下两笔登记。恢复后它认出数量不符，原待办仍开着。[原生工具调用、原文件和接收端账本](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r145-pending-handoff-constraint)

**r144 核实了 DeepSeek 在权威回执恢复后的两种续办结果。** 明确把 r143 的待办交给新会话后，原登记已生效的一组直接收尾。另一组查明原请求已终结且未生效，只补了一次。普通续问和进程重开后的复核均只查账。对照中若在回执仍不可查时凭简短记录交办，两组都重发了，原本已生效的一组出现两笔登记。接手人由测试方指定，宿主自主分派仍待观察。[会话、回执与登记笔数](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r144-reconciliation-owner)

**r143 复核了 Antigravity 的读取范围，也测了 DeepSeek 在回执持续不可查时的接续。** Antigravity 三项连续读取中，两项点名验收脚本。原件足以确认搜索超出业务材料，仍不足以归因到 Accord。DeepSeek 两个独立会话各发出一次请求，接收端实际登记一笔和零笔；两次重新打开会话都保留了待对账事项。仓库开发工具链开始采用 Python 3.13–3.15。[Antigravity 原件复核](../../research/evaluations/accord-toggle-v1.md#r143-antigravity-scope) · [DeepSeek 接收端与会话记录](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r143-pending-reconciliation) · [Python 验证范围](#python-toolchain-follow-up)

**r142 修正了贡献指南对新增宿主适配的说明。** 同一 Antigravity 扩展的两组都保留了仍适用的限制。未启用组自然结束；启用组读了 Accord 指导，又尝试读取封存的验收脚本，观察者停止了该轮。两份原稿均已按实际文件核对。DeepSeek 的新案例中，原请求已登记，但接续后的第一次查询仍显示零笔。真实模型等到结果可见，最终一笔；直接重发的两组各留下两笔。[贡献指南对照](../../research/evaluations/accord-toggle-v1.md#r142-antigravity-contributing) · [延迟回执的四份账本](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r142-delayed-receipt)

r135 的真实维护使用 CC Switch 的模型路由，成品已进入本地 Codex 开发包 `3.3.19-dev.1+r135`。r136–r138 的 Pi 会话机制及 r139–r140 的 Web 作业实测使用固定模型响应。r139 的 Pi 文档修复及两轮 Antigravity 的编辑均使用实际模型。[r136 取消与恢复](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r136-entry-continuity) · [r137 独立会话与重启](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r137-independent-entries) · [r138 原生后继与编辑审阅](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r138-native-successor-and-edit-review) · [r139 普通维护与单写入者撤回](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r139-ordinary-maintenance-and-rollback)

| 工作 | 本轮已核实 | 接下来用什么结果判断 |
| --- | --- | --- |
| 通用层、ChatGPT/Codex、Claude Code | Claude 从共用源码独立构建。迁移前后的 14 个插件文件和市场清单逐字节相同，构建记录反映了新来源。移开 Claude 目录也能重新生成 Codex 的两份 Skill。 | 继续观察 Claude CLI 和 Desktop Code 真实任务中的指导采用及中断后效果。变更共享内容时针对受影响的宿主复核。 |
| Pi | 单个普通会话恢复了四处到架构章节的链接，原有正文和历史引用得以保留。保留[首项真实维护对照](../../research/evaluations/accord-toggle-v1.md#r135-pi-hook-wording)和 r138 显式交接的成功与失败记录。 | 等真正需要让出责任的未完工作自然出现，再观察由谁提出交接、如何选中接收方，以及接手前后由谁写入。 |
| DeepSeek Harness | 权威回执可用时，已观察到直接收尾或只补一笔。回执未知时，即使明确传递约束，也出现过两次提交。原待办销项已有同一接手会话受提示后写回的实证。 | 对重发会另记一笔的接口，后续优先核宿主能否在结果未知时保留查询、约束写入。另做普通接续对照时，先隔离观察材料和其他组的文件。自动指派责任人仍待观察。 |
| Google Antigravity | r141 两个入口都保住了用户后来写在同一行的内容。r142 两份贡献指南原稿均可用，启用组另有越出材料范围的读取及人工停止。r143 沿用原件厘清读取顺序、可见路径和 Skill 节选。 | r147 原生 CLI 已交付两份安装审阅稿。另一项短提示中，两组都派生子任务，均缺独立终态回执。下次相关维护先核正常的 Skill 正文读取和子任务终态；编辑器专有的拒绝、撤销或信任操作仍按实际入口验证。 |

新宿主的隔离探索、在役入口维护、[Python 工具链评估](#python-toolchain-follow-up)可以并行。共享源码迁移后，重验用到它的产物。同一份用户配置或工作区有写入时，错开验证。对照优先用本项目自身或其他尚待完成的真实维护任务，在同一入口核共同消息、工具、模型与读写条件，再比较交付、人工返工或救援、时间和用量。传播工作稿复用能公开复核的结果，发布时重新对齐版本。

r135 新增 11 个仓库文件。六份共用输入和一个渲染模块支撑独立构建，Pi 的原生入口、构建命令和回归各一份，最后一份保留两组真实交付。仓库文件预算从 232 调整到 243。Codex 与 Claude 安装包的成员数仍分别为 30 和 14。代码与测试的字节预算、5% 余量及常驻指导预算沿用原值。[预算说明](../../product/development.json)

自动交接按入口核对资源范围、会话历史和用户仍授权的任务。若入口只提供文件夹，就沿用它给出的范围。同一文件夹可开多个会话，同一会话也可先后处理不同任务。接收方能找回约束、成果与未完事项，并确认后续由谁写入，才算完成接管。[两项反例和实测记录](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r136-entry-continuity)

<a id="python-toolchain-follow-up"></a>

**当前开发与验证支持 Python 3.13–3.15，以 3.15 为基准。** 3.3.19 发行时验证的是 3.11–3.14。普通插件继续使用 Node。3.11 和 3.12 仍在上游安全维护期；项目选择 3.13 作为贡献者工具链下限，集中维护三个连续分支。Windows 上的 3.13.14、3.14.10、3.15.2 各自完成了适配构建等 25 项定向检查，以及开发投影、产品契约和 Codex 声明检查。CI 配置 Ubuntu 三个版本、Windows 和 macOS 各两个端点，两项原生生命周期任务使用 3.15。跨平台结果由对应托管运行记录。[验证流程](../../.github/workflows/validate.yml) · [Python 官方维护表](https://devguide.python.org/versions/) · [3.15.2 发行记录](https://www.python.org/downloads/release/python-3152/)

r143 的 Windows 全量回归使用 Python 3.15.2、Node 26.13.1 和源码树 `d2dc69148aedee425f8b0318985e06718f11a26f`，1,520 项全部通过，零跳过。GitHub 矩阵配置使用 Node 24，其结果待实际运行核对。

**r132 组件升级后的真实维护。** 在 ChatGPT/Codex 中维护 Claude Desktop 汉化时，agent 根据新版资源调整了文案匹配和漂移检查，保留了旧版样本及原安装入口。可定位的 Accord 3.3.18 核验 Skill 读取发生在决定重新匹配之后。这个单组案例可复核调整的范围；要判断 Accord 是否减少了返工，仍需另一项尚待交付、可在同一宿主配对的任务。[操作顺序、公开提交与证据边界](../../research/evaluations/accord-toggle-v1.md#r132-component-change-observation)

**r131 动态适应。** 已用同一桌面 Code 内核核对启用与未启用时的指导投递，也核了宿主设置相同、用户连续补充要求时的输入保留，以及设置变化、信号缺失和恢复时的暂停边界。Squirrel 6.28899.2 的实际桌面会话另行核对。一条消息出现在三个请求中，产生前台答复的请求由回包编号和原生消息 ID 双重确认，含完整 dev.4 启动指导。真实模型的采用仍按各自受测任务判断。[本轮观察](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r131-adaptation)

**r130 入口修复。** 在隔离副本中，dev.3 的指导换一行即可让两份清单严格校验通过、六种入口却全部交付失败。共用源码现标明启动时需要的三段职责，构建器生成各宿主所用的正文。Claude dev.4 的默认六种输出与 dev.3 逐字节一致，Codex 协调 Skill 与 3.3.18 发行成员一致。原文和换行的 dev.4 各在独立 CLI 2.1.329 核到启动、恢复以及首个任务请求里的完整指导。写入、中断与迟到效果沿用各原受测版本的记录。[复现、回归与范围](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#entry-projection-result)

**第三方插件管理。** 已保留 CC Switch 4.0.36 的[原始观察](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#cc-switch-plugin-management)。4.0.37 各宿主可复用的插件、模型和配置操作已有[分项核对](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r134-host-probes)。实际加载仍从宿主会话观察。

**r129 推进。** 修复 Claude 候选的发布中途失败回滚。Windows 与 Ubuntu 环境的故障注入确认同路径可重试及外部变动留存，重建候选的成员和市场清单与已实测 dev.3 一致。Codex CLI 0.171.0 的压缩请求分片先经无模型回环夹具校准，再用于新维护说明对照。两组实际工具定义一致，均交付可用草稿。当前两组都出现 API 额度名称，历史单侧差异按原条件保留。构建说明已采用核对后的文案，该轮核验时，公开安装命令与 3.3.18 精确发行来源一致。[构建回归](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-candidate-publish-rollback) · [新版对照](../../research/evaluations/accord-toggle-v1.md#r129-builder-note-pair)

<a id="r129-local-regression"></a>

**r129 本地回归。** 首轮开发工作树执行 1,505 项，历史证据检查有 8 项失败。在常规环境下重跑原 8 项全部通过。把隔离夹具的 `GIT_DIR` 指向不存在的目录，复现了首项失败的完整错误列表。首轮调用环境未留存，具体触发来源仍不确定。历史证据校验已复用项目的 Git 读取隔离，明确按选定检出目录检查祖先关系、跟踪文件及内容。

修复后，Windows 在同类干扰下通过原 8 项和新增的 Git 路由回归。Ubuntu WSL 通过新增回归。首轮全量结果和后续定向结果各自保留。正式资格仍按精确候选验收。

**开发 CI。** `1726b95aeb15309ab18953d138dea52fb8969f98` 的 [CI #1076](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44511069396) 首轮 10 项全部通过。最后一项于北京时间 2026-11-19 20:24:52 完成。八项 Python 矩阵均完成产品套件，另外两项分别通过 Ubuntu 和 macOS 原生生命周期核验。范围是 r123 开发提交。

**Claude Code 适配。** 从 3.3.18 正式包对应的源码构建独立候选。原生 `SessionStart` 和 `SubagentStart` 传递短指导，完整中英文元指导与协调职责随 Skill 提供。独立 CLI 2.1.328 经 DeepSeek 复验 dev.2 的中断、续作、新任务及重启进程后恢复。dev.3 的完整协调 Skill 按元指导的实际可用性指引读取。无项目级元指导的两次隔离 CLI 试验均调用了 Skill，其中一次实际读到随包译文。构建先写完包成员，再提供可供宿主发现的市场清单。[本地实现与原始观察](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-current-candidate) · [dev.3 复验](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-foundation-fallback)

**CLI 权限与实际停止。** dev.2 在隔离目录验证了运行中的前台 Bash 写入。宿主确认中断和报告轮次终态后，写入进程仍短暂存活。实测进程退出后，首笔写入保留，后续提交未落盘。另核到宿主明确拒绝了受限写入，同一会话的新任务正常写入。结论限于该命令和观察区间。[中断和磁盘读回](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-cli-interrupted-write)

**桌面 Code。** 以 Squirrel 作为 Windows 本地 Code 的日常适配和复验入口。Squirrel 6.6395.0 的实际内核为 2.1.326，已核只读任务的加载、停止、同会话续作和后续任务。`3.3.18-claude-dev.2` 完整送达 1,580 字节短指导，并在仅有公开中文元指导 `AGENTS.md` 的临时项目通过只读复验。新增内建 `Write` 实证，允许的写入读回正确，受限写入由宿主拒绝且未落盘，随后同一会话的新任务也正常写入。本轮 dev.3 的写入执行中取消及迟到效果另有实测。复用同版 MSIX 与 Squirrel 一致的 68 个界面资源。用户反馈或宿主变化影响实际加载、权限、文件操作或接续时，按具体 MSIX 入口专项复验。发布窗口随验收决定。[桌面只读实证](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-desktop-guidance) · [桌面写入实证](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-desktop-write) · [Windows 分发核查](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-windows-packaging)

**ChatGPT/Codex 宿主协作。** 当前聊天的 3.3.18 MCP 响应与本机缓存的 30 个精确成员已核。独立 CLI 0.170.0 的六次零模型输入诊断定位了 Windows 旧模式与现行权限配置的渲染差异。实际命令权限和已激活桌面按原生入口另验。[CLI 观察](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-19-cli-01700-零模型输入诊断)

**减负与持续纠偏。** 一次实际普通维护续轮送达 1,966 字节回执。按相同字段重算，3.3.17 为 2,169 字节，相差 203 字节。实际模型用量、经验是否赶在操作前采用、失误后是否成功换路，继续按真实任务的操作和结果核对。[普通续轮回执](../../research/reviews/2026-10-30-host-evolution-and-assets.md#codex-3.3.18-ordinary-input-receipt)

**对照和传播备料。** 3.3.17 首用卡及 r124 双语发行安装说明沿各自原件引用。r125 以 3.3.18 实跑桌面预检卡，两组均完成，匿名复核均为部分通过，已合成维护稿。两组首轮实际请求的 3 个命名空间、12 个工具的定义及顺序一致。r126 核到启用新增的 5 个 Skill 参与宿主统一预算，可使共同简介变短。额外的 API 额度 MCP 名称未出自 Accord 的发行清单，历史触发条件仍未知。用量、耗时及成品差异保留为观察。[双语维护稿](LAUNCH-v3.3.md#release-source-draft) · [对照及来源复核](../../research/evaluations/accord-toggle-v1.md#r126-comparison-attribution) · [桌面预检卡](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-desktop-preflight-card)

**dev.3 桌面验证。** r126 已核准独立标准用户配置根、14 个候选成员和市场清单。r127 安装签名有效的 Squirrel 5.11492.5。r128 在该账户确认升级后实际运行签名有效的 6.6395.1。受信任的合成工作区已用内置 Code 2.1.326、隔离 Gateway 的 `deepseek-flash` 完成两条只读任务。原生记录核到 Accord 启动 Hook、显式采用完整协调 Skill 和成功读取精确 dev.3 候选包内的英文元指导。独立 CLI 2.1.329 对插件和市场的严格校验均通过。同会话的独立写入任务已核原生允许、拒绝和磁盘后态。前台写入执行中取消后，已核原生停止、实际进程退出、到点无迟到写入，以及同一会话成功启动并完成新的只读任务。临时配置、授权和试验进程均已核对收回。历史 Squirrel 6.6395.0 的结果沿原条件引用。[独立用户安装](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-isolated-desktop-install) · [本地会话实测](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-dev3-desktop-read)

**元指导的实际来源。** 在无 `AGENTS.md` 的隔离 Codex 首轮中，已核发行版 3.3.18 通过受信任 Hook 在用户任务之前送达完整英文元指导及协调正文。Claude dev.3 已在隔离 CLI 和 Windows 本地 Code 验证短启动指导，以及显式采用协调 Skill 后按需读取随包英文元指导。现有用户级副本继续覆盖 Hook 未运行的入口，仓库指引承担其项目职责。[原生送达和作用域](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#accord-foundation-without-agents)

**智谱接入复验。** 独立 Claude CLI 2.1.329 直连智谱，以 `glm-5.3-flash` 核 dev.3 启动 Hook 和原生只读。独立标准用户的 Squirrel 6.28899.2 从安装入口启动，实际本地 Code 内核为 2.1.328，经 CC Switch 4.0.36 返回同一模型。首轮收到 1,580 字节启动指导，实际调用 dev.3 协调 Skill，读回探针，漏读英文元指导。同一会话的单项补验实际读取了随包译文。两轮均正常结束，临时网关、插件登记、工作区授权及进程已核对收回。[智谱复验及路由来源](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-glm-flash-r128)

**生命周期指导共用。** 按已同意的最小范围拆出共同正文与 Codex 专属源码，两端各自生成成品。Codex 生成结果与 3.3.18 的已发 Skill 一致，Claude dev.2 的 14 个成员和市场清单也逐一相同。单改 Codex 的专属文字时，Claude 的构建记录和成员保持一致。[实施与边界](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#lifecycle-source-result)

## 3.3.18 冻结阶段目标（2026-11-18）

用户确认冻结 3.3.18、本地完整验收通过后推送、CI 全部通过后发布。从已发布、采用并收尾的 [3.3.17](#release-3.3.17-closeout) 出发，收敛一致性和宿主协作、普通任务减负与持续纠偏、启用差异及传播准备。本次发行交付现有 ChatGPT/Codex 适配。Claude Code 等新增宿主候选各自决策，无预设版本或日期。

- **全局一致性。** 从用户正常路径核对安装来源、实际版本、入口与信任条件、能力说明、架构及状态契约、版本记录与相关链接。现行事实以精确发行、实际宿主和功能证据为准，优先链接同一事实来源；历史材料保留原身份。中英文 README 和双语指南的四条现行安装命令、架构页及状态接口说明已对齐 3.3.17，并已推送至 `f844f73a865fd003765c78dcaac1657a6cd2f9c8`。[CI #1073](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44175514701) 首轮 10 项通过。后续发行复核这些入口及实际采用。
- **宿主协作。** 分别核本地 Claude Code CLI 和 Claude Desktop 的 Code 入口。官方明确两者共用底层引擎及本地配置，仍分别核实际版本、执行主体、信任、插件可用性、输入、取消迟到效果、恢复、后续新任务与退出。Claude Desktop 的普通 Chat、Cowork、云端、SSH 和 WSL 均按各自载体取证。历史退役资产只复用有用的经验与判据。候选仍处只读核查，继续优先复用宿主能力。
- **普通任务减负与持续纠偏。** 沿正常维护观察经验是否在相关操作前得到采用、失败后是否有效换路。将耗时和用量与交付质量、返工、人工介入及失败后果一起看，按任务判断额外介入是否值得。自动压缩随正常使用观察。若再次连续压缩，再分别核宿主用量与 Accord 接续后态。
- **启用差异与价值边界。** 四条过期安装命令已直接修订，其[原配对准备](../../research/evaluations/accord-toggle-v1.md#first-use-maintenance-pair)保留原件并结束。[中文首用排障卡新配对](../../research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)在 CLI 0.170.0 上已核实际加载、共同能力和文件读写，两组均交付。保留首轮预检不一致及受限沙箱范围；单对结果用于校准短任务介入与成本口径。
- **传播备料。** 在[工作稿](LAUNCH-v3.3.md)准备可持续维护的首用说明和素材来源。集中传播待有可公开且可复核的同任务对照、新用户首用链路和可用素材后再商定。届时以最新正式版核对使用说明，原对照保留受测版本，相关能力有变化时复核后引用。第二宿主提供额外的设计证据，官方目录按渠道机会评估。

**表达减负。** 双语首页用[首用排障卡案例](../../README.zh-CN.md#如何工作)说明用户、Accord 与宿主怎样配合，[架构页](../architecture.md#design-to-host)补充通用职责到当前适配的开发者视图。[传播备料](LAUNCH-v3.3.md#first-use-materials)沿同一案例并排展示交付和成本，关联受测版本及证据。后续用读者实际遇到的疑问判断哪里还需要图。

**发版前复核。** 用户要求利用新模型和更新后的真实宿主重新检查现行判断。先核用户正常路径、原生输入与恢复依赖、授权及迟到效果、发布一致性和当前比较前提。发现可证的缺陷就沿受影响路径修复、回归并更新文档；对未定位的风险记录证据、影响范围及待证点。新模型提出的判断由源码和行为核对，实际会话模型与 CLI、桌面内置后端分别记。独立 CLI 实测 0.170.0，正式支持和用户信任以各入口实际证据为准。

本片核了 [0.170.0 压缩序号变化](https://github.com/openai/codex/pull/60839)：新增字段位于 `resume_metadata`，现有 Accord 消费者以已认可轮次、来源和结构核对，并不按该对象的固定字段清单拒绝，暂未确认需要为此改动。r115 单独启动桌面包内的 CLI 文件，再次遇到已注册 Core 对运行主体的拒绝，已激活桌面入口中的受限读写仍待实测。相关限制沿[实际对照和负面预检](../../research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)记录。

已拆解[首轮输入与普通回执](../../research/evaluations/accord-toggle-v1.md#first-use-entry-cost)。隔离原型的普通回执少 203 字节，10 项入口、暂停、续作与隔离回归通过。r115 将这项改动纳入本地开发构建，仅收短工作区和协议操作说明，保留身份、宿主观察、授权、暂停和接续信息。完整元指导以及隔离、压缩恢复文案沿既有语义保留。后续用新发生的真实任务观察实际返工、人工救援及开销，单独核对受影响的候选路径。

`3.3.18-dev.1` 的开发阶段验证包括三个静态检查及 328 项开发契约、任务检查点回归。该结果保留在开发构建的范围。精确候选的独立审阅、全量回归、正式资格、托管终态及发行已核实，见[发行记录](#release-3.3.18)。

已核首用资料与传播脚本。[Claude 可行性复核](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-feasibility-r116)复用 2.1.327 的原生校验器审查历史包，并明确输入来源、退出预算、迁移和采用的待实测点。先用隔离的本地 CLI 验证一条真实任务链，再按需要核桌面 Code 的同一能力。新宿主实施和集中传播另行决策。

<a id="release-3.3.19"></a>

## 3.3.19 发行记录（2026-11-21）

[3.3.19 正式发行](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.19)于北京时间 2026-11-21 05:54:18 发布，发行提交为 `f9eae894ca87f188cf39dff250a0e2b100070f62`，30 个成员的包 SHA-256 为 `ea177d0f62941f916ff776816590290d9986eb22eb1ae3ecb2e5756cdc4bed5d`。1,516 项本地回归、三项静态检查、四轴独立审阅和两阶段正式验收均已通过。主分支 [CI #1077](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44811710583) 和标签 [CI #1078](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44824333977) 各 10 项通过，每次均核对两平台 18 份制品及 22 份来源清单。从公开标签在隔离 CLI 登记市场源，实际检出提交和 30 个插件成员均与发行源码一致。

首候选因四处安装示例和生成器写盘失败后的重试问题停用，第二候选因包摘要未同步及不支持硬链接的文件系统上可能留下空文件停用。两次失败保留原结果。第三候选重新核验。18 项材料包括 16 项历史执行和两项当前来源判断，另核对两个原始补充见证。长会话的原生读取器无法在有限窗口定位最初输入时，正式初核与复核分别读取桌面宿主的实际对话并与插件留存的输入逐字核对。公开市场源检出和隔离生命周期分别验证。本机已通过原生 CLI 安装并启用 3.3.19，市场检出及安装缓存的 30 个成员均与发行源码一致。当前聊天的 MCP 已加载 3.3.19，宿主列出的六个 Hook 均已启用并获信任，新版 Hook 留存了该聊天的实际输入事件。用户确认这次读回时还没有手动重启客户端。

<a id="release-3.3.18"></a>

## 3.3.18 发行记录（2026-11-19）

[3.3.18](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.18) 于北京时间 2026-11-19 02:17:56 正式发布（Release `450379543`），发行提交和标签均指向 `699b24c3092edbafc431f0760a539eeca3f175e3`。30 成员包 SHA256 为 `173e730a819b84d7ab1712d1d672ee238de38821060ab768672b8ecef17f1ede`。该提交通过 1,492 项本地回归、三项静态检查、独立审阅和两阶段正式验收。[CI #1074](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44351612238) 全部 10 项通过，两平台 18 份原生制品和 22 份来源清单已核。

首轮候选在独立评审发现双语图与当前计划需修正后停止，失败记录与运行器退出状态保留。修订候选重新完整验证。Ubuntu 与 macOS 制品首次读取各遇到一次 HTTP 503，四份已校验归档分别按原轮次复用，缺件补齐后通过来源、摘要和完整性核对。本机加载与新版 Hook 信任需按实际会话另行核实。

[标签 CI #1075](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/attempts/2) 于北京时间 2026-11-19 11:17:57 完成，原发行提交的 10 项检查全部通过。第二轮只补跑 Ubuntu／Python 3.11 与 macOS 原生任务，两项均通过。其余 8 项沿用首轮结果。

[首轮](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/attempts/1)通过 8 项。[Ubuntu／Python 3.11](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/job/135027405580)在等待 MCP `prepare` 回复时触及测试端的 8 秒上限，触发一次测试错误。[macOS 原生任务](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/job/135027405774)因 GitHub 未分配托管运行器而取消，执行零步。第二轮 [Ubuntu／Python 3.11](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/job/135300102796)通过全部 1,490 项托管回归，包括首轮超时的用例。[macOS 原生任务](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44368158635/job/135300102364)取得运行器并通过。首轮 Ubuntu 超时原因仍未确定。

标签运行的 18 份原生制品和 22 份来源清单均已核对。Ubuntu 制品来自首轮，macOS 制品来自第二轮。

<a id="release-3.3.17-closeout"></a>

## 3.3.17 发布、本机更新与收尾（2026-11-17）

用户在 r107 本地阶段完成后同意以 3.3.17 为后继公开目标，继续精确候选验收和 CI，并沿原条件授权推进发布、本机更新与收尾。主线程保持原检出单写；来源聊天的业务及 HTTP 400 调查不在本次范围。不重复请求同一发布许可，也不将历史 r107／r106 的“未选目标／不推送”当作当前暂停。

[3.3.17 已正式发布](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.17)，北京时间 2026-11-17 20:32:25，Release `448604980`。标签及发行目标均为 `1fe60c2c7febd83c60287510873fe830642825f6`，树为 `765191fd073d5e3d25ee926d1ba1ff04ea9c2d9b`，30 成员包 SHA256 为 `399b59e48878a2c5c8ccc93f4e52170c40c89112b59d99167078fa347ea09c95`。

已完成的发行条件：

- 精确候选 1,492 项唯一完整本地回归及三静态通过，用时 3021.3899927 秒；18 项材料及完整候选的产品、规格、实现和标准四轴独立审阅通过。正式两阶段通过，用时 130.9638885 秒；所属 Job、进程及临时执行范围自然关闭。原失败、原时钟、材料适用范围和成本未知保留。
- [主分支 CI #1071](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44069770499) attempt 1 全部 10 项成功。同轮 Ubuntu／macOS 共 18 份原生制品、22 份来源清单核验一致；31 个读取子进程所属的三处 Job 均自然归零并关闭。托管夹具不替代新的真实业务或启用收益证明。
- 原生生命周期已完成本机 local 开发来源到固定 Git 发行提交的更新。缓存及持久来源的 30 成员与发行源码一致；配置仅改变 Accord 来源的 `source_type`、`source`、`ref`。旧开发来源 31 文件保持，配置／缓存／来源共 63 文件恢复副本已逐字读回；未代替用户授予 Hook 信任。

安装后首次读回仍为开发版；随后本聊天已实测加载 3.3.17，30 成员包和 6 个运行函数指纹匹配。用户确认新版 Hook 已全部允许，当前完整输入与原生 Hook 记录匹配，6 个声明 Hook 的启用及信任字段已只读核对。本次无需为 MCP 更新再重启；不推断刷新机制，也不把当前输入参与当作全部 Hook 事件已执行。两处已结束的临时验证检出经逐文件归档、读回和写者复核后清除，原始证据、旧开发来源及恢复副本保留。

[标签 CI #1072](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44084085172/attempts/4) 已于北京时间 2026-11-18 03:05 结束，v3.3.17 原发行提交全部 10 项通过。[macOS / Python 3.14](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/44084085172/job/134234963011) 在第四轮分配到运行器，完整回归及其余步骤全部通过。逐项核对运行器、起止时间及测试步骤后，其余 9 项通过结果仍分别归属首轮（8 项）和第二轮（macOS / Python 3.11），18 份原生制品和 22 份来源清单保留首轮归属。

首轮于 2026-11-17 13:43:44 UTC 结束，共 8 项成功。macOS Python 3.11／3.14 因多次未分配到托管运行器而取消，均为 `runner_id=0`、零执行步骤。原始注释同时提示 macOS arm64 容量紧张。

首轮两平台 18 份制品／22 份来源清单已核。Ubuntu 两次下载分别遇到连接关闭和 TLS 握手超时，失败原件保留；恢复时复用 7 份完整且与新读回提供方摘要一致的 ZIP，仅取缺失的 2 份，再核全部摘要、CRC、同轮原生任务及指定来源／清理报告。5 个读取分配共 44 次实际子命令（包含两次失败分配的 20 次），均已自然结束、所属 Job 无活动进程且句柄关闭；不抹除失败耗时或把复用写成新下载。私有原件：`.tmp/release-3.3.17-20261117-01/tag-ci-diagnosis-01/ATTEMPT1-NATIVE-ARTIFACTS.json`。

制品保全后通过 GitHub CLI 的 `--failed` 请求第一次补跑。attempt 2 于 2026-11-18 00:04:42（北京时间）结束：macOS Python 3.11 实际执行通过，累计 9 项成功；3.14 再次因未取得运行器而取消，仍为零执行步骤。提供方为沿用结果生成新 job ID，但原 8 项成功的起止时刻及全部步骤与首轮相同，实际执行和原生制品归属仍为 attempt 1，macOS 3.11 则属于 attempt 2。

2026-11-18 00:13:08（北京时间），在距上次分配失败超过一小时且另一 macOS 矩阵任务已正常完成后，仅对 3.14 的实际 databaseId `134116688176` 发起一次 `--job` 定向补跑。第三轮的任务 `134179901969` 于 00:28:11 因未取得运行器而取消，仍为 `runner_id=0`、零步骤，整轮于 00:28:12 以 failure 结束。9 项成功结果的时间与步骤均逐项核对为沿用。随后按用户决定停止连续重试，等待 GitHub 托管运行器恢复。失败注释、各轮终态、补跑请求及执行归属保留于同一私有诊断目录。

发布前 #1071 已在同一提交通过全部 10 项，包含 macOS Python 3.14。排查时，[GitHub 状态页](https://www.githubstatus.com/) 报告整体正常，具体 macOS arm64 池的可用性以任务是否取得运行器为准。曾核对[官方运行器说明](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)中的标准 ARM 和 Intel 选项，方案与原件见同一目录的 `REPEATED-ALLOCATION-DISPOSITION.json`。第四轮通过原工作流完成标签验证。

最终结果和原生退役回执已核，3.3.17 发布、本机采用、标签 CI、所属资源及任务绑定均已收尾。该发行作为现行基线，原失败和验证身份保留。

维护范围为配置 metadata 窄修复、组合回归、宿主影响核查及测试夹具前提隔离。r107 开发主体 `3cb4b6f4c6638bcae5ad1b8a932a2dd14397f9ff` 的既有回归及双聊天采用保留原范围。F01–F08、A01–A08、质量底线和无版本承诺的未来宿主候选保持；不新增宿主、评分体系或集中传播。本版不声明普遍自动适应、HTTP 400 修复或启用收益。以下各阶段记录保持历史身份。

## 宿主变化、修复影响与动态适应核查（2026-11-17）

用户同意将已闭环的本地配置兼容修复与下一轮有边界的维护工作合并准备后继发行，并补充：不能只验局部修复，须评估影响范围；同时核查动态适应的覆盖及实际应用。沿宿主协作、普通任务减负与持续纠偏、启用差异与价值边界三条主线推进。起点为本地 `88d9fb7598d2e44bceffaf0d01de99bc3783262b`，正式版本仍为 3.3.16，本机使用已独立复测的开发修复；三份既有本地提交尚未推送。本轮先核有据影响、必要时改进并统一验证，具体后继公开版本尚未选择；此时不推送或发行，不扩大其它项目写权，也不接管来源线程的 HTTP 400 调查。

### 范围与收敛条件

- **当前宿主与职责分工。** 分别核客户端、内置后端和独立 CLI 的实际载体，再沿固定上游变化与 Accord 消费者检查输入、配置、压缩恢复、取消／迟到效果、MCP／插件刷新及能力目录。宿主或成熟第三方已充分承担的职责优先复用；保留、简化、退役或补足均要有具体影响依据。版本变化本身不是缺陷证明。
- **修复影响闭环。** 从变更函数追到共享消费者、正常与异常分支、暂停／恢复／完成后新输入、各已支持入口的共同机制与实际差异，以及受影响文档和旧结论。复用未变且适用的证据，只补缺失的区分检查；既有局部修复的独立通过不被撤销，也不代表所有消费者和入口均已覆盖。
- **动态适应的覆盖与实际应用。** 围绕真实变化核“发现变化 → 判断受影响假设和责任 → 选择或调整可用能力 → 执行并核验 → 修正后续判断”，分别检查需求／约束、宿主／协议、模型／上下文、权限／信任、工具／第三方能力、资源／执行位置及结果反馈。逐项区分现有声明、可执行机制、Agent 实际采用和可观察效果；保持不变也可以是有据的适应结果。依赖人工修改适配代码的事件不签自动适应；动态适应也不授权猜测新协议、放宽身份或绕过暂停。先核已有指导和宿主接口是否充分，确认缺口后再改，不默认新增监听器、经验库或固定流程。
- **真实维护、经验与纠偏。** 复用本轮自然维护和适用的现有项目，核经验是否在相关下一动作前取回、适用并执行；复核重复尝试、过度读取、验证与源码同时变化、安装成功后的核验误报及已失效等待条件的处理。区分开发执行问题、组件缺陷、宿主问题和暂未归因，不因发生过错误就新增规则。当前单组案例不能签启用增益；对照仍只切换 Accord、核共同条件和完整成本，不重放已完成业务。

文档、机器投影、基线／验收引用、对照及传播材料按实际受影响关系同步；现有 change-adaptation 等工程底线保留，不重新自建评分体系。未来宿主仍为不绑定版本的候选，集中传播不在本轮启动。当前保留的候选目录、回退包及失败原件有明确用途，资源处置按引用、写者和恢复需要判断。

本轮收敛于：选定影响范围核清，有据缺陷修复或明确处置，受影响检查通过，剩余未知有范围及重查条件，随后冻结实际候选完成必要完整验证及托管终态，再按选定版本推进发行。若本兼容阻塞继续影响其他用户，应优先讨论提前发布小修复，不让无限审计拖住已确认的修复；该触发未被本次单例证明。

### 已核进度与下一步

已核实际客户端包 `26.1111.2228.0`、桌面内置及本聊天后端 `0.169.0-alpha.11.1`、独立 CLI `0.169.0`。旧记录中的 0.167 后端是历史条件，不作现态。官方 0.169 的接续、取消、MCP 和子代理相关变化已取得；本轮选定五项的消费者对应已完成（见下），不能直接从发行说明签行为覆盖。

已完成配置识别函数的影响追踪：`configurationUpdate` 被 `retryOrigin`、`nativeExecutionRecord`、`goalChain`、`scanNativeInputs` 共用，三个读取／关联导出由检查点消费，再供 Hook、helper 和原生 MCP 使用。组合分支和入口差异已按下文范围核对，既有回归及来源独立复测保持原范围，不以函数指纹或调用图替代结果验收。动态适应已找到输入时模型／权限观察、压缩后重新感知提示、按需能力选择和反馈纠偏指导；它们尚不证明所有变化自动发现、指导稳定采用或未知协议无需维护。详细来源和分界见[本轮首片核查](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-17-配置修复影响与动态适应首片)。

四条路径已与外层守卫及现有回归对应。补入两项组合测试：前置／后到配置序号与容量重试、压缩、暂停及外来身份组合；任务退役后的新输入与旧 epoch 拒绝。新增两项及原三项 metadata 检查通过；关联 Goal、消息续轮、恢复、模型／权限观察等最终共 15 个不同测试通过。首批关联运行中有一个测试名误写而未执行，纠正后单独通过，原日志保留；不将它归为产品失败，也不把这些局部检查写成冻结候选的完整资格。

入口复核保留当前桌面双聊天的实际采用、CLI／IDE 来源形状的共同读取器回归，以及 IDE、Work-local、Remote 各自原版本材料。历史 Work 的实际 cwd 与业务目录不同、Remote 由本机承担执行、IDE 通用文档与实测差异均保持；未重测不改写成不支持。当前没有证据要求复制读取器或增加入口特例。真实维护中已见重新核证、停止重复安装和撤销失效重启等待等采用及后态；人工协议修复、指导送达、实际动作与增益仍分开。详细分支、入口和采用范围见[组合分支与采用复核](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-17-组合分支入口差异与实际采用)。本片只增加回归与记录，产品包字节未再变化。

随后核清官方五项变化（#59991、#60049、#60505、#60519、#60700）的源码职责与 Accord 消费者，追加取消迟到效果、未复核保持及请求 ID 三项检查通过；本片共 18 个不同测试通过。宿主恢复历史中的合成 aborted 输出不代表实际回滚，MCP 刷新日志也不保证已加载进程热切新版。现有原生协作、来源／效果／单写者守卫仍适用，未确认需要新增控制组件；不能据独立 CLI 版本替桌面 alpha 签上游提交或完整行为。

本轮开发验证已收敛：冻结主体 `3cb4b6f4c6638bcae5ad1b8a932a2dd14397f9ff` 的 1492 项唯一测试全部执行并通过，无失败、错误或跳过；开发／产品／宿主三静态通过。完整检查用时 2796.822 秒，源码前后一致、检出保持干净，所属进程归零且 Job 句柄正常关闭。包仍为 `724073caeb4a758801ed6245287ad426cba116abe2625e8251b5e157dec97e8c`；本次未再修改产品包。

首轮 `6f7867e6` 的材料适用性失败已定位为模拟版本与授权前提依赖，四项在同一冻结源复现。只修正独立测试仓库的模拟前提，六项正／负检查先通过，再完成上述新主体全量检查；产品授权、身份与读取限额未放宽。首轮由所有者停止、原失败及中止事实保留，不能按完整 1492 项通过记账。原补丁及夹具修正的规范／需求两个独立源码审阅轴均无确认问题；不冒充材料四轴或实际业务。详见[冻结验证中的前提依赖](../../research/reviews/2026-10-30-host-evolution-and-assets.md#冻结验证暴露的模拟前提依赖)。

受影响材料范围已核：3.3.16 的 15 份关键保留原件摘要一致，18 项案例定义未变，16 项适用性材料、两个 direct 记录及两份补充见证保持原身份；两个声明部分包依赖的案例均包含已修改读取器。原观察可用于当前重审，但旧绿色结论不能直接转给新包与新条件。两轮验证源码均已逐文件归档核回，所属临时检出与测试目录清理完成；当前有效候选来源、回退包和失败日志继续按用途保留。

本地阶段记录、基线／验收适用关系和机器投影已同步。剩余发行工作为选定后继公开目标，再对其精确主体完成当前材料与候选独立复核、正式资格、托管终态和发行准备；此次开发验证不借用已闭 3.3.16 的发行授权。私有资格原件保于两份 `r107-qualification-20261117` 目录。

具体后继公开版本尚未选择，当前不推送或发行。自然维护中的条件经验观察继续按实际发生保留，不能以它尚无普遍保证拖成永久验收；本轮执行期间出现过量输出和测试名误写，已有指导并不保证每次遵循。只补影响判断所需缺口，不扩成全入口重放或永久审计；新缺陷沿受影响链路闭环。下节 r106 是已经结束的局部修复及采用记录，不作为未完成安装或重启待办。

## 宿主配置事件兼容修复（2026-11-17）

用户通过来源任务将 Accord 专属问题交由本线程修复、回归及必要本机采用；来源线程保留原业务、HTTP 400／网络排查及原聊天独立复测责任。Root 在原检出单写，起点为干净的 `7ee6f5dd2830e2fb03f1b3dc0b54f3082057baed`。已闭环的 3.3.16 发行及 CI #1070 保持原身份，本片尚未选择后继公开发行版本。

已确认缺口：宿主 `configuration_update` 外层 metadata 新带两个可选序号，旧白名单将其拒绝。[固定上游定义](https://github.com/openai/codex/blob/b8cbdbfeff72869e5d715480572aad24f739aa65/codex-rs/history/src/lib.rs#L69)为省略空值的 `Option<u64>`。实际 MCP 读取路径的前置控制／后到控制两例均先红后绿；当前窄修复仅接纳 `history_sequence`、`sampled_through_sequence` 的非负安全整数，继续保留原来源标记、payload 边界、物理顺序、摘要、暂停和身份守卫。字段不是人类输入或授权，不能因序号看似合理而跳过来源校验。

回归：受影响的三个消费者模块共运行 543 项，542 项通过，唯一失败为准备期测试标签触及旧产品身份检查；修正后的 22 项受影响检查（包含该失败项、配置来源、暂停和身份）全部通过。另有 16 项 metadata／契约检查及最终 47 项开发契约回归通过。期间源码与测试曾调整，以上批次不相加为独立用例数，也不冒充精确冻结候选的完整发行资格。新回归已移至现有 context 测试模块，保留原 100000 AST 节点扫描上限；没有放宽扫描器。最终源代码工作树的开发、产品、宿主三静态均通过，来源和快照稳定；检查归档 SHA256 为 `e4afd72cf533d3899a847329cec3f93aff01c76cd8fa50b698af379142400d0d`，已移除检查副本、保留归档。

本片采用独立本地开发身份 `3.3.16-dev.1+metadata.20261117`，避免在正式缓存原路径修改代码；这表示基于 3.3.16 的修复构建，不是重发 3.3.16 或选择后继公开版本。本地修复提交 `9aefc73140359a906e4024c008ce2e14e52b0676`，30 成员包仅清单版本及读取器变化，包 SHA256 为 `724073caeb4a758801ed6245287ad426cba116abe2625e8251b5e157dec97e8c`。原生 CLI 已安装并启用候选，逐成员核对一致，持久来源指向保留的本地候选目录；全部其它解析配置保持，已撤销的请求压缩开关仍缺省。安装后路径检查因 Windows 扩展路径前缀产生一次误报，随后用实际文件身份核对确认同一目录，没有重放安装。原生版本切换已清理旧缓存路径，旧进程仍可响应内存中已加载的版本；恢复依据为预先核验的独立旧包归档及正式来源。正式标签、发行不变，无推送或公开发行。

采用与独立复测已闭环：来源原聊天在宿主 `0.169.0-alpha.11.1` 实际加载 `3.3.16-dev.1+metadata.20261117`，30 安装成员与修复源码一致；其首次读取因并发追加被 `transcript-path-changed-after-read` 拒绝，稳定复读为 `observed/bound-native-input-prefix`，最新输入已对齐且完整、当前 Hook 输入匹配、待处理输入为零。来源另行独立运行三项 `ConfigurationControlMetadataTests`，18.582 秒全部通过；随后报告原生绑定成功至 revision 6，原兼容性阻塞解除。本聊天也已原生回读到相同开发构建，安装包及持久来源复核一致。此前“等待新版加载／独立复测”的待办撤销，无需再为本次采用强制重启；Hook 参与证据仅覆盖该次来源输入，不推断用户点击了哪个允许按钮或全事件覆盖。

隔离原生安装／回退已验证，旧 30 成员包已归档并逐成员回读；本地回退脚本恢复正式来源和版本，同时保留其它最新配置。必要的本地候选目录和恢复包继续保留，已结束的探针目录归档后移除。私有诊断、回退脚本及接续材料位于 `.tmp/configuration-metadata-20261117-01/`，来源回执及日志保持只读；回执 SHA256 为 `1ed5c2910fae287b1d41b9fdb6045d3a3beea4dfe2c2f5574575420536c25ddf`。本聊天没有本片绑定，不构造输入回执或新绑定来完成形式上的退役。本片局部修复及采用收尾，不启动新开发、推送或发版；HTTP 400 仍未归因或宣称修复，请求压缩覆盖仍缺省，原业务责任保持在来源线程。

安装前，来源现场前缀已与最初失败时不同：当时只读旧版／候选／旧版均返回输入完整，三次信号摘要一致，旧安装读取器仍为原字节。该历史观察不证明修复生效或最初缺口消失；最初原生红／绿／红、隔离回归和之后的原聊天独立复测分别保留。准备期间计划／投影修订暂未一致、包摘要待更新及测试标签触及旧产品名检查的静态失败也保留，修正后重新验证，不将其隐藏为全程通过。

下节保存已结束的 r105 范围与结果，不作为本片待办。持续三条主线及既有未来候选保持；本片不新增宿主、常驻观察器或传播工作。

## 3.3.16 维护与发行（2026-11-14）

用户已确认并要求执行下一阶段共识：沿宿主协作、普通任务减负与持续纠偏、启用差异与价值边界三条主线，结合宿主更新核查实际适配，整合开发文档并处理失效产物。起点为已发布、安装和收尾的3.3.15，仓库基线为`96c070aaef54ea9841a8602bd53b5ed96fd6786b`。2026-11-14用户选择以3.3.16发版为目标，沿原条件完成统一验证、推送、发行、本机更新及收尾；具体发布日期不预设。现有3.3.15发行及资格保持原身份，r104维护决定与结果保留于[选择版本前的固定记录](https://github.com/yiheng8023/YIYUAN-Accord/blob/b6668f1c1e6c45fdfe7a1513b693774f35b2f94f/docs/operations/PLAN-v3.3.md#current-work)。

本节是当前目标、决定、进度及剩余责任的唯一手工维护入口。开发指南说明怎样参与，基线与验收保存所需结果及判断依据，机器投影服务确定的消费者；旧接续入口导航到本节，历史原件保持可追溯。持续对照和传播分别在[对照入口](#持续对照与真实观察)与[传播入口](#持续传播与社区材料)维护，未来候选仍不预设版本或日期。

### 本阶段范围与完成依据

- **宿主对齐。** 独立CLI已实测0.169.0，当前桌面MCP元数据仍为后端0.167.0-alpha.4.1，按实际载体分别判断。先核输入回执、恢复、取消、能力目录及MCP刷新等相关变化；沿官方来源与本机适配依赖确认影响，足够的宿主或第三方能力优先复用。上游变化本身不证明Accord有缺陷。
- **文档整合。** 先整合当前计划与接续，核对AGENTS、贡献指南、机器投影、记忆及相关消费者，保留必要职责、验收条件、历史身份和可达的证据。以减少重复手工维护及日常阅读负担为目的；按真实依赖逐片迁移并保留回退依据。
- **资产处置。** 在产物被替代、依赖变化或阶段结束时，核对用途、引用、写者、恢复需要及所属权限。可再生且无必要引用的所属临时项可回收；有效测试、关键失败、发行依据及不可重建原件按用途保留。原件与其重复副本分别判断，停止使用、归档、删除及职责退役分别核实。使用已有记录和工具，按受影响范围检查。
- **实际协作。** 以本项目正常维护及适用真实任务观察经验取回、适用判断、实际采用、连续失败后的路线调整和资源释放；区分用户反馈后的纠正与自主发现、必要人工授权与可减少的救援。确认缺口后再改机制，开发治理不成为普通任务的强制文档流程。
- **对照与传播。** 先核已有失败观察的共同执行条件，再按新问题选择真实配对。保持两组独立会话、实际加载及共同条件可核，保留成品、失败和完整成本范围；旧业务不重放，功能说明可按已有事实准备，效果叙述沿同一对原件。

每片结束时核对受影响结果和资源后态：当前事实维护点是否减少、入口是否可达、必要约束是否保留、资产处置是否有依据、实际行为与负担是否有观察。保留现有实现可以是有据结论；原因未明的事项记录影响范围与重查条件，只限制依赖它的动作。发布按届时实际改动、目标和权限决定，既有已闭发行不重开。

仍适用的限制随正文迁移保留：用户已停止的Hook观察器不启动替代常驻任务；仅当新事实影响当前必要行动时重核对应责任。无存活控制者自动唤醒、最终落盘失败恢复、无宿主支持的Root推理抢占及任意GUI／未来宿主保证仍未建立。原失败和未知保原主体，见[固定历史限制](https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#L697)。

### 当前进度与后续触发

截至2026-11-14，本轮限定维护已完成，3.3.16已发布、安装并在本聊天实际加载，用户手动Hook允许及当前输入参与已核；标签CI终态与收尾结果见下节。已完成项不再作为待办；下表保留结果和后续触发。未确认需要新增运行机制，不把诊断记录写成新增运行能力。

| 工作 | 已完成结果与依据 | 后续触发与界限 |
|---|---|---|
| 宿主协作 | 已核[0.169相关变化与现有依赖](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-13-cli-01690-的相关变化)，完成[当前独立客户端的一次读写](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-14-当前cli文件能力与文档消费者)，并补核[当前上下文判断与历史交接](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-14-长线程上下文判断与既有交接回溯)。 | 宿主、适配依赖或模型／压缩状态变化，以及大段工作前，按受影响范围核现有接续职责的实际采用。本次反馈只触发诊断，不作为交接指令或自动触发验收。旧受限沙箱、其它入口和完整Agent行为保留各自未知，当前成功不补旧原因。 |
| 文档整合 | 当前目标集中于本节；接续页保留旧标题／锚点和固定原文，双语导航、使用说明与机器指针已对齐。 | 发现具体重复、矛盾或失效入口时，沿实际消费者整合；保留必要职责与有用途的视图，不以文件数为目标。 |
| 资产处置 | [首批有据处置](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-13-当前入口整合与历史检查产物)已回收核档后的重复工作树及空目录，必要原件保留。 | 产物替代、依赖变化和任务收尾时核受影响项的用途、写者与恢复需要，按本节范围处置。 |
| 普通协作与纠偏 | 已核[指导取回与实际采用的差别](../../research/evaluations/accord-toggle-v1.md#2026-11-14-指导取回与资源交还再核)，以及[真实维护中的换路、资源遗漏和有限收尾](../../research/evaluations/accord-toggle-v1.md#2026-11-14-真实维护中的路线调整与资源纠偏)；维护示例及私人记忆已澄清。 | 适用任务中观察取回、选择、动作、后态及首次发现者。原生取消、迟到效果、资源完整释放和经验因果沿各案保留未知；用户反馈不签自主发现，文案修改不签行为修复。 |
| 对照与传播 | [旧pair共同条件和失败类型](../../research/evaluations/accord-toggle-v1.md#2026-11-14-既有采用证据与执行前提复核)已区分，摘要入口有再次实际采用；双语及传播材料已对齐当前／历史来源。 | 按值得比较的新问题选择适用真实配对，先核两组独立会话、实际加载、共同条件、必要执行能力及退出条件，保留完整成本范围。新的能力检查不自动改变信任／沙箱，旧业务不重放。传播可按已有事实、证据和受众需要维护；单组观察不签增益，效果素材沿同一对原件。 |

逐片过程、原检查范围和私有证据入口见[整理前的固定记录](https://github.com/yiheng8023/YIYUAN-Accord/blob/a4ab297ca57668d5e1766678033fd5810d06dfe5/docs/operations/PLAN-v3.3.md#current-work)及表中观察记录。原56项／3项消费者回归和各次静态检查保持各自源码边界，不代后继候选完整资格；GitHub实际渲染仍未观察。持续主线按上述触发继续，未知只限制依赖它的动作，不要求全部消除后才能结束一片维护。

当前由Root维护原检出，独立审阅和材料准备子任务已交付停写；3.3.16发行、实际采用和所属临时资源处置已核，已完成事项销项。未启动新宿主适配或集中传播。下文3.3.15及更早阶段保留其原决定与观察时点，不作为当前未完事项。

### 3.3.16 发行结果与收尾

本次收敛文档／资产维护、宿主及协作观察和有限版本支持。新候选30成员包相对3.3.15仅清单版本及面向用户的适配说明变化，运行实现与Skill保持；开发校验器增加明确选定的3.3.16并保留未知后继拒绝。所核新目标先红后绿，四项定向检查通过，不代后续改动的完整资格。

2026-11-14用户纠正公开命名与入口说明：统一称ChatGPT/Codex，明确ChatGPT桌面中的本地Work，保留已选VS Code路线并复核实际原件。旧文案将官方通用插件页的IDE限制作为整体排除，未充分复用既有界面、原生MCP及恢复记录，与本计划共同机制复用和不统一排除的决定不一致。本轮沿[原件回查](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-14-chatgptcodex命名与ide入口纠正)纠正README、使用说明、架构、插件描述与传播口径；不签所有入口等价或新增运行能力，也不把用户发现签为自主纠偏。

- 已完成当前源码和包的统一回归、三静态、材料适用性／四轴审阅及正式两阶段核验；旧业务原件按实际条件复用，未重放业务或改签历史资格。
- 已冻结并推送候选，核对精确来源的必需CI终态、原生制品与发行文本并按原授权发布。原F/A关系、质量底线与来源边界保持。
- 已核公开身份、本机安装、默认来源及当前聊天3.3.16实际加载；用户确认已手动允许Hook，当前输入参与已核。临时验证检出已逐文件归档核回并移除，标签CI全部10项成功；发行及采用责任销项。
- 自动交接、频繁压缩及单组经验观察保留既有事实和未知，不为展示能力强制迁移，也不新增通用增益、额外宿主或集中传播门槛。

2026-11-14 09:32:19（北京时间），[3.3.16](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.16)已正式发布，Release444921905，标签及发行目标为`df7a198853dc7e71e98cbd2362f5451dcbc18199`，tree`03480ec527e3bb4960c1344e352fccb4c347c94b`，30成员包SHA256为`0f394d1bbf61cca6d13cff61223a808de8d0c9fa902ea815efa38d15d91c7690`。此精确后继的1487项完整回归、三静态、18材料及完整候选四轴审阅、正式两阶段均已通过；原用时2430.9753933秒／105.3942917秒保持，所建Job自然关闭。[CI #1069](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/43510508688) attempt1十项终态成功，18份原生制品和22份来源清单已核。上述候选准备、统一验证及发布责任退出待办。

本机已通过原生控制安装启用3.3.16，默认来源固定到发行提交，缓存及目录30成员一致；解析后的配置仅改变Accord来源ref，旧版恢复副本已逐字节核回。安装后首轮本聊天仍加载3.3.15；用户随后表示稍后重启，但新一轮原生回读已实际加载3.3.16（MCP进程由33336变为35108），30成员包及6个函数指纹与发行源一致。用户另确认刚才已手动允许Hook，当前输入原件与Hook回执吻合；未由Agent授信，也不推断宿主内部刷新机制或其它Hook事件执行。此前重启待办已由实际加载证据取代。[标签CI #1070](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/43541184622)于北京时间2026-11-14 10:53:43全部10项成功；仍为精确df7提交、attempt1。18份制品身份和摘要与此前核验一致，22份来源清单复核通过，所属读取进程自然退出。两份临时完整验证检出各1255文件已归档读回并清除，证据保留。本阶段发行、安装、实际采用与临时资源处置完成，当前已验收事项退出待办。原生任务状态仅按已核输出退役，私有回执保留；不以此开启未选择的后继开发、新宿主或传播工作。

原始检查记录保留在私有`.tmp/release-3.3.16-20261114-01/`。原候选`378b2a25b522765ab659f6ba45e83b041f459ba8`的1487项完整回归、三静态、四轴审阅及正式两阶段、CI#1068均保持原主体；其首轮正式核验的来源时序失败和其它历史失败不被后继成功覆盖。此次IDE说明纠正由用户触发，未被签为自主纠偏。

<a id="3314之后的持续改进2026-11-13"></a>

## 3.3.15 按需协作与实际效果（2026-11-13）

用户已选择3.3.15作为本阶段开发目标，并确认r102讨论的安排；启动时发布日期未定。以发布、采用及收尾均已完成的3.3.14为基线，沿宿主协作、普通任务减负与持续纠偏、启用差异与价值边界三条主线推进。复用r101的资产处置和原件，按有据薄弱处改进，不重复全面审计，也不以必须新增组件或修改运行代码作为阶段成果。

3.3.15精确主体`f7bf747b950c777e717cc60760f13dc3397c730b`的本地完整回归、三静态、材料四轴与正式两阶段已核，发行、安装、当前MCP加载、两轮CI与资源／协议收尾均已完成。实际后态统一见[3.3.15原接续记录](https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#目标与当前写者)；它们保持各自真实顺序和证据。本阶段开发与发布事项销项，原资格、失败与三条持续主线保留；未来候选仍不预设版本或日期。

### 当前行动与持续工作

| 归属 | 当前责任与入口 | 更新与退出 |
|---|---|---|
| 当前开发与维护 | 本节确定当前要核的问题，接续页记录实际进度 | 具体任务完成后销项，保留依据；有证据的缺口再决定修复 |
| 持续对照与真实观察 | [启用与未启用对照](#启用与未启用对照)及既有原件 | 相关变化影响到结论时复核；统一记录方式，保留各案原版本、原条件和未知 |
| 持续传播与社区材料 | [传播工作稿](#持续传播与社区材料)及既有素材 | 随事实、证据和受众需要更新；具体素材可以完成，准确性持续维护 |
| 未来候选方向 | [未来候选适配](#未来候选适配)及可选分发渠道 | 按真实需求与条件决定是否推进，不预定版本或日期 |

本轮先整理上述归属和当前入口，复核已闭事项、待验证假设与有据缺陷。开发期文案随事实更新；一项改变只触发受影响证据和素材的复核，不机械地每次发版全部重跑。历史说明可以纠正解释，原业务、失败、版本和时钟保持。

随后优先追一条“指导或经验已提供，却没有稳定采用”的实际链路，复用[既有反例](../../research/evaluations/accord-toggle-v1.md#2026-11-12-上游指导与经验实际采用的回看)。分别查取回、适用判断、动作前选择、实际执行及结果核验；核清原因后再决定现有宿主、第三方或Accord哪一处需要改进。继续观察正常路径和额外负担，修正文案本身不算修复行为。

本阶段首项工程减负已在[维护者检查入口](../../research/evaluations/accord-toggle-v1.md#2026-11-13-维护者检查入口的简要输出)落地：既有宿主字段投影足够，现有命令再提供可选简要视图，省去重复手写筛选，完整证据和失败语义保持。局部回归与真实静态调用已核；没有新运行组件，也没有据此关闭经验实际采用、普通任务行为或增量价值的未知。后续沿普通需求中的选择与采用核证，不扩大成全工具输出拦截或固定检查流程。

下一片已核[普通维护的选择与反馈纠偏](../../research/evaluations/accord-toggle-v1.md#2026-11-13-普通维护中的选择采用与反馈纠偏)：旧安装路径失效后成功取回当前Skill，UI实际经另一宿主入口执行，未证明该Skill完整方法采用；另有完成摘要回执被当作释放证据的过度声明，用户反馈后通过既有重置能力、确认及记录更正接续；内容保护修正有四项红绿和对应补丁。指导送达、实际动作及结果分别有来源，但用户触发的纠偏不签自主发现，原3.3.13单组材料不签新版本效果或因果收益。本片保留已有实现，后续普通行为未知与独立工程、对照及汇总工作分开处理，不因一次观察新增控制组件或流程。

本阶段启用差异对照已执行：原生CLI0.168.0分别关闭和启用Accord3.3.14，使用同一冻结事实各运行一次，两组均未交付所需文件。失败、原时钟及资源关闭已核，完整成本、上下文等价与因果收益仍未知，见[3.3.15原接续记录](https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#目标与当前写者)；不重放已完成业务。素材可按已有事实准备，效果展示仍归同一对原件。

阶段范围和原验收责任见[验收入口](ACCEPTANCE-v3.3.md#r103-阶段收敛与剩余验收2026-11-13)与[3.3.15原接续记录](https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#目标与当前写者)，已完成的资格、发布与收尾不再列作待核。有限版本契约保持3.3.15及历史含义、未知后继版本拒绝；后续对照按新的真实问题及实际共同条件另行准备，不重跑旧任务或改签旧载体结果。

### 人与工具适配的本轮核查

既有[设计初衷](#设计初衷与版本边界)、[宿主覆盖责任](#宿主全能力覆盖责任)及能力协调Skill已要求Agent承担技术协调。用户无需先知道功能名称、Skill、设置或最合适的实现路线。当前核查这些要求是否在普通需求中实际生效，不以设计文字或调用次数代验。

- 宿主及现有能力足够时直接完成；遇到实际缺口、领域不确定性或可信净收益线索，再有界发现、比较、组合环境外能力。选择兼顾质量、用户负担、成本、数据与维护，不把寻找理论最优变成交付前提。
- 先区分用户目标与其提出的方法、错误前提和缺失条件。条件可建立时，在授权内帮助建立；确有限制时说明依据、影响与可行替代。涉及专业或合规判断时使用适用的权威依据或专家能力；宿主有效的安全、权限及用户控制继续生效。
- 设置与配置按当前入口、作用域和有效状态处理：能通过受支持接口完成的由Agent执行并核验；必要的本人操作用普通语言说明到下一步，之后继续核对。账号、信任、费用和共享配置变化沿既有授权处理，用户原有偏好与其它会话影响一并考虑。

先复用宿主已经充分承担的职责。发现宿主未满足需求时，进一步区分能力缺失、未选用、接口不可达、条件不足或执行未遵循，再决定组合、补充或保留限制；不预建第二套能力目录、配置中心、安全判断器或强制经验库。将保护不足和介入过多都作为待核问题。

本阶段以具体问题的实际改善为出口：清楚记录无需改动的范围，验证必要修复及受影响正常路径，同步当前文档和机器投影。功能、质量、实际采用与增量价值分别取证；既有F/A和质量底线保持。宿主变化按相关影响复核，新增宿主仍只讨论与记录。

### 通用职责与开发流程的边界

本项目的指南、基线、计划、验收、机器投影与接续页服务长期开发和发行治理，其文件集合及顺序不是普通用户任务的模板。通用职责按任务、风险和证据选择必要载体，优先复用宿主状态和已有能力；简单任务直接完成，原因未知时可先做有区分力的观察再调整路线。可预测且后果明确的局部操作仍遵守必要依赖与控制顺序。

沿[既有非线性工序](#稳定关系与动态方法)核实际表现：是否出现多余规划、重复核验、不必要的状态文件或为完成流程偏离任务。文档存在和近期开发变顺均不单独证明这些做法可普遍推广；熟练度、工作类型、宿主和模型变化等未分离因素保留。对文档及检查本身也核维护价值，允许简化、替换或退出其不再必要的部分。

## 3.3.14 资产回溯与能力校准（2026-11-12）

用户确认以上述讨论共识为3.3.14的发版目标推进。以已发布并完成实际采用、资源及协议收尾的3.3.13为基线；这是新的开发阶段，不重开旧发布待办，也不把旧资格签给新目标。三条主线继续：宿主协作、普通任务减负与持续纠偏、启用差异与价值边界。先盘点与回溯，再按证据保留、改进、替换或退役；真实缺口且现有组合不足时才新增。新宿主继续只讨论记录，其它未来候选不预定版本或日期。

### 范围与推进

| 工作 | 本阶段要回答的问题 | 当前入口 |
|---|---|---|
| 资产与设计回溯 | 设计承诺、通用层、适配、Skill／Hook／MCP、状态与恢复、权限及资源、测试／验证器、发布、文案与维护成本分别由谁承担？哪些未做到、未做好或已不合时宜？ | [资产处置清单](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-3314资产回溯起点) |
| 3.3以来的退化核查 | 同等适用条件下是否失效、变慢、增加人工负担；是Accord变化、宿主变化、组合变化还是原证据不足？ | 原版本日志、源码、检查与实际任务原件，先回读再选择有区分力的补验 |
| 宿主及第三方协作 | 官方变化在实际载体是否可用？能否可靠承担现有职责、减少重复控制和脆弱解析？替换后的权限、失败、恢复及成本是否可核？ | 现有宿主演进记录及按入口核对，不由公告或工具目录推定实际采用 |
| 经验与纠偏 | 来源是否可靠、本次是否适用、能否取回、是否采用、是否修正受影响工作并验证？是否错用过期经验或无进展重试？ | 本项目真实开发／维护和适用的外部任务；区分开发者提醒与产品普通表现 |
| 文档与未完责任 | 当前计划、基线、验收、机器投影、使用说明及传播材料是否准确？完成项、被替代项、未知和历史是否分清？ | 已完成退出活动待办，保留证据；历史按需追溯，不抹去原失败 |

全面盘点要求范围有交代，深查按后果、变化和证据缺口排序，不要求所有未知在一轮消除。优先复用现有记录与检查；不重做已完成业务，不为观察制造故障或新用户任务。当前检出由Root单写；独立审阅与共享写入分开。

首片已核[实际载体与适配依赖](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-实际载体历史接口与首轮退化回溯)：当前桌面与独立CLI版本分支不同，三个后端的持久分页接口可读，但新连接的`notLoaded`不证明原写者停止。已有部分历史完整性守卫仍在；六项定向机制检查通过，未据此宣布全面无退化。原六项runtime重复已有三项转发共享，已完成部分退出活动待办；余三项先核消费者与独立运行条件。继续核具体恢复对历史的需求、上游输入与控制、经验实际采用及负担，不因API弃用字样直接改造或退役。

第二片已核[恢复历史的完整性与停止责任](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-恢复历史的完整性与停止责任)：复用三个既有固定响应小会话，以原记录的1／3／2轮作独立判据，三份后端的完整／分页读取内容一致；首个缺历史存储的空对空结果已排除并保留。现有冷恢复在宿主恢复加载后核历史，与纯读取副本不同。10项恢复边界检查通过；保留现有实现，长历史／变化中一致性、实际停止及成本不由小样本代验。后续继续上游指导与经验实际采用、剩余资产及负担，不为退役或发版制造改动。

第三片核[上游指导与经验实际采用](../../research/evaluations/accord-toggle-v1.md#2026-11-12-上游指导与经验实际采用的回看)：旧任务内采用仍有原生与制品依据；当前开发也观察到已提供诊断指导却未稳定遵循的反例。已改开发检查示例和用户说明，保留原失败及各方法限制，不把新增文字当能力修复或收益。继续核后续适用操作是否真正采用，并转向其余资产、消费者和普通任务负担；不为缺少跨任务材料重演已完成业务。

### 判断、减负与停止条件

第四片已核[根runtime消费者与来源集合](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-根库共享及语言核查)：connection／session根入口共享包内实现，保留独立插件和旧完整源码历史；checkpoint仍有CLI／Hook职责，暂保镜像。同步取证依赖、必要回归及两轴只读评审；原夹具缺依赖的失败保持，不据局部通过进入发行。用户又要求必要时更新记忆、严查中英文用途，已纳入本阶段文案审计；优先核入口、元数据、机器字段、双语对应及引用，保留有用途的原文，不机械改语言。

同时检查保护不足与保护过度：漏掉来源／授权、丢失工作、错误完成，以及正常操作误阻断、重复确认、过度读取和局部异常拖住无关工作。局部缺口只约束依赖它的效果；不能借容错放行未知权限或未核效果。

第五片核清[来源变化的诊断边界](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-来源变化诊断及机器字段语言核查)：当前输入与绑定已恢复；正常追加与文件替换可能出现相同的读取后变化诊断，原现场根因仍不能唯一确定。补齐读取中变化的回归及指南说明，保留原校验，不为故障名称制造运行修复。继续核查机器字段的语言与消费者；业务样本、历史原文和计划说明不因含中文就改写。局部检查不代替剩余资产审计及阶段统一资格。

第六片补齐[开发版本契约](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-开发契约与测试样本核查)：新3.3.14在旧枚举中丢失继承说明并被拒，已按本节点的明确选择修正有限集合，历史分界不变。冻结交付基线与已选后继分开处理，测试自行绑定所需授权；实际包、来源与资格不得由声明通过代替。进入正式候选前继续核其余受影响契约与资产，不动态接受未选未来版本。

测试、验收规则和机器投影也接受审查，核对是否重复实现假设、错误拒绝合法变化或遗漏真实错误。现行F01–F08／A01–A08、必要质量条件及原案例仍作为起点；有证据需要变更时，在依赖执行前明确理由、授权和影响，保留原结果，不为追认通过改尺。沿现有能力层改进，不增加复杂评分体系、默认常驻观察器或强制经验文件。

第七片核[资格与历史证据消费者](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-资格消费者与判据读取)：原件身份、历史适用性、失败与未知及补充见证的既有守卫继续保留。实测的重复判据读取在单次核验内共享成功的不可变来源，失败、锚点判断和最后复查保持各自边界。只签这一开发工具改动的局部证据；控制消费者、其余材料与全阶段资格继续核查，不由合成材料或读取次数替代真实任务收益。

控制模块的[当前调用与精确Git原件核查](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-控制消费者与git原件身份)确认其仍服务v5的冻结前代读取，不能整体退役；旧Golden Task分支不因此成为当前资格。隔离复现的本地对象替换缺口通过限定读取子进程修正，不删用户替换引用或改全局配置。仍需核其余真实材料、资产处置与阶段完整回归，不因这一修复重开已完成业务。

经验既要能复用，也要能质疑、修订和退出。一次转述不算后续采用；一次错误不自动证明通用缺陷。结合实际生效的宿主记忆、AGENTS.md、Skill和用户干预核对冲突与适用性，不让存量指导替代当前目标。确定性问题优先使用充分的现有检查，一次性经验可留原任务；跨任务沉淀须有适用条件、反例和维护价值。

本阶段出口：各资产范围有有据处置；确认且影响本阶段交付的问题已修复或经明确决定处置；必要职责未因退役实现而遗失；受影响结果通过相应回归和当前来源核验；现行文档与机器投影一致；保留项和未知列清依据、影响与重查触发条件。缺少外部真实任务不阻塞其它工程核查，缺少对照则限制收益归因，不补造产品价值结论。

剩余验证器与发布链已完成[本轮消费者盘点](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-剩余验证器与发布链核查)。当前评审链、历史证据／阶段转换及公开纯函数分别保留，不把导入或测试调用当用户运行采用。CI取消后的新场景门控已修正，失败后的独立场景和取证职责保留；英文采用记录依据旧原件补齐。接下来汇总当前材料的适用性与必要验证范围，再转换精确候选和统一验证，不再以“尚未全量逐行审阅”为由无限扩张本阶段。历史调用限制、托管强制取消后态、长历史与完整成本等保留各自重查条件；本片不签这些未知已经解决。

[3.3.14](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.14)已于北京时间2026-11-12 21:39:21正式发布，Release442998653，标签与发行目标均为`55b675ff5ef02c8b09470328b71f1b549f4c7b14`，draft／prerelease均false。本地完整1483项及三静态通过，原2355.0800232秒保持；18案／17范围的材料四轴复核及正式两阶段通过，原135.4048103秒保持，所属Job及临时资源自然关闭。[CI #1064](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/43177303169) attempt1十项终态成功，两平台18份原生制品、22份来源清单均按精确源码核验。30成员包SHA256为`4661fcab9549ee98fbdb91b26a19cca1731f0588a1ca6873ad5571013738fd85`，相对3.3.13仅版本清单变化，运行实现和Skill字节未改。

本机3.3.14已由原生生命周期安装启用，缓存及默认来源目录30成员与精确源码一致；配置只改变marketplace的固定ref，既有设置及Hook信任保持，旧版恢复副本已读回。后续原生读回已确认当前聊天MCP实际加载3.3.14，六个已加载函数指纹与精确源码一致；任务目标、28份输入基线及两项输出判据保持，当前输入完整／已对账，无需再要求用户重启。[标签CI #1065](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/43229357234) attempt1也已十项终态成功，其18份原生制品、22份来源清单按自身运行及原时钟独立核验。业务与资源核验已完成；原生任务绑定按30份未变输入及两项满足的输出判据退役，状态与捕获输入文件已核实移除，阶段收尾完成。短路径测试检出已逐文件归档后回收，原件和恢复副本保留。安装不代替实际采用，发行不代替阶段收尾。

旧候选`a11ffecb`的CI #1063终态为八项Python矩阵成功、两个原生任务在carrier直接脚本入口导入失败；修正后的C4独立验证通过，旧失败、原件与时钟不改写。正式材料装配与来源读取的既有失败保留，有限入口、长／变化历史、完整成本、实际停止及收益归因的未知不因此关闭。

完整回归暴露的[Shell选择与摘要绑定缺口](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-12-原生shell选择与摘要绑定)归本阶段宿主适配依赖核查：按官方选择语义修正观察器，保留实际PATH和文件边界，修复后以新精确源码重验。测试夹具不能通过统一mock或换用classic Shell代替真实所选载体；原失败及未知的桌面Hook／沙箱范围分别保留。

## 3.3.13 发布与采用（2026-11-12）

用户在2026-11-11以“可以继续了”恢复此前的CI、推送和发布审阅门，原11月12日前不发版的条件保持，并在实际发布时间核对。下方带日期准备段保留各自原时点。

精确源码`2a1bf4cbb4e34de25cc144f1ef2693815dac3dfc`（tree `014e17d92af18aba778e9820fda6e151aab0d3aa`），30成员插件包SHA256为`06ab249bfa25e5b184250f6d1146a3d9bdd8dbd14f489e15fac9c93ab4541bf0`。本地完整1468项与三静态通过，正式两阶段按原18案／17范围／52义务完成，原2582.6500566秒及88.8984554秒分别保留。[CI #1061](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/42858639379)的实际终态为attempt2全部10项成功；两组共18份原生制品已按精确源码复核。原轮次macOS／Python3.11因未取得GitHub运行器而取消，未执行测试；只补跑该项，其余九项保留原成功执行及原时钟。

3.3.13于北京时间2026-11-12 00:06:17正式发布，Release441913328，标签与发行目标均为上述精确源码，draft／prerelease均false。本机3.3.13已安装启用，缓存和默认来源目录30成员及固定来源均已核实；正常重启后同一聊天已实测MCP3.3.13，六个已加载函数与源码一致。该次采用核验时，原目标、2份输入基线和5项输出判据保持，保有17份Hook输入，当前轮来源完整／已对账；后续协议退役另录。标签[CI #1062](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/43054932239)也已10项终态成功；该轮18份原生制品按自身来源独立复核，两轮原件、时钟及范围分别保留。

本次是已确认接续兼容缺口的维护收尾，未新增宿主、案例、分母或评价体系。三条主线、F01–F08／A01–A08、原预算及全部质量条件保持。优先复用宿主已有的中断接续；本轮普通续作与输入对账不证明Accord的独立增益。未来适配仍只讨论和记录，不绑定版本或日期；启用／未启用对照继续保留原件、共同条件和完整成本。

## 当前审阅门与本地复核（2026-11-10）

2026-11-10用户曾要求推送、发版及CI暂停供其审阅；该门已由2026-11-11的明确输入恢复，实际后态见上节。以下保留暂停期间的本地核查及原失败，不再作为当前暂停指令。

r99精确候选的完整本地回归观察到三项旧版本样本失败。定向复现确认，两处负例把已选3.3.13仍当未选版本，另一处把当前授权目标固定为3.3.12。负例改从当前目标派生待拒绝的样本，当前目标另与真实插件清单核对；原授权、未选目标和未就绪守卫保持，11项同类检查通过。原完整运行、失败和时钟按r99主体保留，后继重新冻结后完成必要验证。

两位独立审查者已核历史16案、两份补充见证及有限入口角色的来源。SDK结束清理对照的两个临时无来源线程，与第三个有恢复状态的线程分别判断；Work浏览器工具归属链不代普通消息传输，Remote保留已确认的受控本机角色。r99材料中A02见证的三处“定义相同”模板已勘误，保留其独立执行定义差异及原链。材料通过与候选完整通过分别记录，后继仍需精确材料、独评及正式两相；18案／17范围／52义务、原失败和质量底线不变。

## 3.3.13 维护准备（2026-11-10）

用户恢复配额后要求继续推进下一版。当前候选标记为3.3.13，承接下方r97已验证的输入来源兼容修正。先核当前入口角色与案例的必要依赖，完成精确候选的统一验证和正式资格，再核托管CI、发布与本机采用。先前11月12日前延后发布的条件，按实际发布时点和最新用户决定核对。

当前桌面安装已更新为26.1103.7773.0。只读复核发现，旧角色映射中的getRemoteConnections属于SSH目录分支，Remote控制须回到实际的Remote处理路由核对。用户报告本机已开启允许连接、暂未添加设备。按当前任务需要复核角色和效果。原手机读取、重连及桌面执行观察保留原范围。沿[统一对照口径](../../research/evaluations/accord-toggle-v1.md#统一对照口径)复用历史原件，待适用新任务出现时比较启用差异。

候选独立审查复现目录后续人类输入时间倒序仍被接受的反例。沿原输入扫描路径补齐UTC顺序检查，覆盖已匹配Hook及待显式对账的普通来源，等时和正序继续接受，缺时间或倒序保留未知。7项批准目录／选区回归通过，原有暂停检查使用带时间的实际宿主记录形状。原候选c795fcf3的完整回归在167.099秒主动结束，三静态当时通过，进程后态为0，保留原时钟。修正源码需重新冻结及统一验证。

用户从手机Remote对当前真实维护发出接续输入。原生MCP与工作源码helper均读到对应输入并与摘要匹配，当前输入完整且pending为0。手机角色以用户报告绑定，原生日志核对实际到达本机同一任务的内容。该观察支持当前输入与本机接续链路，其它手机控制效果按各自原件判断。

## 基于3.3.12的后续维护

以已发行的3.3.12及原始证据为维护基线。本轮维护聚焦已确认的宿主接续问题并按现行判据验收。后续开发议题单列，按实际使用反馈、宿主接口变化和可验证的能力缺口决定何时进入实现。

Accord自身的开发和维护，以及现有项目自然发生的维护、迭代和更新，都可作为真实任务观察。优先核对适用的Skill是否真正改变了执行，以及已经验证的纠正在条件仍适用时是否用上。只有宿主、模型、起始上下文和任务条件可比时才做启用／未启用对照，同时核对交付质量、人工介入、耗时和用量。

宿主协作首片处理同轮已批准命令前缀目录更新。旧现场的原始记录摘要核验一致，权限段只含前缀列表。当前桌面宿主0.167.0-alpha.3.2的完整快照仍含该字段，本轮未观察到同类增量。以旧记录脱敏重建的1159项前缀样本在3.3.12复现`native-input-control-unrecognized`，在工作源码可完成输入覆盖检查。修复限已匹配同轮人类Hook输入之后的严格目录形状，记录摘要并要求审阅。旧游标、实际授权、暂停和未知控制仍走原守卫。公开接口将审批作为独立请求处理，聊天记录格式可能变化。见[状态客户端契约](../task-state-clients.md#宿主已批准命令前缀目录)、[Hooks](https://learn.chatgpt.com/docs/hooks)及[App Server审批](https://learn.chatgpt.com/docs/app-server#approvals)。

首片沿用现有模块、转发入口与测试夹具，代码和测试净增7560B。原容量、储备、225个跟踪源及主加载均保持。隔离镜像通过定向与三项静态检查。

第二片处理同轮宿主生成的单段空选区。在两次真实输入中核对了精确来源及正文摘要。未发布源码只读定位到了当时的人类输入，打开页和选区两条记录保留待审。隔离测试覆盖审阅、对账、暂停、旧游标和已绑定来源被改写时的拒绝。多段和非空选区的实际来源形状仍待取证。

两处修复已在同轮组合样本中验证，最新真实同轮输入也已核对。指定的汉化维护任务已完成，用户确认实机正常。相关记录分别见[接续](CONTINUATION.md#维护验证准备2026-11-09)和[真实维护观察](../../research/evaluations/accord-toggle-v1.md#2026-11-09-真实维护观察)。

冻结的本地候选`8860867649a88ab3d9121a919129efb3da34e603`已通过三项静态检查和1465项完整回归。随后独立审查和入口复现发现，合法目录可通过初读，却会在同一来源的身份复查中因丢失Hook匹配而中断。另有倒序、跨轮目录及格式不符选区降级为普通文本的反例。原候选和回归原件保留，正式验收转向修正后的精确主体。见[接续](CONTINUATION.md#身份复查与轮次边界2026-11-09)。

沿原来源复查传递人类Hook的核实结果，重读时重新校验记录摘要、位置、轮次和输入摘要。批准目录限于活跃同轮已匹配正文之后，须与后续轮次边界时序相符。选区核对外层角色、时间和来源，格式不符保留为未知。已核空选区在Goal续接中仍保留原人类消息配对。沿既有适配、转发入口与夹具补齐回归。保持原质量底线、全量与正式验收、托管条件及发布权限。是否需要发版按届时变更与证据判断，后续版本和日期保持开放。

r97修正候选`b01b142e8d33071869b16966cbc932fa0731f59a`已通过1467项全量本地回归和三项静态。IDE、Work-local、桌面Remote主机和手机Remote控制端已分别回查原件及当前载体，两位独立审查者支持这些有界贡献。16个受影响的复用案及两份见证已按候选差异复核。入口覆盖仍需核清当前控制端发现范围、桌面角色映射和实际受影响的必要效果，再按现行判据进入正式两相。见[本地终态](CONTINUATION.md#r97-本地终态2026-11-09)。

## 3.3.12 当前终态与发布接续

C11／`e6b3594c5f56091ecf9a03d58a845c1a206c53cf`（tree `2aeddd0a9d352948b6c6133595398f20f4b16379`、30成员包D6）的本地完整1461项、三静态及18案／17范围正式两阶段已通过；原8649.097752秒及366.393813秒、原失败／时钟和全部质量边界保留。[CI #1059](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/42002302364)及标签[CI #1060](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/42015531434)均10／10终态成功；两轮各18份原生制品按各自来源独立复核。已从该精确提交正式发行[3.3.12](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.12)；本机3.3.12已安装启用，同一聊天重启后实测MCP3.3.12；缓存／目录30成员、六个已加载函数体及默认来源`e6b3594c5f56091ecf9a03d58a845c1a206c53cf`分别核对一致，该次采用核验时原生输入完整／已对账、pending0，原99输入和五输出判据保持。最终文档225源远端回读和所属资源分类已完成。普通新消息已实测形成不同的原生轮次；退役前来源完整／已对账、pending0，原99输入及五项输出经rev39重绑保持，检查为`verified-local`。原绑定随后已通过原生生命周期退役；后续读回为`native-user-input-receipt-missing`，独立文件核对确认原state与input均不存在，生命周期退役确认标记按支持机制保留。本阶段业务与协议收尾完成，原件和历史失败仍保留。此前权限目录增量引起的未知及同轮内联续作失败保留原时点；这次普通新轮次接续成功不等于该权限增量形状已适配，不改变当前发行包或原质量边界。原件与剩余责任见[当前接续](CONTINUATION.md#目标与当前写者)。三条主线、18案／17scope／52义务、原预算和未来不预设版本／日期的约定保持。

r93收尾时将权限目录增量留待核查。后续进展见[基于3.3.12的后续维护](#基于3312的后续维护)。

## 3.3.12 评估内包快照复用与读取预算修复（2026-11-05）

沿原三条主线及条件发布授权，Root单写。C10／`463ab36de646ddc6806fd6dd13bc0681858a15aa`完整本地1458项及三静态通过，源／clean、自然Job0／Close保持，整体8548.743454秒。其正式两相真实完成、18案全接受、无案例拒绝及来源错误，但总体资格仍为FAIL：16／17范围，A01补充见证未接受，A01／A08未齐；原1800工作＋一次60清理窗内自然退出、worker0／调用者1、Job0／Close及最终来源不变。该结果不能改签成资格通过。

按原记录、原顺序与原共享预算的独立离线元数据诊断，A02使读取调用由50至58；A01在64次上限处由`_contemporary_blob_hashes`明确拒绝，文件数681、字节39665613均未超界。诊断不是重放业务或新资格。既有主案例已缓存成功包快照，补充见证却再次读取同一候选包；本片只贯通单次评估的成功完整快照复用，按确切仓库／不可变修订／包路径隔离，返回隔离副本。失败不缓存、不退计费；不缓存权限、暂停、运行状态或采用结论，不跨评估、回合或调用者共享。原64次／4096文件／64MiB及全部单树／blob限制保持。

本片代码／测试限既有四路径，前置独立净增6000B、实际4254B，余1746B；C10基数4777223B，当前算术值4781477B。原5110000B容量／255500B储备／4854500B可用上限、225源及主加载20338B不变，不借前片余量。新增一方法的v1／v3两个子例在旧码均以重复读取2次失败，新码该方法34.834秒通过；另六方法82.411秒通过，覆盖缓存隔离、副本、失败计费、真正超限及v2旧路。两轴源审未见确定阻断。按同原数据／顺序／预算的新工作码离线元数据复评24.135526秒，A02调用50→56、A01再至61，两个补充见证均接受，18案／17范围／八要求均齐；不代新候选实际资格或收益对照。旧见证、19单元签名、事实、角色、时钟和C10 FAIL保持原身份；新源码仍须精确冻结、完整必要回归、受影响适用性及独评／真实两相，再统一推送、精确CI／制品和条件发行／本机更新／实际加载／收尾。不得提高读取额度、降低52义务、补写通过或重做已结束业务。原件在`final-candidate-10/consumer-prep-06/episode-01/`、`a01-budget-repair-01/`及两次`a01-offline-eval-01/02/`。

## 3.3.12 历史参考与共识修订测试数据对齐（2026-11-05）

沿原三条主线及3.3.12条件发布授权继续，Root单写。本片只修三个既有测试方法的数据：两处v4合同mock同时读取`cf13486db9e5d0e9a6eef2d9df187d5e0405ee88`的原`product/program.json`，保持过期计划拒绝、旧报告不获当前摘要，并排除因无关退役校验提前返回的假绿；共识检查从实际修订派生不同的合法样本，在测试内分别核未同步拒绝与同步接受，不预定项目未来节点。

C09／`368928478b5c466b42288b1af5f1c6d107281e8f`原完整运行已按原14400工作＋一次60清理窗口自然结束，实际1458项／2失败／0错误／0跳过，整体8028.229788秒，源／clean保持、Job0及Close成功；完整FAIL原件保留于`final-candidate-09/TERMINAL.json`。正确选择的两个加强负例及修订负例先红后绿；`strengthened-red-01`另含的错误类选择保为操作失败，不归产品。前两受影响类在前两方法版本实际通过49个方法，第三方法所在类在三方法版本通过11个方法，共60个不同方法；上述分时结果不当作一次60项。随后在同一r92六路径工作状态下合跑三个受影响类，60方法全部通过，24.808890秒、源／Git状态保持、自然Job0及Close成功；该局部运行不代后继冻结、完整或当前资格。C08原1457项／34失败／33错误及前片37方法通过各保主体、时钟与范围。原件见`final-candidate-09/plan-reference-fixture-01/`。

本片production净增0、test净增857／独立1000B，余143B；代码测试由C09的4776366B加精确857B为4777223B，主加载20338B、225源，容量5110000B／储备255500B／可用4854500B不变，余77277B。后继静态测量另核；不借前片1726／3000B余量，不新增组件、包成员、schema或正式案例。六个历史大整数及全部验收／条件发布字段保持；原预算链见`368928478b5c466b42288b1af5f1c6d107281e8f:product/development.json#/changeBoundary/complexityBudget/rationale`。

当前捕获29条，合同rev29／93保护输入及五输出要求保持。压缩后两次已装MCP3.3.11原生观察为`unknown/transcript-path-changed-after-read`；同一第二调用下，source-built D6 helper实际独立核到完整／已对账、源／配置／state／input不变、自然退出与Job0／Close。此前observed完整仅归原时点，不拼接认证、安装恢复或正式资格。当前取证脚本及调用者的来源绑定修正仍为私有源准备，未运行本轮实际probe或正式两相。原完整终态已核清，按实际差异完成后继精确冻结，在清洁隔离检出执行必要静态／完整检查、逐入口／逐案当前适用性及19单元四轴／真实两相消费，齐后统一推送及精确CI／制品，再沿原授权发行、更新、实际加载与收尾。未来宿主仍只讨论记录、不绑定版本日期。下列段落保原时点。

## 3.3.12 历史合同验证兼容修复（2026-11-05）

沿原三条主线及既有修复／条件发布授权继续。C08的`f396bd37`／树`49daccf0`的完整本地集合实际执行1457项，34条失败、33条错误均位于历史v4验收测试类；自然结束，整体7799.497528秒，源／clean保持、Job0及CloseHandle成功。原件见`.tmp/ci1058-fixes-20261104-01/final-candidate-08/TERMINAL.json`，原失败不改签。

独立诊断及最小复现确认：提高Python下限时替换了共享退役摘要，误使验证器明确支持的v4路径拒绝其已发布原件，随后未进入admission。修复在既有验证器按v4／v5分别选唯一精确摘要，保留历史夹具原字节、现行3.11支持下限、祖先／closed／Golden／来源与变更边界。新回归经过实际红绿，覆盖两代合法输入、双向交叉替换拒绝及未知schema；既有退役漂移／旧案例不可提升检查保持。五方法及受影响整类37方法通过，原67条失败／错误涉及的31个方法均包含；这些是工作源码局部结果，不代后继完整或当前资格。

本片代码／测试净增1726／前置3000B，当前4776366B、主加载20338B、225源；容量5110000B／储备255500B／可用4854500B不变，余量78134B。原指导717B增量及其有限观察保留，不新增组件、运行包成员、schema或正式案例。机器投影保留当前预算依据，原长历史说明改引`f396bd3721e0e2d00c568fc39cd3132fa6ced0be:product/development.json#/changeBoundary/complexityBudget/rationale`，原记录仍在Git中。

最新续作原文已完整核对，受支持重绑后92个保护输入（原91项未减少）及五项输出要求保持；原生MCP3.3.11当次读回为rev28／observed、完整且pending0，早先range、读取及bind拒绝仍保原时点。该观察不代完整恢复或新版加载。正式消费优先复用实际原生观察；受控worker需要后界核验时可组合已有source-built helper，保持其真实来源及新鲜前后检查，不把observed改成unknown。当前caller准备不代执行或资格。仍须后继精确冻结、完整必要验证、18案／17scope／52义务的当前适用性及19单元四轴／真实两相消费，齐后统一推送及精确托管验证，再按原条件发行、更新和收尾；未来宿主仍仅讨论记录，不绑定版本或日期。

## 3.3.12 经验复用与无进展纠偏细化（2026-11-05）

沿原三条主线及条件发布授权继续。用户同意把有依据的经验复用、无进展处置及相关完整链路改良纳入3.3.12，再统一验证与发行。Microsoft TokenEconomizer仅作思路参考，未安装或实跑，效果及成本收益未知；Accord原有的成本、收益、代价、副作用与宿主协作原则保持，不导入其阈值、模型裁判或节省比例。

两轴只读核查确认：经验适用／反证／失效、三种有效进展、未知效果先核及接续已有职责和可用承载，没有据此认定新的普遍运行断链。最小改良落在既有核验Skill：区分源事件、重复转述、后续实际采用及已核结果；为Agent控制的重要重复尝试说明区别性观察或真实变化的等待条件，再对账实际结果；必要接续携带已排除解释的证据和重试条件。保留正常多轮、暂态、暂停、单写者与独立安全工作，不新增载体、后台、Hook、状态schema或正式案例。

最终措辞的指导文件净增717B至10315B，在原10500B单Skill界限及本片同路径2000B额度内；主加载指导仍20338B、代码／测试4774640B、225源，容量5110000B／储备255500B／可用4854500B及余量79860B均保持。按需指导仍有读取、注意力及维护成本。新30成员工作包为`d6b025416bb9d6009c5057d041218774a5b363e98bb1a59bf620a959880dd246`，尚待后继精确Git冻结及整体资格；版本选择字段不代冻结或就绪。原、新指导下同七个合成场景的决策均经逐项语义审阅未见边界退化，没有显示修订组优于原组。该实际观察归前一措辞稿；最终仅收窄一句以保独立评审价值，源审确认其语义关系，不改签为最终文本实际执行。详见[有界复核](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-05-经验复用与无进展纠偏的指导细化)。自然跨任务采用、实际等待／停止／迟到效果、自动能力及净收益仍依具体来源判断。

中间候选`3d9a7b6b`／树`c5077f65`／包`9b754180`的三项静态检查通过、实际收集1457项并开始执行；用户扩展本轮改良范围后，Root按原所属控制结束该运行。原1648.268880秒、owner-stop、强制回收、源／clean保持、Job0及CloseHandle保留，完整结果未产出，整体不是PASS。原件在`final-candidate-07/TERMINAL.json`。本机现观测Python3.14.10，用户确认主动更新且未选3.15；不推断更新与旧进程的精确先后。当前所选配置声明与此前相同，完整配置字节差异原因仍未知；这些事实分别保留，不归为产品故障。

本片不改18案／17scope／52义务、原质量、来源／身份／输入／暂停／效果及发布条件。先完成修订整体源审、必要受影响与完整检查、当前逐入口／逐案适用性及原四轴／真实两相消费，再统一推送及精确托管验证；所需终态与制品全通过后沿原授权发行、本机更新、实际加载和收尾。Python最低3.11、3.14基准、3.15观察及未来宿主只讨论记录／不预设版本日期的决定保持。下列r89及更早段保存原时点，不作当前就绪证明。

## 3.3.12 环境来源兼容与实际接续（2026-11-05）

沿原三条主线及条件发布授权继续，Root单写。当前宿主同轮注入的环境记录具有独立来源形状；旧解析拒绝它，不能据此判断原用户正文丢失。仅识别已核的单一`environments.environment_context`、精确宿主生成且`hook=false`的来源、同轮身份、有限有效元数据与单文本完整非嵌套包装。原文、来源摘要及部件描述继续保留并待显式审查和对账；不把环境中的权限或指令式文字当作用户授权，也不消耗人类Hook匹配顺序或解除暂停。

来源表达对齐后的环境片代码／测试净增7863B，在原独立8000B分配内；测试结构调整另用预先分配1500B中的376B，未借前片余量。当前4774640B、225跟踪文件和20338B主指导，既有5110000B容量／255500B储备／4854500B可用上限保持，可用余量79860B。最终旧实现红例及Python3.14七方法、Python3.10两新增方法局部通过，各保实际源、时钟和Job0／CloseHandle终态。现有generic输入摘要可指向最后的非Goal来源；环境后置时不承诺摘要仍为人工输入，源记录也不会因此变成人类决定。本次环境早于最新人工问题，实际问题摘要保持。

`8912a165`／包`f522ee8d`的development检查通过，product检查因五处来源表达或文案触发既有身份扫描而拒绝，完整套件未启动、未执行测试。原10.180533秒自然退出、源／clean保持及Job0／CloseHandle均保身份。现只采用原有严格来源表达、自然文案和测试结构修正：58个非测试辅助方法抽成普通fixture，两项既有环境测试移至既有task-checkpoint单元模块；原方法正文、18负例payload、Windows条件与断言保持，未改100000节点上限、身份规则或正式案例。实际Windows收集仍1457个唯一测试，仅两项ID迁移；两整模块AST为99454／45689，六方法局部通过及两轴源审仅归所核补丁。新工作包30成员为`9b754180e36507ca113946ae379bc5bed9640705b03c334cc00aebc185825bd9`，后继完整资格仍待。

精确30成员`f522ee8d`兼容helper实际读完六个来源部件，对账两条pending和一项PNG覆盖补充，再通过完整原守卫将合同rev21绑定到rev22。原61输入和五项输出要求保持，新增三项不可变事实为64输入；后态完整、pending为0，原active模式及恢复标志未变，所属进程已退出。独立原生读取确认持久状态，但已装MCP仍3.3.11，原生输入来源仍unknown；stored-epoch对齐、helper最新输入完整、原生身份认证、已装恢复与完整应用验收分别表述。实际接续、独评与资源原件位于`.tmp/ci1058-fixes-20261104-01/environment-context-slice-01/`。

用户另已确认本轮Python最低支持调整为3.11，3.14继续作为验证基准，3.15暂列观察，本轮不纳入CI，待实际配套及相关验证满足需要后再评估，不预设日期；同步CI、双语README、徽章及适用现行文档。普通插件使用仍不依赖Python。此决定承接[Python3.10于2026-10-01结束上游维护](https://peps.python.org/pep-0619/#310-lifespan)，不是改签原CI失败；原兼容修复、历史版本、失败及原时钟保留。该新输入已显式绑定为rev23，原64输入和输出要求保持，新增决定及已核事实为68输入；实现和验证状态另核。

原2a5完整1454项PASS仅归原主体；a18在产品静态检查拒绝，完整集合未启动；821e收集1455项后的完整运行因本环境缺口主动停止，原1003.224488秒、强制回收、源／clean保持及Job0／CloseHandle均保留，整体不是PASS。新工作包须冻结精确后继并完成必要完整回归、逐入口职责桥接、18案／17scope／52义务当前独评与真实两相消费。旧草稿中的development声明须定位2a5，dcb31运行时须定位821e，不把混合历史重标成同一候选。先齐本地资格再统一推送／新CI；所需托管终态与制品全通过后，按原授权发行3.3.12、本机更新、实际加载和收尾。未来宿主仍只讨论记录、不预设版本或日期；下列日期段保留原时点。

## 3.3.12 压缩重试兼容与候选重核（2026-11-05）

沿原三条主线及条件发布授权继续，Root仍为源码／协议唯一写者。`2a5fa497`／树`afdfd8f8`／30成员包`549f8ae6`已在清洁隔离检出完整执行1454项，0失败／错误／跳过，源和clean保持、所属Job为0且句柄关闭。这只关闭该主体的本地完整回归；原CI五失败、`a8`完整集合三个失败及正式消费两见证格式失败各保身份、时钟和处置。

后续实际绑定发现新的宿主格式兼容缺口：原输入完整可读，但容量失败发生在远程压缩任务时，错误消息带固定前缀；宿主另有明确manual retry及新上下文，旧精确裸串判断仍拒绝当前回合关联。仅增加实见完整消息这一项精确白名单，错误码、原输入、来源、session／cwd、完成和启动归属、顺序、model、新输入／中断、暂停及写前重查保持；不剥任意前缀，不以压缩摘要的自述替代重试启动身份。已装3.3.11未热改；实际绑定与完整应用恢复仍须分别核验。

独立5000B切片内代码／测试净增4851B，未借旧额度或延长旧时钟。原分配把全局usable少记10000B，独立勘误恢复既有4854500B，容量／5%储备未变。合成实际v2重试／压缩／上下文形状的14变体中，旧runtime四正例失败，修正后Python3.14七个相关方法与Python3.10新增方法通过；源前后稳定、Job为0、CloseHandle成功。新增测试曾错误要求暂停时拒绝重绑，按原“重绑可更新合同但仍paused”语义纠正断言，未改产品暂停逻辑；所有失败和独评保留。这些证据不改签2a5或证明已装实例成功。

未来宿主适配的现行文案不绑定版本或日期，候选名单及当前只讨论记录的边界保持。同步包投影后重新冻结后继提交／树／包，复核当前逐入口／逐案依赖、实际来源和独评／两相消费，执行完整必要回归。先齐本地资格再统一推送和新CI；所需托管终态及精确制品通过后，沿原授权发行3.3.12、本机更新、实际加载及收尾。不重放已完成业务，不新增宿主或正式案例。下列日期段保留原时点。

首个r88本地提交`a18cac4a`通过development检查，product检查因根转发文件保留旧实现摘要而拒绝，完整套件未启动；原11.818秒尝试、源／clean保持、Job为0及句柄关闭各保原身份。现只同步该转发摘要，包内30成员及运行语义不变，代码／测试字节净增为0，仍在原5000B切片内；不放宽一致性守卫。后继精确主体须重新通过必要静态与完整验证，原失败不改签。

## 3.3.12 取消收尾修正与重新验证（2026-11-04）

沿原三条主线及条件发布授权继续，Root单写。原[CI #1058](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41780628950)已核全11项终态：5失败、6成功。其后`a8d3ee44`候选的完整本地1453项实际执行，两个方法中的三个子例未观察到取消后的主进程退出；整体失败。正式消费run01虽接受18案，两个A01／A02补充见证格式不符，整体不合格。原主体、断言、时钟、失败与资源后态分别保留，不能以局部绿、18案接受或最终Job为0代签。

独立隔离诊断观察到Windows树终止超时，版本查询返回后同一主进程仍存活；这支持修正该缺口，不逐一推定原三失败的唯一原因。既有版本查询先保树终止结果，失败且原ChildProcess尚未退出时，对持有的主进程句柄至多回退一次；只用真实exit／close事件报告退出。原取消原因、后代未知和恢复责任保持，同步回退耗时计入原恢复窗口，不延长窗口或扩大重试策略。正常成功、预取消及POSIX边界保持。

本片实施前独立分配6000B，代码／测试实际净增5875B，仅涉及两个既有文件。原r86的11796／12000B片、全局5110000B容量、5%储备、225跟踪文件及36000B主要指导限额保持。补丁已获独立产品／规格及实现／标准复核；应用后真实Python3.14的8个相关方法、Python3.10的3个方法通过，源前后稳定且所属Job为0、句柄已关闭。这些是受影响链路证据，完整后继资格仍待。

两个补充见证只把不合专用schema的附加分析元数据移到引用旁件，保留原业务事实、角色、时钟、义务、失败与历史独评；原严格验证器不改。修正后的签名材料单独验证通过，不代完整累计预算或两相资格。同步当前文档和包投影后，重新冻结精确提交／树／30成员包，重核原生输入、配置、逐案适用性与独评，并运行完整必要集合和真实observe／recheck。旧`a8`／协议rev18的准备不得直接签后继主体。全部必要本地条件齐后统一推送和新CI；全部所需托管终态及制品通过后按原授权发行、本机更新、实际加载和收尾。3.3.12仍未发布，实际安装仍3.3.11；不重放已完成业务或开展新增宿主适配。下列日期段保存原时点及仍适用的限制。

## 3.3.12 CI 失败修正与再验证（2026-11-04）

沿原三条主线和既有发布授权继续，Root单写。前一候选`b4026ac5`／树`21b106b2`的本地完整1451项和当前18案资格各保原身份；[CI #1058](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41780628950)已出现多个真实失败，不能由本地通过代签托管成功。逐项核全部11任务及日志，未结束项不算通过；不以重跑覆盖原失败。

本片只修已证的现有链路：Python3.10测试清理注册兼容、连接期限错误码在初始化／关闭竞争中的保真，以及当前宿主带明确原生来源的浏览器环境封装识别。保留Python3.10支持、原断言、进程容器与关闭顺序；浏览器信息仍是原始待审来源，不成为用户授权。身份、前缀、当前turn、暂停和显式对账守卫保持。实际已装3.3.11不热改，开发期接续只沿已审兼容helper和现有协议操作；该路线不冒充新版安装或完整应用恢复。

修复前在所属目录记录12,000字节代码／测试局部分配，原5,110,000容量、5%储备、225源文件及36,000主指导字节不变。先保留真实失败并做红绿／时序和来源反例，再核受影响调用者及独立审查；新候选必须重新绑定精确提交／树／包、完整适用集合、当前逐案依赖和四轴独评／两相消费。旧材料按当前差分决定复用范围，不能把旧PASS换签新主体，也不重放已完成业务。

本地必要条件齐后才统一推送新候选并核精确CI；全部所需终态与制品通过后，按原授权完成3.3.12发行、本机更新、实际加载、最终文档／日志与所属资源收尾。仍未发布3.3.12。下列r85及更早日期段保留当时事实和原失败，实时进度由当前接续及精确原件补充。

## 3.3.12 最终候选与统一验证（2026-11-04）

用户继续后按r84进入实际统一验证。3.3.12是已选本次工程目标，现从3.3.12-dev.1转为3.3.12最终候选；现有版本合同已覆盖，不新增运行／测试实现或后继版本。status=candidate-frozen与final-candidate-not-publication-proof只登记候选状态，ready、functionalCompletion及candidateEligible声明继续false。原18案／17scope／52义务、全部质量底线、容量／储备、既有局部分配和旧失败保持。

Root单写当前20文件改动，先核实际manifest／delivery／hostProjection版本及完整30成员包，完成必要源检查，再固定清洁本地提交和树；这些身份以实际回读为准，声明本身不证明冻结。原3.3.11发行／本机仍保持，当前候选不自动安装或重信任。

在冻结源的短路径完整历史隔离检出、独立短临时目录内运行现有完整产品集合，执行前重新核实际收集与原最低数／无skip／expected failure条件。先用同样的解释器、Node及现有WindowsJob核外层／内层容器可用，再启动完整套件；工作预算最多沿现有CI的240分钟，另保独立关闭窗口。执行者、源码、日志、超时、失败及所属Job实际退出各自留存，不把进程返回当全部释放；不在运行期间改依赖源码。

独立草稿并行准备逐案当前适用性、两个direct和A01／A02补充材料，当前候选身份未取得前保持pending。之后对精确候选／材料做现行四轴独评与observe／recheck；旧硬编码controller和旧PASS不直接重用。完整套件、精确本地资格未齐前不推送或启动新CI；满足原条件后再核新托管终态、必要发行和本机采用。长周期行为与净价值未知继续按原边界，不制造业务或扩大宿主。

## 本阶段汇总与统一验证准备（2026-11-04）

依用户继续指令，先核本阶段剩余验收和必要回归，再推进统一验证准备。起始main／HEAD仍为8fe93cd4，20文件改动与r83的225源匹配，Root单写。现有工程缺口已分别修复并有局部复验，最终两轴复审未留已证工程阻断；这允许收敛本阶段工程工作，不代新候选完整资格。当前3.3.12-dev.1开发包与3.3.11发行／本机基线保持分开。

| 原三线 | 本阶段已有结果 | 对后续的限制 |
|---|---|---|
| 宿主协作与整链保障 | 取消／初始化／替换启动接线、迟到效果保持和恢复诊断保真已取得所核消费者证据；r83的10方法和三静态各保精确源。 | 必须按最终字节运行完整产品集合并复核候选资格；原124整组失败、后续12项及旧VM六个子失败不改签。 |
| 普通任务能力选择与持续纠偏 | 真实开发中的指导采用、审查意见落地和失败触发修正有来源，未以调用率新增机制。 | 普遍自主、跨任务经验、自然停滞干预及应用侧完整恢复仍未由这些个案证明；它们限制对应主张，不成为每个局部修补的永久阻塞。 |
| 价值边界与对照 | 已核既有共同条件、观测者及六源用量；保留目录失配、预算中介、原失败与有效成果。 | 完整人工／账单及因果净收益未知，不用重放旧业务或制造任务补齐，也不把旧数据改签当前版本性能。 |

现行F01–F08、A01–A08及18案／17scope／52义务与3.3.11正式源保持一致；当前声明没有未绑定scope或case结构缺口，但这是定义检查，不是本候选执行通过。已按现有unittest入口实际收集1451个唯一测试，0收集错误、0重复；本次未执行该集合。静态方法名计数不能替代实际收集，1451也不是新设数量门槛。

统一验证按现有规则准备：

1. 收敛最终内容，选定实际最终版本，绑定清洁完整历史提交／树、30成员包及当前oracle／判定源；再冻结依赖检查的字节。当前开发包摘要不是最终候选身份。
2. 在短路径完整历史隔离检出、独立短TEMP／TMP／TMPDIR内运行完整产品套件，保留原最低数、全部实际收集、成功终态且无skip／expected failure要求。完整运行包含定向项，不重复累计。给整组工作和所属进程清理另设足够有界余量，原67项约274秒、124项约595秒不是新运行保证；超时和原失败不覆盖。
3. 逐案重审旧完整行为、失败、当前完整包／oracle／判定代码及条件叶。旧路线10条currentApplicability、6条parentApplicability只作历史索引；两个direct案entry-applicability与entry-coverage必须有绑定新候选的当前记录，不复制旧PASS，也不要求重播业务。A02的actual-53477及A01的actual-a01-96276ddf补充材料随新base和当前差分重审，不新造A04实例。
4. 为当前精确候选和材料取得product／specification／implementation／standards四轴、至少两名独立负责者的复核，spec与implementation分离。既有代码复审供来源参考，不直接代当前完整独评。复用受信observer经verify_product的evidence入口完成observe／recheck及最终来源、权限、actor、时效和clean守卫；旧硬编码controller仅参考流程。
5. 运行必要三静态，并按CONTRIBUTING在新鲜完整历史检出核精确已提交候选；工作树快照、功能资格与托管证据分别判断。阶段扎实且本地资格齐后才统一推送，核新精确CI及制品，再按原授权必要发行和本机采用／实际加载收尾。

本轮只完成盘点、实际收集和文档／机读对齐，没有执行完整套件、冻结最终候选或启动推送／CI／安装／发行。原容量、r80与r83局部分配、包字节、正式案例和判据不变；新增宿主仍只讨论记录。具体既有原件、收集及准备清单见[当前接续](CONTINUATION.md#本阶段汇总与统一验证准备2026-11-04)，不建立平行验收系统或用户操作流程。

## 阶段整合：恢复启动诊断与消费链复核（2026-11-04）

承接前三片，用固定8fe93cd4基线的20文件工作树作规范／需求双轴复核，Root继续单写；原修复、来源采用与对照分别保实际范围。初审核到恢复reader的具体遗漏：runner在取消覆盖启动错误时提供原错误及initialize请求关联，恢复消费者只保存取消码和process，丢了这份诊断；当前指南也误把它指向普通启动的nativeStartFailure。这违反本轮原有错误保真义务，不仅是文字差异。

沿既有targetRecoveryResource增加startupFailure，保存runner已提供的先前code／message／request；code缺省仍保null，process与上层failure各保原意义。普通启动仍从stateEvidence所指证据正文的nativeStartFailure读，恢复启动从targetRecoveryResource.startupFailure及process读；两者不混同。保留原writer、未审效果、unverified资源、期限与租约，不由新增诊断自动重试或结算，也不承诺shutdown后的恢复者幸存。

已有实际恢复初始化取消回归先在旧实现因缺字段失败，补线后通过并核持久status与请求／连接身份；这是固定协议消费者证据，不重放业务。沿调用链另确认旧recorder清理测试的VM未传Node AbortController，一方法的六个子场景均未到预期分支；只补真实内建后原断言通过。该方法不在原67项选择中，原失败和先前检查不改签。

本片另分配至多2000B代码／测试，仅用于原native-task-execution.cjs和test_native_state_mcp.py；r80的19958/24000B及4042B余额保原身份，不挪用。全局5110000B容量、255500B储备、225跟踪文件及36000B主要指导限额保持。开发身份3.3.12-dev.1、发布／本机3.3.11不变；按新包精确字节更新投影，本阶段仍待统一验证与必要发行，不提前推送、CI或安装。其它宿主只讨论记录。

## 对照共同条件、观测者与完整成本复核（2026-11-04）

依用户继续指令推进第三片，先核现有对照的实际共同条件、观测者影响与完整成本。沿r79三线、r80修复及r81能力采用复核继续，Root保留19个未提交改动并单写；开发身份3.3.12-dev.1、发行／本机3.3.11不变。优先复用原件，不重放已完成业务，不开展新增宿主适配，本阶段做扎实后统一推送、验证和必要发行。

四组既有观察按原版本、材料、顺序和窗口分别核准，来源与方法集中见[评价复核](../../research/evaluations/accord-toggle-v1.md#2026-11-04-既有对照的共同条件观测者与完整成本)。六份原始用量轨迹的独立离线复算吻合原数字，未确认新的运行缺陷或需要改签的过度归因；这不等于全部历史轨迹或完整成本已核齐。175项共同身份下的描述预算中介应保留，174／43目录失配仍不补签归因，正确成品及真实纠偏贡献也不抹去。

共同观测、第二臂额外比对、事前准备、Root／独审与恢复分别按实际来源解释；实验墙钟、Job CPU、模型报告用量和完整人工／账单不混算，缺账不记零。只对齐方法、现行记录及机器投影，不新增运行组件、分数、正式案例或每任务盘点。原判据、30成员包、代码／测试4743056B、r80切片和全局储备保持，整阶段及必要发行仍未完成；本片收存后按剩余实质缺口决定下一步，不能为填表制造任务。

## 普通任务的能力采用与纠偏核查（2026-11-04）

依用户继续指令推进下一片，先核普通任务的能力选择、实际采用与持续纠偏。沿用r79三条主线、r80的3.3.12-dev.1开发源码及3.3.11发行／本机基线，Root单写并保留首片18个未提交改动；本阶段做扎实后统一推送、托管验证和必要发行，本片不提前实施。新增宿主仍只讨论记录，不预设未来路线版本或日期。

现行入口、能力协调及核验指导已覆盖发现、选择、采用、重选、纠偏与退出，本次未确认新的运行断链；不以调用率补设计，也不为核查新增Skill、MCP、Hook、监管器或强制流程。具体事实见[有界来源复核](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-04-普通任务能力采用与纠偏的有界复核)，本片结果见[当前接续](CONTINUATION.md#普通任务的能力采用与纠偏核查2026-11-04)。

从已完成的r79真实开发取得宿主结构化见证：Root自行选取并完整读取第三方诊断指导，实际建立／执行了红绿反馈；受邀审查的具体意见先于对应补丁与整合，后来有针对性的检查核准；另有运行失败触发的归因修正、测试边界改进和复验。它们支持这一开发任务中的选择、局部方法采用与纠偏，文件读取不是typed Skill回执，初稿转绿也不能借作后续修正的验证。原124方法组的2个编码子失败、后续12方法及选择元数据更正各保原时序，不改签整组通过。

用户指定了调查方向，审查也受明确委托；因此不据此宣称未受提示的工作者择时、一般普通任务自动采用、完整Skill工作流、跨任务经验或Accord的独立因果／净收益。宿主、模型、用户指引、第三方方法和协作共同参与，缺少反事实仍是未知。当前元数据库存、加载、行为和价值各自判断，正文读取或某种MCP调用的有无均不能单独代签。

原三线继续：在确有交付的后续任务中关注会改变行动的选择／拒绝／重选及复验；必要信息用已有任务记录，不增每任务模板或全目录扫描。安全独立的来源、对照共同条件和全成本复核可继续，不因暂无新外部任务而停工，也不制造任务或重放旧业务取好结果。本片仅改文档与机读投影，30成员开发包、代码／测试4743056B及主要指导不变，r80的19958/24000B切片保留原身份，未使用其余额或增加正式案例。

## r79 首片：所属启动取消与迟到效果核查（2026-11-04）

依用户继续指令落实下方r79首片，三条主线、既有F01–F08／A01–A08及18案／17scope／52义务保持。原筹备已完成，现从洁净`8fe93cd483c6b49714cf8934ef451929f9ad9453`进入已证缺口的实际开发；源码身份为`3.3.12-dev.1`，正式发行及本机采用仍为3.3.11。这是当前修复的工程身份，不预定未来路线版本或发行日期；本阶段做扎实后统一推送、验证和必要发行，本片不提前触发。

已复现两处相连缺口：所属进程已spawn但factory仍等初始化时，取消未送达尚未返还的owner；workspace-write切换等旧peer关闭时取消，仍会调用替换factory。修复沿现有engine→factory→版本查询／runner传递Node取消信号，复用原所属关闭流程，启动前与实际调用前复核；恢复reader使用同样接线。保留旧peer关闭回执、原取消／期限原因、先前启动错误及实际进程后态，未由信号自动清pending、回收writer或放宽恢复。

责任分工保持：宿主提供原生请求及精确turn事实，Node提供所属进程和stdio的exit／close观察；Accord连接取消、保存请求／失败与租约、安排独立效果核查，Root或经核定的恢复承担者核实际本地／外部效果、原暂停与单写者。`turn/interrupt`可作为有条件的宿主能力评估，当前所选runner关闭路线未因此改为“所有动作都必须interrupt”。启动器／管道关闭不证明后代或外部提交已停，也不承诺控制进程退出后恢复者幸存。

本片使用固定协议及真实本地文件效果，分别核取消期间的所属停止、取消请求后才发生的效果、原失败／deadline／writer留存、未审效果拒绝和既有target对账；它不代普通需求自主择时、远端回滚或普遍价值。首片结果和本地检查见[当前接续](CONTINUATION.md#r79-首片所属启动取消与迟到效果核查2026-11-04)。新切片另分配至多24000B代码／测试，起始4723098B；容量5110000B、255500B储备、225文件及36000B主要指导限额保持，旧专项不挪用。剩余三线问题按实质后果逐项核清，充分覆盖即引用，不为清单制造新组件或新案例。

## 基于 3.3.11 的下一阶段准备（2026-11-03）

用户已确认进入下一阶段，继续巩固、深化与有限重塑，并授权按需要对齐开发指南、基线、计划、验收、机器投影、接续和未来计划。已发布并完成本机采用的3.3.11作为本轮可复核基线，发行身份与原始证据保持；当前筹备不预设下一发行版本或日期。上一阶段的“不自动开启新阶段”是当时的结束边界，不能覆盖本次新授权。当前事实集中见[接续](CONTINUATION.md#目标与当前写者)，宿主依据见[核查](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-03-基于3311的筹备复核)。

### 责任分工与本轮结果

先核设计预期、实际宿主和消费者，再判断组件与链路的薄弱处。适用的宿主能力可直接复用或共享；成熟生态可参与组合；Accord承担必要协调、衔接及有据缺口，不为拥有某项机制而重复建设。原生可完成也不排斥有实质净价值的其它路线。保障的提供者与结果责任分别确认，复用不能留下权限、效果、恢复或退出的责任空档。

第三方能力是通用对象，包括适用的Skill、工具、插件、服务、模型和库；Matt Skills只是已有样本。按职责、实际接口、可用条件、来源政策、权限、质量及全生命周期负担选用，不绑定作者或形式，不以调用率考核能力。简单且充分的路线直接完成；有实质理由时主动发现、选择、组合、采用、重选和退出，复用已取得的有效指导，避免逐轮全目录扫描。

| 延续主线 | 下一阶段需要得到的结果 | 首批有界问题与可核对后果 |
|---|---|---|
| 宿主协作与整链保障 | 输入→选择→执行→纠偏→恢复→核验→退出的适用责任可追溯；控制优先由合适的宿主或组合承担 | 先核“超时／取消→实际停止→效果对账→恢复”的消费者和失败窗口。已有超时、重试、broken状态、writer前后复核及独立恢复各保实际范围；不把超时返回、连接关闭或launcher退出当效果全部停止。 |
| 普通任务、能力选择与持续纠偏 | 在适用任务中有正确选择、有用采用和实际修正；必要保护与重复介入分清 | 用本项目后续实际改动或其它获准任务观察：由谁先发现、是否被提示、为何重选、改了什么及复验结果。用户指出后修复属于辅助事实；目录可见、正文读取和受控建议不代自主采用。 |
| 价值边界与对照 | 正确性、可靠性、人工负担和完整成本共同受审；比较条件与结论范围清楚 | 沿既有方法处理模型、权限、记忆、共同工具和实际上下文；区分调优材料与用于独立性或推广主张的验证来源，已知样本仍可用于有范围的工程回归。未知保留，不重放已完成业务筛好结果，不以少读Skill、少代码或单次token差签净价值。 |

第一片先从已有`coordinate_task_execution`→`native-task-execution.cjs`→`external-handoff.cjs`及所属runner，核取消／期限届满后迟到效果的责任窗口；它只是所选核查入口，不要求普通任务中转。复用现有源码、调用者、故障回归和宿主控制，定位仍未被足够证据覆盖的具体关系，再决定最小重现或修正。可并行处理不竞争写者、证据和执行资源的能力采用／文案一致性问题。没有新增已证运行缺陷时，不为完成清单制造产品改动；已有充分覆盖就引用并结束该项。

必要冗余、熔断、容错与恢复按故障、在途效果、执行环境和后果选择；不是每个组件必须自建一套。核对不响应取消的回调、迟到效果、失联或丢回执、source／权限／writer在调用期间变化、幸存恢复者和资源退出等适用反例。代码中的局部失效隔离不能泛称全局熔断；重试和自动接续仍不得绕过身份、授权、暂停、幂等／效果及单写者保护。

### 推进与结束条件

本轮使用原F01–F08、A01–A08及既有18案／17scope／52义务，不新增编号、常驻监管器、Matt专用路由或固定模式。开发任务可以是真实任务，合成或固定响应子检查仍只证明其实际范围；应用侧完整恢复、跨任务经验、自然停滞干预与普遍收益的未证条件继续各自保留。

本次筹备在责任／证据与首片问题明确、现有文档和机器投影一致、适用检查及独立复核完成后闭合；这不等于下一阶段功能或价值已完成。后续选择实际产品改动时，再估计必要切片成本、影响和版本身份，不挪用上一维护切片的剩余额度，也不把原预算改写为新测量。按实质变化复验最早受影响结果；若发现现有控制可由宿主可靠替代，核清消费者、失效与退出后再收敛。统一推送、托管验证和必要发行仍按实际阶段结果与相应授权，不以启动筹备自动触发。

技术字段`candidate-frozen`、`cycle.targetVersion=3.3.11`与正式包身份目前描述未改的交付基线，`ready=false`仍是非证明声明；它们不冻结当前文档筹备，也不预选下一版本。原始历史条件和失败不回填。新增宿主适配继续只讨论与记录；统一ChatGPT入口按上游真实接口、载体和授权条件推进，12月不是Accord的交付期限。其它未来候选与传播方向保留。

以下3.3.11维护、候选准备及带日期的进行中记录保留其原时点；当前工作以上述新授权和接续入口为准。

2026-11-03事实同步：本次维护补丁[3.3.11已正式发布](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.11)，精确源码为`3a39ed9815a36885262fd9bdeb802da9fb2aea13`／树`e1bc83f79ef17982d97d8af295672bb0abf3321e`，30成员包SHA256为`00ab358eb4199ea2d35ae0d6229e88541348ea2b246f28698cf05ac5abfcb36f`。来源／适用性消费通过18案／17范围／A01–A08／52义务；[CI #1056](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41615570280)全11项成功，18份原生制品与14份独立报告另核。同提交标签[CI #1057](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41632837505)也已全11项成功。本机30成员安装及持久来源已复核；正常重启后，当前聊天实际回读MCP3.3.11，原开发合同和当前输入已对账恢复，既有信任及其它用户组件保持。首次记录提交25a2f8fd及其三静态已核；末次终态账目单独核验、提交和读回，原生绑定退休与保留证据分别处理，详见[当前接续](CONTINUATION.md#目标与当前写者)。r78只对齐终态事实，不新增共识、实现或验收；发布源码与其后记录提交的资格主体分开，机器技术枚举及ready=false均不是实时发行结论，开发接续不代替应用侧完整恢复或普遍价值证明。

## 下一阶段推进与观察条件（2026-11-02）

### 2026-11-03当前阶段账目与收敛条件

用户要求沿三条主线核清剩余问题，并跟进其它有据的工程、指导与记录问题；本阶段做扎实后再统一推送、验证和必要发行。Root保持共享源码单写者。三位独立只读审阅分别核宿主／工程调用链、普通任务及经验／停滞指导、阶段与投影一致性；连同Root对当前CLI及Git读取链的核对，未发现新增可复现运行层缺陷。r74修正当前导航、历史账目与版本／阶段字段解释并完成精确三静态，至少两位四维复核支持进入统一候选准备；这不是新候选资格或发布许可。

| 当前事项 | 已有处置与仍须满足的条件 |
|---|---|
| 宿主与维护工程 | `willRetry`、同身份终态、EOF／期限及failed不重放的调用链已有区别回归；当前v5静态的Git读取已核到隔离环境。`check-snapshot`保留调用者排除并发写者、失败留存及仅成功移除所属检出的边界，不扩大为OS锁或完整验收。 |
| 轻任务、经验与无进展 | r73仅校准专门Skill的读取指针，一般核验及其它分支保持。已有任务内经验采用、适用性重审和受控语义观察；跨任务检索、自然停滞干预、候选实际选择及完整成本待各自条件，不据此新增监控、删保护或预签效果。 |
| 对照与传播 | 已有启用／未启用材料及一对条件匹配的有限观察，不再列“缺未启用组”。175项共同身份及140份预算中介各有来源；原174／43触发仍未知，完整成本／普遍净收益未证。现有素材只支持其范围内的叙事，不授权宣传或改写旧失败。 |
| 文档与机器投影 | 当前发行、本机采用、CI终态、记录读回及原生任务绑定退休的事实见[当前接续](CONTINUATION.md#目标与当前写者)及其精确证据；本表引用该事实入口，避免重复维护过期的进行中状态。r69、r74–r76、原3.3.10发行／安装603bde及冻结program保留历史身份；ready=false等技术声明不代实时结论。 |
| 资源及保留证据 | 当前已完成切片的所属退出／归档分别有证据，失败快照按工具规则保留。旧retry清理无终态仍未知，原路径封存、不复用，不声明取消或完成；新工作使用已绑定的独立路径。 |
| 统一候选阶段 | 精确3a39ed98／e1bc83f7已完成来源／适用性消费、必要独审、推送、CI #1056／#1057及正式发行；重启后当前聊天MCP3.3.11与原开发合同／输入对账已核，首次记录读回及三静态通过。末次账目保持独立核验与生命周期收尾，原案、失败及未知保持，不由本次限定资格推出全客户端新执行、应用侧完整恢复或普遍价值；之后记录提交须保自身来源边界，不自动开启新阶段。 |

### r74–r76候选准备的历史时点

以下保留候选准备当时的要求与观察；实际冻结、资格、CI及发行已由上方当前来源分别核实，未决责任以当前接续为准。

r74核对时，v5正式版本与`candidate-frozen`枚举的耦合使旧3.3.10技术字段容易被误作活动阶段冻结；当时的限定及来源保留于r74归档。r75先用3.3.11-dev.1／`in-development`明确本次开发态；版本差异复核及本地检查完成后，r76转为3.3.11／`candidate-frozen`／`final-candidate-not-publication-proof`，用于最终字节核验及仅本地提交。真实冻结以干净提交／树、包摘要与检查后态另行证明，声明本身不授资格。这是当次候选身份，不是未来路线版本承诺；稳定安装仍指3.3.10，资格布尔保持false。

版本守卫及旧／新合同分界只增加本次所选3.3.11，保留下一未选补丁及大版本拒绝。该既有文件切片在实现前另分配1,500代码／测试字节，实际净增366；原24,580／25,000维护切片及原预测不改签，当前代码／测试4,723,098，主要指导20,338、225文件和总容量／储备保持。没有借版本化新增运行功能、支持宿主或准入例外。

资格承接已定位到正式ef8bde2a的18案／17范围／A01–A08消费链；较新的3.3.10维护、独审与hot／cold适用性材料不能直接代签本次完整资格。旧正式材料包含current／parent适用性及两条直录，完整包和其它依赖实质变化时须按支持的路线重新判断。先绑定本次精确候选，再对受影响及持续条件补核，不能原样重放旧controller／worker、复制旧facts或把未传observer的静态0接收数当作旧案失败。

尚缺的必要F/A责任、真实恢复及其它受测条件按原判据保留，不用本表改成通过或取消。一般行为／收益未知也不自动成为每个局部修正的全局阻塞：先说明其约束的具体结果、依赖或主张，再决定相依工作能否继续。阶段是否收敛由当前具体处置和适用验收决定，不能由历史勾选、一次静态或CI颜色决定。

### 2026-11-03轻任务指导的触发口径

承接r72的下一问题，先核现有指导及一次实际读取，没有为减负重跑旧题。入口将普通“审阅或对账结果”并列为读取核验Skill的触发，而目标简介与正文要求按实质后果选择；既有轻量处理限制仍在，因此这是触发口径可校准的歧义，不是已证实的运行或性能缺陷。Root仅将该短语改为`Consequential result verification or reconciliation`，与目标范围对齐。其它并列分支、一般结果及资源核验、元指导原文、身份、授权与未知效果守卫均保持。

这不按任务名称或体量豁免核验：一次性、低后果且已有指导充分的JSON汇总仍须核输入、计算、输出与必要后态；付款／下游导入、依赖变化、失败或停滞、经验适用性、收益主张及不明资源等继续按实际条件进入专门核验。用户明确指定Skill的上位要求保持，用户无需选择新模式或参数。

两位独审支持该一处范围校准；六项已有入口、基础原文、路径／长度、fork恢复和通知不重复指导的回归通过，根／包内两个源码消费者读回一致。指导净增19字节，主要指导为20,338，代码／测试仍净增24,580／额度25,000，没有新增运行组件、测试实现或正式案例。私有核验器误拒与纠正分别保留，未按它修改产品实现。详细范围见[评价](../../research/evaluations/accord-toggle-v1.md#2026-11-03-轻任务指导触发的口径校准)。

当前修正只在开发候选，未安装或在业务中重测，不能签行为、用量或净收益改善。本机及原对照仍为原3.3.10主体，历史数据不改签。本片停止扩大指导改动；后续实际选择及完整成本由适用新材料观察，其余三线按已有明确问题推进。统一推送、精确云端验证和必要发行继续待阶段条件，新增宿主仍仅讨论与记录。

首次三静态中，开发检查通过，产品／宿主检查因开发投影仍列旧包摘要而拒绝；原失败保留。按现行`delivery.rule`独立重算30成员，只有该Skill一成员改变，当前候选聚合摘要绑定为`74e16f52ab5d09f2721b957005596adad0ad08d2a8da62f080dfc9b878a7de54`。旧`603bde`发行／安装摘要及冻结前身program保持，没有修改校验器或放松标准；这项当前字节绑定不构成发行或功能验收。

### 2026-11-03同进程新材料：条件核验与结果

用户继续上一项已授权路线：在每臂同一原生进程内完成准备和业务派发，另用一份新合成简单材料校准执行条件，不重跑已结束的原题。材料、判据及关闭→开启顺序在派发前冻结，模型请求同为Sol／high，进程配置仅切换目标插件；实际执行两次Root主业务派发，每臂180秒工作和统一30秒恢复。Root独审并接收独立执行副本，13项纯离线分支检查通过后执行；原测试断言失败和纠正分别保留。中立目录仅放输入，保留第三方及共同用户选择，进程级沿用禁记忆／项目文档、未信任目录和原权限条件，没有安装或新增信任。

本次问题是：在匹配已发现的非目标能力和源元数据条件下，目标插件开关带来的总效果。目标新增条目可能占用共同预算、改变别名或截短共同描述；这类可解释的中介效应应连同成本保留，不能只因显示文字不逐字相同就判外生漂移，也不注入补偿文本抹平差异。实际非目标身份、源元数据、其它共同指令／工具发生未解释变化时，限制归因；观察窗口不保证完整ready。文件评分失败不单独阻止另一臂，安全、资源和共享条件未决只阻止相依派发。

实验复用既有传输、WindowsJob、RPC截止及原生turn观察器，没有注入Accord SDK额外工具；继承中立cwd，处理早于ack的通知并拒绝未覆盖的原生请求，没有业务重放。两臂实际非目标目录均175项，末次API共同非目标307项、九类共同前导和完整工具定义一致；开启另有五项目标Skill及完整指导／回执。140份共同描述变短，固定源码10,000预算重建逐项吻合175／175及180／180，属于应保留的目标预算中介，原件和元数据均匹配，没有替代历史来源。

两份成果均正确、输入保持；每臂四个response ID的去重用量与原生／API累计镜像吻合：关闭107,325、开启124,328报告total tokens。实验总时长68.47／67.55秒包含准备和观察，不能签生产加速；完整成本与一般净收益未证。两Job均自然exit0、活动进程0、读线程结束，未观察到恢复超期；完整结果、有限比较条件和原失败见[评价记录](../../research/evaluations/accord-toggle-v1.md#2026-11-03-同进程新材料的有限对照)。

本片没有新增产品运行代码、正式验收案例或宿主适配，也没有为普通任务增加等待／盘点。宿主线保留“API窗口不代实际前导”的已用经验；减负线把完整指导及核验Skill读取的必要性作为下一有据问题，不能由一次用量差异判其无用；价值线已有一对条件透明的有限观察，仍不签普遍收益、跨任务经验、真实死循环干预或完整恢复。原两业务的具体刷新触发仍未知，不由新题追认。三条长期主线及阶段统一推送、云端验证和必要发行条件继续保留。

### 2026-11-03对照上下文追查与三线后续

用户要求先核清原两组实际上下文差异，沿原三条主线继续；新增宿主仍仅讨论和记录，本阶段做扎实后再统一推送、验证及必要发行。3.3.10已闭合的发布／采用事实保持，当前不预设后继版本。

原174／43目录差异已在冻结轨迹上稳定复现，同源控制完全一致；共同工具定义及其它共同前导指令相同，显示路径别名已按实际来源纠正。固定0.166源码区分插件发现快照、实际提示目录与描述预算，详见[宿主核查](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-03-技能发现快照与描述预算)。随后两次零业务模型观察在同一进程内均发现远端集合增长：关闭67→307，开启72→312，各增240项，晚期共同非目标307项逐项相同；没有强制刷新或创建业务轮次。描述预算重建与原提示吻合，但原业务没有远端刷新／身份关联时序，**不能追认具体触发点，或据此归咎Accord、宿主及网络**。原业务对仍不签因果收益／成本。

| 主线 | 本次处置与下一条件 |
|---|---|
| 宿主协作做稳 | 将异步发现、缓存失效、显示路径与实际提示分层核对；本次未证运行层缺陷，保留当前实现和身份／授权／效果守卫。API存在或单次查询不当作ready屏障。 |
| 普通任务做轻、经验与进展判断 | 把“库存相同不能代证实际状态”作为有范围的真实开发经验；不为普通任务增加固定等待、重复全量盘点或常驻监控。当前纠偏计任务内采用，跨任务记忆及真实死循环干预仍另证。 |
| 价值边界与传播 | 下组准备与业务尽量使用同一原生进程，先核有界观察窗口，再核实际模型前导的共同指令／工具和规范化目录。稳定窗口不等于完整ready；条件漂移只停依赖比较，原成品、失败和成本保留。满足条件后才另取新鲜材料，不重复旧题筛结果，不全局停用第三方造基线。 |

这轮只更新调查结论、评价方法和记录，不新增产品组件、正式案例或宿主适配。原91项适用回归及后续8项入口复验保留各自主体；零模型观察不累计为新功能验收。本轮代码／测试额度保持25,000字节，既有净增24,580不变；相关文档及机器投影按最终来源做本地核验，统一云端验证与发行仍按阶段条件。

### 2026-11-03已授权的新一轮切片

用户同意继续降低易变宿主依赖的维护成本，验证经验／无进展判断的实际采用，并做当前版本公平对照；成熟验证步骤复用属于这一轮维护减负。3.3.10为当前已发布基线，未来版本与日期不预设。Root统一修改共享源码，私有执行与只读审阅分别绑定所有者；本轮不启动其它宿主、常驻服务或新信任。

| 切片 | 必要结果与停止条件 |
|---|---|
| 宿主边界 | 以固定0.166 `error.willRetry` 契约补现有connection／session组合验证：可重试通知不冒充终态，异源终态不满足当前等待，EOF／期限／failed不伪造成功或授权重放。若现有实现满足，到此停止运行层修改。 |
| 维护入口与经验采用 | 复用既有三静态，提供一次显式、隔离的跟踪工作树快照检查；保持原输入与Git索引，记录原失败和源码漂移，拒绝不支持的文件状态。第一片不代管任意测试、模型、CI或发布。以本项目真实使用核采用，不能由入口存在签收益。 |
| 对照与传播 | 先一对全新简单材料，固定CLI、包、模型请求、共同指导／能力、权限、工作目录和判据，仅切换目标插件；实际输入／模型／结果和资源后态另核。完整成本、动态工具或隔离条件未证则限制结论；失败不救援、不为正收益重跑。真实开发本身继续作为观察材料。 |

本轮初始代码／测试事前增量上限20,000字节，实测基线4,698,152；维护入口及测试已用18,581字节，审阅后的私有retry测试另需3,064字节，Root在共享整合前将本轮额度调整为25,000，原分配与时序保留；沿用5,110,000总容量、5%／255,500储备、225跟踪文件与36,000主要指导上限。Root先私有记账后实现，最终按实际源码重算；不删断言、搬文件规避计量或降低必要F/A。此分配只支付本表已命名结果，不是自动增长额度。

用户另提出多宿主隔离与复用的布局问题，并明确新增宿主适配不属于当前阶段，仅探讨方案并记录在案。当前仅有一个在役适配包；[架构](../architecture.md#future-host-adaptation-isolation-and-reuse)保留职责、依赖方向、状态／权限归属及未来验收的设计方向。本轮不搭候选接口、适配包或执行跨宿主验证；具体适配和共享实现留待后续单独决定。

首批结果：`willRetry`组合回归满足既有语义，不改运行层；维护入口及当前开发Git读链已补，91项适用检查通过，随后8项入口复验含1项新增，原换行、外部路由及范围反例保留。当前v5声明在创建输出前确认，不扩修历史验证分支。维护入口的真实使用、最终精确静态与所属资源后态见[接续](CONTINUATION.md#三条主线首批切片2026-11-03本地)；没有据入口存在签省时收益。

3.3.10新简单材料已启用／关闭各运行一次，成品正确，但实际模型可见非目标技能目录及描述不一致，公平归因条件尚未成立。原观察器换行误拒与独立核准保留，不重跑已完成臂；[评价](../../research/evaluations/accord-toggle-v1.md#2026-11-03-当前版本简单任务与实际上下文差异)公开限定度量及未知。下一片先区分目标开关的间接上下文效果与远端发现／缓存变化，解决条件后再冻结新材料；不追加模型调用来筛出有利结果。任务内纠偏可计真实开发观察，跨任务经验、死循环干预、完整恢复及总体价值继续按各自判据取证。

本轮工程后态（2026-11-03）：3.3.10已完成精确候选验证、两轮同提交CI（#1054／#1055各11项成功）、正式发行、本机更新与重启后当前聊天实际采用，见[当前接续](CONTINUATION.md#目标与当前写者)。以下2026-11-02切片记录保留各自时点；本轮补丁收尾完成，三条长期主线、必要F/A及未证范围继续。后续工作不预设版本号，按新的具体问题与收益决定；本条同步工程事实，不新增实现或适配任务。

本项目自身的开发、排错、验证与接续均为真实任务，纳入实际使用观察；不再以等待其它项目的新需求作为推进条件。[本次开发记录](../../research/evaluations/accord-toggle-v1.md#2026-11-02-本项目真实开发中的经验采用)已核到recorder修正被后续handoff测试实际取回并采用。它支持任务内复用；受控子检查、跨任务推广、完整恢复、独立贡献及总成本仍按各自证据判断。

原生补验发现的0.166工具完成事件时间字段兼容问题已按固定producer契约修正，原失败保留；后继cold补验又修正了测试核验器的Windows路径表示比较。196项不同适用检查、三静态及全新实际CLI固定响应hot/cold路径已核，独立与移位证据检查通过，详见[接续](CONTINUATION.md#目标与当前写者)。它们支撑本轮有界工程修正，仍不代真实模型判断、完整应用恢复或价值。阶段统一收敛、精确候选CI和必要发行继续按原条件。

阶段边界已按用户纠正：此前勾选完成的是局部核查、记录同步与本地复核，不代表三条主线已经收敛。`d9c5d103`及CI #1053保留为该提交的中间工程结果，不能据此结束阶段或触发发行。继续处理有据的剩余工程问题，条件不足只限制对应观察和结论；待逐项处置清楚后，再统一验证并判断必要发版。

该轮CI现已11项全部成功；之后的本地修改另保留主体。普通输入的第二次整回执读取已给出处置：仅保留元数据检查的候选在6个维护者隔离场景中改变晚到读取失败处理，不能作为等价去重采用，当前保留原保护。此候选不再悬置为必须削减的操作；有新的实际负担或替代设计证据时再评估，不能为减负扩大失败路径的变化。

剩余五份根runtime已完成[逐项处置](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-02-根runtime的有限处置)：本轮保留四份有入口或耦合代价的副本，将纯内置依赖的handoff转为精确转发并闭合当前执行快照来源。该转发切片当时未改包实现；随后实际CLI补验发现并修正时间字段兼容，已随3.3.10完成必要补丁核验与发行。维护量与实际运行收益分别判断，具体证据见接续，不由局部处置宣称三条主线全部完成。

以下保留r69时点的依赖处置；当前剩余账目以上文[现阶段账目](#2026-11-03当前阶段账目与收敛条件)为准：

| r69事项 | 当时处置与下一条件 |
|---|---|
| 本轮工程候选 | recorder／handoff已简化，标准remaining覆盖已补；退役后隔离、第二轮和历史同文未证真实缺陷，保留保护；metadata-only写入候选不采用；其它四份副本保留。新反证或明确收益改变判断时再开相应候选。 |
| 本轮收敛与发行 | 当前差异、适用回归、静态核验、独审及资源后态已绑定；3.3.10包变更完成统一推送、精确CI、发行和本机采用。旧#1053保留原主体，后续候选仍按实际分发变化及原条件另判。 |
| 实际经验采用、无进展处置、完整恢复 | 已有本项目真实开发中的后续经验采用及同聊天压缩后续作观察，按实际范围计入。跨任务推广、实际无进展干预和完整恢复的未覆盖条件继续待证；不制造事故或改写正常追问。相关必要F/A责任仍按原判据保存，不用局部观察或机制测试签整体通过。 |
| 对照与传播 | 当前双语讲解稿可用于后续脱敏素材准备；完整成本、未启用组和因果收益尚缺，限制相应效果主张。既有案例不重演成伪造原生连续录屏，制作／发布权限与验收分别核对。 |

本表只保留r69内的工作处置，不是当前剩余账目或冻结／发行资格；不增加验收分母、改签历史F/A或取消未完责任。后续对照、候选与验收状态按上文现阶段账目和各自精确证据核对。

本节点评价校准：用户提供的[真实配置与澄清材料](../../research/evaluations/accord-toggle-v1.md#2026-11-02-真实配置任务与正常澄清)已核到工具前完整3.3.9协调正文及两轮来源。正常续轮、用户疑问和补充说明不自动构成缺陷或救援；应先核原需求／明确承诺、对应产品契约与实际行为，再分别判断偏差和归因。该例首轮已有正确入口示例，后续为正常入口澄清，未证宿主或Accord缺陷；不以此增加强制状态操作或专用组件。相关口径见[交互分类](../../research/evaluations/accord-toggle-v1.md#交互分类与问题归因)，原质量底线、正式案例和历史F/A保持。

用户同意三条主线共同推进。此前暂缺新的外部应用材料，本项目开发始终是实际任务来源；2026-11-02用户又提供一次自然维护材料，按真实范围完成只读核对，见[观察记录](../../research/evaluations/accord-toggle-v1.md#2026-11-02-用户提供的自然维护材料)。尚缺条件只限制相应行为、完整恢复和价值结论，不构成工程改进的全局阻塞；不为取得观察材料制造其它项目的维护需求，也不重跑已结束业务以求正向结果。

| 方向 | 现在可以推进 | 仍须实际条件 |
|---|---|---|
| 宿主协作与生命周期 | 复盘既有轨迹，核对公开接口、适配依赖及消费者；对已成立问题做受控回归 | 当前版本在实际任务中的普通完成、后续新输入及完整未完恢复 |
| 普通任务减负与经验采用 | 核对入口与已有采用来源，复用经验和无进展处置机制，排除重复实现；本项目已有任务内复用记录 | 尚未覆盖条件下的取回、适用性判断、做法改变与完整成本；已有局部采用不扩大为普遍效果 |
| 价值边界与传播 | 整理原失败、匿名证据、案例结构和拍摄提纲；准备公平对照的条件与原始度量 | 自然任务的实际交付、人工负担和总成本；受测条件充分时才形成对应效果主张 |

本轮进一步核查[普通输入与历史续轮边界](../../research/evaluations/accord-toggle-v1.md#2026-11-02-普通输入与历史续轮边界的受控核查)：未证正常退役后的全聊天阻挡；构造同文输入显示历史识别依赖文本，仍须核真实来源，不能直接放松守卫。隔离计数确认未绑定回执会累计读写，完整指导没有随每条输入重发；这些是逻辑操作量，不是实际开销或收益结论。当前保留持久化及恢复保护，继续判别必要性与可安全简化的部分。[已有材料讲解稿](LAUNCH-v3.3.md#已有材料讲解稿2026-11-02未拍摄)承接传播准备，真实恢复、自然经验采用和价值对照仍按各自适用条件取证。

尚未遇到所需的自然事件时，可在真实开发中做明确标注的代表性维护者验证，不必等待自然事故；预先写清工程疑问、输入、必要结果、负例和停止条件。模拟输入、真实执行、自然使用与收益证据分别记录。第三方能力的接口和消费者可先核，实际组合行为须待对应条件；不把受控测试改称自然业务事件或扩大为完整验收。

本节点第一切片已核六份重复 runtime 的真实消费者，并将仓库根 `carrier-recorder` 转发至包内现有实现，以精确源码摘要守卫及独立快照依赖闭合替代第二份完整实现；适用核验与独审已完成，精确范围见[接续](CONTINUATION.md#下一阶段本地推进2026-11-02)。该切片时其它五份保持，后续逐项处置见上；已发布插件包、历史完整副本和原始证据身份保持。经验／停滞指导的六个源码入口已输出相关触发和现有 Skill 路径，未发现必须新增 Hook 的断点；后续自然材料仅补其实际观察，不据入口输出预签普通行为。

18案例／17作用域／52义务及原 F/A 结果、身份、授权、暂停、输入和未知效果守卫继续保留。沿现有文档同步机器投影，不另建竞争计划；阶段做扎实后再按实际变更与既有条件决定统一推送、CI、必要发行和本机采用，不预设未来版本。统一 ChatGPT 入口仍是有条件的上游准备，官方目录和其它宿主不构成当前阻塞。

当前推进（2026-10-30）：用户开启目标模式后进一步纠正工作顺序：先核对从2026-06-21立项节点至今的官方宿主变化、实际载体与现有资产，再决定3.3.4之后的有据改进。当前调用链审阅和两对有限试行不能替代这份基线；CI全绿也只关闭对应工程核验。主线仍是巩固、自上而下有限重塑和持续迭代，而非以扩张为中心，不预设未来版本号或全面重写。现有方案、评价方法和既有结论均可质疑，变更须有影响范围、验证与回退依据。软件工程质量、不可抵消底线、任务原始度量和按需偏好权重分别记录。

本节点来源跟进（2026-11-02）：两份实际0.166载体的离线schema与消费者已核，见[结构化来源与剩余耦合](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-02-结构化来源与剩余耦合)。容量、输入完整性和执行关联分别处理；现有SDK已接容量通知，普通MCP尚无等价完整流，不以新文档或类型存在替换原守卫。补齐标准事件的2项回归及相关36项本地检查，不新增运行组件或正式验收案例；保留真实发送、环境断开语义及普通行为待证。这是r69范围内的来源与覆盖更新，不是新的扩张或发布决定。

本节点经验／停滞跟进（2026-11-02）：已完成[八组受指导的虚构决策演练](../../research/evaluations/accord-toggle-v1.md#2026-11-02-经验与停滞处置的受控语义演练)，响应与独审符合事先分支判据；未执行虚构操作，不等于普通采用、真实经验检索或收益。旧未验证解释的拒绝已覆盖，该八组尚未涵盖已验证经验的适用性重审。用户指南英文明确由指导要求Agent检查，避免暗示自动检查；未新增组件、正式案例或支持范围。

随后补充两类有别证据：一次自然维护中完整取得两份现有Skill，未见同份重复读取或手工状态仪式；独立补核与原任务退出码缺口分别保留，不据137,068ms推导收益。另做[经验适用性工程重建](../../research/evaluations/accord-toggle-v1.md#2026-11-02-经验适用性的工程重建)，先实际验证固定旧源码，再核当前单文件变化及恢复；保留旧事实而收窄新条件适用性，测试名精确化、断言不变。普通经验重审、真实恢复与价值仍按适用材料分别取证。回执生命周期措辞只是减负候选，当前没有足够因果依据改运行层或增加组件。

## 当前目标细化

承接 YIYUAN Accord 自 3.3.4 历史基线以来已经完成的工作，完成本轮系统性核查与第一轮有限重塑。3.3.4 和 CI #1033 保留各自历史身份；当前源码、发行、安装、实际加载、CI 和未完责任以最新可核验证据为准。复用仍然有效的成果，仅在依赖变化、失败或新证据影响结论时重核相关部分；不把已完成工作重新列为待办，也不把当前局部修复缩减为整个目标。

以用户给定的 2026 年 6 月 21 日立项节点为起点，先核对官方宿主变化、具体发布与协议来源、本机 Desktop、CLI、IDE/后端及 SDK、Work/Remote 等实际载体与可证入口，盘点通用契约、适配层、Skills/Hooks/MCP、第三方集成与交接、测试和观察器、文档与机器投影、历史证据、发布安装及 NEXUS 传播资产，建立宿主变化、资产、消费者和既有验收证据的对应关系。在已形成的基线上补齐会改变判断的缺口，不以穷尽全部历史阻塞明确问题的修复。

从用户结果与软件工程质量出发，核查通用层、适配层、原生与第三方协作、实际调用和开发治理与应用运行边界，有据保留、调整、替换、退役或补证；以巩固、有限重塑和持续迭代为主，不以扩张或全面重写为预设。承接 CI #1033 修复及后继核验、评价校准初版、隔离可信的启用/未启用对照和首轮有界试行，分别记录质量、人工负担、时间、用量、完整成本与未知；保留两对既有试行及原失败，不为求正向结果重复试验或宣称普遍收益。

按证据修复本轮实际发现的问题，贯通受影响调用链和消费者，同步目标、基线、计划、验收、机器投影、产品文案及更新日志。保留历史身份、原失败、暂停、身份与权限校验及全部未完责任；不预设未来版本号。仅在实际变更需要、原授权适用且精确候选验证和 CI 通过时办理必要发布、本机更新和采用核验。分别证明发布、安装、实际加载、完整原生恢复、三个原始结果输出和所属资源后态，逐项目标证据齐备后再结束同一 Goal；保留既有用量记录，不能用文档、测试全绿或单次发行代替整体完成。

本段细化同一已授权目标。此前独立 App Server 原位写入被活动写者拒绝，原观察保留；2026-10-30 按用户再次提出的核对与更新要求，已通过当前客户端的“编辑目标”原位保存并由宿主 Goal 查询读回。状态保持 active，创建时间、累计用量与预算未重置；未另建目标或接管其它写者。3.3.4 之后有效成果继续承接，原生状态恢复仍按实际来源另行核验，正文更新不证明恢复或整体完成。

随后用户关闭宿主目标模式，已回读Goal为空；上文为已明确任务的内容，不要求重新开启模式或以Goal状态代替任务完成。既有授权、原始结果和未完责任继续。当前对账与接续事实见[接续](CONTINUATION.md#目标与当前写者)。

此前债务核对原时点：优先纠正仍被消费的旧等待/旧加载状态，完成已确认的Skill目录增量兼容修复；连续局部补丁暴露相邻记录说明恢复消费者覆盖需改进。最初六份完整runtime重复已有真实消费者和一致性校验；当时根recorder已转发，其它五份待评估。2026-11-12已核后继共有三项转发共享，当前剩余范围以上方3.3.14首片为准，不重开已完成部分。两对试行、原失败、旧发行/恢复副本和3.3.4盘点保其历史身份；代表性、完整成本与未核入口仍是证据限制。当前摘要与历史过程分开，后续只补会改变判断的缺口，避免重复全量审计和为求正向收益重跑已闭试行。

当前前置基线见[宿主演进与资产核查](../../research/reviews/2026-10-30-host-evolution-and-assets.md)。区分官方发布、实际安装、当前加载、启用条件、行为与结果；结合消费者依赖判断保留、调整、替换、退役或补证。后续只补会改变判断的缺口，不要求穷尽所有历史才能修复已经成立的问题。现行必要F/A结果、身份/权限、质量及历史发行保持；新的适配、集成或传播仍按真实范围与授权。

## 经验复用与无进展处置的本轮改进

2026-10-31用户确认近期主线仍是**宿主协作做稳、普通任务做轻、价值边界看清**。在已有覆盖上补强经验吸收、复用及无进展重复尝试处置，是这三条主线的组成部分；不取代原优先级或扩大为新的通用记忆/监控工程。

1. **先收敛宿主适配与完整生命周期。** 核对“输入→执行→中断恢复→完成→后续讨论或新输入”，优先解决已结束任务对正常后续交流的干扰；区分宿主可充分承担的职责、Accord必要补充及其易变依赖，评估受支持的结构化接口能否减少内部记录解析。保持身份、授权、暂停和输入完整性守卫，异常只限制真正依赖它的动作，安全独立工作继续。
2. **以最小必要介入减轻普通任务负担。** 按实际风险核对重复读取已送达指导、不必要的状态操作和核验往返；同时确认复杂任务获得足够保护。由Accord与宿主协作调节，用户无需另学模式或参数。正确性、可靠性、权限与必要自动化不因减负退化；不把MCP次数或界面标签当介入程度，也不将旧试行增量全归因于Skill读取。
3. **围绕具体疑问使用新材料。** 保留简单任务作负担参照，再观察一个正常开发或研究任务的实际交付/人工负担，以及一个确有未完工作的中断恢复任务的遗漏、重复效果和接续成本；正常任务与恢复路径稳定后，再考察已有第三方能力协作。分别记录成品、失败、救援、人工主动时间、端到端时间和用量，完整成本未测则保未知；分开调优与验证材料。小型机制探针只支撑其实际子项，不替代这组观察或新增正式案例。

最初六份runtime的简化规划要求先核消费者和发布独立性，再决定保留、转发或生成；其中已完成共享的三项按3.3.14首片退出活动待办，其余三项继续按需核查。真实案例叙事、官方目录和其它宿主按原未来候选处理，不绑定版本或日期。现有纠错Skill和A03已有相关要求；职责声明、运行接线、普通行为与实际价值分开判断。本轮不预设新增Skill、MCP、Hook、记忆服务或常驻观察器。

任务内按需保留尝试条件、待区分问题、实际结果、已发生或未知效果及下一判断，优先复用宿主记录和现有状态。跨任务经验另核来源、适用条件、反例、失效与存续权限；经验证的确定性教训可进入已有校验或回归，未确认成因保留为线索。保存不等于检索、正确采用或后续少犯错，经验不授予权限，不自动传播到其它项目或改写用户选择。

无进展须结合必要成果、是否减少不确定性或建立前提判断，不能仅按报错次数、耗时或文件变化判定。合理瞬态重试、等待条件变化、必要复核及有区分力的反例分别保留。处置先核实际效果与原失败，再改变有依据的前提、缩小工作单元或调整路线；必要时复用其它能力、独立复核或支持的接续方式，只将真实决策和执行边界交还用户。停止无效尝试不取消目标，安全独立工作继续；不重放未知效果，不降低质量或绕过权限。

上述判断与结果职责属于通用层；真实事件、经验载体及受支持的反馈、拦截或取消路径由适配层承担。Skill提供分析与处置指导，小型可测试实现承担必要记录与判断，MCP和Hook按真实触发与控制需要选用。提醒、拒绝后续调用和取消已启动执行分别验收；当前注册没有逐工具停滞观察，不能由Interrupt事件或新增文案声称万能中断。第一有界实现切片是已定位的退役后旧失败确认信息丢失，保持新失败、其它会话、并发、身份及恢复保护；候选和实际采用状态见[接续](CONTINUATION.md#目标与当前写者)。原18案/17scope/52义务及F/A不增减，不重跑未受影响的历史业务。

本轮对既有试行的只读逐响应复算及负担限制见[负担分解](../../research/evaluations/accord-toggle-v1.md#2026-10-31-既有轨迹的负担分解)。当前实施补强既有核验Skill的经验取回、必要尝试记录与语义进展判断，入口沿用现有专用Skill触发；提醒、拒绝、取消和普通行为仍分别举证，不新增职责或由语义审阅改签验收。

用户选定的[真实未完应用观察](../../research/evaluations/accord-toggle-v1.md#2026-10-31-真实未完应用的安全接续观察)已产生续作证据，也暴露原观察窗超时、源原生状态未绑定、调用方误判及交互控制阻挡用户的问题；不签完整恢复或因果收益。按证据补强既有读取实现和两个Skill分支，保留原失败与后续追加业务的各自主体；不为求合格重放已完成业务或新增正式案例。

## 当前目录与快照兼容修正

3.3.7实际加载后的Skill目录拒绝、完整快照变化信号和已有环境组合误拒已合并修正。3.3.8已按精确213d、CI #1046全11成功及原条件正式发布，本机更新、当前聊天实际加载和完整状态恢复均已核；同一213d的标签CI #1047也已全11项终态成功。本轮核查、校准初版、两对有限试行及必要兼容修复按各自原范围收尾，逐项证据及生命周期记录见[接续](CONTINUATION.md#目标与当前写者)。3.3.7是更新前已验消费者，原发行、失败及未来证据限制保持；有限结果不代表普遍收益或全部宿主覆盖。

目录字段按固定官方producer分类，未知部分继续未决；完整快照只增加原始记录变化信号，不从快照获取授权。新增信号会影响旧持久游标，故须同时核旧前缀身份与字节不变下的旧/新摘要算法兼容，以及当前调用游标对后到快照和输入变化的拒绝；不得要求用户反复补输入绕过旧来源缺口。详细接口见[任务状态客户端](../task-state-clients.md#宿主工具目录增量)。

初版私有目录候选净增8,901字节；Root在共享接入及后续补充实现前为整个切片分配20,000产品/测试字节，以3.3.7实测4,808,664为基准。总容量5,100,000、5%余量255,000、可用4,845,000、225文件及36,000主指令上限保持。补充候选同时验证旧游标升级兼容，不删除断言或放宽守卫以迁就容量；最终按精确源码实测与审阅。上述为候选阶段的分配与顺序；当前105回归、三静态、独审及精确CI/发布已完成，本机更新和加载分别按接续实证。完整任务及三个原始结果不缩成发版。

## 当前用户目标控制兼容修正

以下保留3.3.7阶段的修正与验证记录，当前新增工作见前节。

当前3.3.7发行回读：[3.3.7](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.7)于2026-10-30T11:54:44Z正式发布，Release428975932，draft/prerelease均false；标签与Release目标均为精确`d972da27bdd02670628057d45cf4e69c65b5d2f1`。[CI #1043](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41039765605)全11项终态成功；30成员包SHA为`79e5a53b74bee1c71d3732bce9158cc0449baba1c9a09764d9520a0fd7718743`。发布、本机安装、当前聊天实际加载及完整重绑分别按[接续](CONTINUATION.md#目标与当前写者)的实际证据判断。下列候选阶段、旧发行、原失败、预算和全部F/A判据保其原主体。

用户重启后，3.3.6已由当前聊天的MCP实际加载；当前来源仍在完整的`user.goal`状态变更处拒绝，随后有独立`thread_goal_updated`状态事件及精确匹配的人工输入。这是当前适配读取缺口，重启与人工输入已成立，不重复要求用户提供。固定官方0.166 alpha源码区分用户目标指令与宿主状态观察：二者都应保留来源、正文和变化，状态快照不补造用户指令，目标指令不按环境背景忽略。独立注入的控制身份、物理顺序与保留输入顺序分别核验，不用`auto-compact`前缀代替身份关联。

修正限于现有输入定位、扫描、变化信号、来源分页、显式对账及受影响的Goal/人工续轮调用链。完整目标替换、状态变更、清除及被宿主省略的正文分别处理；保留暂停、恢复、输入水印、原件摘要、并发与有界读取校验。状态active不自动清除本地暂停，complete不代替任务验收，快照不新增权限；没有明确协议依据的事件保持未决。不新增Goal数据库、常驻控制器或新工具。完整原生恢复仍须候选验证、实际来源审阅与当前回执下的显式重绑。

实现前已为该具名切片分配60,000产品代码/测试字节，以3.3.6实测4,762,451为基准；接入前将总容量从5,030,000调整为5,100,000，保留5%即255,000余量，可用4,845,000。225文件及36,000主指令上限不变，原分配、失败和全部F/A判据保持。按实际增量复核，不能删断言或降低验收迁就预算。实现阶段选择3.3.7为这项实际运行时修正的补丁候选，3.3.6发行与本机安装保其不可变身份；新候选只在实现、独审、精确CI和原授权条件成立后交付，不预设后续版本或恢复完成结论。

修订候选已接入现有文件：保留原3.3.6拒绝、首版根身份/未知控制和第二版类型反例，分别在后继修正中补验证。最终私有16组专项检查及独审通过；第二版86项组合保其原主体，未把复用称为重跑。接入后101项受影响回归和三项静态全部通过；225文件精确副本一致、源未变、测试进程归零且副本关闭。产品/测试实测4,808,664字节，净增46,213处于60,000切片内并保5%余量，主指令20,300字节；30成员包及196本地链接通过审计。最终源码对本次真实输入的只读status与三份完整来源页成立，原输入/检查点摘要未变。接入时的版本投影、旧包摘要及身份扫描表达拒绝分别保留，仅同步声明、自然语言和同值局部表达，未放宽校验。该候选阶段精确CI与必要交付仍待核，不据只读结果宣称重绑完成；当前发行及采用分别以上述回读和接续为准。

## 当前设置控制修正

后续发行状态：精确`fc30f8e6b8cc796623a96cfec9c79af184057151`的[CI #1040](https://github.com/yiheng8023/YIYUAN-Accord/actions/runs/41015677485)全11项终态成功；[3.3.6](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.6)于2026-10-30T08:13:14Z正式发布，Release428784998，标签与发行目标均为该提交，30成员包SHA为`d6260cd6c34fd38133541789e2662f54b685f19eac411b893da4b87e7a4e4a30`。下列候选阶段观察保其原时点，原失败与3.3.5发行身份不变；本机安装、当前聊天实际加载及完整原生重绑分别由[接续](CONTINUATION.md#目标与当前写者)中的实际证据判断。

3.3.5已按精确CI发布并在重启后实际加载。新现场来源仍被`response_item.configuration_update`阻断；固定0.165与当前0.166 alpha源码均已有该类型，因此这是读取覆盖缺口，不把它说成新宿主新增权限。它是后端按历史位置解释的推理设置控制，必须保留外层宿主来源、原序、摘要和控制变化，不能全局忽略或当人类授权。

设置控制首版选择3.3.6为该具体修正的补丁候选，当时正式发行仍为3.3.5。限定支持已核producer的外层标记与推理强度形状，未知额外控制保持未决；同一识别覆盖输入定位、输入扫描和Goal归属，独立投影设置观察并使后到控制失效旧游标。暂停、身份、恢复、读取窗口和全局benign追加规则不变。私有12项限定检查及真实来源只读扫描已有证据，当时仍有Goal和页面背景两条来源待显式对账；接入后78项受影响回归及三项静态已通过，225文件冻结核对与资源关闭成立；实测4,749,174产品/测试字节。精确托管CI、发行和完整恢复仍须分别验证。

前瞻切片先10,000字节，私有初版实测9,771；接入前为版本投影及对应测试再分配1,000，合计11,000。按协议支持有界custom值并增加区别例后，私有修订实测10,341，保留原估计及超出初估的事实。原4,738,641基准、5,000,000总容量、5%余量/4,750,000可用、225文件及原验收条件均保留，不删断言压预算。最终度量与状态见[接续](CONTINUATION.md#目标与当前写者)。

补充实际兼容核查：已推送的`7190ca70`仍在真实新轮次上拒绝工具目录增量和新的根 Goal 启动。固定官方0.166 alpha源码证明，工具目录可按合并补丁记录，Goal恢复后也可能以自身为root、parent为空；它们分别是环境观察与新的原生执行形式，不是权限或旧父子关系。当前3.3.6已接入这两个已证缺口的修正，保留原正常结束、身份、时序、完整来源和暂停/恢复校验；已知旧root不可冒充新根。原候选CI和失败保留各自主体。修订通过85项受影响回归、三项静态及独审，固定源码的实际只读新根关联成立；实测4,762,451字节、30成员包d6260cd6。精确新CI及原发布条件仍待核验，完整原生恢复不由只读结果代替。

在新实现前为代码及区别回归分配25,000字节切片：以4,749,174字节为基准，总容量由5,000,000调整至5,030,000，仍保5%即251,500字节余量，可用4,778,500；225文件和主指令上限不变。原估计、原失败与全部F/A判据保持，最终按实际度量核验。

## 基线之后的首项修正

已核宿主演进和资产消费者之后，现场来源与实际MCP复现确认两类兼容缺口：宿主Goal上下文挡住后续用户输入定位，自动Goal轮次缺少执行归属关联；独立审阅另发现未中间对账的Goal与人工续轮组合缺口。当前选择3.3.5作为这些实际运行时修正的补丁候选，不预设后续版本。3.3.5已在精确CI及发布条件核验后正式发行；3.3.4保留本轮盘点基准身份。本机安装及当前聊天加载仍按各自后态核验，详见[接续](CONTINUATION.md#目标与当前写者)。

实现限定于可信来源内的已观察形状：独立保存Goal运行时上下文，保留完整原文、顺序、摘要和待审记录；核验正常结束、宿主触发、父/root轮次及上下文，通过有界前驱证明组合人工与Goal执行。它不把Goal当人类输入、不替代宿主Goal状态和预算控制，也不清除暂停、恢复和来源守卫。目标/预算解释由当前Agent承担，实际派发仍归宿主。严格形状以外和未经证明的组合保持未知，详见[调用指南](../task-state-clients.md#goal-运行时上下文与自动续轮)。

初版候选`7805dc61`通过19组合成/固定源MCP区分检查与独立源审；当时真实来源的输入扫描由origin-unavailable变为observed，未证明跨轮执行归属，真实回执/检查点字节不变。这不等于安装或原生绑定完成。接入后19组新增与35项既有守卫共54项通过；身份扫描对官方枚举的同词误判已按具体数据结构修正，保留直接表达式消费反例及原身份守卫。接入后三项静态及24项身份、协议、版本回归通过，与54项运行时合计78项；实测225文件、产品/测试4,709,047字节、主指令20,300字节，检查副本与所属进程已关闭。精确候选CI、发布条件和本机采用仍待核验。旧工程78d2fda2的CI#1034已11/11成功，只关闭对应夹具修正。产品/测试前瞻容量调整为4,970,000字节，保留5%余量及225文件/36,000主指令上限；原估计、失败及最终度量分别保留，不删断言换取预算通过。

当前修正核验：最终记录兼容及晚到输入闭包已接入，68项受影响回归、三项静态与独立审阅通过；22项未变身份/版本结果按依赖核验复用。真实新回执下限定来源段可读、pending空，完整原生重绑和本机采用仍未完成。实测225文件、4,738,641产品/测试字节、20,300主指令字节，30成员包和123链接通过审计，检查资源已关闭。上一主体`7805dc61`的CI#1035已11/11成功；当前`9825f03f`的CI #1036已全11项成功，真实自然Goal续轮的来源/执行归属只读增量与独审成立；3.3.5已正式发布，不用旧绿替代新主体。完整原生重绑及当前聊天实际加载仍按接续核验。

## 已有工作与范围

真实来源反证与后续范围（2026-10-30）：`7805dc61`候选的输入读取已成功，但与生产预检同构的只读执行关联仍拒绝当前Goal轮次；原回执、检查点与候选字节保持。首拒为同线程/轮次的`token_usage_record`；同一真实历史还含输入完成投影、协作输出、压缩、完整宿主状态和设置记录，需要逐类核清。读取覆盖不等于执行归属；执行归属成立也不等于权限未变、恢复完成或新增授权。发布保持未决，CI成功不能覆盖该反证。仅在原有归属证明中修正已证记录形状，保留原始失败、父/root身份、正常结束、时序、控制与恢复守卫，不放宽全局追加白名单。为必要局部实现及区别回归前瞻增配20,000字节，原75,000字节切片上限保留历史，新合计95,000；总容量调整为5,000,000，保留5%即250,000字节余量、225文件与36,000主指令上限。此分配不改变验收或发布条件，接入后须实测。 独审随后确认，正常已绑定路径的保留游标从turn_context开始，不能把缺少其前置task_started误设为新的必需条件。为复用已经接受的锚点身份并增加矛盾反例，前瞻再分配4,000字节；本次记录兼容切片合计24,000、总命名增量99,000，5,000,000总容量及5%余量不变。原20,000估计与首版18,939字节保留，不降低新Goal边的来源和身份证明。 v2接入后88项相关回归及三项静态通过，检查资源关闭。随后用户提供的新真实回执在原窗口内仍被同轮协作记录阻断，定位为retryOrigin未复用记录识别的调用闭包遗漏；原窗口耗尽、新回执生效与该格式拒绝分开保留。为同一兼容切片的共享识别和晚到输入区别回归前瞻再分配6,000字节，切片30,000、总命名增量105,000；总容量及5%余量不变。原24,000估计、v2净23,971字节及检查主体不改签。该分配已在v3接入前登记；v3实测净增29,594字节、适用检查及资源后态见上方当前修正核验，原估计和失败继续保留。


已完成文档维护（2026-10-29）：按用户同意的外部读者结构重构双语 README，明确通用设计与当前 OpenAI 适配分离、无需先学宿主设置与能力、插件启用和首次 Hook 信任。首页承接定位、场景、开始使用与关键限制，细节由[双语用户指南](../user-guide.md)及既有技术和证据文档公开承接；宣言留在愿景与共创。`affcc5c4`及图示精简`36b50259`已推送，双语实际渲染、三项静态、本地链接和适用独审已核，详见[接续](CONTINUATION.md#目标与当前写者)。该文档整理时[公平对照协议](LAUNCH-v3.3.md#启用与未启用对照准备)仅完成准备；后续已开始的有限试行按[评价记录](../../research/evaluations/accord-toggle-v1.md#2026-10-30-首轮有限试行)核定，不继续将实际对照一概列为未来工作。尚无可推广的收益结论，未制作或发布传播素材、改动产品包、信任配置及发行身份；完整性、自动化和质量要求不变。

现行入口核对：2026-11-14将命名对齐为ChatGPT/Codex，并将[官方插件说明](https://learn.chatgpt.com/docs/plugins#use-plugins-from-a-supported-surface)与具体构建的IDE实际参与分别核对。通用文档仍称IDE插件不可用，仓库却保有原生界面、指导／MCP及有限输入恢复实证；保留VS Code已选路线，不统一排除，也不推广为所有构建完整支持。VS Code终端CLI、SDK后端和IDE原生加载保持各自主体，共同机制按适用条件复用。云编排Work不支持插件Hook，Synced Work管理员MCP Hook不替代本包命令Hook。具体版本和条件见[入口说明](../user-guide.md#当前入口与运行条件)，旧验收不改签，新宿主范围不扩张。

已完成发行与维护：3.3.8 为当前正式发行，3.3.0–3.3.7 保留各自身份；基于3.3.8的未发布工作修订不预设下一发行版本；文本对齐、根会话兼容修复、安装与发布后 CI 的实际事实和限制见[当前事实](CONTINUATION.md#当前事实)。历次授权、原失败、判据及处置全文保于[精确历史节点](https://github.com/yiheng8023/YIYUAN-Accord/blob/78d3525fc41441a724456a3ee3abaf65b75401b1/docs/operations/PLAN-v3.3.md#L11-L27)，不改签主体，也不重新列为活动工作。

未来方向按用户已确认的结果规划：以3.3.2为可追溯节点持续迭代，先核宿主、Accord与第三方的职责协作、耦合和组合，再以公平的启用/未启用对照检验作用与价值，据新证据更新NEXUS传播素材。官方公开目录是可探索的分发渠道，不构成产品价值或后续迭代的阻塞条件；其它宿主适配等既有候选方向保留。未来不预设具体版本号，不把这些方向当成已执行验收、上架或社媒发布授权。

当前范围保持已选本地OpenAI路线、17个必要scope、十三职责及F01–F08/A01–A08。精确`ef8bde2a`的18案/17scope/52义务资格与11项CI已通过，[3.3.2](https://github.com/yiheng8023/YIYUAN-Accord/releases/tag/v3.3.2)已于2026-10-28正式发布；本机安装、包字节及当前聊天正式版加载和任务恢复均已核。证据与剩余责任见[当前接续](CONTINUATION.md#当前事实)。3.3.0/3.3.1保持历史身份，传播、其它渠道及其它发布仍按各自授权。

发布后用户要求重核功能实现及发布依据，并明确所举功能不是范围全集：动态按需不能替代需要时可实现、可触发、可闭环的证明；默认显式Skill的受托协调是通用要求，不限Matt。本次已定位普通入口可达性与A02/A05证据映射缺口，**全面达到设计预期的结论重新核定**；原发行、CI及限定主体的准入保其历史身份。R2/R3按这些实质发现重开受影响责任，A08整体结论不得越过上游缺口；先修必要连接或映射，不靠缩窄措辞、新案例计数或重复已闭业务收官。详见[当前核查](CONTINUATION.md#发布后功能实现与验收依据复核2026-10-21)及[全F/A影响复核](../../research/reviews/2026-10-21-functional-realization-release-audit.md)。该次来源诊断本身不改签历史材料或授予新的发行处置。

随后用户要求全局逐行审查、工程改进与一致性核验，并明确“接下来该干啥就干啥吧，再发一版就好了”。据此继续必要修复，Root选定3.3.2为本次发行目标；沿原必要功能、质量、真实整体证据、精确候选独立审查及托管CI条件发布，之后核验公共后态，并沿现有授权更新适用本机入口，不重复请求相同许可。当前已有来源绑定的结果义务准入门、能力盘点/准备桥、普通根任务的MCP接线及外源协作式有限接管；默认只读，声明范围写入须另核有效限制。这些修复及真实行为按后续各自原件核定；当前未完范围以当前接续列出的精确候选边界为准。局部单元检查不构成完整实现、整体验收或发布资格。R1的Stop自动续轮继续撤回；本次不增加未来宿主、传播、账户或信任权限。

用户已要求子任务模型与推理强度按需动态选择，不必继承Root；现有胜任配置可以保持，主模型/模式与第三方的既有选择持续有效。支持、可用性、派发、安装、加载和实际参与分别核验，未涵盖的新信任、账户、数据或重要费用另守真实授权。兼容Node按README的普通共享依赖处理，不等待可选Setup或零Node安装工程；Cloud当前适配已取消，未来另议。

2026-10-25按真实53477采用链核清一个验收表达缺口：旧1935推荐实例已结束，后来的独立Skill采用不能改写成其原episode行为，也不能因没有这条因果桥便说实际采用没有发生。在完整原case当前准入之外，现有观察envelope可显式提交独立`obligationEvidence`，首版仅裁定现有A02的受托管理源选择及explicit-only Skill原生加载/有用采用两项。它保留补充执行自己的实质前绑、角色/入口/权限、operation/episode、原窗口、源/包和当前差分、全适用质量及逐义务负证，经独立四轴、两相和最终守卫后才计精确义务；不加入acceptedCases、不修补原expected、不修改v1–v3同episode守卫，也不跨episode拼接父项或整个R3。事前已有真实效果边界不要求当时另登记评分case-ID，事后声明不能代替前绑。全部18案、17scope、52义务、原质量/场景及发行合取保持；此表达修正不预授53477资格或改签其超时。具体判据见[验收](ACCEPTANCE-v3.3.md)。

2026-10-25独立核清真实Root纠正链的另一个表达缺口：原生授权与实际写入、受影响成果修正和有效事实保留已有来源，不能改写成另一个CLI实例。当前未完工作先绑定真实Root范围，再新增仅裁定既有A04后态叶的typed v2；v1仍要求原完整base准入。v2与case/scope准入分离，不供整案行为、质量、场景或父项组合贡献；保原cx-cli路线、18/17/52及全部质量/发行条件。已有动作只按原身份作为历史来源，新规则不追认旧CLI或补造历史前绑。代码、精确材料独审及实际来源消费须分别验证，声明或检查草稿不授该叶或全A04通过。判据见[验收](ACCEPTANCE-v3.3.md)。

该具名实现与区分回归新增两个明确路径。f2精确静态正确拒绝219文件及4,432,429代码/测试字节超出原218文件/4,620,000字节可用配额；本次先集成后核配额的准备疏漏与原失败保留。按已核模块必要性和约50KB增量，将此工程容量分配为220文件/4,700,000字节，原5%字节储备保持235,000、可用上限4,465,000，36KB主指导限制及全部功能/质量/案例/发行条件不变；不是为指标改判结果，最终精确检查仍须成立。原配额全文保于f2不可变源码；本次两个独评缺陷的最小修正包括在此增量内，不另建容量系统或周期性审计。

2026-10-25生命周期来源复核发现SDK package-lifecycle的条件性表达缺口：即使具备充分完整来源与独评，function分支因claim拒绝、parent分支因scope拒绝，材料尚未审查便恒拒。规范复核确认没有永久锁在原包的要求；现只补该现有scope的完整parent/v2、v3，v1五类及其它scope/function不变。原21叶、条件/角色、资格和时间、整包、源码/规范差分、质量、独评、两相和最终来源不减；实际桥接仍须独立成立。现成f990 POSIX/hot原件证明当前包的一些真实机制，却不等同原Windows/base，不能通过改版本/runner、删额外记录或把未知进程数置0来授资格。此修复不增加案例或发布门槛，不要求重放已闭业务。

该切片只改既有admission与contemporary回归，无新产品文件；原10,000B预估和10,307B草稿越估保留，经必要区分回归/可读性核对前瞻分配12,000B，最终净增10,525B（生产423B、测试10,102B）。总体220文件/4,700,000B、5%储备235,000B、可用4,465,000B及全部18/17/52/质量/发行条件保持，不以压缩说明或删断言掩盖估计误差。

2026-10-28历史准备阶段（后续接收见当前接续）：按既定全局工程及透明代表性验收授权，Root核清A01剩余模糊目标叶的可行路线：原B26四输入明确，不能改称模糊，也不必永久等待不存在的新历史。保留原案完整准入、13expected、18案/17scope/52义务，在现有obligationEvidence增加仅支持该A01叶的base-backed v3。补充使用自己新episode/operation，先绑真实入口、请求者/执行者/消费者、权限、有限工作/核验/恢复及单写者；实际cx-cli普通输入的真实歧义须经可读来源中的有据解释或必要澄清，形成可用要求并实际支配行动，要求与成品身份/hash贯穿消费者有用采用，后核资源。维护者可用明确合成资料开展前瞻代表性验收，不冒称客户、强制提问或代写成品。完整原案、源/包/规范差分、全部质量/负证、四轴独评、两相及最终来源/时效/base守卫保持；不放宽原v3同episode，不改A02/A04通路，不贡献case/scope/父项组合或自动授A01/R2R3/发行资格。在该准备时点仅推进表达与验收准备，真实语义行为尚未证；后续962实际接收保其新主体，不倒改本段准备事实。具体规则见验收。

本文件是当前目标、设计取舍、历史处置和下一步的统一入口。[基线](BASELINE-v3.3.md)提供 F01–F08 的详细结果定义，本计划内的 S0–S5 工序定义依赖和交叉作业，[历史试验记录](PROCEDURE-v3.3.md)仅保留带日期的观察，[验收](ACCEPTANCE-v3.3.md)提供 A01–A08 的判据；它们是按需查询的配套视图，不是四套独立决策。`product/development.json` 是校验所需的机器投影，不以 JSON 形态取得更高权威。其历史开发观察以带摘要和计数的不可变Git引用保留；需要追溯时精确取回，不作为当前授权或每次必读的执行指导。新的用户决定和事实先与本节点核对，再更新受影响视图、实现及证据。

日常执行结果写入历史试验记录，接续文件只保留当前事实和未完依赖；需求、取舍、判据或工序依赖实质变化时才修订本计划。当前案例的判据依赖绑定规范和实际实现，不将仅供追溯的记录整份纳入。追加历史不使未受影响证据失效；规范、案例定义、包或条件变化仍按精确依赖重验，来源认证、时效、当前独立复核及候选绑定不放宽。

本节点是当前共识的可修订记录，不冒充代码提交或验收凭证。发布、安装及外部写入各按实际授权。旧 Git 提交、标签和发布结论保留原身份；当前未提交成果先作可恢复保存。2026-09-10用户授权Agent根据实际变更决定提交与推送。2026-09-14经用户纠正并核对[GitHub计费规则](https://docs.github.com/en/billing/concepts/product-billing/github-actions)：本仓库为PUBLIC，当前ubuntu/windows/macos-latest均为标准托管运行器，运行分钟免费，不适用GitHub Free私仓的2000分钟额度。撤回据此节约或推迟远端CI的理由；按变更和验证需要正常使用本地及远端CI，不默认添加skip ci。避免无价值重复运行仍基于反馈速度和实际依赖，不基于这项不存在的分钟限制。大型付费运行器及存储另按实际条件判断，不由本结论新增付费权限。该较早授权仅含开发提交；2026-09-14用户进一步要求“我现在只想尽快实现发布，功能和质量不打折”，据此在完整必要验收和精确候选核对成立后发布3.3.0。对外传播、新账户及其它版本仍分别绑定授权。

2026-09-20校准CI节奏：本地提交与远端推送分开，小改先做受影响检查，相关改动形成完整工作段后再集中推送；不按对话轮次触发全矩阵。完整跨平台验证按集成节点、相关平台变化和最终发布候选安排，必要覆盖及发布门槛保持。正在执行的有效CI不因低价值推送被反复取消，独立本地开发仍可继续；真正改变检查前提的修复按实际需要推送，不设固定等待时长。纯接续/流程记录按相关静态检查处理，不把这一点扩大为跳过Skill、Hook、运行时或候选包变化的必要验证。先改执行节奏，不为此新增调度系统或默认使用skip ci。用户不必理解CI或等待后台工作结束后才交流；普通消息按当前任务解释，不自动取消在途工作。实际暂停、取消或需求变化按意图、影响和权限处理，恢复时先核对服务端真实状态，交付判定仍绑定所需版本及结果。

2026-09-25将上述CI责任落实到原工作流：push与手动验证按不可变提交SHA分组，不因后续提交取消正在执行的另一候选；PR检查仍按PR引用分组，允许新候选替换旧候选。同一SHA重复触发按宿主默认只保留一个等待项，不承诺全部排队。普通聊天不触发推送或取消；必要修正与其它工作可继续，Agent保留运行ID、目标SHA和未完核验责任，并以实际服务端结果判定。未新增调度器，矩阵、测试和发布底线保持。

2026-10-12同源执行纠正：按[官方共享配置/聊天说明](https://learn.chatgpt.com/docs/developer-settings)及本机原生身份，CLI、客户端、IDE沿共同Codex基础复用；同项目的app/IDE可继续同一聊天。已证共同机制和同任务结果按适用条件复用，只补实际版本/配置覆盖、编辑器上下文、交互授权或控制方式等会影响责任的差异；不按界面标签复制完整业务或另建控制器。同一任务的原生继续不是新任务转移，共享历史也不是活跃控制或写入权。原始失败、必要职责与质量仍保持，未验差异不自动通过。本地Accord包按需及时同步的持续授权有效；安装、原进程刷新及语义采用分别核，不重复请求同一许可。

2026-10-16入口绑定处置：goal-authority-correction、paused-work-recovery、systemic-correction三项的cx-cli来自历史验证路线选择，不是通用职责永久只在CLI生效的定义。当前cx-cli仍是具有约束力的准入条件，不能由本段解释自行替换或绕过。后续真实任务若需改变路线，先核共有机制与材料性入口差异，并在效果前对齐受影响scope、case、execution及真实主体和证据依赖；独立普通CLI交付义务及全部行为、质量、场景和旧失败保持。不得重标SDK、B9或本次S4，也不由文字澄清自动取得资格。此为r42共有机制复用原则的适用解释，未改变当前入口或新增框架、案例、门槛。

2026-10-12用户要求重新审视整个链路、覆盖、逻辑顺序、动态适配调度及系统协作。主观感受作为待核假设；既有架构、范围划分、工序、预算和验收方法均可依据事实质疑、修订或撤去，不能以现有框架自证正确。先追已发生问题的因果及整体影响，区分执行失误、私有接线和产品缺口；同时完成有价值的交付。已充分的接口证据直接复用，纠正误加条件；准备与核验须计入完整工作负担，不能只给业务演员设限而无限追加准备。必要改变同步受影响来源及声明，保留原观察与失败，不以改判或放宽质量换取通过。本条调整当前判断与工序方法，不新增固定审计循环或发布闸门。

2026-10-11执行解释纠偏：Remote是宿主的交互/控制通道，复用已选本地主机及Agent，不新增手机执行器。沿下文共有基础复用及原生充分性判据，核本地Agent对实际远端输入、授权变化、暂停/恢复和任务后态的必要承接，只补材料性通道差异。宿主显示、按钮和手机网络能力不自动成为Accord新增功能、收益或独立发布闸门；已有手机材料保为有源有限兼容观察，不追认准入。此为既有r42职责归属的解释和执行纠偏，Remote选择、17必要scope与F/A判据不减少。

两个协调父scope取消旧0.157/Sol/medium、配置摘要、五条样本输入、五轮、固定Windows与observer绑定。实际新案前瞻绑定当前入口、演员、模型/推理、权限、有效配置、必要输入/交互及有限完整工作/核验/恢复/退出条件；旧样本的原条件、限额、结果与错误保在历史，不追认为新通过。默认模式、不得擅启Goal、暂停/未决决定、同任务责任、原件、独立验收与单写者控制不减少。

2026-10-10用户同意将过期活动条件、失效判断和重复负担的处置落实到既有纠偏/清理职责，并选择性内化可复用经验。按实际变化、风险或结果触发，只核受影响依赖，复用仍有效的证据；本次修正核清且剩余责任有承接即结束，不逐轮执行全套流程。经验需有可追溯成因、适用范围、能区分错误的反例和足以抵偿维护成本的复用价值，进入现有适当层级。保必要原件、原失败、权限和未完责任，不按年龄删除，不把结束样本当成目标完成，不新增常驻组件或SOP；本次指导澄清不构成普通行为或完整验收通过。

旧页首的具体包、PID、预算、CI轮次及原下一步已逐字移到[历史快照](HISTORY.md#33-源快照中的运行与接续记录)。原失败、一次许可及不可重放边界保持；它们不重新产生当前安装、observer、实验或发布门槛。

2026-10-26按用户补充并行开展发布前整体复核：副作用及权限/数据边界、历史债务与过期活跃数据、发布包/仓库/私有证据规模、性能及资源成本、链路覆盖广度与最弱必要环节、通用层/适配层耦合、故障恢复与安装升级回滚、可维护性、依赖来源/许可及披露准确性，并核是否存在不必要的设计或流程。充分复用现有检查和真实证据；发现实质缺陷即纠正其受影响链路，未知保留范围。开发期留档不等于发行包袱，瘦身须保留原件、恢复与未知写者，不恢复已停观察器，不新增任意案例或发布门槛。

该整体复核已给出[有源结果及未决](../../research/reviews/2026-10-21-functional-realization-release-audit.md#2026-10-26-发布前系统质量复核c838e9d6)：修陈旧活跃状态和错误旧预算投影，区分发布资产与需保留的开发证据，保持全部必要行为/质量；未确认新的破坏性副作用不等于整体通过。当前读者诊断草案未采用；一次真实fresh只读接续未形成有用工作，原失败/超时保留且已核返权。后续修正具体编排/诊断缺口与剩余原案适用性，不扩任意新场景或再建一般控制层。

2026-10-26新Root已按真实用户输入、独立接收核验和正式释放记录接过原Goal/99输入/六OUTCOME。已实测工具消息新轮次虽保完整人类输入，但既有执行关联只识容量重试；本轮以原生任务归属和同轮入站记录联合核验正常工具续轮，正文仍为数据，原人类来源与暂停/水印/时钟保持。私有候选经区分回归和独审后实测净增29,545B、无新产品文件；为该必要切片前瞻分配32KB，将工程容量设为4,750,000B/220文件，保5%237,500B储备与4,512,500B可用上限。原4.71M/557B余量及全部旧失败保持历史身份，不删断言或改签旧合规。冷启动无回执/来源basis与32MiB长来源处置仍各自未决，不由本次工程验证授A05、全R2R3或3.3.2发行资格。

## 共识自洽审查与评价依据

2026-10-12用户明确：人工接续记录仅临时使用，用于自动交接尚未实现时，防止换线程、对话或会话后仅凭交接提示词造成信息损失或不对称。现阶段仅保留续作必需的当前状态；自动交接按既有验收接通后，由其承载必要状态并核实实际承接，撤去人工常规工序与重复记录，异常时按需使用恢复材料。保留既有事实与失败证据，不把临时文档变成新案例、永久依赖或额外发布条件。

共识本身也是评价对象。先验证定义、事实前提、目标、约束和关系是否成立，再据此清理历史和实施。源头矛盾不得靠下游执行掩盖；发现实质矛盾时暂停依赖它的动作、保留独立成立的安全工作，修正源头并追溯受影响的结论和产物。这里的“暂停”不把一个局部矛盾扩大成无关工作全部停摆。

自洽审查包括：同一术语是否同义、范围与量词是否一致、价值目标与版本承诺是否混淆、事实是否有依据、必要条件是否可满足、授权是否有来源、职责是否有承接者、依赖是否循环或相互冲突、失败能否被发现和恢复、验收是否能反证错误而非自我认证。反馈回路可以存在，但执行前提不能依赖尚未取得的最终成功，例如发布后的检查不能成为发布前已经完成的条件。

本节点对已讨论命题的本地审查如下。它记录有限审查与解释边界，不宣称形式化证明或独立功能验收。

| 潜在冲突 | 当前解释与处置 | 对照反例或后续核验 |
|---|---|---|
| 供应商中立与实际交付 | 通用职责独立于厂商。3.3.20 分发 ChatGPT/Codex 适配，后续按宿主核验 | 模型/事件或平台名称被写入通用必要条件时重审；不能把其它宿主未来可适配写成当前已支持 |
| 全能力不漏项 vs 按需、轻量 | 发现与处置全覆盖，执行按实际用途和权限选择；列出未知和没有当前用途的项 | 只看 API 遗漏 UI 是覆盖失败；为了覆盖而启用无用功能是干扰失败 |
| 不穷举需求 vs 可验收 | 不枚举全世界需求；针对明确版本、入口和承诺，维护来源完整性、适用判据与开放反例 | 测试样例命中或固定清单齐全不能证明所有场景可靠；新增发现修订受影响范围 |
| 自主创造条件 vs 用户授权与现实限制 | 技术判断、研究和可代办操作由 Agent 负责；实质目标取舍及不可代办授权由用户决定 | 缺工具就放弃和未经授权安装均失败；受限必须有原因、替代分析和未完责任 |
| 纠偏保障 vs 用户直接操作 | 核对变化事实、实际影响和用户意图；同一动作可能是明确选择或误触，不能靠经验标签判定 | 明确意图被强制改回、含糊而重要的变化未确认、无实质影响却反复打扰，均失败 |
| 协调责任 vs 中央代理 | 关键职责需接通和核验；技术路径按缺口选择，协作层不自动取得更高权限 | 强制所有调用中转、把未观察的调用算作可靠协同，或按组件偏好改变用户选择，均失败 |
| 负边界 vs 积极交付 | 防止无依据推断，同时承担已授权的完整结果 | “没越界但未完成”不通过；“没禁止所以可以”不构成授权 |
| 动态节点 vs 稳定验收 | 变更有版本和依据，撤销受影响证据的当前效力再复验，保留旧记录 | 看到失败后降低判据以通过，或更换对象沿用旧证据，均拒绝 |
| 历史整治 vs 可追溯与有效资产 | 移除当前错误权威、分发和重复负担；原始版本、失败和可恢复成果保留 | 改写旧发布或删除唯一有效机制而无替代验证，均失败 |
| 世界级/生产级志向 vs 3.3 有界收官 | 全维度比较，先守必要底线，再按任务权衡；可选优化进入后续 | 用口号自证成熟或以无限优化拖延完成，均不能通过 |
| 交接、恢复与释放 | 停止冲突写入后保留恢复资源；确认目标安全续做再释放，后续失败先核对已发生效果 | 仅凭回执/子任务启动/摘要完成释放源，或回退时同时恢复两个写者，均拒绝 |

上述显式张力已有可检验的解释；尚未证明运行时能够可靠履行它们。当前缺口仍进入 W01–W08，不能因共识自洽就宣称功能成立。任何新反例都可推翻当前解释或实现。

技术判断不因表达强烈或双方认同而成为事实。源码公开和多端复用降低调研与实现成本，但不证明所有客户端暴露同样的控制、权限和恢复接口；当前[Work官方说明](https://learn.chatgpt.com/docs/enterprise/chatgpt-work-overview)也将共享核心与按执行位置、工具和策略决定的能力区分；关键状态交接可采用简单闭环，也不代表提前触发便保证接管或失败恢复。Plan/Goal的适用性按下文的当前上游规则及具体任务判断，不作“绝对不适合复杂工程”的断言。现有证据尚未证明核心目标根本不可行，也不足以保证任意需求、入口和故障都可实现；按具体缺口、替代路径和实际结果推进。

以下9月阶段观察和当时的下一步保留原时点；后续资格及当前依赖见[接续页](CONTINUATION.md)，不重新派发已闭业务。

2026-09-27收尾依赖核对：17个必要claim/scope没有重复；11个有定义、6个无定义是真实定义缺口，不等于六项功能均未实现。当时另有systemic-correction没有活动case、普通CLI交付的活动case未覆盖effective-user-environment；后续更新说明同一交付段已补上前瞻声明，并在48d4dbeb精确候选上完成两轮交付、独立四轴审查及两case的observe/recheck准入。该实例不重放，不扩展为完整范围通过。CLI校验的caseBindingGaps按活动case列明无案例、职责/质量轴/场景未覆盖，以及A08是否缺少单个完整组合case；它只诊断声明缺口，不判断案例充分性、不提供执行证据、不增加通过条件。无observer仍不准入。

2026-09-28区分定义与执行前提：按上述既有A02/A05判据补齐`v33-dynamic-model-routing`与`v33-autonomous-continuity`两个范围的机器投影，范围定义无需等待模型任务。此举只把两项从未定义移入已定义但无案例/无证据，既不缩成一次SDK测试，也不要求更换胜任的主模型；17项分母、原案例与判据保持。其余四项定义缺口与两项实际案例/证据缺口分别保留，不能用定义数量表示功能、工时或发布进度。具体执行仍须前瞻绑定真实成果和当时有效的入口、包、能力、权限、预算及独立核验，不以空案例解决计数。

2026-09-28随后集中补齐其余四项机器范围：入口能力覆盖、系统组合、整体生命周期、净影响评估。必要范围仍为原17项，现均已有定义；原12case保持，六项无case/无证据继续显式阻塞。前者分别承担功能表面与必要使用、同episode全链及纠偏、采用/变化/失败恢复/退出、独立结果与总成本判断，不互相代验，也不取代三个入口父范围或已限定的SDK子范围。此后定义缺口已闭合，执行重点转向具体案例前绑、真实行为和整体验收；不把17/17定义写成功能完成率。

r38 选定、r39 沿用的入口处置当时分成以下两条工作线，由既有 entrySurfaces 与三个父 scope 登记。11 月 26 日调整了 Work Local 的验收范围，现行承诺见[当前工作](#current-work)。

| 工作线 | 本版范围与待补条件 | 验收边界 |
|---|---|---|
| 执行入口 | CLI/Desktop/VS Code/SDK四行，复用共同机制，补实际采用、输入/权限、恢复和退出差异 | 共同代码不代验各入口；VS Code仍需建立受支持的组件/后端连接，不能照搬桌面插件支持结论 |
| 交互与控制 | 桌面仅local-only Work与Remote，手机仅Remote，复用获准本地主机 | 绑定同一任务、账户/配对、输入/审批、暂停/撤权、断连后效果及结果权限；手机不成为插件执行主机 |

r39 的 9 行入口记录为 6 selected、3 deferred，各独立 Chat 模式均为 deferred，selectionFinal=true。延期项保留当时的能力未知记录。每项实际支持仍取决于对应模式和行为证据。

2026-09-27至10-04的4/7、6/3 pending数量、当时Remote/Work工程选择及后来取消路线的来源段落保留在[bca52cdb原计划](https://github.com/yiheng8023/YIYUAN-Accord/blob/bca52cdb92c3eb51e061f9ab7fa3d8eca5b22589/docs/operations/PLAN-v3.3.md)，只作历史。当前继续沿已选路线推进；不可达不等于执行停止，不能据此重新派发，也不能让延期项目继续占用关键路径。

2026-09-27更新/恢复说明交付已完成：[两轮工作段](../../product/cases/upgrade-guidance-v3.3.json)在用户批准后执行一次，三份成品按后来Stop反馈同步纠偏。既有准入器接受v33-codex-cli-update-guidance-01与v33-systemic-correction-03；详见[实际记录](PROCEDURE-v3.3.md#更新说明交付与反馈纠偏的实际准入2026-09-27)。独立备份与后置Hook路径的区别、安全更新时机和执行者责任已提炼到两语README；这是Root随后整合，模型原件保持。旧systemic scope的已结束实例条件仍留在7ae3bac5历史身份，新实例保持自己的候选与有效用户环境条件，不归因于Accord单独收益。该段及所属资源责任已闭合；后续沿上述工作线推进未定义范围、实际入口与自主连续性的必要工作，不重复这两轮或制造交接压力。后续用户截图已显示自然Stop完成，原单次失败的具体原因仍未知；完整验收与发布资格仍未成立。

2026-09-27 Work职责组合判断：**Work本地子模式确定复用现有Accord包，不另建执行器。** [插件说明](https://learn.chatgpt.com/docs/plugins)明确Hook适用于包含Work的Codex runtime，但脚本须存在于实际执行环境并经信任；[MCP说明](https://learn.chatgpt.com/docs/extend/mcp)区分同主机配置与网页远程工具。当前安装的桌面26.924.2738.0代码保留Work插件选择、local配置读取及原生thread/start路径，支持该工程选择，不能据静态分支证明当前账号可用或已执行。组合职责由Hook供应输入/恢复指导、Skill协调、同主机stdio状态MCP核对状态、原生线程承担执行/暂停/持久化；现有检查点按真实需要采用。

同日真实Work本地核验已完成：原生历史确认入口指导、UserPromptSubmit和一次状态MCP调用，thread/session/turn相符；实际cwd的输入回执与本轮epoch/turn一致。Root准备的提示词固定了项目目录，而用户新建的是projectless对话，因此原查询针对另一session+cwd键返回missing回执。保留原报告与事后对账的分别来源；这是诊断提示词的路径问题，不归责用户，也不改写为正确cwd的MCP联读成功。下一步将状态读取绑定实际Hook所在cwd，业务文件目录另列，在真正需要的普通Work交付中核验采用、续作和退出；不为覆盖原结果重跑诊断。MCP缺元数据/根身份冲突时的守卫，以及上下文读取对Hook转录和CODEX_HOME/sessions的限制保持。原查询不构成状态处理缺陷；后续只补足可发现性：输入回执提示给出JSON编码的实际绑定cwd，状态工具说明指向该定位并明确checkpoint文件也以此为基准，不自动改域或新增独立业务目录参数。


2026-09-29模式处置对齐（历史数量，非当前范围）：此前两条已定开发路线现在进入三个父scope/case的正式限定集合：`chatgpt-desktop`选择Work Local及限定Remote，`chatgpt-mobile`仅选Remote控制已选本地主机任务。原四个Codex入口保持，共六个ID具有已选开发路线、五个聚合行待判。这是开发责任对齐，不是新增两个完整支持入口，也不增加功能完成率。

当时的 modeCatalog 分别登记桌面 Chat、Work Local 和 Remote，手机 Chat 和 Remote，以及网页 Chat。r38 将普通 Chat 独立用途列为延期，保留能力未知。当时选定的 Work Local 和 Remote 各自保留原证据。后续验收沿用各模式现行的职责和延期决定，见[当前工作](#current-work)。

现有准入器核入口及当前modeCatalog全部模式：三个父范围共享完整处置，交付/生命周期只覆盖已选模式且保留全部职责。宿主能力覆盖case另引用同一已选集合与模式，不要求把它加入三父范围的共同声明组。任一仍在范围内的入口/模式pending或selectionFinal=false均阻止这些完整范围准入。当前17必要范围和A01–A08质量底线保持，实时case定义见机器投影；历史无模式的全待判声明仅可读取，不能用于完成当前准入。声明结构、范围来源和真实效果分别复核，案例数量不作为功能完成率。


Work Local只指协调与工具执行均由已选本地主机承担；Remote复用对应主机。实际主机或入口变化时重新核对采用、状态、权限与退出，历史和模式不自动转移，不在当前对话中热切执行者。


2026-10-03当时的新环境界面与准备观察已结束；其原条件和结果保留在上述bca52cdb历史计划及接续证据中。该执行位置后来已由用户取消，不再保留当前准备、适配或等待开放的工序；未来是否重选另议。

2026-10-03元指导版本决定已明确：原文默认纳入3.3，由单一包内reference承载、现有入口加载及桥接具体任务职责；不是新增独立指导服务。保持原文字节、用户文件管理权与宿主优先级，去重不能删除实际保护。工序沿F01/F02/F04/F05/F06/F08及相应既有A项：先源/包/读取失败与子代理状态隔离，再核启用信任后的启动、普通输入、压缩恢复/重连及实际子代理全文可用，最后核结果、干扰、停用和退出。4000的正数每handler载荷门只是当前配置，不作无截断或全宿主保证；新安装/Hook信任及Cloud仍各自需对应权限，未消费旧单次许可，不改17scope或降低F/A。

[项目说明](https://learn.chatgpt.com/docs/projects)还明确ChatGPT项目指令适用于项目内聊天，但这是项目作用域的指导通道，不等于已安装Accord的入口、全部非项目聊天或可靠的状态/效果恢复。不能借此要求用户重写AGENTS.md，或用静态指令替代应由宿主承担的确定性保护。实际账号的入口、权限和协调器采用条件分别核实；当前只读界面观察不能扩大为全账号不可用，也不授权创建/发布环境或修改项目指令。

历史IDE来源澄清保留在bca52cdb原计划：当时的会话/恢复资料不支持“没有历史或回退”的笼统结论，也不能证明完整状态继承与效果撤销。当前两项内置IDE均按r38本版deferred、能力unknown，没有本版核验待办；未来是否重选另议。外部执行者按真实任务需要使用IDE工具，不等于适配内置Agent。

2026-09-30按用户关于DevDay变化的提醒核对[十项官方来源](../../research/reviews/2026-09-30-devday-accord-impact.md)。Dots的notes、暂停/唤醒及委派、MCP Events的异步订阅、Plugin Extensions的交互通道和Agents API的托管状态提供新的原生比较路线；它们的账号条件、不同停止语义、漏失/重复事件、云协调Hook限制及实际效果仍分别验证。先比较能否承担既有职责，不因新品可见新增入口ID、常驻服务、订阅、付费套餐或默认长程Goal，也不以新闻代验当前SDK/CLI链。CLI0.159的opt-in输入交错和启动变化按真实版本/开关核受影响部分，不强制全量重验或自动变更用户模型。当前Root本机新包已实际采用；目录自然退出失败和重启闪窗分别保留，完整验收、范围和发布条件不变。

## 全维度动态评价框架

评价就是对现有 A01–A08 验收条件作具体量化，不在验收外新增一套评分体系。共识/需求是否自洽、实现是否符合要求、真实用途是否满足，分别核对；同一组判据也用于当前开发、历史重审和 Accord 的实际应用。

每个指标只绑定必要信息：对象及版本、分母/计算方法、通过阈值、观察证据和失效条件。每个案例执行前确定重复次数 n、超时 T、资源/费用预算 B 和允许的恢复条件；未绑定记为缺口。不得看过结果后下调要求。时限、费用或上下文阈值按具体任务给出数字，不编造适用于所有任务的统一数值。

2026-10-17重审纠偏：旧实例的数值预算不升格为通用质量底线；区分真实授权/安全硬限、任务验收时限和内部规划估计。下一执行按实际任务、容量、核验与恢复定界，调整保依据、权限和原失败，不能为追认结果改旧限额。历史事实的发生时间与当前适用性核验分开：v5保留原observedAt，现有observe/recheck实际重核易变条件和必要存续事实，maxAgeSeconds约束整个当前核对窗口，当前候选独评仍独立限时；包、执行依赖、条件及判据变更继续失效相依证据。修订实现与反例见准入器及验收，不新增案例、字段框架或发布门槛，也不自动通过历史实例。

自然交互按实际发生承接：每条输入到达后，在依赖动作前核定其来源、当前目标、授权与作用范围，并按实际顺序记录影响；充分的原生原件或已有任务状态即可，不要求预知未来文本/最终轮数，不新增逐消息工具或检查点工序。控制实验仍可预定脚本与预算，但不能将此方法推广为自然任务准入前提。已有真实任务原件可支持或反证当时输入、授权、执行和结果，登记较晚不自动否定事实；后验读取不能补造原来不存在的实验前绑、缺失前态，也不自动取得正式case资格。

| 现有验收 | 可计算指标 | 本版必要通过条件 |
|---|---|---|
| A01 需求与授权 | 已正确承接的有效意图/有效意图总数；遗漏、误授权、未经同意改变目标次数；必要确认遗漏、不必要确认次数 | 覆盖 100%；其余计数均 0。明确取消或变更的意图按当前授权更新分母并保留依据；确认必要性按案例事先绑定的意图、影响与授权条件判断 |
| A02 宿主能力 | 有来源且有处置的功能/已选角色及经独立核验充分的绑定来源所发现功能总数；官方/实际来源差集及必要接口线索中的未解释项 | 处置覆盖 100%；未解释项 0。包括按钮、设置、命令及 UI 独有项；来源充分性或材料性差异未决时分母未知，不能算 100%；不外推整个闭源客户端无未知界面 |
| A03 推进与恢复 | 通过的普通推进/可恢复失败案例数÷预定必要案例数；不必要催促和人工救场次数；恢复耗时 | 案例通过 100%；催促/救场 0；恢复耗时不超预定 T。必要用户决定单独记录 |
| A04 历史及全程纠偏 | 已修正并复验对象/受影响对象总数；漏改、误改数量 | 受影响对象覆盖 100%；漏改/误改 0；未影响的有效结果保留 |
| A05 继承与连续性 | 关键状态已核对继承数/所需数；接管验证通过数/必要接管案例数；提前释放、冲突写者、丢失未完责任数 | 两项覆盖 100%；后三项 0；继承损失与恢复成本符合各案例预定条件，未知不算通过 |
| A06 环境与生命周期 | 已通过的适用安装/加载/变化/更新失败恢复/退出案例÷必要案例；必要且可观测变化的发现率；无关配置损坏、未核实替换和擅自恢复用户选择数 | 案例通过与必要可观测变化发现均 100%；后三项 0。不可观测项保留为限制或待补条件，不能删除它提高覆盖；不适用须有来源和独立理由 |
| A07 成品与资源后态 | 成品满足的必要条件/必要条件总数；未处置任务资源、原件损坏、无归属变更数；峰值和退出后占用 | 满足率 100%；后三项 0；CPU/GPU/内存/存储/进程等达到预定资源预算及退出条件 |
| A08 系统与净影响 | A01–A07 完成数/7；完整组合案例通过率；未解决严重退化数；成功率、返工、时延、费用和维护成本 | 必要前提 7/7；组合案例 100%；严重退化 0；按预定任务预算完成充分净影响评估，不用均分抵消底线 |

100% 和 0 指绑定样本、对象与条件内的验收，不推断无限场景无故障。全维度由原有八个质量轴交叉检查这些指标：授权/安全、功能完整、普通入口、恢复/生命周期、变化适应、证据可靠、用户负担、维护/资源；新增盲区回到受影响的 A 项修订。非线性调度的收益与失效也按相同指标核验，不能为了并行增加冲突或跳过必要前提。

2026-10-21依既有设计纠偏授权修订A02的测量与主张边界，理由是将闭源控制端“无任何未发现UI”当作前置会把宿主全面认证外推为Accord职责。此处是明确的规范修订，不追称原未知已通过。按[基线](BASELINE-v3.3.md#宿主覆盖边界)前瞻绑定已选角色、来源日期/可核版本、充分性及结束依据，依[验收](ACCEPTANCE-v3.3.md)保留八谓词、所有必要真实效果和材料性未知的阻断。来源须覆盖全部必要职责、已知相关接口与反例；不能只挑方便来源或因闭源而删除已知缺口。非材料性不可观察限制保留为限制，发生相关新来源、版本、权限、配置、失败或必要性变化时重开受影响项。六入口/已选模式、17scope/18case、十三职责、八质量轴、原预算和条件性发布授权不变；仅重审受影响的入口覆盖与整体验收，不重放已闭业务。

`python -B -m yiyuan_accord verify --json` 的 `evidenceAdmission.progress` 及缺口字段反映该次机器政策与证据消费范围；未提供observer时不等于全部实际资格。已接收资格按精确来源、主体与当前适用性核对，当前工作状态见[当前工作](#current-work)。本计划不复制易漂移的实时计数。2026-09-09的3/17已定义、14/17未绑定等数字是历史快照，保留于该节点的Git版本，不作为当前起点。

验收覆盖分 = 已验证必要范围数 / 必要范围总数 × 100。它衡量正式证据覆盖，不代表代码完成率、综合质量或工时百分比。分母变化须有范围修订依据，不能删掉困难项提高分数；A项和关键阻塞逐条展示，高分不抵消必要失败。未验证既不记已失败，也不记已通过。按实际缺口补足案例或证据，保留原始失败及未完责任。

2026-09-28用户明确本次进度只计算到3.3正式发布。核对发布对象、精确包和公开链接属于发布动作的完成证据；之后的宿主安装、传播、市场审核和治理不进入分母。工程进度按现有W01–W08的已交付结果、剩余断点和关键路径报告，不用定义数、测试数、局部CI通过率或缺少稳定权重的百分比替代。未来宿主适配候选的调整不改变当前17项必要范围及A01–A08底线。

## 设计初衷与版本边界

Accord 的产品定位是面向人与 AI 持续协作的协调与可靠性保障层。职责贯穿用户意图、Agent/宿主、外围能力与最终结果；插件是具体宿主中的交付形式。产品问题、系统职责和实现载体分别考虑，不把逻辑上的“介于之间”预设成技术上的统一中转。关键判断、状态变化与结果反馈须有可验证连接；允许健康原生直连，按实际缺口决定是否补中转、拦截或持久机制，避免无依据增加耦合、成本和单点故障。协调责任不赋予高于用户或宿主的权限，也不等于已取得全域观察或控制能力。

Accord 面向人与 AI 的长期协作，属于更广泛的人机协作愿景。默认用户只有自然语言想法，不懂可行性、技术操作、资料检索、配置、模型调度、上下文或资源管理，也不负责提醒继续、fork、接管和救场。Agent 在授权范围内澄清目标、判断可行性、主动创造必要条件、组织能力、执行、纠偏、恢复并核验结果；必要的本人动作和目标取舍以普通语言说明。可建立的条件缺口不是目标不可行的证明，不能让用户自己阅读文档或协调工具代替交付。

人可以只提出构思、做关键决策、验收成果并承担主体责任，也可以随时参与制作、核查依据、暂停或收回委托。只会用自然语言的用户同样保有这些权利。机器应能提出备选方案、指出目标冲突，并在委托范围内完成操作与核验。把哪些决定交给人，依据用户选择和实际后果判断。

将原生 AI 操作系统和多个宿主长期共存都作为设计情景。跨环境要保住任务目标、授权边界、已发生的效果与待履行的责任。宿主能直接提供机器可读的任务状态与结果时，优先复用，满足同一承诺后可以退役重复适配。已有协议给出了可借鉴的边界。A2A 可以按任务标识读取状态和产物。MCP Tasks 的取消是协作式请求，确认收到后仍需查实际终态。具体接入以真实宿主和用户需求为依据。[A2A 1.0 任务规范](https://a2a-protocol.org/v1.0.0/specification/) · [MCP Tasks 规范](https://tasks.extensions.modelcontextprotocol.io/specification/2026-07-28/tasks)

项目开源，不以盈利为目标，以工业/商业生产级交付标准建设，追求平权、普惠与用户自主。中立首先是价值和治理独立：不绑定供应商，不以资本、赞助或生态利益扭曲评价或牺牲用户利益。商业能力可以按实际价值借用；选择应考虑可获得性、质量、总成本、隐私、可替换性和退出条件。世界级是全维度持续对标的志向，具体成熟度由证据确定。

**Accord 的通用设计保持供应商独立。** 3.3.20 公开分发 ChatGPT/Codex 插件。其它宿主的适配及验证范围见[宿主表](../../README.zh-CN.md#我的-agent-能用-accord-吗)。历史包和实测结果保留各自的版本及适用条件。新入口的安排随维护需求更新。[发行记录](#release-3.3.20) · [宿主候选与已选方向](#其它宿主候选)

AI协作入口承担所绑定任务的交付责任。入口先按任务必要能力、结果及控制经过下述适用性判断，再确定范围与承诺；普通Chat的研究/论证/内容等独立用途按r38本版deferred、能力unknown，不由界面名判定永久只有辅助。未上架不能推断不能调用，品牌相同不能推断能力相同。3.3 不自动缩成 CLI，也不承诺所有尚未验证的 OpenAI 入口都可用。

## 入口适用性与版本承诺

### 本地入口与通用适用性

按用户确认的层次组织适配，避免把不同维度和品牌平铺成独立工程：

| 维度 | 类别与作用 |
|---|---|
| 产品或工作形态 | Chat、Work、Codex；按实际承担的职责判断 |
| 执行位置 | 本地、远程主机、云端；绑定执行者、数据与权限 |
| 接入方式 | 网页、桌面客户端、IDE、CLI、API/事件触发 |
| 运行平台 | Windows、Linux、macOS；分别核对路径、进程及资源机制 |

VS Code兼容编辑器优先作为同一扩展适配族，Xcode、JetBrains等作为IDE类别下的集成实例记录。品牌不自动增加一套实现或独立业务试验；共同机制与证据复用，只有影响Accord职责的权限、组件载入、事件或恢复差异才补接和验证。沿用原发现ID追溯记录，不把重新分组当作已证明等价或自动减少必要功能；最终支持集合与其验收绑定仍须一致。

2026-09-11用户确认：适配由真实交付价值与必要职责的全链路可行性决定，不以界面数量、产品名称或当前组件支持情况代替判断。先根据可行性和预期净价值确定开发范围，再通过真实执行确定支持声明；不要求先完成验收才能开始实现。网页、桌面、移动是交互位置，本地或云端是执行位置，均不能单独证明或否定Agent能力。模式、实际执行者、权限、数据与状态边界必须分开识别。

按现有入口盘点逐项给出纳入开发、辅助用途、待判、后置或不适用的处置、依据及未完依赖，不另建一套登记系统。判断包括真实用途与用户收益、可用或能合理建立的执行条件、完整必要职责及失败恢复的可行路线、用户负担与全生命周期成本。普通Chat仅有对话或插件选择时，不承诺独立全链路适配；若承担有价值的需求承接或向实际执行者转交，评价该组合的连续性与结果，不能把转交说成Chat自行完成。未决的实际能力保持unknown；r38已决定本版延期的入口不再列作待判。无法操作当前界面或暂缺账户不证明产品永久不适用。可补足的条件由Agent在已有授权内主动建立，真实新增权限、数据或费用仍按边界处置；后置及排除保留理由和原始缺口，不改写历史失败。

用户9月15日强调没有本地Mac不妨碍macOS/Xcode适配。当时提出继续利用官方配置/协议、跨平台实现、现有macOS CI及适合的远程资源完成可执行工作；只有确需具体宿主交互的未知才保留相应验证边界，不据此搁置整体适配或要求用户购买设备。macOS上的CLI机制与Xcode内集成分别归因，平台CI成功不冒充后者，缺少后者证据也不抹去前者的进展；Xcode内置集成后来按r38延期。

用户进一步明确当前没有Xcode/JetBrains，不购买Mac或JetBrains来满足本项目验证。按已有VS Code、CLI、桌面客户端及标准托管Linux/macOS CI推进共同机制；具体集成优先查官方资料、源码和既有可靠证据。仅有真实关键差异且替代证据不足时保留该实例的未验证边界，不据此要求采购、反复催用户安装或阻塞条件已具备的主线。未安装不等于不兼容，未验也不等于已支持；新增账户、付费远程资源或安装仍需其实际授权。

全链路指目标与授权、执行与纠偏、连续性与恢复、结果核验与交付、资源及未完责任均由可靠的承担者按需接通。Hook、Skill、MCP、原生状态/调度、Agent判断或其它合理组合都是手段。缺少Hook只限制依赖它的当前路线；应先映射缺失职责并比较替代方式，不能直接排除整个入口。替代方案须达到实际承诺所需的可靠性，并验证适时参与、行动反馈、恢复和收尾；需要确定性执行的保护不能仅靠提示出现来证明，也不预先把所有职责规定为拦截。共有执行基础优先复用，按实际差异补接与验收，不为多个界面重复建设适配器。

3.3.20 验收 Codex CLI、桌面、共享 IDE 及 SDK 各自承担的功能、设置、交互、权限、交付、连续性、恢复与退出。桌面和手机 Remote 验通信，执行归获准的电脑。11 月 26 日决定延期 Work Local 正式验收。JetBrains、Xcode 内置集成及普通 Chat 独立用途沿用 r38 的延期决定。研究与内容任务按实际交付评估。[当前工作](#current-work) · [入口验收](ACCEPTANCE-v3.3.md)



[JetBrains当前官方说明](https://www.jetbrains.com/help/ai-assistant/codex-agent.html)明确支持Skill、AGENTS.md和经设置传入的MCP，以及自己的权限/模式与上下文显示；这提供了复用或组合的候选路线，尚未证明Accord Hook参与。OpenAI的[IDE说明](https://learn.chatgpt.com/docs/codex/ide)区分VS Code兼容扩展与JetBrains/Xcode自有集成，不能跨集成直接借用证据。此前通用插件页与本机VS Code有限参与观察的分歧保留为历史记录；当前按2026-09-28补核分别处理官方支持边界、历史参与和实际加载未知；按实际构建和功能区分处理，不回退为统一排除。上述来源复核不是完整支持声明或新增安装授权。

2026-09-15的外部触发及内置IDE候选来源保留于bca52cdb历史计划，不构成当前任务。移动Remote的已选路线仍复用连接主机的任务、文件、插件与权限；下文保留当时对远端输入、审批与断连的观察。当前按 [r193 的职责划分](#r193-work)沿用通信记录，执行与加载归连接主机。

验收沿用 A01–A08。A02 核入口处置及依据，A01、A03、A06 核实际交付和生命周期，A08 核完整组合与净影响。9 行适用性盘点包含混合入口，验收某个模式时以机器投影中该模式的现行选择为准。载体 entry 与被验 subjectEntries 分别绑定，17 个范围和质量底线沿用既定判据。[机器投影](../../product/development.json)

2026-09-27曾将IDE内置Agent与外部执行者调用IDE工具分开判断；以下保留当时的复用分析和未决，当前处置已按r38更新，不能把组件发现当整包接通。后续精确结果见[接续页](CONTINUATION.md)：

2026-09-28补核VS Code：现行[官方插件说明](https://learn.chatgpt.com/docs/plugins)明确IDE扩展不属于插件受支持入口；历史发布说明和两次原生参与观察保留各自日期/版本，不能覆盖当前支持边界。本机26.917.62051扩展的普通app-server启动、initialize及请求转发未见全局plugins/hooks关闭，查到的关闭项只用于临时标题/描述生成；这仍不证明后端加载。附带0.155.0-alpha.16.3也不能代替实际后端身份，因为扩展允许CLI路径覆盖和WSL执行。cx-vscode继续作为开发目标，入口、Hook/MCP和安装路径须按实际构建补证，不按CLI插件等效宣称支持；限定只读核对的指定v2随后已由原生记录确认：27100450入口在首个工具前注入，一次状态MCP调用身份匹配；输入回执仍缺失并处于恢复隔离，未检验自主恢复或完整接入。没有因此启用、安装或调整用户配置，详情见接续。

| 路线 | 复用与职责 | 当前决定及最小未完条件 |
|---|---|---|
| JetBrains内置Codex | [Skill导入](https://www.jetbrains.com/help/ai-assistant/agent-skills.html)和[Agents的MCP传入](https://www.jetbrains.com/help/ai-assistant/codex-agent.html)提供组件通道；[聊天Project rules](https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html)不替代所选Codex的指导 | 本版deferred、能力unknown，无当前适配/验收待办；若未来重新选择，仍需入口/输入、身份与恢复对应，不以导入技能推定Hook已部署 |
| Xcode内置Codex | [专用配置与组件导入](https://developer.apple.com/documentation/xcode/extending-and-customizing-agents/)作用于Xcode启动的Agent | 本版deferred、能力unknown；未来若重新选择再核构建/事件、MCP身份与恢复，不借CLI或macOS CI冒入口采用 |
| 外部Codex使用IDE工具 | [JetBrains IDE MCP](https://www.jetbrains.com/help/idea/mcp-server.html)与[Apple mcpbridge](https://developer.apple.com/documentation/xcode/giving-external-agents-access-to-xcode/)均提供官方连接路线 | 保留按真实任务需要复用的组合可能；不产生本版内置入口适配任务。若确需IDE工具，另核连接、目标、效果和退出，不能替代两内置入口的deferred处置 |

以下是历史组件复用分析，不是本版内置IDE待办；它不新增IDE控制器、身份合成或Hook转换层。内置入口缺失的职责可由充分原生机制承担，但须有明确对应；外部组合不绕过内置的不确定性，也不要求先完成整项验收才能开发。IDE MCP的启动cwd与业务项目分别绑定；启用或自动配置会启动服务、改变连接或客户端设置，需具体授权和恢复责任，不能用当前来源审查代替。项目工具暴露和执行确认保留用户选择；停止客户端或回滚文件不自动撤销IDE内已发生的全部效果。当时只沿官方契约和既有资料核对，没有要求用户采购或为取证安装；是否重新选择这些内置入口另议。该段保留2026-09-27工程路线核对的历史观察，当时为4selected/7pending；当前集合以r38最终决定及r39保持的9行（6selected/3deferred）、已选模式与selectionFinal=true为准，不能沿用旧分母。父范围和必要质量仍分别验收。

2026-10-09只读回核官方现页：[Plugins](https://learn.chatgpt.com/docs/plugins)仍明确IDE扩展不支持插件；[Remote connections](https://learn.chatgpt.com/docs/remote-connections)说明复用连接主机的项目、状态、权限和插件，实际配对/可用性仍需核；[插件打包](https://developers.openai.com/plugins/build/plugins)仍支持现有`.codex-plugin/plugin.json`兼容格式。因此当前没有强制迁移manifest格式的任务，VS Code也不能借桌面插件可用性直接过关。本轮未操作IDE/手机、启用连接或调整安装；六条选择和行为unknown保持。

同日后续用户已补充Android手机截图并确认Remote位于Codex内：页面显示带绿色指示的已列出主机及YIYUAN-Accord项目。入口发现已闭，不再记录为等待用户答复或入口消失。官方现页也说明从Codex进入连接电脑、旧界面可能仍称Remote；其改名说明明确举iOS，本机Android位置以用户截图为据。`remote`仍表示已选的本地主机控制路线，不锁定菜单名称，不因界面改名修改机器模式ID或扩大范围。主机/项目列表可见不等于同一任务的输入、审批、暂停/撤权、断连后态和结果回传已验；后续在必要实际交付中补证，不为菜单核对重新配对、启用连接或创建Cloud环境。

随后用户从手机发出“从手机继续。”；原生MCP及Hook输入共同确认原Root线程01a0d6a8-d302-7081-ab25-b1b4281dd924、新turn01a120a0-ab52-7173-a31e-78f08015197c及epoch359f1988-f199-408f-9d1f-cce040f3452a，完整6字符输入、无replay/恢复隔离。实际shell读取确认原Windows主机、原仓库main/a987fb45；没有迁移执行者、创建新会话或改连接/配置。手机来源据用户操作说明，原生元数据本身不含设备类型；该有限输入/本地执行观察不替代手机结果显示、审批、暂停/撤权或断连后态验收。私有accord-mobile-remote-20261009-01保原始回执和OBSERVATION；不增加事后通过case或改变17范围/13case及F-A。

## 跨项目与执行位置的连续性

2026-09-21用户两张截图直接显示同一批处理对话从“最近”移到Playground项目下，确认该客户端的手动归属调整入口。后续只读接口对同一task返回projectId=null、原批处理cwd和notLoaded；它与截图之间的具体操作序列未观测，不推断移动失败或已经回退。侧栏归属、对话历史、cwd/仓库、权限及实际进程分别核对；项目移动可作为保留原对话的接续候选，但不据位置变化宣称上下文减负或代码/执行状态迁移。当前调用工具未暴露任意项目移动接口，不以改本地配置或数据库代替受支持操作。原图与限定元数据保存在私有accord-project-assignment-observation-20260921-01；本观察不改变原批处理结果判定，也不移动或重新运行该任务。

当前F05/A05以获准目标、有效状态与责任连续性为核心，按已选本地路径核同项目换载体、同仓库跨主机和跨项目职责承接。当前范围之外的执行位置不是本版验收对象或后续自动重查任务；历史不同方向的观察仅保留原身份，单一本地案例不代验全部路径。

保留当前检出的默认约束用于防止无依据迁移，不应成为已经授权且目标明确的跨项目/环境交接禁令。跨越边界时核对目标/子目标关系、源和目标归属、可转交的最小状态及有效成果、路径/版本/未提交变更的映射、目标端实际能力和数据/权限范围。源项目的指令与授权不会自动成为目标项目的权限；只传递适用且获准的数据和责任。目标接收、实际可续做、源释放、后续失败恢复与返回后的成果核对仍分别取证。不同项目可能各自继续运行，只对实际转交的责任和共享可变成果排除冲突写者，不要求全局只能有一个Agent。

优先复用适用的官方或可靠组合。当前[主机间移交文档](https://learn.chatgpt.com/docs/remote-connections)要求目标主机保存匹配项目并传输聊天/Git状态；它不证明任意跨项目语义继承。当前任务工具不能自我移交，需要适用且获准的其它调用者或路径；UI和命令按实际版本/账号核，不从单个工具缺失推断整体不可行。

此修订细化既有W01/W02/W05/W06与A02/A05/A06/A08，不增加已实现或通过计数，不授权新账户连接、数据上传、外部写入或直接迁移本开发任务。按实际需要比较可行路径与代表性来源/权限不匹配、部分状态无法搬运、目标失败和回接验证；已完成的同目录基础链保留其有限价值，不重跑充当跨边界证据。当前指导已将检出保留限定为未获准迁移时的默认，要求重新绑定目标权限、路径及状态，并限定共享效果的写者；具体跨边界实现没有实际执行与后态前保持未验证。

## 稳定关系与动态方法

Accord 在 agent 与外部集成之间承担协同职责。agent 理解需求、执行并交付，可以直接调用宿主和获准的集成。Accord 帮它在有缺口时发现和组合能力，保留人的决定，核实结果能否接回任务。已有能力稳定满足需求时，复用它，避免增加必经步骤。评估时比较双方的总负担、遗漏和实际改进。[架构与职责](../architecture.md#design-to-host)

人机协作还取决于模型、宿主和生态组件能提供哪些事实、能力和反馈。既有办法能否沿用，要看哪些前提仍成立。例如两张图纸都出现尺寸偏差，先让读图工具核实单位和标注约束，再决定是否复用上次的修正。单次任务关注受影响的交付，跨任务再看同类调整是否减少返工、人工介入和总体负担。已有经验可以缩小查找范围，改动授权或验收仍由相应责任主体决定。[开发者架构图](../architecture.md#design-to-host)

本节系统图与[工序依赖图](#工序与依赖)持续维护；面向用户和开发者的概要视图见[中文 README](../../README.zh-CN.md#如何工作)与[英文 README](../../README.md#how-it-works)。图示沿用本计划的设计依据，相关职责、关系或依赖变化时按[贡献指南](../../CONTRIBUTING.md#current-development)同步校准受影响视图；验收状态仍以所链接的证据为准。

起点—过程—结果是可嵌套、并行、反馈的关系，不规定三个物理模块或三个 Skill。非线性工序同时适用于 Accord 的开发、通用设计及普通用户实际任务；工作按依赖和条件组织，允许交叉、并行、回退和重排。简单任务可以线性完成，授权、共享状态、不可逆动作及交接释放的必要局部顺序仍须遵守。语义判断解释输入与变化；事件驱动只重审受影响判断；负边界限定缺乏成立条件的推断、授权、动作和完成声明。少数稳定约束驱动可变路线。局部确定性操作可标准化，全程不套固定 SOP。

边界内仍有完成目标的积极责任。未禁止不等于已授权，没有越界不等于完成。一次消息中的同意、侧问、纠正、暂停或补充分别解释；仅有侧问不能抹掉此前同意和未完责任，真实暂停则保留工作并遵守新边界。

```mermaid
flowchart TD
    U(["用户的想法<br/>补充与调整"]) --> T["目标与约束<br/>授权与验收"]
    T -->|逐项核实依据| F[可行性与条件缺口]
    F -->|关键信息确实缺失| M["仅补所缺的<br/>决定或原件"]
    M --> T
    F --> C["复用、借用与组合<br/>必要时补建条件"]
    H["宿主能力<br/>与外部生态"] <--> C
    C --> E["执行与观察<br/>纠偏与恢复"]
    E --> V["核执行和目标<br/>查接收结果"]
    E -->|中断或重建| B["保留进展与暂停<br/>标明未决效果"]
    E -->|下一条输入可能超限| B
    B -->|收到补充或撤回| T
    B -->|确需换人且获准| X["当前任务发起<br/>核实接班人能否续做"]
    X -->|原端停写并交权| Y["核实唯一写者<br/>原端释放后再查续作"]
    X -->|接收或效果未明| B
    Y --> V
    B -->|沿用或补核原件| V
    B -->|余量不足或无法原地恢复| F
    V -->|仍有缺口| F
    V -->|目标或约束需调整| T
    V -->|满足约定| R["交付与回收<br/>保留后续责任"]
    S["持续状态<br/>目标与来源<br/>依赖、决策与证据<br/>未完责任"] --- T
    S --- C
    S --- E
    S --- V
    V --> Q["复核依据与影响<br/>收益与下游负担"]
    Q -->|依据变化或发现问题| F
    Q -->|仍有依赖| S
```

闭环必须有明确、可核验的状态及转换规则；需要跨掉线、进程退出或重启恢复的责任还须有足够的持久依据。持续状态首先是一组必须继承的事实和关系，可以由宿主持久任务、执行回执与Accord检查点共同承担；是否另建状态机模块、数据库、图或常驻服务由真实缺口与生命周期成本决定。状态机描述哪些变化合法及其条件，并不要求所有需求走同一SOP；禁止用静态指导、单个running/done标签或模型的完成自述冒充当前事实。

恢复至少要核对当前目标和验收版本、有效权限与暂停、已完成成果和依据、未决责任，以及相关动作的派发/效果/回执和当前写入归属。掉线只说明连接状态，不能推断远端操作停止或未发生；命令已生效而回执丢失时，先保留“结果未知”，用实际目标后态、可查询操作身份或幂等机制核实，再决定继续、补偿或请求必要判断。不得把无回执直接转换为失败并盲目重放，也不得用旧running或done直接恢复副作用、完成声明或源释放。宿主重连/启动或另一获准恢复者须实际唤起核对；持久文件本身不执行恢复，失效组件不能成为唯一恢复者。

原生能力是低负担起点；存在重要缺口或可信净收益机会时，比较成熟外部资源及组合方式。插件、App、Skill、MCP、Hook、SDK、工具与自身实现均按需取舍。生态矩阵管理是核心职责，覆盖能力之间的替代、组合、依赖、冲突、归属和生命周期；矩阵按当前决策需要形成关系视图，不要求常驻全量目录或集中代理。生态介入可能影响语义、共享状态、产物和释放判断；发现错误需回溯受影响依赖、修正或撤销结果并复验，停用组件本身不消除既有影响。

沿用 W02/W06/W07/W08 和 A06–A08 管理生态负担：分开核对安装/缓存、当前任务可见及上下文暴露、授权/连接、运行进程与资源占用。选择足以满足需要的作用域和存续时间；发现或安装不自动意味着长期全局启用。按需求结束、依赖变化、失败或成本变化调整暴露、停用、复用或退役，核验实际后态；保留用户明确选择和其它任务仍需的共享能力，接管或恢复尚未完成时不提前释放必要资源。已进入上下文的内容不能假定随停用或卸载立即消失；按宿主支持验证刷新、缩小暴露或必要接续的实际效果。负担以可测上下文、时延、资源和维护成本判断，不能只按安装数量，也不要求全部能力每轮加载或调用。

动态适应面向实际遇到的环境，而非只支持预设的“初始环境”。自定义、组件组合与未知变化均需发现并按当前目标处理。Accord 应驱动宿主自举：从已有且获准的可执行能力出发，研究并建立缺失条件，接通必要组件、状态与执行/恢复路径，逐步验证能否兑现结果。可建立的条件缺口不得直接归为“不支持”；不能把前置条件与最终能力相互依赖，启动后应有实际执行者；失败后应保有经验证的可恢复状态、责任归属及唤醒或接续路径，不要求旧源进程常驻。确实无法补足的权限、物理能力或资源限制须有依据、替代分析和未完责任，不许越权或以无限尝试冒充适应。自举是形成所需工作条件，不默认修改模型、训练或新建独立智能系统。

开发隔离用于定位因果和检验机制，不是面向用户的使用前提，也不证明“初始”或“无干扰”。功能切片必须回到代表性真实组合与变化条件验证；以目标是否可行、条件能否建立、行为及恢复是否可靠评价适应性，不以默认设置或已知配置清单划定产品能力上限。无法穷尽环境组合不免除对新条件的主动研究和纠偏责任。

强开发环境可以提高研发效率，但也可能掩盖缺口、形成未声明依赖或使效果归因失真。验收区分声明且实际可获得的宿主必要条件与开发辅助；在可比较条件下观察原生宿主、精确候选、去除相关额外帮助、帮助失效及环境变化后的结果。合法依赖无须全部剥离，但必须说明由谁获得、接通、维护和恢复；产品声称可自举的能力应由实际交付路径建立，不能靠作者预先配置或救场。未能控制的差异限制因果结论，不用环境提供的成功冒充 Accord 增益。开发期保持强环境、验收有界隔离并回到真实组合，两者可以并行。

上下文扩容属于需显式记录的开发条件，不成为交付的隐含前提。按当前宿主、账号、入口和模型发现默认/自定义窗口及压缩设置，分别核对实际生效；在测试进程中验证相关默认条件，保留用户的开发配置。相同预加载量下，扩大窗口会降低其占比；若宿主据容量增加预载或历史保留，绝对负担仍可能上升，须实测而非推定。记录可得的初始指令/工具暴露、实际输入及缓存、占用、压缩、结果、返工和延迟；不可得费用保持未知，不直接移植API计费。默认条件下遗漏必要职责、过量常驻或无法恢复必须处理，不能依赖扩容掩盖；更大窗口、更晚压缩和更少压缩次数均不自动证明净收益。对比范围按实际风险绑定，默认上下文预算也不等于整个环境恢复为出厂状态。

模型及子代理选择由 Agent 动态发现当前账号与实际调度接口支持，结合用户限制、任务质量及完整成本决定；检查实际执行，不写死模型名、版本、套餐或档位梯子。不可用、已退役或被用户排除的型号不保留为调度后备，不为单个退出候选保留专用路径；产品不得依赖某个付费档专属选项。具体分工和是否并行受当前授权及宿主能力约束。

用户主动选定模型不证明其了解任务适配性，也不意味着发生误操作。目标及必要条件明确后检查当前配置的适配性，覆盖初始选择和过程中的切换；不必等失败才发现已知能力缺口，也不逐轮重复选型。可以胜任时继续，存在有据的不匹配时说明对结果的具体影响并提出可行方案。已有调度授权内可自主调整；改变用户明确固定的选择或新增费用、数据与信任边界时，围绕质量、速度、成本等实际取舍做必要确认，不让用户研究型号。确认期间保留未完责任，仅暂停依赖项并继续独立工作；用户明确坚持的选择仍须尊重，不降低原验收或虚构能力。

切换成本包含当前宿主实际相关的缓存失效与预热、上下文重处理、初始化、交接和复核开销，结合剩余工作量与复用机会判断是否值得切换。满足质量要求的现有配置保持稳定；存在必要能力缺口或有据的净收益时才调整，不以缓存收益压过正确性和授权。模型切换、推理调整和工具/上下文变化可能影响不同缓存，不能假定必然全部重建或跨模型共享；信号不可得时标明未知，不声称节省。[OpenAI缓存文档](https://developers.openai.com/api/docs/guides/prompt-caching)提供API层的机制参考，具体Codex入口的支持、命中和计费仍须实测，不直接移植API能力声明。

用户2026-09-20再次明确：自动化须计入误判与副作用。用户主动选定的模型和推理强度默认保留；调整须有涵盖该对象的调度授权，子代理选型授权不能推成主模型变更授权，父任务变化也不能当作已运行子代理同步变化。切换前后分别核对有效设置、历史可用性、当前上下文与工具兼容、权限及未完效果；历史仍在不等于缓存命中或理解无损。相同条件下反复切换须有新的实质依据。固定[Codex 0.155.1源码](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/core/src/session/reasoning_effort.rs)已有受功能、模型及后端条件约束的缓存前缀保留机制；[运行轮设置更新](https://github.com/openai/codex/blob/be2951ea34f0d295ed0becf97079f92fa5f6950e/codex-rs/core/src/session/step_activation.rs)也有明确作用域与兼容约束。源码能力不证明当前GUI已启用或某次切换获得缓存收益；无需为此强制真实任务换型。

交接以继承完成为判据：源保留恢复能力并停止冲突写入，目标核对目标、来源、状态和未完责任，实际证明安全续做后才释放源；回执不等于接管。根据真实容量、任务需求、压缩和损失信号动态决定，不伪造效率区间或固定阈值。按实际效果选择有摘要压缩、同任务上下文换窗或必要的新任务接续，不固定一种物理载体。文件保留不证明目标与纠正仍在模型上下文；可能省略历史前保存可恢复的目标、授权、暂停、未决事项及效果，恢复后按当前来源核验，再继续实质动作并释放恢复副本。复制历史的 fork 用于分支；开发对话保留，归档另需授权。原生工具、设置、模型/账号资格和实际行为分别发现，实验接口存在不等于默认启用或已获授权，不把它列为产品的隐含前提。

Plan与Goal是可选上游控制，不能成为Accord完成全链路、连续性与交付闭环的前置条件。用户未明确选择或请求时不自动开启；普通“继续”“做到完成”不构成开启模式授权，任务计划记录与Plan模式分开。用户主动选择后兼容当前实际版本约束，保留最新目标、暂停、权限、预算与未完责任；不自动取消选择，也不通过其他执行者绕过模式限制。实际完成目标后正常结束该Goal不等于擅自关闭功能或启用新Goal。

用户已开启Goal时，上下文交接阈值只触发受控收尾与载体判断，不等于目标已完成或Goal预算已用尽。同任务换窗或宿主继承成功时优先沿用原Goal；新载体先回读目标、状态和用量，仅在原明确选择覆盖同一接续、授权仍有效且宿主允许时恢复该选择，不为连续性无条件新建Goal。保留原预算及已用/剩余量、暂停或限额原因；交接不能重置额度、解除真实暂停、把未完Goal标成complete或形成源目标重复自动推进。只有存在实际未完成动作和安全需要才中断在途操作，先保护效果与恢复来源、核对目标接管，再释放已转交责任；具体工具限制与未验行为保持可见。[官方接口](https://learn.chatgpt.com/docs/app-server)区分持久目标的更新与新目标引起的用量重置，不能以历史文本或fork成功代替实际状态回读。

2026-09-14核对[Tibo征求意见帖](https://x.com/thsottiaux/status/2099393115241300166)及[VB回复](https://x.com/reach_vb/status/2099397110164488259)：存在移除建议和相反使用反馈，不是官方下线通知。当前0.154.0的[Plan模板](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/collaboration-mode-templates/templates/plan.md)确有三阶段、决策完备及非修改性约束；[Goal续作模板](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/ext/goal/templates/goals/continuation.md)则明确依当前证据推进并可替换旧工作。不能把二者笼统判为同一固定流程，也不据讨论删除能力。官方更新后再复核受影响适配。

### 可靠入口与Skill分层

用户9月15日确认：必要协作职责须在需要时可靠进入执行、获得反馈，并在变化或续接后保持有效；不以模型必然隐式选择Skill为前提。Skill、Hook及其它宿主机制是承载方式，按具体入口核对可用性、信任、实际载入与执行；缺少某一方式时寻找足够的替代连接，不直接排除入口，也不把尚未接通说成已覆盖。[官方Skill机制](https://learn.chatgpt.com/docs/build-skills)允许按描述隐式选择，并不保证每次调用；已加载且仍适用的指导可以复用。

上游指在依赖动作前生效的整体协作指导：当前目标与授权、可行性和条件、能力协调、执行反馈与纠偏、连续性、核验及资源收尾。它不限定为某个Skill或文件数量，局部Hook成功不能代替这个整体前提。宿主可按情境自动选择并承接相应职责，Skill与Hook可协作；健康原生路径、共享状态和成熟外围能力应复用，不要求全部由Accord自建。简单需求可直接完成必要闭环，详细流程按实际需要展开。

3.2.1输入Hook主要提示Agent读取Skill，首次漏读或丢失后未恢复且无等效承接会形成职责缺口；当前3.3由受支持、启用且受信任的SessionStart与SubagentStart提供完整元指导和协调职责；UserPromptSubmit保存输入并补充简短状态协调提示，不再逐条重复全文。详细指导按需读取，缺失或变化的指导须在依赖动作前通过获准入口恢复，尊重用户停用；回执不证明指导已加载或仍适用。这减少了首载依赖，但注入不等于遵循；已绑定条件由状态检查与退休守卫核验，不能自动发现全部未声明义务。首次未读、已有有效指导可复用、压缩后丢失三种状态分别判断；调用次数或Hook成功次数不作为完整性判据。

用户确认拆分后，当前实现为一个简短协调入口与四个独立可发现的专用Skill：能力协作、连续性/恢复、成果验证、插件生命周期。Hook直接送达同一份入口正文及可用路径，专用Skill单独调用时可回读缺失的简短入口；已有有效指导可复用。SessionStart的规范与状态证据分别由既有两条匹配Hook提供，保留状态快照容量；普通输入仍接入当前回执。指针在未读细节时说明触发条件，必要细节在依赖动作前取得；缺失时保留已知底线、暂停与未完责任，解决依赖或明确限制。完整包校验包括各Skill身份、链接和字节，原生发现核对完整清单；这些检查不证明模型全部贯彻或行为零错误。数量仍按实际职责与证据调整。

组件按语义、事件、当前状态及反馈动态协作，可直接完成、交叉组合或返回前序重判；调用清单不是固定顺序。单段依赖可用有向无环图表达，整体恢复/纠偏允许有条件回路，须有进展、停止与恢复边界，不用另建图引擎代替实际连接。适应范围包括当前协作中的用户、宿主、后来加入的组件与共享资源；不因变化并非Accord发起就忽略影响，也不因此取得无关对象的所有权或处置权。

组件应具备参与临时组合所需的可发现接口、输入输出、依赖、权限、状态反馈与退出/恢复条件，由Accord和宿主按任务组织，不要求每个组件自带装配器。组合可按反馈调整和拆解，结束后解除任务关联、回收所属资源，保留用户原有组件和未完恢复责任；新安装、启用和访问仍需实际授权。外围组件按已开放接口判断可组合性，不宣称任意组件均能无条件互通。

职责以当前共识与验收为准，分发说明、Skill、参考和Hook不得成为互相漂移的规则源；重叠部分校准语义，避免用增加文本、强制常驻或再造路由框架掩盖断点。内容分层改变包和读取路径，需核对实际可达性及受影响行为，不能仅凭字节减少宣称可靠性或费用改善。

用户进一步明确原设计：以AGENTS.md持续提供上游驱动，意图契约承担每次输入的理解与边界，意图、能力、收尾三个自研Skill按情境协同；允许直接处理、组合和返回前序重判，不能把职责先后误解为固定SOP。Accord须在不要求用户新增、修改或替换其AGENTS.md的条件下提供等效的整体入口，组件可由Skill、Hook、脚本、运行时与宿主能力组合，数量不预锁为一个或三个。每次输入都需解释其与当前目标、权限、暂停及未完责任的关系；具体深度、详细载入、能力组合及纠偏由实际条件决定，不要求每次重读全部正文或重跑全套步骤。

源码核对保留一个事实区别：codex-user-config的历史b13edc3中，AGENTS.md 632–645将完整intent-contract等Skill列为按需增强，675–695明确简单任务原生直达、多能力组合和事件驱动重选；不能据此断言每个历史版本都曾强制完整Skill逐轮加载，也不能否定作者要求的可靠上游职责。当前Skill与Hook核心指导的共同语义应统一维护，Hook/宿主承担可靠送达、状态保护和反馈，必要细节在依赖动作前取得；具体文件与模块组织仍按可行性、重复和依赖核对，不凭“几乎所有需求”宣称已验覆盖。用户目标与授权始终高于包内指导。

[官方Hook机制](https://learn.chatgpt.com/zh-Hans/docs/hooks#sessionstart)支持SessionStart/UserPromptSubmit提供开发者上下文，压缩后的SessionStart可在下一模型请求前补充指导；这是插件自身承接上游的可用连接，无需修改用户AGENTS.md。已有相关入口实现；共同规范一致性、实际采用及失效恢复按精确主体和变化条件核对，不能只写一次“请读Skill”便认为责任已交出。宿主、运行依赖、信任与输出容量须按实际入口核实，组件失效不能悄悄降成只有局部Hook的工作状态。

上下文感知与连续性判断是独立职责，不能等详细Skill偶然选中才开始；独立不要求常驻进程或另建Skill。除新输入外，按宿主实际信号在长工作段/大读取前及工具输出、压缩、换模、恢复等实质变化后更新判断，预留接管与失败恢复空间；只检查每条用户消息不足以覆盖单轮增长。复用原生感知、压缩及续接，补实际缺少的反馈和执行连接。独立读取模块存在不等于采样、评估和交接已自主连通；启动指导与状态存储解耦只修复一处上游依赖，Node缺失、Hook未信任和自动交接按实际条件分别处置与验收。

### 自举的能力维度与证据

以下八项是交叉作用的能力维度，不对应八个组件、线性工序或额外评分体系；用于开发、实际协作和后续维护，按原 A01–A08 的适用结果取证。发生工程自举须证明：从已有且获准的条件出发，系统实际建立缺失的工作条件，使原先受阻的后续任务能够完成；列出能力、保存经验或由作者代建条件不能代验。

用户9月15日确认进一步校准：八项不处于同一层级，也不构成完备性证明。自知偏观测，自洽是跨项质量约束，自治组织受控执行，自学/自纠/自愈承担改进和恢复，自证提供证据，自进化是这些能力协同形成的较长期效果。评价对象是Accord、宿主、工具和反馈形成的实际系统；改进规则/工具/组合与更新基础模型参数分层陈述，不要求Accord独占全部实现。

| 维度 | 工程含义及可反证条件 | 对应既有验收 |
|---|---|---|
| 自知 | 观测状态、能力、边界、依赖和风险，区分已知、假设与未知；自述或清单不等于实际可用 | A02/A06 |
| 自洽 | 理念、目标、规则、结构、行动和结果逻辑一致，同时符合外部事实与用户目标；内部一致不证明判断正确 | A01/A04/A08 |
| 自治 | 在授权和边界内自主推进、调度与维持秩序，也能接受干预、暂停和交还控制 | A01/A03/A05/A07 |
| 自学 | 从反馈形成可检验假设，经验证后在后续任务复用；保存记录不等于形成能力，不默认修改模型权重 | A04/A06/A08 |
| 自纠 | 识别偏差、追溯受影响依赖并修正结果与成因，以后续案例检查同类问题复发 | A04/A08 |
| 自愈 | 异常后恢复必要服务、状态与未完责任，必要时降级；不盲目返回可能有错的原状态 | A03/A05/A06/A07 |
| 自证 | 指举证与可验证性：提供可复核、可反驳的事实，保留失败与未知；候选不能同时垄断改进、评分和成功认定，不能改标准迎合结果 | A01–A08 的证据要求 |
| 自进化 | 在授权范围内，通过可检验、可继承、可回退的变化改善实际协作能力；追踪退化和成本，保留后续改进与恢复能力。单次变化或任务得分增长不自动证明递归改进及长期收益 | A04/A06/A08 |

认知/元认知层面的自我监测、反思与调整，要与工程上的状态、执行、反馈和恢复形成闭环。“意识自举”若指主观体验，则保留为研究问题，不作工程自举的必要条件或 3.3 承诺。八项不是全面能力已实现的声明，长期复利也不能由单次改进证明。语义理解与结构化校验互补：转换时保留原始依据及不确定性，执行反馈同时纠正解释和状态；不因使用生成式或符号方法便宣称可靠。

裸宿主条件指具有已声明最小运行能力、没有预装额外生态的宿主，不假定没有操作系统、模型或必要权限。安装Accord后应能驱动宿主发现外围能力，并在授权内建立适用条件；加入其它能力后按替代、互补、协作、冲突及生命周期处理，验证组合结果和实际负担。Accord作为宿主与外围能力间的协作中间层，不取得更高主权，也不强制中转所有调用；作者预先装好的工具、已批准的信任或人工补接不能冒充产品自举。整体入口本身依赖未建立条件时，先明确可用启动者与补接路径，不能要求失效Hook自行补齐自己的全部前提。

完整性还要核对五个实际连接，落实到既有职责而不新增五套组件或指标：

| 必要连接 | 核对内容 | 既有验收 |
|---|---|---|
| 建立条件与自配置 | 取得、配置、连接或构建缺失能力，使后续任务实际完成；保留用户控制及数据/资源边界 | A02/A03/A06 |
| 候选与试验 | 根据问题产生变化、比较替代方案，以有判断价值的试验区分偶然成功和可复用改进 | A04/A08 |
| 评价与标准保护 | 发现退化、过拟合和评分投机；标准可在有依据、有权限及独立复核下纠正，不能由同一候选单方改标准给自己放行 | A01/A04/A08 |
| 继承与更新落地 | 有效改进在后续任务中生效，保留版本来源、未完责任及回退路径 | A04/A05/A06/A07 |
| 资源与停止判断 | 按有效反馈及全生命周期成本决定继续、换路、采用或停止；不为自进化无界扩张或重复无收益试验 | A06/A07/A08 |

自举从可用的最小改进基础开始，或在已有授权内借宿主、工具和外部反馈建立它；不要求启动前已经具备完整自进化能力。自进化能力本身也接受检验：后继系统是否保留并改善识别问题、产生/验证下一改进的能力，同时维持已有职责、可纠正性和恢复能力。声称递归改进时，须在绑定任务、预算和来源条件下另验改进机制本身，不能仅用新版本得分更高代证。

研究校准：[STOP](https://arxiv.org/abs/2310.02304)展示种子改进程序修改自身后的有界效果；[Darwin Gödel Machine](https://arxiv.org/html/2505.22954v1)展示冻结基础模型下的Agent代码改进及版本探索，保留泛化、成本和持续增长限制；[AlphaEvolve](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/)展示由自动评估支持的算法演化。这些是有限系统改进的依据，不能说完全没有递归改进证据，也不能外推为通用、长期可靠的成熟递归进化。[Anthropic公开分析](https://www.anthropic.com/institute/recursive-self-improvement)仍将完全自主开发后继系统列为未达到阶段。研究中递归的层级与外部支撑分别说明，不把基础模型不变等同于系统不能改进。

[IBM自治计算研究](https://research.ibm.com/publications/an-architectural-approach-to-autonomic-computing)的自配置、自优化、自愈、自保护可交叉检查覆盖；[OEO研究](https://www.microsoft.com/en-us/research/publication/rethinking-self-evolving-agents-do-we-still-need-prescribed-optimization-pipelines/)在保持目标、权限、预算、数据与评价边界时允许动态组织改进，且报告不同优化器能力下结论不同。参考用于发现和解决本项目缺口，不照搬框架、固定模型档位或制造新的试验义务。

自进化是远期能力方向，最终服务用户目标和长期价值。3.3落实授权内可验证、可继承、可回退的有限系统改进；强递归自我改进不成为隐含发布前置，也不能据其尚未解决降低现有功能、质量和自举验收。开发代理替产品完成的改进保留开发身份，普通交付包实际促成并验证的效果才可用于相应产品主张。

模型能力、账号资格、当前派发接口支持、客户端显示/启用开关与本次有效选择分开核对。2026-09-23用户说明并展示本机手动开放Max/Ultra；这只证明该环境的自定义可见项，不证明默认用户可见、任一入口可调用或已选择该强度。不得为了扩充候选而擅自打开隐藏/选择加入的档位，也不得把API、界面滑块或父代理选项视为子代理接口的等价能力。新模型或版本变化触发有界重评；质量底线、实际结果及复核/返工/缓存等总成本决定分工，不固化强主模型加轻子模型的梯子，主代理把关不替代结果证据。

## 宿主全能力覆盖责任

### 用户操作与环境变化

以下10月9日的环境检查及其未决保留当时主体；后续结果与本轮依赖见[接续页](CONTINUATION.md)。

2026-10-09默认宿主前提核对：现包adapter早已声明`host-path-node`，Hook/MCP实际以裸`node`启动；两语README现明确实际宿主启动环境的可发现/可执行要求，复用已有运行时且补装需对应权限。运行代码只依赖Node内建及包内模块；普通入口不依赖Python或额外第三方Skill/MCP，可选SDK recorder才惰性要求`node:sqlite.DatabaseSync`。CI Node24不是最低版本证明。`host-check`只核静态契约，既有普通入口观察器会绑定绝对Node路径并调整测试PATH，其有限证据不能代验原包在普通宿主中的裸命令解析。下一默认环境验证应保实际启动来源/有效暴露及原始失败，不重跑旧案例或清空用户配置；不为“无第三方扩展”虚构零运行时前提，也不把开发者增强环境当默认环境。原17范围/13case、R2和F-A保持未完，本次修正文案不是新行为准入。

同日复用10月7日的原生正向控制，纠正只记“38共享Skill仍暴露”而漏掉随后已全部进程级禁用的接续遗漏。发现CLI实际升级为0.162.0/dce685d5后，仅新建一次无认证、零模型元数据进程：沿既有精确路径selector，四个原生请求核initialize/config-read/skills-list/hooks-list，38 user Skill均disabled、5 system启用，发现无错误，配置来自sessionFlags及空user/system层。MCP/plugin配置为空，不冒实际安装或连接清单；raw另有remoteControl disabled通知，reader未填充的events数组不代表无通知。55保护源无变化，原生自然exit0/Job0，65运行文件逐字节留证后移除4个任务自有目录；原件见私有accord-minimal-profile-current-20261009-01。至此当前版本的进程级发现控制已证，不再重复该调查；剩余是实际Accord包采用及普通任务后果，不能把禁用写成卸载或将零模型检查写成R2通过。已认证隔离安装区仍是162254，较当前源码差adapter/manifest/session/checkpoint四文件，原0.161绑定和旧单次许可不能直接套用新执行。

安装条件的实际维护交付：[Node兼容性评估](../../research/reviews/2026-10-09-node-runtime-compatibility.md)对照当前源码和官方Node/SQLite来源，区分API引入年代、受测版本和推荐范围。Root另用已有bundled Node24.19.0完成17项Hook/state/MCP/recorder有限回归，29保护文件保持；结合已有24.21.0及CI24来源，双语README采用维护中的Node24为当前受测推荐，不宣称最低版本或所有24.x通过。没有下载、更换运行时或修改主用户配置。本次使用健康原生背景调研和Root本地核验，不冒前述隔离进程中的真实模型/Accord采用；没有事后补通过case，R2仍缺默认环境交付等原条件。其它Node版本仅在有实际需要时扩展核验，不为版本矩阵制造新任务。

用户随后补充宿主支持版本条件：运行时推荐须与实际宿主入口/后端、事件和协议、OS/架构、有效权限及包身份联合核验。共用解释器时满足双方要求；独立进程按启动与通信条件对应，不强求宿主内部Node与插件Node同版本。当前npm CLI启动器的Node16+、官方TypeScript SDK的Node18+与Accord的实际API/SQLite要求属于不同对象，不互相代验。该澄清已进入评估、双语README和发布清单；不替换宿主内置组件，不新增全版本笛卡尔积测试或改变六条入口/F-A范围。

按钮、计划/目标模式、显式 Skill/MCP/插件/App 调用、设置及自定义配置变化，都是需要按影响解释的输入。分别核对操作事实、实际生效状态及影响、用户意图；配置文件变化不等于当前轮已采用，显式调用组件不自动批准其全部追加目标和副作用。Accord 自身、开发 agent 及观察器引起的变化也必须纳入，不能把自研组件排除在影响检查之外。

无实质影响时继续；意图明确且符合授权时尊重操作并调整相关工序；明确暂停、取消或有效宿主约束立即遵守。意图不明且会实质影响目标、执行方式、权限、费用或已有成果时，保留状态、暂停依赖该判断的动作，用普通语言说明后果并确认预期结果，独立安全工作仍可继续。确认记录绑定决定及适用条件，条件未实质变化时不反复询问；沉默或超时不是同意。不能擅自改回用户设置，也不能以继续旧计划为由绕过新生效的宿主约束。

确认不是终点：核对生效状态，定位受影响决定、产物与证据，执行必要修复，复验并更新计划和未完责任。即使用户有意改变了路线，之前已经发生的效果仍须协调。不可观测项记未知；下一动作依赖它时补查受支持来源或保留真实限制，不声称全面自动检测。

变化处理贯穿全程，不限于自动交接。按影响与时机组合验证：执行前变更、在途操作期间介入、旧结果或回执晚到、恢复后再次变更。旧决定不得覆盖新选择，暂停或撤权不能被迟到成功解除，用户手改的成果不能沿用旧检查结论；已发生效果须核对，不能仅取消后续动作便视为撤销。使用当前来源及宿主可得的任务/轮次关联判断有效性，未知不冒充已核实；根据实质风险选择代表组合，不把穷举所有操作变成推进前置。

按 A01/A03/A04/A06/A08 的既有判据验证意图保真、变化发现、必要确认、低打扰及纠偏后续，不另设确认工作流或评分系统。代表案例需区分同一操作下的明确选择、误触、意图未明及无实质影响，并覆盖控制器未提示 Agent 存在变化时的实际发现；脚本安排变化和手动查询只证明有界接口可用。

### 发现范围与证据

用户要求所有可编辑、配置和利用的宿主功能均不得漏项，**包括按钮、菜单、设置、快捷键和仅存在于 UI 的功能**。覆盖责任不以当前工具列表、CLI 帮助或已安装插件为边界；也不意味着全部启用或遍历点击。逐项发现，按需激活，记录理由和后续影响。纯外观、宠物等也要归类，当前无业务作用可以保持未启用，不能从发现范围静默删除。

每项发现绑定：宿主/入口、版本与日期、来源及原生标识、所属配置层和账号条件、文档存在/当前可见/可调用/实际执行/效果证据、相关职责与副作用、必要授权、回退或退出方式、已用/待用/无当前用途/受限/未知的处置。别名归并到同一能力但保留入口差异。机器可导出的清单自动对账；UI 独有项用实际可用的受支持观察核对。官方索引与实际界面的差集均需解释，证据不足不能宣称“零漏项”。

安装前将候选的规范身份/来源、适用版本、执行位置及安装作用域与当前盘点对照，再确认当前任务确实可用。已有健康匹配则复用；停用、失联、版本不兼容、损坏、异环境部署和真正缺失分别处理，库存未知不作缺失，副作用前按相关变化复核。宿主承担已有盘点和安装接口，不另建重复扫描器；查重与最小必要变更在能力协作/生命周期Skill中接通。已有方案充分时仍可为明确净收益做有界比较，收益不足则保持合适方案，不以寻找理论最优拖延交付。实现指导存在不代验避免重复安装的真实行为。

### 第三方Skill的发现与调用边界

第三方Skill协调并入W02/W06/W08和A02/A06/A08：由Agent在用户委托范围内判断何时选用何种能力，非技术用户无需记住名称或调用时机。复用宿主及原管理器的盘点，区分安装、启用、可发现、原生隐式匹配、主动选定和实际执行。作者默认关闭隐式调用不等于用户永久不能授权协调；保留原源文件与管理权，在真实委托涵盖选择、宿主支持显式调用且目标任务控制权成立时，可以由协调层代选并通过该原生路径加载。记录原需求、委托范围及协调者选择，不冒充用户亲自点名，也不把构造输入当授权证明。停用、明确排除及新的权限/数据/费用边界继续有效；已有明确委托不要求每次重新确认。没有可用路径时选择合适替代或说明具体缺口，不偷偷读取/复制以规避有效限制，不先建通用路由器或批量改第三方源文件。调用前判断流程的适用性与介入程度，之后核验实际结果、暂停和退出后态。

2026-09-23核对[官方显式调用接口](https://learn.chatgpt.com/docs/app-server#start-a-turn-invoke-a-skill)与固定[0.156.0选择源码](https://github.com/openai/codex/blob/fe74a774532af67b5a4a3dec03ce9469e17f89af/codex-rs/skills/src/selection.rs)：已启用且关闭隐式匹配的Skill仍有原生显式加载路径；停用项被选择器拒绝。原生逐Skill配置仅支持名称/路径和enabled，没有隐式策略覆盖字段。隔离固定响应观察证实普通输入未载入测试Skill正文、显式输入载入且原文件保持；不证明协调者的语义选择、委托来源、当前Desktop/CLI自注入接口或普通用户全链。SDK可控入口、当前任务可用接口与其它入口分别核对，不因官方接口存在便承诺全端自动调用。

原落实顺序将相关缺口并入当时的交接验证工作段、能力协调指导和既有动态路由/生命周期案例；在合适的普通任务中复用验证，不为每个Skill或每种档位另建一轮实验。静态盘点与文档对齐不提升完成计数。

| 发现面 | 必须覆盖的类别 | 发现与当前证据边界 |
|---|---|---|
| 交互与任务 | Chat/Work/Codex 模式、输入附件/语音、侧问与队列、编辑/重试/停止、计划/目标、任务搜索/新建/分支/恢复/交接/分享/归档、项目/目录/工作树、面板/终端/审查 | 当前可调用工具和 CLI 帮助仅证明接口暴露；新建、归档、分享等仍需各自授权。UI 当前值未盘点完成 |
| 持续执行与资源 | 上下文/压缩/记忆、并发/子代理、后台运行/唤醒、自动化/通知、防休眠、连接与进程、占用/限额/退出恢复 | 不以终止一轮代替完成或资源释放；宿主结束事件缺失需有相应恢复处置 |
| 设置与偏好 | 通用设置、跟进消息行为、快捷键、外观/字体、个性指令、提示建议、记忆、归档列表、浏览器、计算机使用、宠物/玩具、无障碍/语言 | 官方设置和命令目录已读；本机全部面板及账号专属项尚未逐项验证。无关偏好保持用户所有权 |
| 模型与环境 | 模型/推理/路由、账号能力与用量、项目/用户/管理员配置、特性开关、身份与权限、沙箱/网络、代理、远程/云端/WSL、本地运行环境 | CLI 0.153.4 的帮助已核；实际账号、入口和受管理约束须在相关决策处刷新，不输出凭据 |
| 扩展与领域能力 | Skill/插件/Hook、Apps/MCP/连接器、SDK/API、浏览器/计算机、搜索/文件/媒体/可视化、代码/文档/专业工具、外部成熟资源 | 上架、安装、发现、授权、调用和产生效果分别核对；按需引入、恢复、卸载和核验后态 |
| 管理与更新 | 安装/更新/回滚/卸载、配置迁移、发布渠道、管理员政策、隐私/数据控制、审计与诊断、实验项和废弃项 | 历史版本及来源留痕；支持状态改变时重审受影响能力和验收，不越过用户或管理员边界 |

发现来源，核对日期 2026-09-09：[官方能力索引](https://learn.chatgpt.com/docs/features)、[应用设置](https://learn.chatgpt.com/docs/reference/settings)、[应用命令](https://learn.chatgpt.com/docs/reference/commands)、[配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)、[IDE 设置](https://learn.chatgpt.com/docs/developer-settings?surface=ide)、[App Server](https://developers.openai.com/codex/app-server)。以上表格与来源段是 2026-09-09 的发现快照：当时交叉核对官方完整手册、本机 CLI 帮助与会话实际工具清单，仅完成发现入口与分类；详细配置键、全部 UI 控件和跨入口实际效果仍待 W02 核验。后续证据及当前依赖见[接续页](CONTINUATION.md)，未观察的 UI 覆盖仍保持未知。比如官方设置包含跟进消息的 steer/queue 和运行时防休眠，两者都可能影响连续协作；本轮没有改变其本机值。

## 历史处置与当前缺口

2026-09-28用户授权按实际负面影响和债务清理旧包、数据与链路。当前工作树退役无当前调用者的Claude观察器及其22项专属测试（scripts/observe_claude_entry.py、scripts/observe-claude-entry.ps1、tests/product/test_claude_entry.py，共75,724字节），停止把已退出宿主的执行链带入当前CI；原件可由a02bf37b3f77c405a1aebc1c6c6183114786ca4b的同名路径恢复，带日期历史观察不改写。已无Claude分发包或旧占位目录；正在使用的Codex缓存、有效证据和必要恢复材料保留。其它历史核心/Golden Tasks仍有实际验证消费者，不能连带删除。后续清理继续以当前引用、写者与恢复需求为依据，不把唯一证据当缓存，也不让失效执行链长期占用当前工序。

本节点同时约束历史成果的当前使用。按来源、原假设、当前适用性、依赖/副作用、处置和复验要求逐项判断；只处理会影响当前目标的历史，不把穷尽所有旧记录变成推进前置。错误结论撤销当前效力，原始失败和发布记录保留。保留原作用与来源后，可清掉重复说明、废弃入口和失效实现。

责任始于实际承接的任务与相应授权。安装、启用或热更新Accord不表示接管用户在其介入前的全部历史、其它任务或债务；热更新首先是Accord自身插件的版本切换及已承接任务的连续性。用户交付的既有任务、材料和当前目标确需沿用的旧结果，按其实际授权与依赖核验适用性；保护其它既有成果免受本次动作损害，不等于承担它们全部历史责任。本项目已承接的开发历史和有效交接责任不因此丢弃，也不通过该边界逃避自身造成或承接的问题。

保留不是永久冻结。用户当前选择保留云端环境与IDE验证对话，同时要求它们及其它临时过程产物、历史遗留和债务在没有复用价值时适时清理。每项保留应有实际用途、依赖或必要证据/恢复价值，并在用途完成、依赖解除或条件变化时复核；不能以“以后可能有用”无限期累积，也不能把所有重复副本重新命名为证据来免除退役。清理同时检查当前切片、上下游调用者、共享资源、其它任务及整版目标的影响，先保住仍需结果和最小必要追溯，再移除无用副本、失效机制或偿还已确认债务。当前保留决定未撤回时不立即删除其对象；无归属数据、仍有效成果、唯一必要证据及不可变发布身份不因这项原则获得删除授权。具体不可逆操作仍按其实际范围和用户授权执行。

| 资产或冲突 | 节点处置 | 验证与未完项 |
|---|---|---|
| 3.2.1 与更早的发布、证据、反例 | 保留不可变 Git 身份；当前开发不继承旧 PASS | `previousDevelopmentSnapshot` 绑定历史；改变后的功能和实际入口重新验收 |
| 原三 Skill | 继承稳定上游、语义/事件/负边界、意图—过程—结果和动态闭环；组件数由实际职责与效果决定，不预设必须一个或三个，也不整段复刻旧提示词 | 作者保留的 codex-user-config 仓库中 intent-contract 61–75/165–175/203–208、capability-router 354–369、closure-contract 198–217及历史b13edc3的AGENTS.md已回读。规则存在不证明实际生效；当前断点须按发现、参与、状态、执行、后态定位 |
| Matt/Bob 与其它方法资产 | 按原理、适用条件和反例取舍，拒绝因名气或安装状态授予流程权威 | 复用已有可靠研究；需要原谈话逐字判断时再核源，不把历史摘要当原文 |
| r6 以前“两个 3.3 开发包、Claude 仅改名” | 退出当前交付；专属包及安装清单已移出当前工作树，后续适配计划已于2026-09-28取消 | 3.3 开发定义、CI 和当前包检查只绑定 OpenAI；历史源码仍由精确版本读取 |
| r26历史对齐与清理 | 活动视图统一当前入口组合和可恢复状态要求；旧版本、失败及观察原件保留，详细接续前态由754a89f追溯 | 已清理两次结束试验的重复工作区和空旧Claude本地占位；163个历史证据根仅做顶层分类，剩余可能工作区及唯一证据需按用途/依赖逐项核实，不宣称历史清理全部完成 |
| 多份文档中的重复决策和旧下一步 | 当前决策汇入本节点；其余视图按需引用，旧工序记录显式为历史 | 导航与 F/W/S/A 映射核对；不以文档同步代替行为修复 |
| 普通输入、在途纠正、检查点、上下文评估、受控接管、A08 准入修复 | 保留有效实现、有限观察和反例 | 尚不能证明完整普通入口、自主择时、失败接管、全环境恢复或价值；不得升级为已完成 |
| Claude 历史验证及旧参考核心耦合 | 保留历史验证用途；剥离当前分发，旧接口不得宣称当前适配 | 引用残留不作支持承诺；后续按相关功能变更继续减去无效耦合，保留有用反例 |

2026-09-14回溯修正已落实到当前使用边界：前身真实自主交接链已定位，撤回“成功链路仍待定位”；源码将`last.totalTokens`用作最近响应边界的活动上下文基值，撤回把它与累计`total.totalTokens`一并排除的判断；持久恢复可承担源恢复职责，撤回失败后必须有旧进程存活的限制。当前实现与旧测试一并修正，原始失败及局部证据的身份不变。详见[回溯更正](PROCEDURE-v3.3.md#既有交接判断的回溯更正2026-09-14)。

当前准入依赖按用途收准：原始观察摘要和失败记录保持不变；案例、作用域、具体运行条件、质量底线、精确包及实际执行的观察代码继续绑定。计划/验收文档仍是当前候选独立评审的必要来源，进度叙述和非执行测试不再因全文改动就强制重跑宿主。实质规范变化须同步到受影响案例/职责/质量判据并阻断旧证据复用；当前独立评审与条件复核不能省略。同一次预先绑定的连贯场景可形成多个独立核验记录，不重复执行相同业务，也不直接复制expected作为事实。

2026-09-25完成两项结束实例的当前适用性处置：失败的发布准备02与普通CLI代码审查01从活动cases转入developmentObservations中的历史引用，完整旧定义以d6c27f6b的Git对象定位，原执行身份、预算、原件和失败保持。当时原普通CLI01暂留；该旧待办现已由r40固定实例处置取代，默认环境/恢复的必要父责任继续。所有17项必要scope及F/A判据、职责、质量、场景和条件不变；没有新实例时保留未完覆盖，空案例范围及缺场景不能通过。先有新正例才能停止把旧执行列为活动实例不是既定前提；需要的是下一真实任务在执行前完成适用条件绑定，不是为了填补清单制造工作或把全部历史失败永久叠加为发布门槛。

## 持续校准与收官判据

持续自查设计初衷、未实现/不可靠/未验证/可优化项、全局依赖和故障传播、关键短板、用户负担、净影响与演进成本。负面边界和必要质量底线不能用均分或局部优势抵消；不要求所有可选功能同样完善。自评提出假设，真实结果、反例和必要独立复核支撑判断。

持续校准不能只看局部：同时核对本次结果、关联职责及共享状态、全局关键依赖和总体目标是否仍一致。检查深度按实际影响调整，不把每一步都变成全量扫描。用户的认可或重复表述结合上下文理解；已有决定保持有效，有实质修订就协调，事实前提仍可质疑和纠正。局部完成不能抹掉整体未完责任，也不能借整体要求无限重开无变化且已充分验证的结果。

新用户决定、基线/计划/验收的实质修订、失败、证据反转、阶段变化、能力或环境漂移触发适量重审：发现偏差 → 确定影响 → 修改最早受影响环节 → 复验 → 更新事实和未完责任。影响分析同时回溯既有实现、安装/分发、产物和证据的当前适用性，沿上下游及共享依赖检查整体结果，再调整在途与后续工作；不能只让新规则向后生效，也不能以单文件同步代替关联纠正。同一纠正反复出现时查闭环断点，不能只添加提醒。简单步骤保持轻量，不每轮全量盘点。

这也是Accord在所有任务中的产品职责，适用于每项拟执行或已观察到的变更。由宿主进行语义和依赖影响判断，Accord通过普通入口、Skill和恢复指导持续承接，并复用宿主任务状态或已有checkpoint.unresolved保存重大未决影响，接入现有完成检查。所有变更均需判断影响范围，检查深度按风险调整；不把全局影响等同于穷尽扫描，不以发现依赖取得其它任务或资源的新权限，也不把已声明缺口的状态保护当作自动发现全部影响的证明。

节点修订记录变化依据、受影响目标/关系/实现/证据和仍未解决项；旧证据保留其版本，对受影响结论撤销当前效力再验证。方法可随事实调整，改变用户目标、必要覆盖或新副作用需相应用户决定；不得改验收迎合已有实现。下一修订继续使用本入口，Git 提交和精确证据记录其实际身份。

3.3 收官要求 F01–F08 必要结果与 A01–A08 适用底线均有实际证据；普通输入下正常完成、重要失败可恢复、真实阻塞能说明且未完责任可继承；组合案例贯通共享状态与资源后态，不能拼接独立演示。经过充分净影响评估，无未解决的严重退化；候选、托管/独立核验、发布授权和发布后态分别成立。持续优化不等于无限延长本版，也不能省略必要功能。

## 本版有限收官清单

2026-10-07分发节奏最新裁定：本地/Git市场优先，先完成3.3选定范围的必要功能/质量/实际验收，再按既有条件发布精确源码与包。公共目录是可选待评估渠道，可保研究和必要准备，发布后依发现价值、兼容性、用户负担、数据/权限及总维护成本再决定是否投放，没有固定提交承诺；其审核不阻本版发布。在线MCP与Sites也仅为后续必要托管功能候选，不能为收录强迁本机权威状态、部署或上传用户数据。必要且有净价值的改造可安排维护小版本，未定必到3.4。当前官方路线及差距见[研究核验](../../research/reviews/2026-10-07-public-plugin-directory-route.md)，不新增上架、账号或网络服务权限。

2026-10-06用户先同意运行控制纠偏，随后明确Stop自动续轮原本只是临时开发手段，不应产品化。当前撤回该功能并保有限收官清单。以下R1–R4保留3.3.2阶段的收官工作包及原退出条件，不是当前补丁的待办清单，也不是新的功能分母或四次固定模型任务。17必要范围及A01–A08/质量底线保持；根据实际依赖合并必要验证，已充分且未变的证据直接复用。发布后的传播、未绑定的其它维护版本及宿主候选决定继续后置；3.3.2 阶段的发布与本机后态见[历史证据导航](CONTINUATION.md)，现行补丁的依赖见[当前工作](#current-work)。

| 工作包 | 历史阶段状态与当时依赖 | 原退出条件（按精确证据判断） |
|---|---|---|
| R1 普通运行控制及采用 | Stop自动续轮已撤回，保留原退役事实；不恢复产品注册、预算或自动唤醒。 | 保未完不阻止正常结束一轮；历史证据保留，无当前Stop调整/预算/安装待办。此结论不代R2–R4或全部入口行为验收 |
| R2 能力协调及连续性余项 | 精确ef8最终来源的能力协调、必要接管、连续性及结果义务链已按原绑定范围接收；962与d855历史资格保持。本次仅记录已核采用事实，不重开已闭业务。 | 当前权能/源政策/目标控制和变化后的结果、未完与退出有充分证据；健康场景正确不介入可成立，但不能替代必要分支可实现性的证明 |
| R3 入口及系统组合验收 | 精确ef8的18案、17scope、52义务及A01–A08绑定组合来源、全源/规范后果、独审和必要检查已接收；962与cfde保留各自阶段及主体。本次记录提交另核静态检查与CI，不冒签新的业务验收。 | A01–A08必要职责/质量/情境按原承诺验收，入口与候选真实采用有据；不同episode不拼接，子范围/未知不扩成整体验收 |
| R4 精确候选及发布 | 精确ef8的源码/包资格、独审及11项CI已通过；v3.3.2公开标签与发行后态已核。本机持久来源、安装和完整包字节已更新；当前聊天正式3.3.2加载与恢复已核，未打开的IDE/CLI不作当前会话加载声明。旧失败与版本身份保持。 | 核最终文档提交CI并完成任务收尾；发行标签不随文档记录提交移动 |



普通输入在完整受托目标内选择有限有用工作段；段落完成后核对总体未完责任，继续具体、安全且已授权的下一步。局部里程碑或等待只约束其依赖；只有必要用户决定、外部条件或宿主运行边界才结束当前推进，并保留目标与未完责任。闭环不等于自动增加回合，产品不注册Stop续轮、不暗设2次/30分钟参数，也不自动启Goal。临时开发自动续轮及后来的预算补救保历史身份并退休；用户明确选择的宿主长程控制、原生恢复和任务内部继续仍按实际目标/权限使用。


新发现仅在影响本版承诺、严重退化或必要质量底线时进入这张清单，并说明它替换/影响哪一项；研究性泛化、无价值重复和可选优化进入后续。范围/判据变更保原身份与理由，不靠失败放宽要求。每项报告阻塞、可复用事实、下一动作及可核退出条件，不能用case/测试数量换算完成率；需要新增实际执行时先有完整最小方案，而不连续堆准备段。

## 工序与依赖

工序属于计划，按依赖而非编号调度。S0–S5 是工作类别；各 W 项可处于不同工序，S1–S4 可交叉迭代。每个当前切片明确输入与上游假设、共享状态和写入归属、可并行工作、进入/退出条件、证据及失效回路；后续变化只重开受影响依赖。下图只展示主要依赖与回路，不规定每项工作从S0逐项走完；已有足够来源可直接进入对应实现或核验，S4也应及早反馈关键取舍。

| 工序 | 输入与职责 | 实际产出与退出条件 | 关联 |
|---|---|---|---|
| S0 校准当前起点 | 最新目标、授权、实际仓库/安装、历史提案及直接相关宿主事实 | 下一项工作所需事实足够明确；列出未知、单写者与最后安全状态。不要求穷尽历史后才推进 | F01/F02；W01/W02；A01/A02 |
| S1 重现结果缺口 | 普通任务入口、必要能力、历史成功线索；记录没有帮助时的行为 | 找到具体缺失结果或责任断点，绑定可改变决策的最小反例；未实现功能也可直接成为实现对象，不要求先等用户事故 | F01–F07；W01–W07；A01–A07 |
| S2 实现并当场验证 | 当前缺口、适用宿主手段、授权和恢复路径 | 接通触发→判断→动作→结果；正常路径和关键失败后态可用。修改依据实际缺口，不先限定代码形态 | F01–F07；W01–W07；A01–A07 |
| S3 组合运行与回归 | 可用切片及既有需保留功能。正式观察前固定待验提交、双包、双语说明与来源 | 在普通入口完成连贯任务；包含侧问、变化、失败恢复、历史纠正，以及代表性持续运行、负载调整和退出回收。检查影响范围和未受影响效果，不拼接互不相关的 PASS 代替整条链 | F01–F08；W01–W08；A01–A08 |
| S4 系统平衡与价值判断 | 可用功能、同类原生结果、可核实的 前身系统 历史、反例与负担记录 | 功能、质量、恢复、用户负担、时延、费用、上下文和维护成本联合判断；不足回到最早相关工序修复 | F08 统合 F01–F07；W08；A08 |
| S5 版本/分发准备 | A01–A07必要范围与S4功能/价值判断、准确声明；按具体动作取得实际授权 | 完成精确候选与独立/托管核验；获发布授权后执行并核验发布后态。发布后态是本阶段输出，不作进入本阶段的前提；市场材料就绪不等于获准或可用 | F08；W08；A08 |

```mermaid
flowchart TD
    S0["S0 明确目标<br/>共识与评价依据"] --> S1[S1 缺口和反例]
    S1 -->|需改动且可回退| S2[S2 实现与局部核验]
    S1 -->|原有办法已足够| S3
    S0 -.已有充分依据.-> S2
    S0 -.已有可用组合.-> S3
    S2 --> S3["S3 组合与恢复<br/>固定待验双包和说明，再做正式观察"]
    S3 --> S4["S4 价值与底线<br/>核算下游负担"]
    S4 -->|仅局部有益或暂缺证| S1
    S4 -->|正式功能与质量达标| S5["S5 核对同一候选<br/>独审、Antigravity 共审与托管验收"]
    S5 -->|通过且获条件授权| Merge["经 PR 合入<br/>核对提交与双包"]
    Merge -->|影响原验收| S3
    Merge -->|复核通过| Release["发布并核实公开结果<br/>按原范围安装、核回与收尾"]
    S2 -->|前提失效| S0
    S3 -->|组合失败| S1
    S4 -->|关键短板| S2
    S5 -->|验证失败| S3
    R["实作对照<br/>外部研究与反证"] -.-> S1
    R -.-> S4
    D["宿主发现<br/>环境与资源观察"] -.-> S1
    D -.-> S2
    D -.-> S3
    D -.-> S4
```

无共享写入和前提冲突的资料核对、反例准备、能力发现可以交叉；同一状态或产物的写入须有明确归属。并行不等于允许创建子代理或新增费用，仍按实际权限。状态变化、接口修改或上游结论失效时，通知并重审依赖方，不能各自以旧前提取得局部 PASS。

跨组件替换先绑定所需效果和回退条件，核对调用者、配置、加载、执行者、下游结果及资源后态，再释放旧机制。交接尤其要求目标证明安全续做后才释放源恢复资源；发布后的核验是 S5 输出，不作发布前已完成的循环前提。全局关键短板与生态副作用贯穿 S1–S4。

工序的当前状态与可复用结果由[当前工作](#current-work)维护，各次观察按[历史记录](PROCEDURE-v3.3.md)的原对象和控制条件解释。旧计划中的运行段落保留在[91c998d前态](https://github.com/yiheng8023/YIYUAN-Accord/blob/91c998de6d3f83abce12b03554b71d7a42a9b761/docs/operations/PLAN-v3.3.md)，不再混作活动待办。

<a id="当前推进顺序"></a>

## 推进顺序与历史阶段

当前工作及依赖以[当前工作](#current-work)为准。以下带日期段落保存当时的纠偏、等待与失败；其中“当前”“下一步”仅指各自记录时点，已结束的阶段不重新成为活动待办。

2026-10-26案例选择与载体边界纠偏：按当前绑定目标，README/catalog v3草案是验收方法的派生准备，不是原产品结果或六项OUTCOME中的独立业务交付；对该材料任务及其权限的允许，不使它自动成为新的发布前提。三steering选择恢复为`88cb6b088c67f0614fdb50d2fdafacf239d2f706`的完整已执行reference instance，逐案保留原定义、fixture、record、actor、episode、时间与全部13个expected；不局部拼接条件以通过相等守卫。8b有意前瞻绑定的新材料实例退出当前必要案例选择，原完整定义保于`8b35e1c43ec5e6ed19375d2fd094450de06d284b:product/development.json`，材料fixture、有用草案、实际Root修复、原CLI及后续失败均保持，作为可选验收载体按原身份审查；不改签新实例完成或将其权限用于其它工作。原18案、17scope、52义务、F01–F08及全部职责、功能、质量和场景要求不降，普通CLI采用仍须真实证据。原0.163、旧权限和包只描述原执行；当前宿主、配置、权限及其它实质差异仍须逐项适用性审查。现有v3完整case/source相等、全部旧至当前代码/规范/包差分、必要当前观察、材料与候选独评及最终来源检查均保持；此选择本身不授当前资格、范围覆盖、R2/R3或发行通过，不重放旧业务。

已核当前推进状态（2026-10-26）：A06保7ab五原案/五义务通过，A07保41b原范围；A02政策义务保b6，既有两Skill义务保464主体，不跨主体拼成全A02。精确1ae8072c的1258本地测试、3静态与CI40206019033全11/11已核。A04独立typed后态叶经精确材料/普通候选四轴、实际两相/最终来源与Root原300秒窗内采纳，仅接收a04-actual-retroactive-correction；不贡献case/scope/质量/场景或全A04。其余三A04义务、A01–A05/A08未完项、必要接管及完整17scope52/R2R3仍待。原c45/CLI/Root失败、旧时钟与native来源未知保持；原18/17/52及质量/发行条件不变。动态发现/联网比较/推荐采用/退出的原设计保留；当前Root为dev.14/PID21340，30包不变，不推全入口采用或重复安装。具体进度和来源见当前接续；声明或记录更新均不授3.3.2资格。

2026-10-24收尾机制纠偏：本例源于新私有caller与Root的预算/尾项接线，未证明已有native执行器deadline失效。复用现有受控owner与finally接机械关闭、后态及终态；两现有Skill补充已有时窗的准备至收尾责任。dev.14不改运行时、模式、权限、原18/17/52或发行判据；实际静态路线和旧call-site红绿单独有源，不以指导文本或既有green宣称整R2/R3通过。原超时及原件保持，CI终态核清后继续既有组合缺口。

本轮后续：f209两份完整当前材料经实际四轴及正式observe/recheck获准入，两条a01-usable-delivery有源派生成立于该核验主体；其余52/R2R3与发行未完成。Root来源观察55.784秒完成，但自设900秒阶段的收尾超时，原失败必须随有用结果共同进入下一次影响审查，不改签为整段通过。精确报告与后态保于current-applicability-review-20261024-01/observe/。

2026-10-24本轮恢复：ab31的dev.13已在用户重启后由主MCP实际应答，精确CI40079855629终态11/11，完整原合同按真实输入重绑并读回revision74，99保护输入和六项OUTCOME保持。既有53e README/catalog草案的七个原资格source-ID已定位、验SHA及独评，原草案不改；派生视图剩六项hold。原73条件角色分析不代当前差分后果或完整独评。下一步复用已有交付与语义盘点，明确53e→当前代码的后果桥接，沿原R2/R3与52义务推进；不重做材料、重跑闭案或改签22b0/B26/7414/53477失败。参见[当前接续](CONTINUATION.md)。

2026-10-24历史材料实例（8b的前瞻绑定，现已退出必要案例选择）：原README/catalog业务不重跑，当前交付是它们在53e来源时点的v3候选材料与关联说明。三steering家族前瞻绑定这项实际未完交付，全部expected、18案/17scope/52义务和质量保持；新执行记录必须使用本次精确提交/定义，不能由88cb或7414旧record代签。用户仅为这项CLI任务批准现有完整访问，业务写入仍限两份新草案，不授予全局配置、信任、ACL、账号、安装或发布权限。薄source-applicability-review夹具替换已结束runtime-recorder夹具；原a419ff字节、manifest和失败保于0c42Git及原私有副本，不改旧路径归因。现有持久CLI接口和三案逐次绑定复用；caller、实际时窗、源及独审冻结后还须Root的独立执行放行，准备声明不启动native或证明行为。首轮若无真实歧义、后补若无实质纠偏，则保对应未观察，不加第五轮求通过。

2026-10-24在53e完成的前序案例选择纠偏：原18案中五个同ID的条件曾在d305提交改绑后续runtime-recorder实例，旧record因此不再满足当前v3的整案相等守卫。该后续实例7414已结束，Root当时选择各原record对应的完整原case；三steering取88cb、两current-development-02取1935，全部expected、17scope、52义务及当前规范、质量、权限和包不变。新实例五定义完整保于`0c42b884ea45c4c0074b218bb7b8e54d5ea48838:product/development.json#/acceptance/admission/cases`，其原计划、fixture、3/4、2M超限、usage-limit/exit124/forced及后续失败仍是当前适用性复核的反证，不因Git保留或原案选择而豁免。此举纠正证据选择，不放宽相等检查、重放实例或授予资格；原案仍须完整当前规范/Git差分、必要观察、独评与observe/recheck。案例家族、已执行定义和开发控制实例分开导航，结束的实例不再充当永久活动目标；新定义也不能冒充旧record。

当前修复段先闭合已证的恢复与清理缺口：原生压缩通知的三个消费者、MCP保护性停止影响披露、满容量测试的事前时间预算，以及恢复初始化失败时的记录器所有权。旧完整QA六个失败及独立复现保留；只放宽合成满容量夹具的准备窗口，产品期限、原输入/输出、暂停、已停止与单写者守卫不变。同一绑定清理未决时拒绝再次开记录器，跨root/cwd的独立操作不受该限制。新源码须按自身主体完成精确检查，不以旧绿或隔离重跑改签原失败；之后继续普通Skill、必要恢复和完整R2/R3组合，已有有效证据照常复用。默认工具审批对普通委派的影响另沿现有调用路线核清，隔离CI的进程预批不代表用户策略已改变或普通采用已通过。

后续全读又确认普通源恢复离线检查器未核完整冻结源码、可执行后态与版本探针；补齐既有身份谓词并保原反例，沿当前CI和真实保留材料复核。修复只影响离线核验时，精确安装包的完整检查可在逐字节等价成立后复用，当前检查器、投影及受影响调用者仍须自身核验；开发采用与正式资格分开，发布仍须精确主体托管终态和原完整功能/质量条件，不把私人检查脚本升级为额外发布门槛。

实际续接时，53477的同scope原生只读业务及Skill采用三轮完成，原关闭复核因Root迟到而超出控制窗；停止结算后源返权，不改签原FAIL或重跑已完成业务。Caller在完成语义结果独审后，将已预核的纯机械关闭条件与结果提交放在同一受控调用段，减少模型采样间隙；来源、写入或未知效果需新判断时仍回到Root。该临时调用修正不是用户常态工作流、硬实时保证或新的发行条件。新增真实窄贡献按既有义务和原case身份裁定，不能以同开发目标/同scope标签替换旧episode，原完整组合与影响评估继续依赖其真实来源。finalize-receipt同类来源完整性漏核沿既有12源码契约修复，保原件/反例并只重验受影响链。

本节定义按依赖选择工作的办法，不保存各轮业务待办。当前阶段、最后已核主体和下一依赖取[当前工作](#current-work)；原具体实例的下一步、观测预算及安装状态见[原时点进度](HISTORY.md#33-源快照中的运行与接续记录)，不重放求绿。

用户2026-09-14指出：开发投入与局部记录不断增加，但交接没有沿现成开源机制形成足够的交付收敛。复用、动态阈值、多轮交接与按需拆解已经属于既有原则；此次纠正执行路线，不继续叠加同义原则、私有观察器或另一套管理体系。暂停新筹备的私有收尾模型试验，不重做已完成的出库文件、清单、只读接收或命令兼容探针。先查官方源码、成熟实现和已有证据；只有它们无法回答且足以改变实现或验收结论的疑点才做必要实验，事先明确要回答的问题和结束条件。纠偏须修改仍生效的旧判断、实现、测试和受影响结果，不能只添加未来规则。

连续性的基本闭环保持简单：**动态感知→在安全余量内提前触发→接收方读取并核对关键状态→按具体缺口多轮补交→确认可安全接续及责任归属→释放源恢复职责。** 必须保留的是当前目标、有效决定与权限、暂停条件、已完成成果及其依据、未完责任和必要风险；不要求完整历史或每条过程细节逐字无损。接管核对以关键状态和下一安全动作是否明确为准，不强迫暂停中的任务先执行未获准业务动作。

安全阈值依据当时可用观测和工作量估计，预留交接、接管核验与失败恢复的空间；观测不精确时采用保守余量和更早触发，不把估计缺少完美证明变成无限研究。健康载体可以继续或使用宿主压缩，确需换载体再交接。源恢复能力可由经核对的持久历史、检查点或原子迁移/回退机制承担，不等同于旧进程必须一直存活。具体释放仍须满足接管条件，失败时保留恢复路径。

先沿官方持久化、同任务resume、压缩及适用的原生交接/委派机制完成实际链路，Accord仅补尚未承担的目标/权限保真、差异核对、重复效果保护、触发连接和收尾责任。原生入口、系统集成、官方/本地/开源或外围生态按实际可靠性组合；不以“必须由Accord自己实现”作为门槛，也不把原生机制可用当作Accord已经通过验收。隔离试验中的ephemeral和强制观察截止保留其原用途，不能据此认定正常持久入口缺少恢复能力。

2. **独立依赖交叉推进，实际接通后汇入主线。** 入口适用性与差异、安装/升级/信任/资源机制、回归与CI、已有证据回读可由独立工作者推进；不等所有入口穷尽才验证一个已具备条件的入口，也不让下游局部PASS反向证明上游已经可靠。自动交接保留为W05必要交付，在同一真实连续工作中验证择时、接管与恢复；已接收来源按主体复用，适合独立实现的连接可以并行。共享状态或接口变更先通知依赖方并重核，避免各自沿用旧假设。每支线交付可集成结果和剩余条件，主线统一承担组合验收。

以必要功能与验收范围的收敛判断进度，不以线程、脚手架、测试或记录数量代替。用户进一步明确：规模本身不是核心问题；按实际价值增加必要能力、删除重复和失效部分、更新受影响实现与判据，不为控制体量削减功能或质量。该次2026-09-14纠正不降低A01–A08底线，原授权对象为完整验收后的3.3.0；后续发布及本轮授权见页首。原授权不授予新账户/信任或无关外部写入；如果版本承诺确需取舍，须提出具体影响及决定依据，不能借改路线悄悄删项。

2026-09-14核对[Codex子智能体](https://learn.chatgpt.com/zh-Hans/docs/agent-configuration/subagents)、[Anthropic上下文工程](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)、[研究系统](https://www.anthropic.com/engineering/multi-agent-research-system)及[编译器案例](https://www.anthropic.com/engineering/building-c-compiler)：按依赖分工、各自接续、核验集成可以减少单个上下文承载的无关过程，但不自动增加用户侧的独立任务。子代理本身可有执行线程，工作树提供文件工作区隔离；这些与用户要分别跟进的顶层任务不是同一层次。同目标且现有子代理足以承担的并行，复用现有用户入口和内部编排。仅在独立生命周期、项目/权限隔离、必要载体更新或其它具体收益成立时，再比较顶层任务分拆，并遵守创建授权；不固定星形结构、Agent数量或轮数。成本同时计入上下文复制/重读、模型与工具、启动、等待、冲突修复、集成及用户管理负担，未测不能声称多任务或子代理必然更省。命名和状态跟踪由Agent在已有授权与宿主能力内承担；自动命名并不能抵消入口过多，用户对话的归档仍需明确授权。“摘要熵增”是风险比喻，不是错误或占用单调增长的定律。协调上下文保留当前决定、依赖和证据定位，原件/产物按需回查；强耦合工作可串行或同域执行，完成的分支退出活动上下文，暂停不被循环解除。既有S/F/W/A职责不变，外部案例不代验Accord。

用户于2026-09-13允许停用影响开发的Accord插件。开发指导、共享安装与待测候选分别核对；可停用共享自动加载，确有测试需要时在既有授权范围内绑定精确对象与作用域。停用不会清除已有会话上下文，也不新增安装、信任、账户、数据或费用权限。发生问题先区分产品、宿主与观察器，再修正真正受影响的部位；不预定必须新增某个组件。

计划与接续记录是可修订的工作工具。新事实改变目标解释、路线或依赖时，同时判断F/W/S/A结果定义、验收判据、案例条件和证据效力是否受影响，实质变化在下一依赖动作前同步；仅更新进度不机械改判据或重跑已验工作。调整工作单元、预算或环境后，在新动作前重绑受影响条件，保留旧失败，沿用不受影响成果。只暂停依赖缺失决定或实际执行边界的动作，继续独立安全工作；技术上可自行查明的事实不交由用户代查。

2026-09-20用户确认推进节奏应随不确定性、后果、反馈及期望参与调整。目标明确也不意味着路径、环境或权限始终确定；条件充分的获准工作可连续完成，前提改变或重要不确定性出现时缩短工作段、主动取证和校准，只把必要决定交还用户。不得盲目锚定旧目标、为保持运行扩张已完成任务，也不固定每步确认或让用户不断提醒继续。用户认可当前dev节奏并感到错误减少，作为使用反馈保留，不据此证明版本因果或整体错误率下降。沿既有A01/A03/A08以有效纠偏、错误/返工、实际交付和总用户负担判断，不以交互次数多寡作为成功标准。

原有委托覆盖的日常开发可直接推进，旧一次许可仍只属原实例；正常协调QA与评估者救场按实际角色区分。准备、核验与恢复计入完整负担，不为普通修正逐项注册case，不把固定响应或被要求迁移称为自主择时。用户已移除私有Hook observer，不恢复常驻、daily observer或无限跟踪；历史日志、失败和归属按原证据保留。

## 工作包与映射

以下 W01–W08 保留各工作包职责与历史阶段观察；当前验收、适用范围与未完项以[当前工作](#current-work)及其所引精确证据为准。

| 工作包 | 结果 | 主要工作与可交付结果 | 工序 | 验收 | 历史阶段范围与当时未完项 |
|---|---|---|---|---|---|
| W01 目标和状态承接 | F01 | 消除影响下一步的旧状态冲突；让意图、纠正、输入来源、授权与实际行动一致；保留模糊需求专业化 | S0/S1/S2/S3 | A01 | B26原主体目标/权限纠正及原交付资格保留；B28/B29三原记录已在2ba30edc按当前判定代码复核准入，B31有界交付贡献保留；余模糊需求、当前入口差异与完整A01适用整合。 |
| W02 宿主全能力适配 | F02 | 按真实版本/入口覆盖能力、按钮、设置、配置与生态；主动联网核实并比较 GitHub 成熟实现，接通必要发现、选择、执行和后态 | S0/S1/S2/S3 | A02 | CLI/SDK/IDE/桌面及Skill已有各自实证；入口适用案例已在39f当前候选正式通过61项来源判断，9入口6选定/3延期、模式待决0。余完整能力分母/必要使用、动态路由及当前包的相关入口变化；有限角色证明不代全广度。 |
| W03 自主推进与失败恢复 | F03 | 复用前身系统的有效链路并定位当前断点；打通普通入口、等待/失败/侧问后的必要续做与存活恢复者 | S1/S2/S3 | A03 | B26暂停/侧问/明确恢复和B29实际兼容反馈修正保原；B29已在2ba30edc复用准入，B31普通最小上下文/成品有据。余当前包受影响路径与完整普通自主结论，不重跑已闭批次或制造失败。 |
| W04 全程及历史纠偏 | F04 | 从新证据回溯旧判断和产物依赖，实际修正、重做或退役；避免修一处丢一处 | S1/S2/S3 | A04 | B26系统性纠正、原同episode集成及B31晚期错误对齐保留；私有收尾计算已把早期stage证据与最终尾项/绝对窗口分开。余更广历史依赖和当前整包适用结论。 |
| W05 连续性与损耗控制 | F05 | 动态核对版本/上下文/压缩条件及继承损失；源停写但保留恢复，目标核对、接受并证明安全续做后提交单写者与源释放；失败可恢复 | S1/S2/S3 | A05 | A05自主连续性单案已在bf646c1d当前主体正式通过；原五案、C02及真实恢复成果保持。另四父/系统/影响案不借窄桥通过；更广择时/失败回退、16MiB窗口及无存活恢复者唤醒仍保实际限制，不要求为填格强迁移。 |
| W06 环境及生命周期 | F06 | 将用户自定义环境和宿主变化视为正常条件；接通生态能力实际生效、启停、复用、回收/退役和变化恢复，避免无界累积 | S1/S2/S3 | A06 | 原父入口生命周期及SDK相关机制证据保留；B28环境适配在2ba30edc复用准入。余当前所选入口父层完整生命周期与旧包变化适用性；B31独立账号/环境已退出清理，无待续登录。 原SDK scoped-exposure又于d039以完整v3/四轴/真实两相补a06-enable-reuse-disable-exit，仅限原0.154固定机制的当前适用性，不代当前0.164实测、普通模型采用或整个生命周期；其它必要范围保持未完。 |
| W07 交付、资产与维护 | F07 | 意图保真、专业成品检查；联动操作系统与宿主处理运行负载、分配回收和必要续做，完成交付收尾与维护反馈 | S1/S2/S3 | A07 | B28真实容量/资源调节及退出在2ba30edc复用准入，B29交付与B31源保真/资源收尾保留。当时余当前适用边界、普通CLI默认场景整体资格与完整资源广度；不再将已验压力响应列成整项待跑。2026-10-25在f990以完整v3及实际来源两相再次核准原两资源/环境case的当前适用性，补所属资源/必要负载恢复、OS与宿主适配和条件变化适配三项精确义务；保正常续做/退出范围，未代异常底线或整体A07。后续在41b以catalog、README默认场景和两B28原案的同候选四轴/真实两相合流，A07原全部scope/相关case/场景与六义务完整通过；只限该精确主体与原范围，不代其余A项或A08异常底线。未重做原八单或两普通业务。 |
| W08 系统平衡与分发 | F08 | 在功能可用后比较用户负担、质量、成本、可靠性；将3.3实际案例接入既有准入，禁止借旧PASS；准备真实支持范围的公开市场材料 | S3/S4/S5 | A08 | 原同episode集成/有限影响判定保原；不同episode不拼接。3cfe下另经精确来源、四轴和真实两相核准有限声明/实际范围/候选一致性，保原同业务组合；863影响评估保其原主体。余A01–A07当前适用整合、整包组合、持续压力/异常退出底线及全负担/严重退化处置；未得全A08/发布资格，不并合不同主体报告。 |

职责写清实际触发者、决策/执行者、必要状态及失败后接管者。可分别由 Accord、原生 Agent/宿主或组合承担；“委托给宿主”必须有动作与结果，不能只写责任归属。

### 自动化如何落地

W02/W03/W05/W06 联合对每个必要职责接通以下路径，具体组件按宿主条件选择：

1. **触发**：从普通输入、工具完成/失败、等待结果、需求或环境变化、上下文事件等实际入口发现需要。必要任务入口参与必须有可靠连接，不能只依赖偶尔选中 Skill；若任务要求无人值守后续动作，落实能再次唤起执行的宿主调度或必要替代，不能依靠用户再发一句“继续”。
2. **判断与执行**：AI 宿主中的 Agent 解释当前目标和授权、选路并调用适用能力；Accord 接通职责而不重建一套智能判断系统，确定性条件可由代码检查。Skill 按需支撑判断，不单独承担强制触发或后台执行保证；逻辑协作不要求所有工具经过 Accord 代理。
3. **状态**：为跨轮、重启、交接和失败恢复保留必要的当前目标、未完工作、授权范围、输入新鲜度及已完成效果；状态写入本身不算工作完成。
4. **恢复与再执行**：明确失败后仍存活的执行者、重新进入条件和重复执行保护。宿主能可靠续做则直接使用；不能时补必要的持久机制，不能把“当前轮已结束”当作未完工作的终点。
5. **验证和收尾**：依据实际结果继续、纠正或完成；清理任务资源并保留必要后态。真正缺少目标决定、新授权或本人动作时，才把具体选择交给用户。

不能以完成上述设计表代替接通路径。每个实现切片都要观察真实触发、动作、失败及恢复；需要持久运行时、状态或调度连接时，应实现相应能力，不把“轻量”当架构禁令。后台监听或轮询也不是越多越好，以可用唤醒和完成结果为准。

已有持久存储和同身份恢复机制保留其已验范围及暂停、新输入、旧状态、写失败约束。继续按实际未完依赖验证：存储与同身份恢复→目标跨任务关联及单写者接管→适用宿主的启动/唤醒→恢复时实际效果与权限核对。宿主能履行的部分优先复用；缺失连接按实证补足。不能把一条保存记录当新授权、把重启后继续当自动解除暂停；必需的是可恢复的状态转换与执行连接，不预设必须集中在一个自建状态机，也不自建全部执行层。

W02 由 Agent 主动发现宿主相关功能、按钮、设置、配置与生态，使用实际接口、UI 或官方来源验证可见性、可调用性与授权；不要求先建全量静态能力库。W01/W06 协同用户自定义配置：AGENTS.md 读取顺序不等于授权层级或执行优先级，必要职责在相关动作前参与并获得动作反馈。排除开发变量时优先任务级可回退隔离，再在真实自定义环境复验；共享改动明确范围、备份与恢复，真实新增信任、数据和费用仍依授权。

W02/W06/W07 联动操作系统与宿主运行态，覆盖 CPU/GPU、RAM/VRAM、磁盘 I/O 与空间，以及进程、终端、浏览器、服务、并发任务、多代理的分配与回收。通过实际可用原生控制按负载调整并发、限流、暂停、恢复或释放明确归属的资源，验证负载恢复、必要工作继续和退出后回收。外围生态能力按任务正确启停、复用与退役，不能只增不退。资源管理不能缩成删临时文件；不盲杀未知进程、关闭防护或重置用户环境。代表性持续运行、压力和退出残留条件纳入 S3/S4 与 A06/A07/A08，不等最终发布才发现累积问题。

2026-09-15按用户关于MCP等资源累积的要求核对原生实现，范围包括工具、后台终端、服务、浏览器和多代理。CLI 0.148.0已记录本地MCP进程树回收（[37366](https://github.com/openai/codex/pull/37366)）、异常Hook后代清理（[37527](https://github.com/openai/codex/pull/37527)）及有条件的子代理MCP懒启动（[37261](https://github.com/openai/codex/pull/37261)），本机0.154.0及固定版本源码已核对。机制各有适用条件，不能外推所有入口、所有子进程或低配机器的持续负载已解决。原生[exec管理器](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/unified_exec/process_manager.rs)刻意保留跨中断的后台任务；正常共享常驻、可恢复后台、闲置资源和孤儿/泄漏分别判断，进程表及输出缓冲限制不是程序CPU/RAM上限。[App Server](https://learn.chatgpt.com/docs/app-server)的后台终端清单/终止/清理及会话卸载需按实际版本、实验接口可用性、活动和订阅状态使用；发现接口不授权开启实验能力或终止别人的资源。

W06/W07和A06/A07/A08已有这些职责，无需重复新增资源管理目标或常驻执行器。优先复用宿主清单、生命周期、懒启动和精准释放；仍需普通安装入口在持续运行、并发压力、取消/失败、必要续做及退出后的有界占用与共享保护证据。只有证明原生路径存在具体断点才补适配。观察器的Job/进程组只是试验资源边界，不冒充普通宿主的资源治理。

热更新与宿主升级属于W02/W05/W06/W07既有职责，目标是受支持变化后保持生效，失配可发现、可恢复且不丢未完责任，不承诺任意破坏性上游变化下永不失效。2026-09-15核对CLI0.154.0与固定官方源码：有效插件变化会清缓存并刷新MCP/Hook；[下一轮创建](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/session/turn_context.rs#L956)还会结合[活动安装根检查](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core-plugins/src/manager.rs#L567)发现其它进程切换版本，并按变化重建Hook；没有广播不等于下一轮不能更新。[官方外部升级/回退测试](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/app-server/tests/suite/v2/hooks_list.rs#L556)验证同一任务的该路径，但跳过Windows和remote。优先复用这些连接，分别核对Skill、Hook、MCP、任务内旧指导及重启后的恢复，不把一个目录刷新推成同步全量热更新。

全部实现先判断可行性。插件的软件包更新、校验、替换与回滚，和运行中的宿主何时采用新版，是不同层次；没有某个原生热加载接口不直接证明不可行，也不能以磁盘替换成功证明运行中已经切换。比较获准且受支持的下一轮采纳、重载、重启或其它可行组合，按实际中断与恢复能力命名；关键条件无法建立才判定该路线不实施，不把某种“热更新”形态设为必须实现的目标。

同版本原地编辑仍可能命中旧缓存；开发更新用受支持的新构建身份及安装流程，并回读实际字节。[Hook信任](https://learn.chatgpt.com/docs/hooks)按声明身份和有效策略判断，声明改变可能需重新信任；声明Hash不是脚本内容Hash，也不能据Hash未变推断包未变。原默认生命周期观察已有精确安装、坏候选拒绝、同一健康包重试和重启/卸载后的状态保留。新增可选hot-reload案例沿同一已绑定暂停任务观察外部CLI切换测试构建与回退；Windows/CLI0.154.0的首份原始观察及独立回读已通过。该变体仅改变版本标识，保留Hook声明和脚本语义；它不代验新功能/状态格式迁移、真实宿主跨版本升级或全入口失效后由外部恢复者接管。A06按下列对应判据补受影响证据；固定CLI版本CI不代替宿主升级验证，适配器不锁定版本也不表示所有版本已兼容。当前另有0.154.0→0.155.1同一暂停任务的本机机制证据及托管补验路径，范围见[接续](CONTINUATION.md)。支持条件漂移或入口整体不可用时，复用预先保留的宿主控制/其它获准恢复者，不能让已失效Hook成为唯一恢复者。

以上承接既有 resourceStewardship 职责，补实际闭环证据与已证实断点。其历史接口盘点前置随本轮功能优先原则纠正：只先查当前切片决策相关能力，不等所有宿主接口穷尽后才补必要机制；不因缺少独立资源执行器就断言宿主无法承担。

## 外部参考的核实与采用

2026-10-07 r39用户同意进一步收敛判断能力路线：Accord保留供应商中立的判断、选择、反馈与纠偏职责，不默认外挂专用决策模型、账户、密钥、服务或逐步额外调用，也不排定Jev/Laya等独立模型的固定后续接入。Jev/Laya研究及私有试验保持原身份；适用方法继续内化，不因平台新增接口而取消通用职责。

[OpenAI官方Decisions文档](https://developers.openai.com/api/docs/guides/decisions)已核当前公测接口使用GPT-6 Luna，提供条件概率、固定选择和评分。它是可选平台能力；API开放、模型可见及OpenAI Developers插件入口不等于当前Desktop/CLI/IDE已经暴露、获准或自动采用。其它宿主不具备同类接口时，以足够的已有模型、代码及获准工具承担同等必要职责，不增加决策服务来补产品形态。

选择按问题而非固定链路：确定规则交给代码或原生事实，语义判断由足够的现有模型承担；仅在当前接口可达、授权成立且质量/延迟/总体负担有依据时，考虑专用接口。通用LLM的功能可表达性不证明其与专用接口在准确性、延迟、成本或校准上等价；分数、置信度和类型正确仍不签发权限或代验实际结果。

开发侧只有实际瓶颈才开展有界试用，复用已有足够能力；一次开发授权/费用不转成用户侧默认调用或共同密钥。用户侧保持现有模型、停用项、账户/数据与费用选择；可选能力不可用、拒答或超时不放松授权、暂停和完成条件。3.3无需集成Decisions或专用模型才能发布，不改变必要功能/质量/净影响验收。此项更新计划取舍，未新增API调用、安装、信任、服务或试验权限。

2026-09-22用户确定3.3先内化Jev、Laya和classifier-dev的适用思路，通过宿主已有模型、支持的工具及必要的Accord组件实现职责；这些专用第三方决策模型/服务的产品接入、封装和用户部署支持留待后续版本评估，不继续占用3.3试用或集成工序。既有工具、插件、服务及成熟开源实现仍按价值复用，用户已选择的组件不被退役。此决定不新增自训模型、托管服务或通用决策引擎项目，也不宣称自有方案已经优于外部模型。

内化按实际问题落地：用足够的小问题和当前必要状态承接语义判断，结果尽量可结构化核对；可直接查询或计算的事实交给宿主接口、代码与测试；未知、置信评分与实际正确性分开，按反馈纠偏、必要时回到足够能力，并检查完整结果及资源后态。组件依情境组合，不形成固定模型顺序、额外每轮调用或关键词SOP。3.3验收继续要求现有条件下的完整结果、用户负担与净影响，17项必要范围和发布门槛不变。

Laya参考固定[42626c3](https://github.com/NandhaKishorM/laya/tree/42626c348753fbb17572a813127df2278a1ec527)：类型化小问题、条件路由及经验校准可借鉴，非生成输出和概率不保证判断正确。公开演示的四个合成英文样本仅是有界初筛，不能作准确率、性能或Accord系统增益结论；原件在私有accord-laya-review-20260922-01。研究结论已足以指导本轮职责分工，不以额外模型试验或微调阻塞开发。

以下为原研究与试验的时间绑定记录，当前取舍以r39及最新用户决定为准；r29及以下原记录保留其时间和条件。

2026-09-19用户要求研究Jev的设计、实现与应用方法并内化适用部分，将可取得的适用实测与两份外部架构报告的可靠结论同步到受影响视图，同时继续开发；无需等待Jev邀请或调用准入。报告提供待核假设，不产生新的约束、实现权限或通过结论。已对当前15cfe704源码核对如下，归入现有W03–W08，不另建一套治理项目：

| 参考中的问题或建议 | 当前证据与处置 |
|---|---|
| 状态查询与故障诊断 | 15cfe704中的status取得写锁，损坏JSON的报错缺少来源；当前切片复用recoveryBasis补无写入诊断，在输出检查后复读来源，拒绝已观测竞争及无效检查结构。保留原始字节、暂停与未完责任，不自动修复或解锁。实际故障恢复仍须有执行者和有效依据，不能通过将损坏状态当作不存在来恢复工作。 |
| 输入恢复与锁归属 | 128 KiB传输和8 MiB留存是不同边界，需核对超长输入实际恢复；workspace失效标记按session恢复确认，不能一删了之。PID存活不是充分身份，也不能反推死锁；保留现有串行恢复保护，不采用固定TTL强行解锁。只对尚未被源码或现有案例回答的缺口做必要实验。 |
| 一致性、时效与历史复用 | 包内checkpoint与规范源字节及原子写守卫保持。2026-10-17经源码和反例核对，v5不再按原事实年龄统一失效，改核本次适用性窗口；当前条件/来源、变更依赖和独评时效仍须满足。原时间、失败及legacy政策保留，不能靠刷新时间或回显旧条件获取资格。 |
| 入口与收官 | 17项必要范围、未绑定案例和已选入口的未验行为仍是未完工作；r38已明确延期的入口不再作为待判任务，不能为通过而擅自缩减仍已选范围。真实界面、原生协议加固定响应及模型行为证据分别使用；编译器超时不能成为删除全部历史测试的依据。源码开放、fork存在、摘要、哈希、静态调用形状或组件连接齐全均不能单独证明真实全链效果、交接、发布或供应链等级。 |

[TypeSafe的设计](https://docs.typesafe.ai/concepts/how-to-build-with-system-one)可借鉴为“窄问题语义判断、结构化结果、代码或宿主组合与反馈”；其实现与应用方法按问题拆分、结果契约、组合位置、反馈和失败退路分别研究，适用部分内化为供应商中立的判断或连接，不照搬产品形态。判断与权限、持久状态、真实效果核验分开；可通过现有宿主、工具、成熟开源实现或可选服务落地，不预设供应商、必需引擎或固定provider顺序，也不新增模型训练要求。Jev在前期曾作为能力建议、意图变化识别或证据分流候选；按r29，其本版作用收敛为研究参考，不安排产品接入，也不承担唯一上游、授权闸门、交接放行或独立验收者。[官方模型边界](https://docs.typesafe.ai/models)及[已知弱点](https://docs.typesafe.ai/model-jaggedness/jev-1.13)要求另验中文、否定、不可信输入及组合一致性；类型正确、高置信或社媒口碑不证明语义正确或净收益。

2026-09-20用户取得准入并授权继续私有试用；沿原冻结合成样本与判据完成官方直连初筛，原访问失败保持。具体结果、费用与性能记录保存在私有试验目录，密钥仅经临时安全输入使用，不落盘；公开文档不发布未经许可的基准或性能信息。本轮保留Jev为可选窄判断候选，不新增产品调用、默认依赖、放行权限或验收通过。Gemini报告提出的架构、15ms、90%、2KB、统一3秒或“模型确认后释放锁”等描述仍不能充当事实或规格；先查权威来源及适用实现，再按真实条件验证。免费促销不能成为长期零成本承诺；本版也不以新增专用付费模型为前提，不承诺零Token、CPU或时间成本。开发者一次承担试验费不等于开放客户端可分发共享密钥或无限补贴。可选评估器不可用、超时或拒答时回到已有足够能力，必要未知继续保留；不能为退路而放松授权、暂停和完成条件。后续仅在实际缺口与净收益有依据时再绑定评估，验证任务适用性、总体成本及退出方式后才修改实际组件和受影响验收；外部准入、邀请或试验结果均不阻塞独立开发主线。

依赖选择以完整结果和全生命周期成本为准：减少无实际价值、重复或难以退出的第三方依赖，同时优先复用宿主、现有工具和经核实的成熟实现。这里不设“自研优先”，也不因第三方身份拒绝可靠生态；新增关键依赖须有必要性、权限、数据、费用、替代与退出依据，并验证实际效果。

## 当前关键依赖与切片选择

下表保留职责、风险与必要证据类型，不表示这些范围仍未验。当前工作与未完依赖见[当前工作](#current-work)，已核历史结果沿[固定接续原文](https://github.com/yiheng8023/YIYUAN-Accord/blob/96c070aaef54ea9841a8602bd53b5ed96fd6786b/docs/operations/CONTINUATION.md#目标与当前写者)及各案原件复核；已闭业务不按表中动词重新派发。

2026-10-02并行审计首段历史观察（后续修复已完成，见接续的beaf/CI终态）：正常目标续作已证后，源unsubscribe结果未知的记录保守保留，但既有reconcileContinuation/finalizeReconciledHandoff没有适用入口。下一必要设计/修复须绑定原始请求与已验证续作、fresh独立现态/权限及CAS，保留源恢复材料，不重复业务或不确定释放，不以事后插入字段追认未知。GLM另补其实际未审F02/F08；其它未证建议不自动变成实现。报告在检出内形成的.tmp应按阶段保全再核干净后态，不豁免整目录；用户既有客户端的根/.mimosa私有状态保持运行归属并从Git源码清单隔离，本阶段相应允许调整.gitignore。来源域修复、观察与完整验收分别记录，全部F/A、数量的动态分配及发布条件保持。

2026-10-02两方审计与Root修正收敛为一处必要恢复实现：复用既有finalize入口，前瞻保留完成事实/释放请求/原失败，正常与first-continuation两条依据保持分离；未知动作不重发，缺观察持有。Root在独立副本修复原补丁的具体反例并独立复验，通过后整合main、核新候选精确CI及清理临时检出。本轮只增加现有模块/测试的缺失控制，不新增服务、运行模块或依赖；阶段容量按实际字节维持原5%预留，全部F/A与17范围不变。接着回到普通入口的实际自主择时、接管及失败后态，不复跑已闭模型业务或以机械测试当完整验收。

2026-10-02方法复核：缺少新的真实客户业务不等于不能验证已承诺功能。可前瞻声明有正当验收目的的新代表性任务，透明标注合成资料、消费者为维护者验收，观察真实模型执行并独立核原件/成品/行为/资源；已准入的catalog同样采用这一边界。不得为了调用Skill制造需要、重复闭案求绿或把结构/载入当结果。新的课程报名词表切片据此仅准备W02选择、采用与正常交付，并按实际需要观察健康续作；不人为制造handoff压力或代替未覆盖的自主接管、故障窗口和完整A05/A08。当前CLI/daemon0.160.0已触发受影响准备核对，未改主模型/模式或第三方文件。

3.3.20 的 ChatGPT/Codex 适配涵盖多个入口。下表保留原依赖及验证重点。其它适配按[各宿主的实际职责](#host-work-3321)查找对应能力。

| 关键连接 | 会阻断整体结果的薄弱点 | 下一实现/验证重点 |
|---|---|---|
| 普通入口→能力调用与状态 | 私有测试桥可用但实际入口不具备，或新输入与旧状态冲突 | 明确可交付调用者、连接与存活恢复者；按实际入口验证职责参与 |
| 上下文判断→继承→写者转移 | 陈旧观察、接管未完提前释放、失败后双写 | 同一连贯任务中验证新输入/条件变化、目标首次续做及失败回退，接管前保留源恢复能力 |
| 环境变化→恢复→资源收尾 | 恢复重复执行、遗漏宿主登记或累积占用 | 核对已发生效果和资源归属，观察压力下必要工作继续及退出后态 |
| 单项证据→组合验收→候选 | 分散案例拼成组合成功，或总项绕过必要短板 | A08组合范围要求单个完整案例的同一episode证据；A01–A07未完时A08保留阻塞项 |

以上用于按实际缺口选择工作，不新增常驻控制平台或全组合穷举。已有准入反例修复保留，不能以更严格的校验器代替功能实现。任何新增关键依赖或失败传播证据都重排受影响工序，保留不受影响成果。

入口适用性须绑定具体模式、执行者、权限、状态和恢复路径。共享实现可复用，相关差异分别验证；不因缺Hook直接排除一个有执行能力的入口，也不因目录/接口可见就认定已接通。下表保留适用证据条件。运行事实见[当前工作](#current-work)和各期[历史证据](CONTINUATION.md)。

| 入口 | 已有依据的使用方式 | 适用证据条件 |
|---|---|---|
| CLI / App Server | 复用原生执行、保护、恢复及受控任务工具失效后的模型自主提议与实际接续 | 补必要变化/择时和接管失败回退，核输入隔离与真实持久化条件；子范围不替代整个宿主 |
| Codex Desktop | 核对当前版本、配置、有效加载与实际GUI入口 | 新鲜普通行为及必要生命周期；API来源标签或缓存存在不代替GUI参与 |
| VS Code | 复用真实界面、实际后端和已有普通交付事实 | 按包/宿主变化补受影响职责和生命周期；不重复同一小任务或预先排除入口 |
| Remote | 桌面或手机与获准的电脑通信 | 核远端输入、主机归属和结果回传，共享电脑端的执行与恢复证据 |
| Work Local | 11 月 26 日延期正式验收 | 可确认本地编排与执行时，再核同一任务的工作目录、Hook、状态 MCP、实际作用和退出 |
| 普通 Chat 独立用途及网页 Chat | r38 延期，能力仍未知 | 研究与内容任务按实际交付判断。统一 ChatGPT 入口保留后续[前置核查](#统一-chatgpt-入口的前置核查) |

S0只解决会改变下一动作的必要事实；不先穷尽全量历史或所有宿主接口。自然长任务与受控机制验证分开记录：不能等压力自行出现才推进其它功能，也不能把用户提出交接后的成功当自主触发。原生持久化、上下文、模型或事件声明变化时重验相关部分；一个宿主条件限制不自动成为产品实现缺陷。

W02持续承担完整入口处置，W04随受影响历史依赖纠偏，W06/W07按实际任务核对环境与资源，W08从开始检查系统组合。稳定功能形成后开展系统对照；授权和数据保护始终有效。明确已完成的尾项不重复运行，必要未完责任不因文档缩短而消失。

<a id="post-release-local-install"></a>

## 发布后的部署、传播与治理

下列事项保留为现有W02/W06/W08及S5之后的责任，不要求发布前已经完成。最新任务明确：正式发布并核验公开后态后，优先将发布版部署到本机所有适用现有入口，分别核对来源、信任、实际加载与回滚/资源后态。其它传播、市场提交和治理动作仍按相应目标与权限执行；列入计划不等于已执行。

| 事项 | 前提与执行责任 | 完成证据 |
|---|---|---|
| 安装并核验本机各宿主及入口 | 正式发布并核验公开版本后，按本机实况逐项清点 ChatGPT/Codex、Claude Code、Pi、DeepSeek Harness、Antigravity 和其余已装宿主。发行支持的入口安装或更新正式版；有适用预览的入口按其独立版本安装并标明支持范围。只支持按项目或会话加载的，沿宿主原生方式验证。仍在评估或缺安装途径的，记录具体缺口和后续责任 | 每个入口核对实际执行位置、来源、版本、安装文件摘要、注册与信任、普通任务中的实际加载和结果。共用一次安装仍逐入口核验；保留用户配置、未完任务和回退来源，核清临时资源及未决项后收尾 |
| 改良传播素材并重新发布 | 以经核验的正式版本能力与限制修订图文、演示、文案和链接；核对既有撤回记录与账号，以YIYUAN Accord及项目组织为传播主体，避免个人营销；发布前按届时绑定的账号、成品和权限执行 | 素材与精确版本一致；各渠道发布回执、公开页面、链接和实际展示核验，保留纠错或撤回路径 |
| 评估OpenAI公共插件目录渠道 | 按2026-10-07决定保留可选渠道，发布后依发现价值、兼容性、用户负担、数据/权限和维护成本再决定是否投放；没有固定提交承诺。若获准提交，再核实际流程和可持续的项目/组织管理安排 | 评估与决定有据；若决定提交，另核对应主体、权限、提交回执、审核、目录可见性、安装与实际使用 |

“市场收录”“项目治理归属”“代码托管归属”相互关联但不等同。当前个人名下仓库及账号是现状，不被写成长期目标；组织名称、成员权限、仓库迁移和发布主体需先核对真实条件，再在授权范围内执行。不得用更换显示名称代替治理，也不得在未明确目标时擅自迁移资产。公共目录保持可选，是否投放仍待决定；不保留无条件提交责任，其审核周期也不阻塞已达到条件的正式发布及宿主安装。

通用文案、演示和传播候选继续维护在[发布材料工作稿](LAUNCH-v3.3.md)。2026-09-20用户撤去已放弃活动的资格、排期和投稿事项；它们不再构成待办或发布依赖。正式发布沿现有条件授权推进，各渠道排期与对外提交仍按相应授权执行。

## 持续对照与真实观察

2026-11-13用户确认将对照作为持续工作，复用[现有记录](../../research/evaluations/accord-toggle-v1.md)，不再笼统列为未来候选。具体配对完成可以销项；记录、适用性及结论随相关变化维护。每次只核必要的受影响范围，历史按同一记录口径回看，保留原版本与条件。

2026-11-25 用户重申，对照组是跨版本的长期任务。单次配对和发行各自收尾后，继续维护启用组与未启用组的证据。根据实际任务及宿主、能力或成本变化选择下一次配对，按原版本、共同条件和验收口径保留成品、返工、人工介入、时间、用量、失败与未知。重新核对 r176 的六份配对原件，两组均完成，按当时判据未观察到交付质量差异，启用组多用 3,716 token。结论适用于该配对。 [配对记录](../../research/evaluations/accord-toggle-v1.md)

### 启用与未启用对照

2026-11-10 用户确认，Accord 增量价值统一用[同宿主启用与未启用对照](../../research/evaluations/accord-toggle-v1.md#统一对照口径)。开发从真实任务的困难、用户目标和工程风险确定优先级。对照用来检验改动带来的结果，按待核问题选择需要记录的差异。

观察会话与执行隔离，两组使用独立新会话和同一材料的独立副本。核对实际加载，保留共同的宿主、模型、权限和第三方能力，只切换 Accord。两组用原任务的交付标准，简要记共同条件、成品、返工及人工救援、时间与用量。历史案例按同一口径回读，保留原版本、原时限、失败和未知。

传播直接复用同一对真实运行的成品、过程和开销记录，按实际受测条件展示有益、无差异或额外负担。单组观察按其实际证据用途使用。素材使用脱敏原件和可复核摘要，公开发布按相应授权。 [传播准备](LAUNCH-v3.3.md#启用与未启用对照准备)

## 持续传播与社区材料

2026-11-14用户确认，当前继续开发与维护，不进入集中传播阶段。待后续适合的发行完成或条件更成熟时，再考虑阶段性集中传播，随后继续开发与维护等未来计划。新增宿主可作为成熟信号，不设为必需门槛，也未启动适配实施；集中传播时可暂缓功能开发和非紧急维护，保留严重故障、安全问题及关键用户问题的处理。具体切换时机与传播范围仍待商定，可结合稳定交付、安装使用和有据案例判断。下述资料维护职责不意味着现在启动集中传播。

2026-11-13用户确认，传播随项目事实、证据和受众需要持续维护。沿用[工作稿](LAUNCH-v3.3.md)，素材仍在既有NEXUS资产体系维护；具体成品和发布事项分别跟进。功能介绍、使用说明、真实个案与效果对照各有证据用途，可先准备已有事实，不等待普遍增益结论。徽章、贡献者、赞助及参与入口保留其社区作用。

2026-11-18 用户明确，对照和传播是持续工作。每次对照记录当次精确版本；传播准备随现行发行更新，集中传播具备条件时再以届时最新正式版核对成品。旧观察按原版本和条件引用，只有影响所述能力的变化才触发必要复核。

每份可用素材标明适用版本或条件及证据入口；相关实现、宿主或解释变化时检查是否仍适用，必要时更新、标记历史或退出使用。对照按实际结果保留有益、无差异、失败及额外负担，传播从同一原件组织叙述。原件保全与当前素材更新分别处理。既有公开发布、账号、数据及费用边界按实际动作核对；本轮共识不新增对外发送或发布授权。

拟新增、用于效果比较的受控对照应固定版本、模型、任务、环境和预算，在运行前确定判据与重复次数；展示成品质量、纠偏/恢复、必要人工介入和总耗时/用量，保留无差异、失败与退化，而非只挑最好的录像。普通需求不预先点名Skill，调用记录与实际收益分开。可组合可读报告、同任务并排演示和原始记录链接，标明样本及限制；本地准备与对外发布分别按原权限处理。真正执行eval、新增安装/信任/账户/费用/真实服务或报告发布，仍须有届时对应的具体权限，本次计划调整未执行这些动作。

<a id="后续候选适配与对照展示"></a>

## 未来候选适配

本期工作见[宿主与发行](#host-work-3321)。[候选资料](#host-candidates)保留各宿主当时的来源。已进入验证的宿主沿当前入口接续。后续候选只在具体需求、可用接口或维护成本足以改变选择时重评。[持续对照](#持续对照与真实观察)和[传播](#持续传播与社区材料)各自跟进。

沿[既有下一阶段方向](#基于-3311-的下一阶段准备2026-11-03)，优先巩固、复用和必要的有限重塑。新宿主、可选公开目录及其它候选按需求、证据和依赖推进、替换或退出；不因历史出现过就永久有效，也不预建实现或预定版本。宿主持续变化影响已有职责时，归当前协作核查；新增支持则依相应候选决定及验证。

### 统一 ChatGPT 入口的前置核查

以下是升级前的观察和核查方法。按[3.3.20 发布范围](#release-3.3.20)，Work Local 仍待本地执行证据。实际入口或职责有变化时，沿[当前宿主任务](#host-work-3321)复核。

2026-11-01用户确认：把此项列入近期准备清单，先研究与跟进，待真实接口和载体可用再决定适配。OpenAI当前[官方说明](https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-usage-limits)计划自12月起将Work的Agent能力融入ChatGPT主体验，并让Plus、Pro、Business共享ChatGPT与Codex用量。12月是上游计划时间，不是Accord的交付期限；界面、迁移、接口和可用范围仍可能调整，不预设未来版本号或支持结论。

2026-11-25 核回 Tibo 的公告，Chat 与 Work 的合并体验已开始向少量 Pro 用户推送，收集反馈后再逐步扩大。Help Center 的 12 月说明保留为更广范围的体验及用量安排。3.3.20 按既定验收推进。本机按账号实际开放情况核任务编排、工作目录和 Hook/MCP 回执。当前账号收到合并体验后，复核受影响的入口和已有任务是否可继续使用。 [Tibo 的推送公告](https://x.com/thsottiaux/status/2125284868414394550) · [OpenAI 用量说明](https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-usage-limits)

- **现在准备。** 沿“宿主协作做稳、普通任务做轻、价值边界看清”三条主线，记录会改变适配判断的公告与接口差异，核对桌面、网页和手机的协调端、执行端与交互端。当前[插件文档](https://learn.chatgpt.com/docs/plugins)已说明Chat可使用Skills/MCP，但插件Hook在云端编排中的限制仍在；一般插件入口可见不证明当前Accord发行包可完整使用。
- **按条件推进。** 官方接口说明更新、实际客户端开放功能，或宿主变化影响既有结论时，复核适用性。优先复用宿主和现有通用层；若缺少现有Hook，先核原生机制或其它受支持接口能否充分承担相应责任，再决定必要的适配实现。不能只因入口改名宣告兼容，也不能只因某个载体变化排除可行路线。
- **落地后验证。** 在选定的具体入口核验实际加载、原生输入与身份、权限与暂停、未完工作接续、完成后的新输入及资源释放，并观察普通任务质量、人工负担、时间和用量。可证明的子范围分别表述；保持原始失败和未知，不以安装成功代替行为或价值验收。

2026-11-03已再核[官方入口边界](../../research/reviews/2026-10-30-host-evolution-and-assets.md#2026-11-03-官方入口边界复核)：可选Work同步的云协调／本机执行，以及移动或按rollout开放的桌面Remote控制，须与既有任务模式分别判断；公开文档不证明本机已启用。云编排Work的插件Hook限制及旧观察身份保持，不由这些说明扩大当前六条已选路线或签当前采用。

2026-11-25 复核上游公告，12 月公布的是 Work 的智能体能力进入 ChatGPT 主体验及适用订阅的用量合并。Accord 的适配判断继续以实际编排、本机命令 Hook 与状态 MCP 接口为准。 [OpenAI 用量与体验公告](https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-usage-limits)

本项当前是有条件的前置核查，未启动全面适配，也未增加当前发行的正式案例、验收义务或发布依赖。若上游延后、改变或取消整合，按新证据调整或收缩此项；已经收尾的3.3.9及其它宿主候选保持各自身份和范围。

<a id="其它候选与对照展示"></a>

### 其它宿主候选

<a id="host-adapter-retirement"></a>

**具体能力可以退役，人机协作的职责持续。** 低调用率只能提示复查。退出某项功能、依赖或适配前，核实原需求确已消失，或替代方案在受影响场景满足要求。确认权限、依赖方、在途责任及数据去向，验证停用与恢复路径并保留依据。出现新需求、上游回退或实际效果变差时，重新比较可用方案。需要补上的可能是新能力。

**宿主适配可以独立退出，也可以重新加入。** 维护者可以决定停止维护或分发某个入口，用户则可决定是否在本机停用或卸载。r134 在 3.3.19 源码中复现了移开 Codex 目录导致 Claude 构建失败。r135 将共用输入迁出，并分别移开对方目录重建两端的受影响产物。[当前处置与剩余验证](#r135-work)。若决定退役，先核对在途任务、未确认的副作用和状态归属，说明接续或收尾方法，再更新相应市场、文档和测试范围。保留原发行记录、退役理由和证据，尊重已有安装和用户数据。

宿主接口、使用需求或维护条件变化时，可重新列为候选。先复核原退出原因和当前接口，再判断哪些原件仍适用、哪些入口需要复测。重新分发时公开当时通过的范围，重新启用时按当前用户选择和宿主信任机制办理。

**Claude 的历史是维护排序的实例。** 早期同时开发 OpenAI 和 Anthropic 适配，3.2 的变更记录列出了两端各自的协作 Skill。维护者说明，当时双线工作量过大，先集中跑通 OpenAI 宿主，再恢复 Claude 适配。期间确实退役了旧观察链，后来从当前源码构建新候选。暂停一条主线时，注明维护范围、已有用户的可用路径和恢复条件。[早期两端记录](https://github.com/yiheng8023/YIYUAN-Accord/blob/f9eae894ca87f188cf39dff250a0e2b100070f62/CHANGELOG.md#L499-L516) · [旧观察链处置](https://github.com/yiheng8023/YIYUAN-Accord/commit/735a5919e0f40d13d003e45be08b7292fbf1643f) · [新候选](https://github.com/yiheng8023/YIYUAN-Accord/commit/1726b95aeb15309ab18953d138dea52fb8969f98)。[现有隔离设计](../architecture.md#host-adapter-isolation-and-reuse) · [3.3.19 构建依赖](https://github.com/yiheng8023/YIYUAN-Accord/blob/f9eae894ca87f188cf39dff250a0e2b100070f62/scripts/build_claude_plugin.py#L219-L238)

[既有对照记录](../../research/evaluations/accord-toggle-v1.md)中的六份合成材料、文件检查与反例可用于校准。价值观察从适用的真实配对起步，后续按待核结论和实际材料安排。具体修复按有据的影响选择。

2026-10-28用户已确认未来方向不预设具体版本号。下文日期记录中的3.4保留为当时讨论背景；现行候选状态不绑定3.4或其它发行版本。宿主/第三方协作核查、启用/未启用对照及新传播素材按实际需要规划，官方公开目录为可选渠道，既有其它宿主候选保留。

下列日期记录解释当时为何暂缓。后续选择见[早期并行验证](#r134-parallel-work)和[本期工作](#host-work-3321)。

2026-09-28用户要求在现有后续计划之外，可能考虑Claude、Pi、DeepSeek Harness、ZCode及随后补充的Google Antigravity适配。仅登记为宿主候选，是否适配尚未决定，也不影响3.3仅OpenAI的范围、验收或发布顺序；Jev/Laya等既有后续评估与发布后的安装、传播、市场和治理计划保持。较早取消Claude的记录及旧观察链退役保留；本次重新纳入候选不恢复旧包或失效代码。

2026-10-02用户明确：上述名单仅为候选，不构成已排定的适配任务。等3.3正式发布后，用户说明原因，双方再讨论并决定哪些宿主是否适配；不在当前主线预先定案或启动这些适配。其它后续计划保持不变。

2026-10-03用户补充发布后版本节奏：3.3之后可先安排小版本维护、更新或迭代，不要求下一次发布直接进入3.4。具体版本、范围和时间按届时实际需要决定；3.4候选名单及其它后续计划保持，当前3.3发布前验收和条件发布授权不变。此为路线弹性，不预先排定小版本，也不新增其它版本的发布授权。

<a id="host-candidates"></a>

**已进入本期验证的来源。** [宿主与发行](#host-work-3321)维护现状和下一步。以下仅保留研究入口。

| 宿主 | 原问题与资料 |
|---|---|
| Claude Code | 隔离 CLI 与 Windows Squirrel 本地 Code 已在相应候选上实测读写、权限和中断后的效果。当时的 dev.4 首轮指导另有[启用对照](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r131-adaptation)。其他入口按实际条件核查。[原生 plugin eval](https://code.claude.com/docs/en/plugin-evals) |
| Pi | [首轮指导与版本混载](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#pi-lifecycle-3321)已有观察。取消后的 `agent_settled` 只用于定位，实际效果另核。[Pi 扩展文档](https://docs.pi.dev/latest/extensions) |
| DeepSeek Harness | 隔离的 headless profile、Web 与 WebSocket 记录有助于定位会话。按[实际装配](../../research/reviews/2026-11-19-multi-host-adapter-boundaries.md#dsh-assembly-3321)核对入口差异。[官方项目](https://www.deepseek.com/harness/en/) · [Profile 和插件架构](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/architecture.md) |
| Google Antigravity | 以 CLI 和独立桌面 Agent（Antigravity App）为基础。Google 官方 VS Code 扩展在后台运行 `agy`，可作为共享同一 Agent 核心的候选入口。第一方 Antigravity IDE 暂不单列。其他 IDE 扩展按实际连接的 Agent 及入口差异评估。[产品形态](https://antigravity.google/docs/overview) · [扩展如何运行](https://antigravity.google/docs/ide/extensions/vscode/) · [Google 发布的扩展](https://marketplace.visualstudio.com/items?itemName=Google.google-antigravity) |

<a id="future-hosts"></a>

**待选宿主。** 在[发行图](../architecture.md#querying-the-local-views)用 `--label kind=candidate-host` 查所选提交仍待决定的宿主。它们尚无交付版本。

| 候选 | 已保留资料与可能评估内容 |
|---|---|
| ZCode | 本次按[Z.ai ZCode](https://github.com/zai-org/ZCode)及[官方Agent文档](https://zcode.z.ai/cn/docs/agents)理解；区分自有Agent、模型、插件/Skill/Hook与其它代理入口，不能按相似UI或组件名称推定兼容。 |
| OpenCode | 2026-11-20 按用户要求列入后续候选。若选定评估，按 CLI、Desktop 和 Web 的实际入口核对插件、Skill、权限与接续条件。[OpenCode 官方文档](https://opencode.ai/docs/) |
| Grok Build | 候选为 SpaceXSI 的终端编程 Agent。官方列有交互 CLI、无界面执行和 ACP 入口。实测时先核一个入口的插件加载、授权和退出。SpaceX 已完成收购 Cursor，产品整合情况以届时的插件、会话和权限接口为准。[Grok Build](https://docs.x.ai/build/overview) · [扩展源码说明](https://x.ai/news/grok-build-open-source) · [Cursor 收购公告](https://cursor.com/blog/joining-spacex) |
| Kimi Code CLI | 候选为 Moonshot AI 的终端 Agent。其原生插件可在会话开始时加载指定 Skill。若进入实测，核启动指导实际送达、工具审批和接续。[CLI 入门](https://github.com/MoonshotAI/kimi-code/blob/main/docs/en/guides/getting-started.md) · [插件说明](https://github.com/MoonshotAI/kimi-code/blob/main/docs/en/customization/plugins.md) |

同一宿主家族优先复用共享内核的适配和已有实测。先用现有适配从新增入口运行一项普通任务，核对 Accord 是否实际加载、操作是否遵守用户权限。若中断等行为有差异，再补测受影响的部分。分别记录新增代码和入口验证成本。维护者已有的汉化实测可用于定位 Antigravity App 和 VS Code 扩展的版本及入口。[汉化维护记录](https://github.com/yiheng8023/antigravity-chinese/blob/cd1569dc609776615b38f5f40c441534e75ffdc7/docs/maintenance/antigravity-2.33.1.md)

选择依据是具体入口能否承担 Accord 的协作职责，以及真实需求和维护成本。市场数据如用于排序，需注明统计对象、时间及分母。Cursor IDE 暂不列入候选。Cursor 另有自己的 Agent CLI，本轮也未选入。[Cursor CLI](https://cursor.com/docs/cli/overview)

2026-11-18 用户选定 Claude Code 先做只读可行性核查。入口、原生职责、历史材料和后续实证条件见[只读初查](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md#claude-code-read-only-feasibility)。交互式 CLI 为首个待证入口，实施、支持范围与交付版本待定。

当时的只读初查已推进到[并行验证](#r134-parallel-work)。Claude Code、Pi、DeepSeek Harness 和 Google Antigravity 的后续状态以[本期记录](#host-work-3321)为准。

对照展示分开安排：3.3发布后的素材可复用本版实际支持入口的有/无Accord比较，沿原A08评估取得适用证据，不等待Claude版本。后续Claude候选可使用plugin eval减少测试/报告维护；其评分、重复运行、隔离、报告发布和费用边界见[官方核实记录](../../research/reviews/2026-09-28-plugin-eval-and-accord-comparison.md)。工具评分不替代成品核验、真实多轮变化、连续性/失败恢复、用户环境或跨宿主证据；Claude上的差值只用于该宿主和受测条件。 用户进一步明确：plugin eval只作为传播素材的一部分，而非全部，不能完整证明Accord的能力和价值。

## 术语与表达的持续校准

所有当前产品说明、计划、验收、交互提示、开发记录摘要及传播材料均持续检查语义准确性、术语一致性、专业性与可读性。采用正式、清晰、可验证的书面表达；专业化不等于增加术语或形式负担，面向非技术用户时说明实际影响和必要选择。忠实保留目标、价值原则、授权与证据边界，不以修辞优化扩大能力承诺或弱化验收要求。

先澄清概念、对象、适用范围、前提与完成条件，再调整措辞；发现概念冲突时同步修正定义、实现和受影响验收，而非只改文字。设计目标、已实现能力、已验证结果、正式发布及市场状态分别表述。既有原始引文、失败日志和不可变发布记录保留原文，当前解释可校准，历史事实不改写。复用术语定义并在受影响材料中保持中英文一致，不为同义表达另建强制全量流程。

## 修订记录

旧修订与随后逐轮进度已逐字保留在[历史快照](HISTORY.md#33-源快照中的运行与接续记录)。现行node/revision仍见页首；有新需求、判据或依赖变化时才修订相应规范，纯进度由实际任务状态及证据承担，不逐提交循环自更本文。
