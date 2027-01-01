# MCP 任务状态调用指南

3.3.19 提供本文的三个状态工具及 `coordinate_task_execution`。后者提供原生 Skill 库存、受托输入准备和有限新目标执行。3.3.20 还提供独立目录工具 `search_skill_catalog`，以及下文说明的同轮长输入复核与绑定反馈。各入口按实载版本使用宿主列出的工具。[公开发行范围](operations/BASELINE-v3.3.md) · [当前验证](operations/PLAN-v3.3.md#current-work) · [能力接口](../plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md) · [接管接口](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#ordinary-root-task-through-the-mcp-execution-interface)

所属启动取消首片见[计划记录](operations/PLAN-v3.3.md#r79-首片所属启动取消与迟到效果核查2026-11-04)。执行接口的取消／期限信号覆盖所属版本查询与初始化等待，恢复reader同样接线；旧peer关闭后取消不再启动替换peer。`cancel`回执仍不等于效果全部停止。普通启动按`stateEvidence`定位并读取证据正文中的`nativeStartFailure`；恢复reader读`failure`及`targetRecoveryResource`中的`startupFailure`／`process`，分别核停止原因、先前错误及initialize请求关联和真实关闭事实。先前错误码缺省时保留null，不能补造；未返还owner／未审效果的原pending及租约保留，不自动重试或归还writer。该内部接线不增加用户状态参数或应用接续文档要求。

适用对象：维护者、原生 MCP 接入者及使用此指南的 agent。原调用模板依据源码 `315e2476e4818545d0dbb6a2c241be72b01ceae4`；输入隔离补充依据 `73120669` 与2026-10-06原生回执对账。

Windows版本查询先尝试终止所属进程树，保存`terminationExitCode`／`terminationSignal`／`terminationError`及耗时；失败且原主进程尚未退出时，只对仍持有的ChildProcess句柄作一次回退，另记`primaryFallback`。`attempted`／`signalSent`不等于已退出，仍须分别核真实`exitObserved`／`closeObserved`；同步回退耗时计入原恢复窗口。`descendantVerification=not-independently-observed`及`recoveryRequired=true`保持，不能把主进程停止或最终容器清空当作函数返回时全部后代／业务效果已停止，也不能据诊断自动重放。

状态及输入读取本身不写检查点、记录器主数据库或协议状态，不写业务文件也不派发新任务（只读打开 SQLite WAL 数据库时仍可能读取或创建 WAL/SHM 边车文件）；共享 MCP 处理器仍会核对本进程已有所属执行，来源失效时可保护性停止它并保留操作证据。因此两个 MCP 读取工具需要宿主允许这些潜在效果。

宿主禁止审批且当前只需核回保存状态或原始输入时，可以选择宿主已经允许的纯读取路径。按当前 Hook 给出的会话、工作区和 helper 路径，调用 `status` 或 `read-native-input`；续页时沿用返回游标中的输入代际。读权限也不可用时，让缺失的状态继续待核，并推进有独立来源支持的工作。需要核实当前 MCP 响应身份、保护性停止或更新状态时，使用获得相应权限的宿主入口。

宿主浏览器环境封装只在当前turn、单一原生类型、明确的宿主来源及严格内容形状均匹配时识别；仍保留原始待审记录，读取不自动完成对账或授予调用权限。用户仿写、混合来源、封装外前后缀或额外content部分不能沿该兼容路径通过。封装内部可能包含指令式文本，仍须作为数据审阅，不能据此改变授权。多页续证在当前普通回合核对宿主标记的 `agent.browser_tabs` 记录，随后同一记录 ID 须在相邻目录更新中回读。中间可有一条同回合的客户端时间说明。这一配对记录宿主环境，业务工具效果仍沿各自调用及完成证据核实。初始化使用的连接有界等待器在已过期与计时器到期两条路径保留`DEADLINE_EXCEEDED`；外层取消原因、先前启动错误与进程关闭后态仍分别核对，不能据错误码推断所有效果已停止。

## 在隔离的 Codex 连接里核对下一次输入的余量

同一条连接重新收到 `thread/start` 或 `thread/resume` 的绑定回执时，`context()` 和 `replyContext()` 都从新回执之后核对该线程的模型和用量。未见新回合及对应读数时，余量未知。历史终态查询还须止于该轮完成事件之前。

维护者可在[原生会话测试](../tests/product/test_codex_session_native.py)的独立证据目录下用 `--native-codex <可执行文件> --evidence <新目录> --source-start` 建立对照。另给三个新目录分别追加 `--source-forecast room`、`--source-forecast equal`、`--source-forecast over`。这三个试验仅改变预计的下一次输入量。本地固定响应提供用量，源会话只查一次上下文。只有第一组留有一个词元，另两组应停写，三组均不得派发接班任务。

用 `--inspect-evidence <对应目录>` 复核宿主原始事件、版本、连接、回合、末次用量、预算、唯一写者和进程退出。带预测的试验目录不可当作冷恢复入口。结果只适用于该连接及给定估计。[方法与边界](../research/evaluations/continuity-3325.md#native-forecast-3325)。

再给一个新目录配合 `--source-start --source-forecast transfer`，与 `equal` 比较。两次预计输入和原端任务相同。该选项只授权隔离试验创建一个空白接收会话，限同一只读目录和本地固定响应。独立复核还要检查原端终态后是否有追加、两端空闲回执、接收与首次续作、解除原端订阅、持久写权以及接收方随后完成的新一轮。任何一步不明都不能按交接成功处理。

审批期间收到本回合的完成通知，就结束这次答复的资格。没有核实它仍在运行时，不重复发出停止请求。接管过程中还要对照接班会话已保存的历史，包含原端停笔后、接班人确认时和紧接着的下一轮发出前。核全页序、回合和实际输入。漏页或身份变化时暂停，保留已确认的效果与更正。没有写入宿主历史的草稿，无法用这项检查核实。

普通回合和接管后的下一轮都从实际审批请求开始核对。等待中同一会话的输入、队列或设置变了，停止旧答复，保留原请求。核对发出的内容和真实效果后再决定是否继续。其他会话仍可进行。

写权交出、补交材料、首次续作和解除原端订阅前，逐项核对接班人实际收到的输入、答复和工具结果。恢复后首次退订也要核。分页复核时，每一页的第二次读数只说明该页在当时的情况。末尾还要核对会话状态。其后才保存又没有通知的更正仍可能晚于核查，现场核验要记录这个间隔。

<a id="acp-source-3325"></a>

## 让 Antigravity ACP 客户端在普通请求里保全并接续工作

已获授权的 ACP 客户端把当前纯文字请求接入随包模块后，可以自行评估接续时机，无需用户发出交接指令。普通桌面要另核当前会话能否发起交接、读到实际答复并向同一接班人追加更正。随包的 `PreInvocation` 只作提醒，不能替客户端创建会话、控制写权或保证接班人独立存活。

把现有的纯文字请求交给随包模块。客户端先在自己的授权存储中保存原话、工作顺序、协作分工、暂停和未决效果。原话太长、涉及未授权资料或文件操作时，保留原任务，别把这些材料送到另一端。

**一句话里有仅限核稿人的备注。** 核稿人保留整句。若允许另请作者，用宿主的委派能力交代可见任务、分工、例外和未决项，核实作者实际收到的内容。某个例外不可转述且影响工作时，先由核稿人处理。不要删掉一段再充作原件。作者后续接班以自己实际收到的任务为准。

```js
const {sourceTurn} = require('./scripts/accord-handoff.cjs')
const prompt = sourceTurn({taskId, sessionId, turnId, originalId, timeoutMs}, client, io)
const {result, continuity} = await prompt({
  sessionId, prompt: [{type: 'text', text: originalText}]
}, {signal, onUpdate})
```

**原端能发这次请求吗？** 登记前核对唯一写者、暂停状态、任务和回合。每条原话须有可见内容和独立编号。编号不可重复或含空白、控制字符和隐形占位符。核准 `route.authorityRef` 指向的实际权限。最后一条编号和原文须与这次请求完全对应。缺少接班端的模型或预算依据时，仍可处理原端已获准且能完成的普通请求。缺少可靠预测时，保留这次答复，暂停后续派发。余量充足时，原端可以在没有接班模型的情况下留任。需要交接时，先核对接班条件。遇到 `independent-route-unavailable` 时保留原端，不重放请求。

`client.request(method, params, options)` 沿用现有的认证、消息归属和期限。只把本次请求的有序通知交给 `options.onUpdate`，终态前排空通知。实际发送时，在同一写权检查中核对 `options.sourceGuard` 的任务、源会话、回合、版本、授权依据和请求摘要，确认当前写者仍有权派发。改变就停。该对象只供本端核对，别放进 ACP 报文。

适配器在发送前登记 `sourceRequest`。收到回复后再评估下一段工作。断线、取消或回执丢失时，先查这次登记与实际结果，别创建另一份请求。任务整体暂停时把 `paused` 记为 `true`。某个动作仍待批准时，把该动作和条件保留在原件中。

<a id="acp-notice-3325"></a>

**工具报错后没有答复。** 独立客户端可以在答复区外显示本地状态。即使没有交接记录，也可以单独使用同一模块的 `watchToolFailures`。只有空白、零宽字符等不可见文本时，仍按没有可见答复处理。宿主把一个字符分两段发来时，收到后半段才能判断。失败前的半个字符不能拼进失败后的答复。每次请求单独观察，只传入归属于它的有序 `session/update` 参数。下例中的 `handled` 由客户端提供，界面已显示本次结果、结果已被后续处置取代或不再属于当前任务时返回真。

```js
const {watchToolFailures} = require('./scripts/accord-handoff.cjs')
const watch = watchToolFailures({sessionId, requestId, signal})
// 每次收到本次请求的通知时调用 watch.update(params)。
// 处理完全部通知，核对原请求的真实终态后再取一次结果。
for (const call of watch.finish(result, handled)) {
  showLocalStatus(call, '工具报告失败，之后未收到答复。')
}
```

返回值只含 `sessionId`、`requestId` 和 `toolCallId`。先把三者与当前任务和[本次权限决定](https://agentclientprotocol.com/protocol/v1/tool-calls)核对。返回 `selected` 时，在同一次申请的选项中核回 `optionId`。`reject_once` 只拒绝本次，`reject_always` 按该选项的适用范围处理。返回 `cancelled` 时没有选中拒绝项。工具报错的措辞可能相同。看不到决定时，只报告已核实的事实，例如“装箱单仍是 18 件。上次编辑失败，原因待核”。保留暂停和原件，别据此推断用户偏好。

回读能确认现值。要判断操作发生过几次，还须查执行和目标记录。工具甲失败后，答复可能只谈工具乙。即使对话已有文字，仍要单独查甲。没有结果项也可能是取消、终态未核清或缺少调用开头，不能据此判成功。不要把本地提示写成模型答复、补入会话或重发请求。

要同时查看工具记录和观察缺口，改用一次 `watch.finishReport(result, handled)`。四份清单只列调用标识。`failed` 与 `completed` 分列工具报告的失败与完成。`uncertain` 列尚未结束、缺少开头或状态冲突的调用。`silent` 与上例的提示清单相同。不要再调 `finish`。只有 `handled` 同步返回 `true` 才能确认已提示或已被后续状态取代。遇异常、异步或非布尔返回，保留待提示项并在 `reasons` 中标出 `notification-unconfirmed`。

**取消后，改动还在吗？** [同样报失败的两次编辑](../research/evaluations/continuity-3325.md#cancel-effects-3325)中，只有一次改变了文件。取消时让请求停下，查 `reasons` 和本次调用记录。若有写入可能，在应用已有状态区保留“已取消，之前的改动待核”等简短说明。再按已有权限核执行记录与目标。只有读操作时不必发写入警告。无权核查时保留未决，不新开一轮、自动重试或回滚。

**收到下一条时先查什么？** 上一轮返回 `stay` 后，保留同一个 `prompt`。在同一条记录末尾追加一条原话，按需更新进度、`next` 和 `after`，递增版本。若原话在上一轮结束前已经追加，原样使用。此时仍保留上次的 `turnId` 和 `sourceRequest`。先核准更正，再由适配器决定交给谁。

原端能否继续，先按有效余量和核过的词元估计判断，再核传输和宿主是否收下。128 KiB 限制适用于发给接班人的每一条完整消息，包含原话、进展和本轮指令。接班人每次答复最多 65,536 个 UTF-16 码元。最后一次结果通过后，继续工作前须重新核余量。原端有余量时，不要按交接消息的字节数拒绝一条普通补充。确需换人而装不下时，保留原端和待发请求，不截断，也不重复投递。

```js
const next = await prompt.next(
  {turnId: freshTurnId, originalId: appendedId},
  {sessionId, prompt: [{type: 'text', text: appendedText}]},
  {signal, onUpdate}
)
```

只有当前控制器留有回答后的真实窗口、原件和有效期限，才可用这次读数判断一次。新输入刚好用完余量也不送回原端。交接记录中的 `pendingRequest` 对应这条待发输入，`answeredRequest` 仍指先前的原话。留任时先原子登记新请求，核回后才发一次。下一次终态用量已含这条输入，预算只结转尚未收到的部分。首次没有上轮读数，无法据此预判。换了控制器、过期或同时到来多条待发原话时，保留原件，另核当下情况。

**只剩一份改稿，原端余量不足怎么办？** 例如用户把中午改为下午两点，仍然只要草稿，暂不发送。若更正刚好用完余量，且没有原端退出后可独立续办的工作，适配器会在预留写权前返回 `missing-follow-up-work`。若只许原端处理，则先返回 `transfer-not-authorized`。不要为完成交接另造一项工作。

这两次暂停留下的任务记录可能完全相同。原端仍持权，`originals` 已有更正，`sourceRequest` 仍指上一轮。客户端在现有获准记录中保留本次复核依据和可核回的原稿出处。“已起稿”不足以找回正文，旧登记里没有 `sourceOnly` 也不能证明新内容可以转交。

恢复时先核对原稿、更正、暂停、实际发出记录和唯一写者。旧窗口读数已用过，不能再用它调用 `next`。确认更正尚未发给模型后，按当前可用容量和有效授权判断能否就地完成。已发出或结果不明时先核实效果。能从原件恢复的条件，无需用户重述。

<a id="source-replay-3325"></a>

**同一控制器还在，ACP 进程退出了。** 若原会话只完成过一次纯文字问答并返回 `stay`，可调用一次 `await prompt.reconnect(client, {signal})`。若要支持重连，建立原端时传入 `origin`，包括原连接编号 `connectionId`、服务版本 `version`、绝对工作目录 `cwd` 和新会话回执 `session`。控制器从第一次登记起核对前三项，在请求实际发出前再次确认。新客户端须有不同的连接编号、同一版本和目录，且已核实 `loadSession: true`。重连与下一次输入共用原来的时限和可用读数。只有返回 `restored` 才能进入 `prompt.next` 的正常检查，重连本身不会发稿。

1. 在 `io.reviewReconnect` 里，加载前后各核一次原进程退出、唯一写者、修订、未决效果和暂停。用独立保留的出站记录排除回滚。已有一条待发更正时，须确认从未发出。重连后再按现行权限和预算复核。
2. 客户端在实际发送 `session/load` 前用 `claimDispatch` 核对记录和参数。按序向 `onUpdate` 传入原话和答复回放，在回执抵达时调用 `onLoaded`，等到同会话的用量通知才返回该回执。会话标题和命令目录可能比回执先到，照常转交事件。两者都不能证明恢复完成或容量可用。用户原话完整回放后，答复片段之间可能夹有思考事件。按顺序核对拼合后的全部答复正文。原话、答复、模型、模式、已选推理强度与用量须能对应。按原端已选配置核重连，另核接班人获准的档位。只用 `session/resume` 找回编号不足以完成这项检查。
3. 保留新旧连接的迟到通知。遇到旧修订、其他工具操作、缺少当前容量依据或未知发出结果时，保留原件和已生效的记录，先查清再继续。见[两次试验](../research/evaluations/continuity-3325.md#source-replay-3325)。

更正可能早于原端的答复。若已登记并估算过这条更正，原端交稿后可以单独更新 `progress` 并增加版本号。核实交付才记完成。保留原文、任务、权限和待发请求，再按新版本核准。已到和待到两项估计都不能因进度更新而下调。仅增加版本号或顺便改派工作不能沿用这个判断。

**接班人能看哪些内容？** 在 `io.compareAndSet` 内按现有权限核对 `options.receiverMessages`。三个字符串 `check`、`next`、`after` 分别是只读核对、首次工作和原端退出后续作的待发正文。先查每条原件和编号、进度及两份指令。预览只在本端使用，不存储、不记日志、不整组发送。

| 写入前的阶段 | 此时核对什么 |
| --- | --- |
| `opening` | 原端尚未停笔。接收范围覆盖全部待发内容吗？ |
| `checking` | 已有实际接班会话。它能看全部这些内容吗？ |
| `checking-update` | 只读期间又有更正。新原话和改过的指令仍可转交吗？ |

只读核对期间可以追加多条原话，合并为一次更新。先核原件顺序、修改范围、暂停和预算，再请同一接班人重读一次。若重读期间又有变化，停在核对阶段。不要转入写作或重复派发已做的工作。

在原始选项对象上直接读取。展开、序列化或复制选项不会带走预览。取消、到期或此次调用结束后不能再从该对象读取。先前读出的文字仍由客户端保护。未经允许时不提交该版本，返回 `false`。核实实际写者与在途工作。客户端须自行执行权限判断。旧客户端忽略预览时，不会自动识别受限文字。

**请求排过队时，在出队后核对。** 原端和接收端的每次 `session/prompt` 都要在客户端核实际发送。取得同一个任务的写锁，核对收件人、指定的推理强度、整份实发文字的当前权限与暂停，再用最新完整记录和即将发出的参数调用一次 `options.claimDispatch(currentRecord, params)`。仅在返回 `true` 时立即写入传输通道。核对和写入之间不能等待或释放锁。写入后即可解锁，不占着锁等答复。返回 `false` 时停止，另核已发生的影响。这个本地检查会比对整条记录、会话与正文，检查取消和有效期。没有接入这一步的队列仍会漏掉排队期间的变化。

**没有放行就收到答复怎么办？** 原端和接收端都按下表处理。收到更新再补领会失败。重复领取返回 `false`，不能再发。已放行请求的迟到更新仍交原观察器核对。已暂停的请求若又有动静，客户端保留实际记录并核对影响，不把旧答当作新进度。

| 客户端本次观察 | 适配器返回 | 接下来 |
| --- | --- | --- |
| 首次领取被否决，随后报错，未观察到更新 | `dispatch-declined` | 保留原请求，另核传输记录 |
| 遗漏领取或被否决，却有更新或终态 | `dispatch-conflict` | 暂停，后报错也不接受旧答或交权 |
| 没有足够线索判断报错前是否写出，或放行后回执丢失 | `outcome-unknown` | 按原请求与当时版本查实际写出和目标 |

本地放行只能证明当时的核对结果。三种暂停都保留原话和未决影响，不自动重发，也不让用户重讲。自行发送并用 `watchTurn` 观察的客户端须自己在写出时核准资格并记录实际发送。

即便已看到续作答复，返回前最后一次核对发现会话或设置不再可信，也要按 `hold` 处理。只在尝试提交的版本仍相符时标记 `recheck`。标记未写成时，查实际写者、版本和结果。不能据此认定旧写者复权，或要求接班人重做。

原端用 `options.sourceGuard` 定位，接收端用 `options.receiverGuard`，后者另含 `transferId`、`receiverId`、`owner` 和 `phase`。只读核对时写者为空，首次工作和原端退出后续作时均须由同一接班人持有写权。两种依据和检查函数都只供本端使用。

收到整项暂停时立即用 `signal` 取消在途请求，持久标明暂停，核对迟到答复和真实影响。撤回一项时先停该动作，逐项核准剩余工作。授权或接收范围变化时重新判断，禁止借旧窗口沿用过期授权。

已经自行派发的客户端可改用 `watchTurn(source, io, claimed)`。在发送前核准实际原话、写者和权限，原子登记这一次请求。把登记后的整份记录作为 `claimed`，其中的 `sourceRequest` 与 `source.sourceRequest` 都包含 `turnId`、最后一条原件的 `originalId` 和 `request`。最后一项取 `JSON.stringify(originalText)` 的 UTF-8 字节的 SHA-256 小写十六进制值。先订阅，再派发，按到达顺序调用 `update(params)`，最后用认证的终态调用一次 `finish(result)`。缺少发送前的记录就保留原任务，不能用结束时的内容补签。两种接法只选一种。

自行派发时保留同一个观察器。若 `finish` 返回 `stay`，且要处理新收到的原件，可调用一次 `observer.next(identity, params, {signal})`。参数、二次核对和原定时限与 `prompt.next` 相同。通过复核且原端已触限时，由观察器转交工作。仍有余量并返回 `{continuity: {state: 'stay', correctionReview, nextBudget}}` 时，观察器没有登记或派发新的原端请求。

自行派发者在同一把写锁下核对当前版本、写者、许可和余量，并按本任务全部派发记录确认回合编号从未用过。重建的观察器只能加查本轮和已登记的上一轮。一次登记新请求，把上次请求的标识写入 `sourceRequest.previous`，把 `continuity.correctionReview` 写入 `sourceRequest.inputReview`，用 `continuity.nextBudget` 更新整条记录的 `budget`。按这份记录建立新观察器，订阅后再发。

两种接法都保留 `next` 和 `reserve`。登记时 `budget.anticipated`、`budget.sourceRef` 分别取本次复核的 `inputEstimate.remainingTokens`、`inputEstimate.sourceRef`。例如，原先预计的 5 个词元已经收到，另预计还会收到 30 个。次轮用量已含前 5 个，只结转 30 个。再有新原件时另行复核，剩余预计量可以降到零。后续请求缺少估计或登记与估计矛盾时，`finish` 返回 `hold`。先核原登记与实际影响，不能重试旧窗口。

| 客户端提供的能力 | 必须核实什么 |
| --- | --- |
| `io.read({signal})` | 取回本任务的最新记录。初始 `taskId`、`sourceId`、`turnId` 对应当前任务、源会话与请求。`revision` 单调递增，`owner` 起初等于源会话，`transfer` 为 `null`。 |
| 原件和下一步 | `originals` 按顺序保存经授权的 `{id, text}`，分工、暂停和更正必须能从原件核回。在 `progress` 中说明已核结果、出处与未决操作。逐项对回原答和实际结果，只带获准分享的内容。单独改进度也须复核。不能凭进度文字扩权或断定操作已完成。`next` 是下一项实际工作。能在原端完成时可以省略 `after`。要交接时，另用 `after` 指定释放原端后确实还要做的事。两项都须是获准的纯文字工作。 |
| 余量与接班路径 | `budget` 用同一单位记录下一段 `next`、可能新增输入 `anticipated`、保全余量 `reserve` 和依据 `sourceRef`。若调用端确有限制，另存实际执行的 `limit`，含 `sessionId`、`used`、`allowed`、`evidence`。`route` 记录 `authorityRef`、绝对 `cwd`、已核的 `version`、`mode`、`model`、不可接班的协作者编号 `excluded` 以及 `textOnly: true`。用户指定接班推理强度时，将确切值写入 `route.thoughtLevel`。未指定时不强制两端同档。每次发出前仍核会话、模式和模型。选项里的模型名可能指一组模型。分别以原来选定的选项和实际模型编号为准，核对时不要混用。活动回执已变时立即停下，不能等另一个窗口通知。 |
| `io.compareAndSet(before, after, options)` | 用 `options.signal` 核对取消。原子核对整条旧记录，持锁提交前直接从本次原始参数读取 `options.sourceCurrent`，如有就调用它，返回假时拒写。接收会话建立后，即使原端没有绑定连接也要核对。复制参数可能遗漏此函数。持久化成功才返回 `true`。无主期间双方停写。外部写入也必须受相同版本与写者约束。 |
| `io.connect({signal, onUnexpectedUpdate})` | 提供可独立存活的受控 ACP 连接，沿用相同请求接口。拒绝越权工具和权限请求。确认原件的接收范围，核实原端退出后连接仍可用。交出原件前，若已指定档位，须在 `session/new.configOptions` 中找到唯一 `category: "thought_level"`，核对 `currentValue`。缺失或不符就停下，不自动调档。客户端可提供同步的 `readReceiverSession(receiverId)`，按 `session/new` 的格式返回当前会话，连接期间保持同一个函数。在出队、写权变更和原端退出前，持锁核实会话、模型、模式和指定的推理档位。建会话时的一份快照无法反映后来的变化。没有这个接口时由客户端在同一把锁内核对实时状态。重读旧快照和没收到通知都不能证明配置未变。无法确认就保持暂停，说明未交接的原因。转交配置变化，把没有对应请求的迟到通知交给 `onUnexpectedUpdate`。 |
| `io.reviewCorrection({signal, claimed, before, record, previousEstimate, pendingRequest})` | 原件追加或进度正文变化时，由本端先核工作是否暂停、是否仍可交接、新材料是否允许发给该接班人。可在原端处理且准许转交时返回 `decision: 'allow'`、`paused: false`、`evidence`，以及原记录的 `previousRevision`、现记录的 `revision`、`taskId`、`sourceId`、`turnId`、`route` 里的 `authorityRef` 和当前 `transferId`、`receiverId`（尚未分配时两者都为 `null`）。仅允许原端处理时，在交接开始前返回 `decision: 'source-only'` 和相同的其余字段。两种决定都要附上 `inputEstimate`。缺少复核能力时保留原件待核。 |
| `io.review({signal, stage, text, record, readback})` | 分别核对只读理解、首次结果、原端释放后下一项结果。每次核实后返回 `decision: 'allow'`、`stage`、`evidence`、该次实答的 `answer` 摘要与下列六项标识。只读核对另需逐项结果。复核时发生更正须重新核对。 |
| `io.release({sourceId, receiverId, signal, record, connectionId, sourceCurrent})` | 验明任务、接班人、剩余工作、旧端已停写和独立存活条件。持锁停机前调用原始参数上的 `sourceCurrent()`，核实接班会话仍有效。若绑定了 `origin`，初连和重连都须另核 `connectionId` 仍相符。核实该端确已退出后，回传 `stopped: true`、`evidence`、下列六项标识及这次退出的连接编号（若有）。 |

每份复核与退出回执都要对应当前记录的 `taskId`、`turnId`、`sourceId`、`transferId`、`receiverId` 和 `revision`。已退出却没取得匹配回执时，保留退出待核状态。先查真实进程和写者。

只限原端的更正会在登记时写入 `sourceRequest.inputReview.sourceOnly`。普通改期会继承这一限制。原端余量不足时保留当前任务，禁止把细节发给接班人。

只有用户后来的新原件明确允许分享全部待交内容、接班人和后续工作时，才可在复核该原件时用 `decision: 'allow'` 并把 `transferAuthorizedBy` 绑定到这条新原件的编号。若授权在答复期间到达，结束时和处理待发请求时各核一次。首次答复前没有 `inputReview` 记录，也要做这两次核对。第二次核对完成前保持原端负责，先不开接班连接。两次都须明确批准并指向同一条新原件。复核时仅进度变化，照样检查授权。若交接已在进行中，限制到达后暂停交接，核对已经发出的内容和写权，再继续仍获准的工作。`sourceCurrent()` 仅在当前一次提交或退出操作中有效。

若第一遍核准时原端余量已经不足，客户端仍可收到带初核记录的 `stay`。它保留原端责任，尚未开接班连接。针对已经登记的原件按接法调用一次 `prompt.next` 或 `observer.next` 做第二次核对，无须原模型再答一轮，也无须用户再给一次许可。接班人只读期间又收到普通改期时，原端须核这次改期是否仍在同一许可、接收人和工作范围内。仍在范围内就沿用原件，遇到撤回或无法确定范围就停下核实。

**接班人是否理解了仍然有效的要求？** `answeredRequest` 标明原端已答的原件编号，只说明有答复。若有 `pendingRequest`，它指触发本次交接且未向原端发出的那一条。后来又有更正，要按最新完整记录复核，不能重发旧请求。要证明某项已完成，先在原端核对结果，按权限把必要事实放入 `progress`，不得自动转发整段回答。变更进度须经本端复核。在 `stage: 'check'` 要求接班人用用户的语言简短回答，七个非空字符串组成一个 JSON 数组。适配器依次解为 `readback` 中的 `goal`、`roles`、`order`、`changes`、`pauses`、`unresolved`、`next`。本端逐项对照原话，核对目标、分工和独立性、顺序、更正、暂停、未决影响与下一步。以最新更正为准，撤销的动作不得保留为待办。不能靠关键词同现、摘要或接班人自己的肯定判断放行。

逐项核对暂停的动作和期限。比如用户先限定本轮只校对，下一轮只准写草稿，发送权仍归用户。接班人可以写草稿，不能发送。旧安排已作废不意味着必须先处理旧文件。缺原答复时，列出具体受影响的判断，先做不依赖它的已授权工作。

只读核对还需返回 `verified`，上述七项均明确为 `true` 才能派工。后两轮的 `readback` 为 `undefined`。分别核对已做出的结果、先后条件、只读分工和仍然有效的暂停。能复述分工，不能证明复核人已经同意发布。

三轮回执的 `answer` 均由复核端从自己核过的完整 `text` 计算。用 JavaScript 的 `JSON.stringify(text)` 编码后取 UTF-8 的 SHA-256 小写十六进制值。不要重排或改写原答。沿用早期开发接口的调用方须为 `next` 和 `after` 同样返回此值。缺失或不符时，只读阶段不派工，首次工作阶段不释放原端，原端已退出则保留接班人的责任并核实这一步。不得重发或恢复旧写者。摘要只用来核对复核对象。即使摘要相同，成果不符也应拒绝。

调用 `prompt.next` 或 `observer.next` 时，`pendingRequest` 带新回合的 `turnId`、`originalId` 与 `request` 原话摘要。核准三项后，复核回执须原样返回整个 `pendingRequest`。上一轮的许可不能替这次发送作决定。若当时已核过同一版本，保留两项估计的下限。有效期从末次用量报告到达时起算，包含本轮判断、登记和读回。若结果不明，核实实际版本与执行结果后再继续。

`io.reviewCorrection` 选择 `allow` 或 `source-only` 时都要返回 `inputEstimate: {tokens, remainingTokens, sourceRef}`。`claimed` 保留发送前的登记，`before` 是上次版本，`previousEstimate` 为前次估算，首次是 `null`。客户端按当前版本评估从原请求起累计增加的输入和工作量，另列还会收到的内容，附估计依据。两项都用与窗口相同的词元单位。只改进度且不增加预算时，前项可以为零。追加原话时累计量须比上次大，不能只填本次增量。撤回与改序也会增加需读的输入。实际待做的工作则按生效要求重算。原计划需留出核对和转交开销。总需求取 `next + max(anticipated, tokens + remainingTokens) + reserve`。原预测保留，已计入的材料不再列到后续输入。不可用传输字节数代替词元。无法定界时保留本端记录，缩短工作段或取得可靠依据后复核。

**只看到 `opening` 时。** 接班会话可能已创建，`session/new` 的回执却丢了。双方继续停写。保留本次交接编号和连接记录，由客户端把迟到回执或资源与原请求逐一核对。没有唯一对应关系就不猜、不重建、不误删。迟到的回执不能自行授权接班。`io.release` 只管原端退出，不能用来清理接班会话。

**暂停时有多个原因。** `cancellationObserved` 表示接到取消信号，接到后立即停止业务请求。在原期限内，若记录仍与刚才尝试提交的版本完全相符，可在同一授权记录中原子标明 `recheck` 并读回。若核查本身又失败，`hold` 里的 `initialReason` 保留初次原因，`reason` 表示后一次错误。遇到 `dispatch-conflict` 或 `outcome-unknown`，先查实际派发和影响。保留实际写者和更新的暂停。调用结束后的通知仍由客户端接收，依赖旧判断的工作仍要暂停。

`stay` 保留原端责任。收到待复核的许可时，即使原端已触限也会返回这个状态。按接法用 `prompt.next` 或 `observer.next` 核对待发输入，再判断能否继续。`continued` 只表示同一接班人通过了两次结果核验。`hold` 时保留最新记录、已发生效果和原端恢复途径，查清谁还在写。接班后出现异常，禁止把写权自动退回或重放请求。调用方负责限制每次调用、取消、释放会话并复查实际资源。审查结果应来自独立证据。交接既不授予新权限，也不允许归档。

## 调用前：取得可用的最新观察

从 `3.3.21-dev.6` 起，执行器收到重叠的取消请求时保留首次取消原因。例如，来源输入变化已触发取消，随后关闭 MCP 连接，`failure.cancelReason` 仍指向输入或权限变化。用 `stateEvidence` 回查实际原因，分别核对接收进程是否退出、写权和待查效果。相同的取消记录不能证明任务没有写出文件。[受控复核](../research/evaluations/accord-toggle-v1.md#overlapping-stops-3321)

先判断任务是否有文件交付。新任务只需要在对话里给出结论时，直接在原生对话中保留暂停条件、未完事项和下一步。不要编造文件路径，也不要为此创建空文件。已有检查点时，先核对原合同，保留仍有效的输出要求和暂停条件。

`bind` 至少需要一个约定的交付文件路径。文件可以稍后创建。没有受保护输入时可传 `inputs: []`。在 `3.3.21-dev.4` 中，其他参数有效但传入 `outputs: []` 时，MCP 返回 `invalid-task-state-binding` 和 `effect: "not-requested"`，并在 `recoveryHint` 中说明文件要求。原样重试无法补齐条件。`pause` 只适用于已绑定的检查点。

先通过宿主已获授权的原生 MCP 路径调用 `inspect_task_state`，参数为 `{cwd: absoluteWorkspace}`。确认返回 `checkpoint.state === "observed"`，读取 `checkpoint.snapshot` 的当前 `epoch`、`revision`、完整合同、pause 与恢复标志。每次管理调用都取同一次最新观察的 epoch/revision；更新后的 revision 再 inspect 取得。旧 `checkpoint.epoch` 是上次绑定依据，不可替代 snapshot.epoch。缺失或不可用观察保持未决。[读取实现](../runtime/native-state-mcp.cjs)、[snapshot](../runtime/task-checkpoint.cjs)。

`cwd` 是调用者选择的绝对工作区；inputs 路径与每个 outputs.path 均相对该工作区。管理共同必填字段是 cwd、action、epoch、expectedRevision。当前 root/session/turn 身份由原生调用元数据提供；调用者 arguments 不填 session_id、threadId、nativeTurnId 或伪造 metadata。后代共享 session 的身份差异会被拒绝。[参数与身份 guard](../runtime/native-state-mcp.cjs)、[相对路径](../runtime/task-checkpoint.cjs)。

若细节标为 `omitted-bounded-result`，先读 `checkpointSource.path` 的完整字节，对实际解析的同一份字节计算 SHA-256 并比对 checkpointSource.sha256，取得完整合同。保存文件只有基线/谓词；当前业务文件观察需另行检查。依赖动作前再次 inspect 并核对当前输入、epoch、revision、digest、pause 与恢复标志；变化或未知仍未决，不能把省略字段当空值。[超长返回](../runtime/native-state-mcp.cjs)、[架构：完整状态与有界返回](architecture.md#current-candidate-and-scoped-connections)。

<a id="application-graph-3321"></a>

在 Codex 3.3.20 插件中，若工具列出 `applicationGraph`，可用
`{cwd: absoluteWorkspace, applicationGraph: true}` 查看当前任务的目标、未决及接续关系。
工具同时列出 `applicationGraphFocus` 时，可加入检查点中登记的准确工作区相对路径，
例如 `{cwd: absoluteWorkspace, applicationGraph: true, applicationGraphFocus: "docs/requirements.md"}`。
输入节点显示基准和当前观察，输出节点显示谓词状态。一个受保护输入变化时，
同一任务内的输出读数带 `inputBasis: "review-required"`，包括仍匹配原谓词的输出。
按输入查询可见这一项和要求输出，按输出查询可见这一项和受保护输入。
当前输入与检查点基准一致时，`inputBasis: "current"`。基准经修订后，逐项核成品是否已响应修订。
文件观察保留在本次图的原生来源中，完整谓词沿普通检查点调用读取。
文件明细超出返回上限时，图保留任务关系和选中的文件，并用 `fileDetails.omitted`
标注剩余文件数量。可逐路径查询，或通过普通状态回读完整合同。
任务正文超出返回上限时，长节点使用 `textPreview`，保留原节点标识和检查点指针。
`textDetails.shortened` 给出采用预览的节点数。中断积累的未决项较多时，开发候选 dev.17 会按
32 KiB 上限缩短预览，优先保留全部未决关系及其来源。若仍放不下，整图返回
`application-graph-result-exceeded`，不会只列出一部分未决项。此时可按路径查文件关系。
执行前沿检查点来源读取完整内容，核对摘要和当前状态。
检查图的原生轮次、工作区、时期、修订和检查点摘要。输入未对账或来源不完整时，
读取不可用原因，继续通过原生状态及输入入口核实。暂停或受阻时省略接续关系。
只查文件时按路径查询，结果省略未决项。整图中的不同事项可能显示相同的预览。
要判断某项责任，按来源指针核对原文，或直接查询普通状态取得完整合同。
文件关系表示它们属于同一任务，不能据此断定某一输入只影响某一输出。[同一检查点的三种读法](../research/evaluations/accord-toggle-v1.md#focused-read-3321)
图的读取沿用共享 MCP 处理器的执行观察。受管执行的来源失效时，处理器可能停止当前任务中已有的受管执行并保留操作证据。[图格式与查询](architecture.md#querying-the-local-views)。

<a id="conditional-prepare-3325"></a>

**Codex 什么时候需要接班？** 3.3.25 开发候选的根任务可在工具确实列出 `prepare-if-needed` 时，沿用
[交接所需的授权、停写证据和分工](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#ordinary-root-task-through-the-mcp-execution-interface)。
把同一份带来源的 `contextAssessment` 和原地恢复判断 `inPlaceRecovery` 交给 `coordinate_task_execution`。
只有确认原地恢复不足、下一段会耗尽余量或影响输入核验、还能安全交接时，才进入独立复核。
记录预计新输入，已收到的按实际用量和未计入的尾部重算，避免重复计算。

调用 `prepare` 和 `prepare-if-needed` 时，`deadlineMs` 用 UTC 毫秒表示，须晚于当前时刻且不超过一小时。对账操作 `reconcile` 和 `reconcile-target` 的未来截止时间最多为五分钟。
`intake`、`continuation` 和 `postRelease` 各自最多 32,768 个 UTF-16 码元。
发送前还要按 UTF-8 核算整条 JSON-RPC 请求，连同封装、元数据、转义和可能的 CR 在内，去掉末尾 LF 后不得超过 128 KiB。
完整超长行只返回一次 `-32600`，其中 `id` 为空，客户端未必能关联原请求。先核对结果，避免盲目重发。
例如，三段各 15,000 个常用汉字，仅正文就有约 135,000 字节。长原件可用接班人获准读取且能核回的精确引用。
保留授权和暂停原意。接班人无法核回时，先保留原写者，避免截断交接。

有的宿主要在工具返回后才写入这一轮的窗口报告。当前开发候选的 `prepare-if-needed`
在原地恢复不足、停写依据可查且同一代有完整配对时，默认短等本轮报告。
需要立即返回时设 `waitForWindow` 为 `false`，复审时也不会等待。
收到 `awaiting-window` 后保留原写者，
用同一个 `operationId` 查询 `inspect` 或请求 `cancel`。不要重复申请。
等待只在当前连接中短时有效，此时没有创建目标、占用写权或派发工作。
报告到达时重新核对用量、停写依据、输入、期限和剩余空间。复核后也要查最新报告。
同样的本轮用量不能证明报告归属。当两套累计计数都可核对时，
要看同一回合内相邻两次的各项增量是否都与本轮用量相符。
两侧总数恰好相等也要核进展。保留最近一次确认的完整配对。窗口大小变化后，先留新值作对照，等同一窗口相邻增量一致再核。中间缺报时，连续两份迟到报告的增量也可能一样。此时还要比对自最近一次确认以来各项的净变化，不能让未确认的高值替代原记录。没有漏掉中间轮次、只有计数起点改变时，可以用连续报告核实新起点。
累计总数不能用作当前上下文占用。参见[窗口补报与旧报告反例](../research/evaluations/continuity-3325.md#delayed-window-3325)。

只想知道接下来能安排多少工作时，可用 `inspect_task_state` 的只读评估。
本轮用量先到、当前条件和估算仍有效时，`pendingSpan.minimumWindowTokens` 给出按本次估算所需的最小窗口。
它把本轮用量、未计入的尾部、下一段工作、预计输入和各项储备各算一次，另留一个令牌，避免正好用尽。
若大于 `previousWindowTokens`，缩短下一步。没有可信配对时不提供这个旧窗口。
保留现有记录里的进度、分工、暂停和未决操作，只做有独立依据的小步工作。
等新报告或条件变化再评估。当前容量仍未知，评估不会启动接班，也无需为纯对话创建文件。

返回 `not-started` 时按 `reason` 查原因。只因记录过长而预警，尚未核实交接余量时，
即使评估建议准备，执行仍返回 `transfer-reserve-unverified`。原端保留责任，不得改用 `prepare` 绕过。
若 `failureEvidence` 列出原件变化或资源未核清，先核实对应来源和清理结果。
复核中创建了空目标又停下时，检查原操作、目标和连接。核实确未派发且资源已释放后，
按原操作的 `reconciliationBasis` 独立复核并对账。进程退出后也可能仍有占用。

旧版可能已取得 `thread/start` 的目标，却仍把创建请求列在 `pendingEffect`。查原请求和回执的序号、连接、版本、只读策略、工作目录和目标，确认原进程正常退出、没有派发首轮，写权仍在原端。只有 `inspect` 给出上述依据时，才可用 `reconcile` 申请单独复核。确认实际效果及现行授权后，再提交本次 `review`。即使没有首轮，创建时也可能收到变化。复核请求标有 `receiverChangeSourceRequired: true` 时，先独立查明影响，再把可回查的依据写进这次批准的 `receiverChangeSourceRef`。仍有疑问就保留暂停，拒绝时无需填写该项。结清时原请求转存到 `reconciliation.originalPendingEffect`，原失败和回执仍可回查。取消继续有效。查不到目标或请求结果有疑问，保留占用，不重发。
这个入口依赖有权使用的工作区、有效检查点和实际调用，不能替无项目桌面自动开会话。

接管开始后，用 `coordinate_task_execution` 分两次查询同一操作。

1. 查进度时传 `{cwd: absoluteWorkspace, operationId, action: "inspect"}`。有 `reviewRequest` 时，按请求编号核对原件并答复。没有新请求且 `busy` 为真时，继续查进度。核对接班历史期间，界面可能仍显示上一阶段。确认空闲且阶段相符后，再发起交权或退出。不要重复提交。
2. 查交接关系时另传 `{cwd: absoluteWorkspace, operationId, action: "inspect", applicationGraph: true}`。从同一次 SQLite 回读核对当前作用域写者、这次接管的首次续作和冷接收绑定。此查询只返回操作编号和图。两次查询之间状态可能变化，行动前再查进度。

核对历史时，其他人仍可能保存同名文件。若受审文件已变，保留现场和当前写者，重新核实要交付的内容。转交后查询 Skill 时，接班窗口也可能先收到暂停。发出续作前再读该窗口历史，把后来收到的更正应用到下一步。

接收意见指出需补的原件时，可在交权前用 `supplement-intake` 向同一目标补交。
源端保持写权。图按原生入站项列出有效补交，观察数也随 `inspect` 更新。
查看图中每项的来源指针，缺证项保持未知。如需核原始接收正文和独立审阅，按同一
操作的 `read-evidence` 取得对应原件。[接管与核验](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#ordinary-root-task-through-the-mcp-execution-interface)

### 写权属摘要与图投影边界

- **权属状态与图行为**：存在独立执行存储时，`inspect_task_state` 返回有界 `executionOwnership`，并在启用 `applicationGraph` 时把 `writerOwnership` 投射到任务根节点的 `properties.writerOwnership`（`source`、`source-preparing`、`delegated` 或 `unknown`）。仅有 `delegated` 或 `unknown`（包含记录器不可用或历史冲突）会抑制 `has-next-action` 边并将任务节点 `state` 设为 `held`；`source-preparing` 与 `source` 保持 `active`，且检查点历史字段 `canContinue` 原样保留。触发异步长恢复时，运行时在最终核得的检查点之上重新读取 `executionOwnership`，确保已结算的交权抑制过期 `has-next-action`。
- **明细上限与回退**：`executionOwnership` 至多列出 8 个关联作用域（`relevantScopes`，`omittedScopes` 报告省略数量）、每个作用域至多 8 项 `writeOutputs`（`writeOutputsTruncated` 标明截断）、重叠检查点输出列表 `delegatedCheckpointOutputs` / `reservedCheckpointOutputs` 各至多 16 项（`checkpointOutputsTruncated` 标明截断）。当整个响应超过 128 KiB 上限时，运行时先回退精简作用域明细并置 `details: "omitted-bounded-result"`，仍须结合 `checkpointSource` 与直接只读核查确认完整边界。
- **Windows 工作区归属标识**：新存储与作用域散列统一按规范化路径键计算。成功准备后保存 `<canonicalHash>.binding.json`，供后续定位已核定的库。每次在 Windows 上仍核对可能属于同一任务的旧库，目录名集合相同也会读取当前归属证据。与目录哈希匹配的其他属主记录可直接排除，无需打开其 SQLite。目录或库无法读取、达到 64 次 SQLite 探测上限后仍有候选、发现分叉或同作用域多个拼写时，返回 `unknown`（`AMBIGUOUS_EXECUTION_OWNERSHIP`）。读取和准备复用经核验的路径提示，冷操作查找也会读取本任务的输入回执提示。对实际命中的旧库使用其原始工作区拼写，维持同一作用域的单写者校验。
- **Schema v1 排序、按写升级与回滚边界**：Schema v2 使用单调递增的 `record_seq`、`settled_outputs.provenance` 与独立 `settled_outputs` 表区分先序已结算写者（含跨交权后经核验重归源端的 `source-current` 输出结算，而不覆盖后续已确认的新写者或把未发生交权的只读 intake 停机收尾误记为夺权）与在途预留（`orderingProven: true`）。无论尚未升级的只读 v1 巡检还是已升级的 v2 巡检，均按所请求输出的精确集合及其触及的作用域保持 `orderingProven` 语义一致（新尝试的启动或结算不会补出旧结算的顺序，跨作用域同写者多次无序结算保留 `orderingProven: false`，而无关遗留作用域不会污染独立输出观测）。作用域列表可证明所展示的新尝试顺序，具体输出仍沿用实际结算证据。为延续合法的既有历史并保留单调序号，首次对 Schema v1 数据库发起写操作时，会在写事务内原子升级为 Schema v2，在不伪造遗留历史序号或最后尝试 ID 的前提下按输出粒度保留历史证明级别（单写者冲突输出保持 `legacy-v1-ambiguous` 阻断写入、同写者多次无序结算保留 `legacy-v1-same-owner-unordered` 与 `orderingProven: false`，而独立输出可正常升级并维持有序写权推进）；**只读巡检绝不触发升级，本次写事务执行升级后若失败，DDL 会随事务回滚到 v1。其他连接已提交的 v2 升级继续有效**。如命中 `legacy-v1-ambiguous` 输出或无序冲突，巡检与写入继续 fail-closed 报告 `writerOwnership: "unknown"`、`orderingProven: false`（`LEGACY_V1_ORDERING_AMBIGUOUS`）。**Schema v2 兼容与回滚边界**：Schema v2 随 `3.3.20` 最终定型为含 `settled_outputs.provenance` 与可空 `transfers.record_seq` 的格式。此前已发布版本使用 Schema v1，维护机已核的有效状态库均为 Schema v1。若遇早期预发布草案遗留的无 `provenance` 列 v2 库，运行时会故意按 `SCHEMA_UNKNOWN` fail-closed 拒开而非静默误读，请通过升级前的 SQLite v1 一致性快照恢复，或使用对应预发布构建进行只读核查。一旦 v1 数据库在写事务提交后升级为 v2，不支持自动降级且早于 v2 的旧版运行时会因 `SCHEMA_UNKNOWN` 拒开该库；需要跨版本回退时，请在第一次写入前生成并核验包含已提交 WAL 数据的一致性 SQLite v1 快照，或保持只读巡检。
- **只读与边车说明**：只读状态与写权巡检不会改动检查点、记录器主库或协议状态，但以只读方式打开 SQLite 数据库仍可能创建或访问同目录的 `-wal` / `-shm` 边车文件；该只读边界仅保证主数据库与任务协议状态不被写入。

<a id="recovery-copy"></a>

### 离线复核前先核对副本

先问清要复核的是哪条任务、哪个工作区和哪一刻的输入。只在已有授权范围内操作，按敏感输入保护副本。等相关写入结束，保留原件，记录文件是否存在及其摘要。复制前后重查，期间有变动就放弃这次比较。不要覆盖在用目录。

- 按[当前读取逻辑](../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs)核对该任务的 `.state.json` 与 `.input.json`，以及已有的 `.adopted-proof.json`。若有输入失败记录，还要核对该会话的 `.input-failure.json` 和**同一工作区**的 `.workspace-input-failure.json`。后者可由多个会话共享，文件名前缀与会话不同。没有输入收据而需要判断失败是否已确认时，还要核对已有的 `.retired-input-ack.json`。
- 在独立目录按原有组合只读复核。保留输入收据的原修改时间。长记录在同一原页上的近期输入定位还会用到它，只核对字节不足以复现这一提示。原页访问仍须有授权。不复制运行锁，不合成缺失的批次、确认或授权，不修改共享标记。缺了标记或批次变化都会影响输入依据。碰到 `captured-input-basis-changed`，先查副本与读取时点，再判断兼容性。
- 若报 `invalid-recovery-input-identity`，先核对原会话、原工作区与收据的对应关系。新收据带有任务标识。恢复后仍要核对保留的输入来源。旧收据若缺少这些字段，能读到正文也不能证明归属。不要通过改写来源或清除失败记录来继续。
- 分开核对原消息是否能读完、未决事项是否保留、过期依据能否被拒绝，以及当前任务能否安全续办。一次 3.3.22 与 3.3.23 的复核中，仅复制两份任务文件时两版都停下。补齐当时已有的工作区标记后，两版都读完了同一批输入，仍拒绝过期依据。这只解释这次副本的差异，不能据此认定活动会话已恢复。

每次取页前后都要核回输入、写锁和失败记录。只在同一次同步读取中复用完全相同的输入字节对应的解析结果，下一页仍重新核实。偏移按 Unicode 码点计数。遇到并发变化先查实际写入者，不能将两次读取各自得到的部分拼成一份收据。参见[分页开销与复核边界](../research/evaluations/accord-toggle-v1.md#page-cost-3324)。

## 输入隔离不等于本轮正文缺失

Codex multi-agent v2 的根会话文件也可能带第二个 UUID 后缀，subagent 文件则可能没有该后缀。3.3.3 兼容修复（先在 `3.3.2-dev.21` 验证）对带后缀路径要求明确的 v2 元数据，并核对文件名首 UUID、`meta.id`、`meta.session_id` 与绑定线程一致；继续要求根来源字符串白名单，拒绝 subagent 分类及非空父线程/代理路径。原生调用的 thread/tree 隔离不变，后缀本身不提供身份或权限。

已核验的保留窗从原输入的 `turn_context` 开始，紧前 `task_started` 可能已在窗外。已有定位证明时可以沿原证据复核。后续容量重试、恢复、人类与 App 消息续轮仍按各自归属链核验。输入摘要、暂停、读取预算、文件变更和提交前复核均保留。旧版 `capacity-retry-subagent-rollout` 也可能来自合法的新格式根会话，须核对实际元数据后更新兼容实现，不能重写回执、变更线程身份或清除水印来放行。

**压缩后的第一页也会变。** 在已核对的恢复快照中，`capturedInput.firstPageRequest` 携带 `expectedReceiptEpoch`。直接传给运行时即可。用 `read_task_input` 时沿用这次的输入版本及分页参数。遇到 `captured-input-basis-changed`，从最新回执重新核对受影响的原话、分工和暂停。不要删去版本重试或拼接两版内容。若只保留读取位置，先核实当前回执和原件归属。

**只想先核对最后的更正。** 第一页读不完时，快照有时还给出 `capturedInput.recentPage.request`。把这条请求交给同一个运行时。使用 `read_task_input` 时只传当前 `cwd` 和请求里的 `index`、`offset`、`maxChars`、`expectedReceiptEpoch`，由宿主确定会话。它从 `index` 开始读取连续的完整普通输入。前面还有 `index` 条，末页的 `next: null` 只说明已读到该回执的末尾。按需要从前一条的开头或首读入口核对，先确认省略的上下文、暂停和分工。没有这个入口时沿用首读。没有读取工具时，保留无法核实之处，继续不依赖这些信息的工作。

3.3.25 开发版在首次保存之前若只能看到部分历史，须核到原回合开场，避免把暂停之后重复出现的上下文当成起点。同一桌面回合有完整 Hook 回执时，用 `inspect_task_state` 的 `includeNativeInputs: true` 请求核对。常规 32 MiB 之外，按第一条回执定位，向前最多取 16 MiB 核开场，逐条核对从起点到末尾最多 96 MiB 的正文。定位、完整解析和提交前复读分别计量。切勿用手填偏移代替证明。遇到附件按 `nativeInputEvidence` 逐项读完并核对，随后用 `reconcile-input` 和新回执保存。若只能核到局部，原端保留责任。

首次核对时，如 `nativeInputEvidence` 返回 `firstReceiptRemainingBytes`，它表示首次核查还剩多少字节。从 96 MiB 中扣去已核开场到本次读回末尾的距离，即为这次余额。后续日志、工具结果和补报用量都会占用空间。要在读大文件或让出执行前核对，给下一步与保存留出余量。余额为零时，刚读到的这一段仍可能完整。字段缺失时不能推断余量。另查模型上下文。两项都不能单独证明可以交权。

自 3.3.2 起，原生轮次核验成功后，bind 会将 `nativeInputOriginProof` 与检查点一同保存，绑定当时的回执、输入基准、epoch、会话和工作区。只有运行时可写入这项定位依据。普通查找最多读取 16 MiB。已有证明可定位原锚点，从锚点到当前末尾最多核验 32 MiB。判读锚点处的用量时，读取器从文件头或剩余额度内核对相邻记录。若其中有本会话、本回合已开始的压缩，须等到同一事件完成才能报告可用窗口。只读检查保留原锚点、回执和暂停。旧输入基准、来源漂移或超出核验范围时，依赖它的操作须等原件核清后再判断。

已有权限摘要的起点若在文件头之外，读取器要回看前面的开场。常规读取余额不足以容纳完整的 64 KiB 回看窗口时，即使正文还未满 32 MiB，也可能需要长读取。活动任务续绑后若只更新产物摘要，按同一边界判断，仍要核对输入和改动的产物。

若开场和正文无法一并核验、正文超出常规的 32 MiB 或宿主换了记录文件，使用 `inspect_task_state` 并传 `includeNativeInputs: true`。先查看返回的证据状态与覆盖范围。有可核当前收据时，`nativeInputEvidence.recentCapturedInput` 可给出一条近期用户输入的原件位置与 SHA-256。换文件时，读取器核对新文件尾部 16 MiB 内相邻的用户原文、完成事件和 Hook 收据。读取 `read_task_input` 时，用 `inputIndex` 作 `index`、`receiptEpoch` 作 `expectedReceiptEpoch`，按页读完并核对 `promptSha256`。先前和随后输入仍待复核。结合原检查点、暂停、宿主原件、已有授权与写者核清具体工作依赖，继续已有足够依据的工作，保留其余待办及源端恢复。

同一根会话分页后，普通 `bind` 可复用前一检查点。运行时核对旧游标、父段存储 ID、宿主切点和两侧序号，以及旧轮闭合、新轮归属、Hook 收据和权限设置。若切点舍弃了一轮已中断输入，支持原样重送同一条单段纯文本。两份原文须各有原生回执，中断尾段须没有工具调用。只读沙箱且审批策略为 `never` 时，若两侧设置一致，宿主省略重复权限快照仍可接续。待核的权限变化、输入或效果则保留未决。

写入前运行时重核两段文件和当前回执。新检查点绑定新文件的游标，承接原合同、暂停和未决效果，旧文件继续供独立核查。此后中断或恢复 Hook 沿已绑定的新文件保存输入基线。

多轮父段尚待核时，`inspect_task_state` 的 `nativeInputEvidence.adoptedAncestor` 可给出子段明确采纳的父段范围，以及待核图片和权限目录记录。读取图片部件时，将 `adoptedAncestor.mediaReview.cursor` 用在 `read_task_input` 的 `sourcePart.evidenceCursor`，同时传匹配的记录偏移、摘要、部件序号和当前 `expectedReceiptEpoch`。长读取复用原生核验预算，游标止于宿主切点。当前任务完整对账、权限和效果仍需另核。

`nativeInputEvidence.currentRoot` 在最新 Hook 回执与其根回合原件都能核回时出现。它报告当前根所读记录数、待核数、输入完整性及对应游标，范围从本根原生上下文开始。查看整体接续状态仍用外层证据；父段、此前回合、权限变更和未决效果保有各自的核验依据。

宿主可在一次已排序的模型切换里合并 Skill 目录、协作设置和已准前缀目录。读取器核对归属、设置一致性及各段类型，保留该整条记录的原件摘要和权限目录待审标记。

有当前有效检查点且只剩读取范围限制时，受控接管的 `prepare` 可按同一 epoch
和修订进入专用长读。读证完成后再核原检查点、宿主和受保护输入，然后才允许
准备作用域。在途监看可复用同一份未变化的证据，派发和写权变化再核长输入。
发布后应答丢失时，先从操作和作用域同次读回确认写者，再处理其余工作。
停止操作的两种复核入口也可以按当前检查点核长来源。同一控制器的恢复使用新的
取消信号和截止时间，复核以原操作和作用域记录为依据。

**接班人收到更正怎么办？** 核对原件期间，原端可能在等审批，接班人所在窗口却已收到一句“先别发”。把新消息与它要改的任务对应起来。原端仍负责交权前的工作，交权后由接班人核回。暂停受影响的操作，保留原件、未决结果和实际写者。独立任务可继续。

自有 Codex 连接从申请创建原端会话起就核对新消息。若创建时或绑定写权期间收到本任务的更正，保留会话和写权记录，停在第一条输入发出前。创建接班会话时也要从申请发出起核对。重启或换连接时，从新连接打开起检查这项任务的更正。旧连接关闭期间若原件、暂停或权限变了，保留关闭回执，停在启动替代进程之前。提交前按原顺序检查轮次和空闲状态。缺页、额外一轮、内容或队列变化都会暂停受影响的操作。别的任务收到留言可以照常进行。客户自带的传输须提供同等核验。

接班人等待审批时，继续检查接班窗口。核对当前请求自己的输入回显，区分同轮追加的更正。队列变化后，停止沿用旧批准。只能中断确实属于这次接班且仍在运行的回合。接管时，即使没有启用容量预测，也要核对接班人的末轮回执，直到写权结算、读回和下次发出前。

**用户刚发的更正会不会漏掉？** 接班前，把原端发出的请求、收到的通知和首次读回的历史放在一起核对。开始、完成和原始文本可能是同一次输入的不同记录。按条目标识和内容核对，原始文本另按文字顺序比对。排队变化可能比启动回执先到。新输入未核清时，保留原答复，暂停依赖旧决定的派发。见[同轮更正的对照](../research/evaluations/continuity-3325.md#in-flight-3325)。

留在原端时也要核清启动前后的目标、环境和输入变化。交接时查提议之后的更正。直接中断时查从发出中断请求起的变化。把启动答复、开始通知、实际终态和首次完整历史对上。完成摘要可能省略早先的输入。若仅在终态多出一条消息，不能推定做决定时已考虑了它。

**只改约定时间，早先的“先别发”还算数吗？** 收件人和发送决定仍归用户，接班人只改时间。接班申请和连接持有者决定都要保留原件，按轮核实分工、暂停和后续更正。先对上原端回执，包括中断时的终止回执。准备时、创建接班会话前、每次交材料前、交权前、首次续作前和退订前，核对原端历史。分页时从末轮逐页查到首轮，按顺序比对摘要，核查页版本和游标。原来只能整段读的入口逐轮比对。审批中继续核末轮和通知。早轮发生冲突就先停下，保留双方的原件与实际写者。

**接班窗口还是空的吗？** 先读会话状态。分页时，在两次状态读取之间做两次升序检查。只有刚创建、尚未发出首轮、无预览也无派生来源的持久空闲会话，才可核对宿主两次明确且一致的“首条消息前尚无历史”回执。一般读取失败、两次读数不一致或其他会话的回执都不能算空。若首轮发出前接班被否决，独立复核前后各做一次完整检查。只有原连接能证明“尚无历史”对应这次创建。其他连接必须读到实际历史。收到回复后，把完成通知中实际列出的条目与首份完整历史对齐。保留答复和工具结果的摘要，每次续办都要对上旧记录。完整通知必须逐项一致，简略通知中出现的条目须按顺序对上。用户文本中的空标注可以省略。简略通知可能只列答复，仍须另核工具结果。未发草稿、尚未送达的消息及读后才发生的变化仍要另核。

**重启后怎么续办？** 在领取写权前、领取后和发出恢复请求前检查新连接上的更正。恢复已接手的任务，还要核实接班时的输入、答复、操作和首次续办。后来的普通工作另核。读回写权后、发出首条消息前再查，启用容量预测时还要在预测后查。自定义连接的约定见[恢复首条输入](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#check-the-first-offer-after-either-form-of-restoration)。回执丢失时保留现有写者和未决效果。重复对账只能证明已保存的记录相符，恢复后首次退订仍要重查。

Codex 连接进行交接失败对账、接班首轮核回和收尾时，先按实际需要确定是否要读完整历史。自有连接识别 [宿主返回的历史模式](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server-protocol/schema/typescript/v2/ThreadHistoryMode.ts)。自定义连接支持下列两种调用时，可在 `transport` 上声明 `paginatedHistory: true`。只允许原有 `thread/read` 的连接保留原读取范围。

- 旧模式或旧版未声明模式时，用 `thread/read` 带 `includeTurns: true`。
- 分页模式用 [`thread/turns/list`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server-protocol/schema/typescript/v2/ThreadTurnsListParams.ts) 按升序每次取一轮完整内容，沿宿主游标读到明确结尾。再从头独立取一次，核对顺序、内容和前后线程状态。每次请求沿用原连接、原截止时间。单轮仍超限、游标异常或内容变化时留下待核状态。两遍相同只说明两次所见一致，还要另核原端已停、没有其他写者和实际效果。

受限写入交接在冷恢复后检查宿主实际返回的沙箱策略。Windows 宿主若降为只读，
本次写入交接停在交权前，源端仍是写者。已配置 MXC 的隔离实测允许目标在交权后
写出指定文件，也保留了禁止网络和额外可写根的约束。

桌面输入距离文件末尾较远时，读取器会用本任务收据的修改时间在同一个原生文件里寻址。它最多读取 64 KiB 的文件头和 32 个 64 KiB 数据页。只有同一轮的原生用户正文、相邻完成事件、当前时期和真实工作区的 Hook 收据全部匹配，才返回定位。收据曾被恢复、时间倒退或记录过长，都可能使定位保持未知。

长任务可用 `includeContext: true` 同时查看模型用量和输入核验余量。已绑定来源时，`inputVerificationRemainingBytes` 以字节计数。宿主完整记录过本轮压缩重建时，`compaction.sourceBytes` 包含压缩标记、期间的宿主状态和完成事件。若余量已容不下同样大小的重建，评估会建议提前准备交接。输入核验超界时，开发候选仍可通过 `capacityObservation` 提供同一回合有据可查的近期用量，供安排下一步工作量。新用量先到时，`pendingUsage` 给出实际计数。上一份完整样本仍在有效期内时一并返回，保留原始时间和对应窗口。普通评估也等待当前窗口报告，再判断下一段工作是否可继续。余量用尽时源端保留恢复职责，通过宿主原件核对输入、暂停和待确认效果。只有核实接收方实际接续及唯一写者后才可交出责任。

同一轮里，新增用户话语会让原先的可用空间失效。核对实时连接和回合结束报告时，用已知的累计数辨别顺序。不能让迟到或重复的报告刷新时效，累计数相同而本轮读数冲突时保留未知。已有累计依据时不能改用缺累计数的报告。当前占用仍取有效报告里的本次读数。

在本地开发版里，压缩后的 `lastRebuild` 在快照预算允许时附带观察范围和 `earlierDistinctCompletionObserved`。它只反映有限记录内同一轮、同一模型和目录是否看到了另一个不同的完成事件。缺字段或值为假都不能证明整个线程从未压缩。只有能配对重建起止记录时才有 `sourceBytes`，单位是字节。可选信息不得挤掉已有的输入和检查点。

所属 App Server 的通知按当前线程、回合和压缩项标识核对。一项的结束不能证明另一项也结束了。重复开始同一轮不能清掉未完成的压缩或改回原模型。缺标识时该轮用量保持未知，新轮独立核实。已见的压缩全部对应完成后，还需新的用量报告。纯讨论没有文件交付时，保留宿主能恢复的事实，不为满足检查点要求虚构输出。[接续与停点](operations/ACCEPTANCE-v3.3.md#continuity-3325)

**工作途中能及时发现余量吃紧吗？** 3.3.25 在 Codex 原生 `PreToolUse` 回调内复用末尾 16 KiB。最近一分钟内，同一回合的用量原件与窗口报告相符，且单次用量达到窗口的三分之二时，提醒复核下一步和恢复成本。已读到本段的回合模型或后续改派时，以最近的宿主声明核对用量，不跨压缩借旧声明。前一对原件可见时，即使总数恰好相等也要核增量。若新用量尚无对应窗口，要求它与前一对同模型、增量相符，且两次都达到提醒线或都回落到一半以内。核增量缺少前一对，或这两种同向读数被长结果隔开时，最多再回看 48 KiB。看不到完整配对、时间不合、输入或模型改变时，不凭旧数推断当前余量。工具失败提醒优先。

同一处理进程只保留最近 32 个会话与回合组合的提醒位置和高低状态。提醒后须观察到同回合用量回落到一半以内才重新提醒。未触发不表示安全，尤其在没有工具调用、单次输入很大或宿主提前压缩时。这个提醒不保存任务、不启动新线程。实际交接仍需核实余量、工作进度和独立接收路径。

**下一条消息会占满余量时怎么办？** 在未完任务交还用户输入前，先保留目标、更正、暂停、在途效果和下一步。用 `assess-context` 或 MCP 的 `contextAssessment` 评估当前这一段。以各自的 `estimates.sourceRef` 说明估算依据。

- 使用转录记录时，`contextTailUpperBoundTokens` 只计最新响应边界之后已到但尚未计量的增长。
- 直接使用通知流时，`contextUpperBoundTokens` 表示含尾部的总占用上界。它与宿主余量都有效时，取“窗口减上界”和宿主余量中较小的值，只扣一次保护余量。已有可靠宿主余量且未另设效率上限时，无需补造估算。传入的上界不合法或低于已核用量时，先补依据或重估。[计算示例](../research/evaluations/continuity-3325.md#combined-budget-3325)
- `nextWorkTokens` 计到下个安全停点的工作量。另有可预见的输入时，可用 `anticipatedInputTokens` 单列增量，例如用户准备补的一份长表。已计入工作量的部分不重复预留。省略只表示没有单列，无法预测时缩短工作段、提早保存。
- 先保留交接、核验接管、失败恢复和安全余量。若工作与预计输入恰好用尽或超过剩下的空间，提前准备交接。连保留部分都已受威胁时，先保护恢复依据。软预算不能扩大宿主硬上限。

<a id="receipt-room-3325"></a>

**没有调用工具时也要留余量。** Codex 的普通主会话在一次输入达到 64 KiB、普通输入累计首次跨过 64 KiB 及以后每四倍刻度时，随回执提醒核对窗口。紧接的一条普通短更正也在范围内。重放不占这次机会，历史恢复依据不屏蔽后续新输入。按 UTF-8 原文字节计提醒间隔。实际判断要看当前窗口和用量，用量已覆盖的输入不再追加。完整回执与提醒合计超过 16,000 字节时，省略提醒。回执自身超限仍按原规则报错。提示不包含用户正文，不启动会话。暂停中的检查点、隔离、重放和子代理仍按各自入口处理。

追加输入可能仍在同一回合。开发版看到所属输入事件就让旧估算失效。按实际收到的更正重估，已进入用量报告的部分不要再计入尾部或下一次预留。新报告、完整输入或权限缺失时，保留未知，仅推进有独立依据的事项。宿主在通知前拒收、截断或压缩时，只能从能核实的原件恢复。估算工具无法预知或拦截用户输入，也不授予创建接班者或释放原端的权限。

已核验的附件可以更新检查点的回执代际，同时保留早先的原生输入条目。下一个普通回合续绑时，运行时可用相邻原始 Hook 定位，再核对旧前缀、附件范围、回合边界及当前原文。原生 App Server 直接开启相邻普通回合时，须从原件核对相同的执行设置和权限字段。遇到尚未核清的权限变化、前缀变化或额外回合时，保留原合同和未确认效果。

`includeNativeInputs:true` 的证据摘要过大时，`nativeInputEvidence.details` 为 `omitted-bounded-result`，保留真实来源、完整性和恢复标志，并给出各列表的 `counts`；列表和对账 cursor 被省略，不表示空输入或已读完。按其 `detailRead` 使用可用、兼容的现有 helper 执行只读 `status` 请求，保持相同的宿主环境和状态存储选择。核对返回的 storage、epoch、revision 及原生来源/宿主，再读取完整证据与需要的源部件；任何变化或不可用仍待核。只有取得并审查完整来源后，才使用其新鲜 cursor 对账。回退不安装组件、不改共享配置、不写状态，也不授予新的权限；helper 路径不可用时保留未决并寻找已获授权的兼容入口。

首次保存检查点前，根任务也能凭匹配的原始输入回执恢复长会话明细。按返回的 `detailRead.request` 原样读取。此时恢复请求的 `expectedRevision` 为 0，`checkpointSha256` 明示为 `null`。缺字段、改摘要或换了游标都要停止，不能为了读取明细临时绑定一份空任务。

普通读取后的对账使用 `nativeInputEvidence.state === "observed"` 及完整的返回游标。`unknown` 同时返回空 `pendingInputs` 时保留未决，并暂停依赖该输入的动作。同轮长输入 `bind` 还可返回下文的绑定审阅游标。有限重读仅兼容已核的同身份非控制追加。用量和命令输出只供核对。

已绑定任务以当前收据与匹配修订发起原生 `bind` 时，初核与提交前复核分别可对原锚快照重读一次。每次最多读取锚点起 32 MiB 和 64 KiB 文件头。普通只读重试沿用原累计预算。重读须逐字节核对原已读范围，遇到新输入、控制记录或再次漂移须保留待核状态。

`needsNativeReplay=true` 表示检查点的输入基准尚不能用于绑定或续轮，不单独证明本轮正文漏收。先区分 `inputReceipt.present`、`failureWatermarkScopes` 和 `inputSource`，再将捕获文本与实际当前任务的原生输入、身份及轮次核对。完整捕获可以与 `quarantined-native-input` 同时存在；这既不是恢复成功，也不是输入必然缺失。

未能确定会话归属的工作区故障标记会影响同工作区尚未确认该标记的会话。旧标记只含 generation 时，文件时间不能补出原事件、原会话或丢失内容。不得因新会话、标记较旧或当前正文完整便删除共享标记、设置自动过期或宣称旧责任已恢复。

`SessionStart(source=startup)` 也不单独证明此前没有输入。已核官方 `rust-v0.161.0` 在部分启动错误路径先运行 UserPromptSubmit，再于后续正常轮次消费待执行的 startup；若先前输入传输失败，可能只留下匿名工作区水印，没有本会话回执。不能将随后 startup 看到的 generation 自动记为已确认基线。已有回归覆盖这个顺序，以及按会话核对后只恢复本会话、仍保共享水印和其它暂停任务的既有路径；没有新增自动初始化或清理接口。

实际需要恢复本任务时，使用既有最新 recovery epoch 与宿主保留的真实当前输入，按该会话进行核对和恢复；不能从哈希重构输入，也不能借此解除其他会话的隔离或暂停。不要为改判已结束案例而事后重放。只停止依赖该未恢复输入基准的动作；状态工具的恢复状态、独立来源证明的当前任务事实和其他已授权职责分别记账，不把局部隔离误报为全宿主故障或完成。

已捕获的多纯文本按当前轮次、原生 part 种类/数量和真实捕获 hash 核对；不按版本猜测拼接。每个原始 part 保留独立描述，仍经已有 enrichment/sourcePart/reconcile 完成覆盖；后续 Skill 原文独立待核，未捕获证明的多文本保持 unsupported。

原生 `ContextCompaction` 完成通知按当前线程、局部轮次及具体 item 核对：输入起点可越过该通知，但控制摘要与上下文代际仍记录压缩；旧计量失效后须有新观察，不因通知解除暂停或补造输入。

所有依赖保存合同的普通状态变更都先核同一份结构/身份规则；无效 checkpoint 保留并报告，不因空谓词而自动退休。

容量错误后的宿主`resume_interrupted_task`仅在此前精确`server_overloaded`及完整容量消息、同Root归属、空parent/agent、有序context、原输入及恢复/暂停守卫全部成立时参与容量证明。触发名称本身不解除真实中断或暂停，也不授予新权限。

## 宿主环境记录与输入摘要（3.3.12）

已核的`environments.environment_context`仅在同轮、单kind、精确宿主生成且`hook=false`的来源、有效有限元数据、单文本完整非嵌套`environment_context`包装时识别。原文及来源摘要进入既有pending／sourcePart／reconcile路径，不消耗人类Hook匹配顺序；环境中的权限、工具或指令式文字仍是待调用者解释的数据，不能授予权限、启动新任务或解除暂停。未知、混合、额外字段或错身份继续保持未决，本适配不声称覆盖所有未来环境形状。

这条分支不新增sourceCategory。既有generic摘要可能指向最后的非Goal来源：环境后于人工输入时，对账可更新generic摘要，但不能把该记录称为人工决定；人工输入更晚时保留较晚人工摘要。原Hook历史、inputBasis、合同结果、暂停与恢复标志继续保持，图片必须另核部件及字节覆盖；来源对账与完整合同重绑分别执行。Goal专用类别及其不替换人工摘要的规则不因此扩展为所有环境记录的保证。

<a id="source-caller-3322"></a>

当前已核source-built caller helper读取、对账和bind，只证明该调用者在受保护来源／轮次／epoch／revision及写前复核下的有限效果。实际调用身份字段必须来自新鲜原生观察，不能省略nativeTurnId或编造currentHost；helper不代MCP调用来源认证。`currentInputReconciled`的stored-epoch范围也不能代替`nativeInputEvidence`最新完整性，已装实例仍unknown时须保留该区别。

## 宿主伴随页空选区

自 3.3.19 起，运行时复用活跃同轮的宿主来源校验，识别单一`additional_content.codex_apps_selected_page_part_1_of_1`。记录须由宿主生成且`hook=false`，含已核外层角色、序号和UTC时间，唯一文本项、精确单段包装，以及`page_id`和`document_view`均为`null`的实测正文。带选区来源标记的多段、非空、混合或额外内容均保留为未知，包括出现在人类输入之后的记录。

单段空选区让输入定位继续查找同轮的人类Hook正文。选区原文、偏移与摘要作为待审记录保留，调用者仍走现有来源回读和显式对账。已核空选区保留既有的人类消息配对依据。暂停、旧游标和已核对前缀继续受原守卫保护。

## 已有输入依据下的原生 App 消息续轮

**只改了时间，原来的分工去哪找？** 先在接收对话中查原委派与后来的更正。能直接核对文字任务时，用稿件、计算结果或确实需要暂停的理由验证接续。无需建立项目或拿一次工具调用充当成果。

**输入末页之后又来了委派。** `read_task_input` 在读完普通输入后若发现末条回合与本次调用不同，结果有空间时会附 `controlCheck`。有待核实的来信时，在获准范围内按其 `name` 和 `arguments` 查询。普通重试也可能切换回合。不能据提示认定有来信，也不能因没有提示就断定来信不存在。已经核过的原件无需重读。

已有真人输入回执时，用当前实际目录调用 `inspect_task_state`，带上 `includeNativeInputs: true`。在返回的 `nativeInputEvidence.controls` 中按原顺序找 `type: "app-delegation"`。核对接收回合 `turnId`、消息 `itemId` 及声明的来源线程 `declaredSourceThreadId`。调用 `read_task_input` 时沿用目录和 `expectedReceiptEpoch`，在 `sourcePart` 传入这次的 `evidenceCursor`、该条的 `recordOffset` 和 `recordSha256`，以及 `partIndex: 0`。按返回的下一页读完本条正文。摘要不含正文，读取不带出发送方历史。

这个列表只覆盖当前证据范围里能核实来源的收件记录。遇到最初建会话的委派、早于读取起点的消息或尚无真人回执时，在获准查看的接收线程用宿主活动查询，按回合、条目翻页。找到 `codex_app` 的入站原件，核消息编号和截断标记。无法核对的内容只阻止依赖它的动作。不得要求用户发一句话来制造回执。声明的来源、实际授权、仍在生效的暂停以及写权都要另核。

正常完成后的 `app_tool_send_message` 轮次与容量重试不同。已有可核输入依据时，适配器联合核对原生启动归属、接收 turn/context/cwd/model，以及同轮 `codex_app/send_message_to_thread` 入站记录。发送方 root 可以不同于接收 turn；各轮完成事件必须保持其实际归属。仅有触发名称、XML 文本或普通 stdout 均不足以建立关联。带 `call_id` 的本地调用结果不能充当入站委派证明。

该关联保留原输入 anchor、回执和人类文本 hash，不把工具正文转换为 `UserPromptSubmit` 或新的授权。原暂停、恢复隔离、权限、来源字节及提交前复核仍适用；调用者须核对消息的真实职责、已发生效果和必要授权。连续工具轮次及与合法容量重试的混合链均需完整有序证明，容量边的原错误与归属约束不变。

已识别的入站任务记录进入控制摘要。使用旧 cursor 协调、提交或进行来源一致性重读时，迟到的任务记录不能作为普通工具输出自动放行。它们仍不进入人类输入记录列表；`latestNativeInputsComplete`、执行关联、授权与业务完成分别判断。

无既有回执、输入 basis 或可信原生来源定位的工具冷启动不由此分支解决。不能伪造用户输入、移动旧 anchor 或清除失败水印来补齐它；独立核实真实指令后已获授权的只读工作，与依赖绑定的写入分别处置。

## Goal 运行时上下文与自动续轮

3.3.5适配已观察的`goal.internal_context`来源形状：同轮次、单文本/单kind、完整`source="goal"`包装及明确由宿主生成且非Hook的来源。仅文本相似、错误身份、缺失或混合形状不进入该分支；真实用户的`user.goal`、`user.goal.omitted`也不能据此当作内部背景跳过。会话格式不是上游稳定接口，本适配不声称覆盖所有Goal、模型变化或未知启动路径。

Goal记录完整进入来源顺序、原字节摘要和pending列表，标为`sourceCategory=goal-runtime-context`、`controlDisposition=requires-review`；不消耗人类Hook匹配顺序，不替换最新用户输入摘要。显式reconcile保存这些来源说明，输入分页可读回。`requires-review`表示调用者的解释责任，不是新的暂停状态、已理解证明或自动解除条件。继续、预算停止和目标更新共用同一kind，必须读取实际内容与已有用户决定；对账不授予新权限，不能忽略已知预算停止或真实暂停。

自动Goal续轮另核原执行正常完成、`turn_trigger=goal`、parent/root关系、上下文与当前调用身份。与人工续轮组合时，复用同一来源快照中的更短前驱证明；临时已证明执行只作内部参数，不新增回执权限。连续Goal链和递归均有界，未知控制、缺失结束、错身份、倒序或漂移继续拒绝；保留原capacity/App/human校验、暂停和恢复要求。本结论仅证明原生执行关联，不证明历史/当前权限不变或完整恢复，不从settings、world-state或compaction快照导入授权。成功后仍须新epoch下审查完整合同并显式bind。Goal状态、计量和派发由宿主管理，Accord不注册Stop续轮或另建Goal控制器。

对已观察的晚到首次人类输入，候选在输入起点定位和Goal执行链中复用同身份记录校验；限定用量、完成投影、压缩及宿主快照等已证形状，原始记录继续受来源游标约束。起点定位不凭显示UserMessage代替未覆盖用户输入，不扩全局追加白名单或读取窗口。来源定位成功只说明限定来源段可核，不产生新权限、Goal派发或恢复资格；执行关联、对账及完整合同重绑仍分别核验。

3.3.6另识别官方可能产生的新根Goal：正常结束后，`task_started`的turn/root均为新的轮次、trigger为goal、parent及initiating为空；随后真实context须显式匹配root、model与cwd，可信Goal正文仍不可缺失。原子边界、时序和已知执行/root身份防重用继续成立，与原child路径共用visited及64边上限。返回`native-root-goal-execution-continuation`只证明同线程新根执行关联，不证明旧父子关系或相同Goal数据库ID；目标、预算和权限仍由完整原文与用户决定核对。

## 用户目标变更与状态观察（3.3.7修复候选）

在已核官方来源形状内，`user.goal`与`user.goal.omitted`作为独立`user-goal-control`保存，不能当环境背景或普通人工输入跳过。指令可更换目标、改变状态或清除目标；原注入上下文、物理顺序、保留输入顺序、完整文本及摘要各自保留。目标JSON正文在宿主700字节界限内完整保留；`omitted`明确表示正文不可由该指令取得，不从相邻状态快照补造用户决定。身份、局部producer字段、类型、时间及文本编码不符时保持未决，`auto-compact`前缀本身不证明身份。

独立的`thread_goal_updated`标为`goal-state-observation`，原JSON行可通过`sourcePart`的`control-json`文本页完整读取。它可能来自自动计量、预算或其它状态变化，不能单独证明用户意图，也不与相邻指令推定一一关联。未核实的清除通知不会被虚构成同名rollout事件。

两类记录均进入变化信号与显式审阅；即使只有控制变化，也须先对账，再按当前条件审查完整合同。后到记录使旧游标失效；控制不消耗人类Hook匹配、不替换最新人工输入摘要，也不充当Goal执行启动或人工续轮的证明。`active`不会自动解除本地暂停或恢复隔离，`complete`不会代替任务验收，清除不等于删除历史证据。对账保留相应文字或原JSON，仍受本机回执容量与生命周期边界约束。本段描述开发候选；当前正式发行及实际采用见[接续](operations/CONTINUATION.md#目标与当前写者)。

## 宿主推理设置控制

3.3.6起支持已核来源形状的`response_item.configuration_update`：外层metadata要求`client_authored=false`及`harness_authored_configuration=true`，payload仅type/reasoning，reasoning仅effort。effort按官方可含custom的字符串语义保留原值，并受200个UTF-16代码单元的本地读取界限约束；观察到值不证明当前模型支持该值，也不代表Agent已经理解或批准其影响。空白、控制字符、错类型、超界值、额外控制字段、缺失或伪造外层来源保持未决。

[3.3.17](operations/PLAN-v3.3.md#release-3.3.17-closeout) 接纳 metadata 中可选的 `history_sequence` 与 `sampled_through_sequence`，3.3.16 采用原二键白名单。[已核 producer](https://github.com/openai/codex/blob/b8cbdbfeff72869e5d715480572aad24f739aa65/codex-rs/history/src/lib.rs#L69) 省略不存在的 `Option<u64>` 字段；本地 JSON 读取仅接纳 0 至 `Number.MAX_SAFE_INTEGER` 的精确整数，显式 null、布尔、负数、小数、字符串及超出精确表示范围的数保持未决。未知 metadata 键继续拒绝。两个序号仅随原记录进入摘要，物理顺序、时间、来源身份和恢复关系仍按各自证据核验；仅序号变化也使旧游标失效。

开发版 r176 接纳桌面实际记录中的可选 `model_search_state: "unused"`。该记录随宿主控制进入原始摘要，沿同一来源、时间和顺序核对。其他值保持未决。联网权限和实际搜索仍由各自的宿主动作证明。[桌面续办实测](operations/PLAN-v3.3.md#r176-work)

原记录进入完整控制signals，返回独立`controls`观察：sourceRef、recordOffset、recordSha256、当前来源上下文关联的turnId、reasoningEffort及非人类/非权限说明。turnId不是该记录自带身份。设置不进入人类输入序列或替换输入摘要；后到或改写设置使旧cursor失效。响应过大时省略controls详情并给出数量及既有只读helper入口，不能把省略当无设置。调用者仍须理解实际设置及Goal/预算，保留暂停、恢复和权限；对账与绑定依旧分别执行。

## 宿主工具目录增量

3.3.6阶段识别`world_state`中payload仅含full/state、full为false、state仅含tools的已核合并补丁。tools可为动态namespace到string/null的对象，或整体null；null表示相应删除，缺字段不表示其它宿主状态清空。描述是数据，当前producer的250字符展示策略不作为协议封闭上限；错误值类型、额外控制或未知混合section保持未决。

完整记录加入signals和独立controls，保留sourceRef、offset、摘要、所属来源上下文及tools段标识；后到变更使旧cursor失效，不进入全局benign追加规则或人类输入序列。无需另建工具状态镜像；这不证明目录已完整恢复、工具已可调用或取得新权限。有界结果沿已有controls数量与只读回读入口处理。

3.3.8将同一分类器贯通输入定位、晚到输入、执行关联与最终扫描，识别已核`skills`、`cloud_skills`、`host_skills`目录的递归局部字段，并允许与已支持的tools/environments组合。目录条目身份、fingerprint/shown、roots、usage和allocation分别按固定producer类型核验；路径字符串不会触发文件读取。未知目录schema、额外model/permissions段仍拒绝，不能把一般合并补丁语义当作所有形状的兼容保证。

完整`world_state`快照的原始offset/digest也计入变化信号；这不新增对其权限或内容的资格判断。已有持久retained/recovered游标仅在来源身份和原前缀字节逐项匹配时，可接受该精确前缀按旧算法或新算法重算的信号摘要。当前调用传入的expectedCursor只认完整新信号；后到完整快照、目录或输入仍使其失效，须重新观察、审阅并显式对账。只读兼容不会重写旧回执，也不自动解除暂停或完成任务。

## 普通用户新轮次的模型切换

开发版 r193 支持桌面在普通用户新轮次开始后、首个 `turn_context` 之前发出的特定 `world_state` 增量。旧根轮次须已正常结束，新根须有同一线程的模型设置、`composer` 启动记录和宿主生成的两条指导记录。读取器核对旧版模型增量和带工具目录的新版增量，并将已出现的模型名与紧随其后的新上下文对齐。若开跑前依次应用多份设置，逐条核对其中的模型和推理强度，新轮上下文须匹配最后一份设置。工作区、轮次、模式、权限字段、记录顺序与时间仍按各自来源核对。

读取器在新轮的 `controls` 中返回 `composer-model-transition`、原始记录偏移与摘要。实际用户输入另按 Hook 和原生消息核验。完整记录进入游标校验，过期游标或矛盾身份仍须重新核实。其它起轮方式、工具权限、暂停及未决效果继续按各自来源判定。

3.3.20 也能识别模型名称不变时的说明刷新。上轮正常结束后，读取器核对同一聊天的设置、新轮启动记录及输入回执。宿主生成的 `model.instructions` 后须紧接仅含说明摘要和云端技能额度的 `world_state` 增量，再接同一轮、同一工作区且权限一致的 `turn_context`。这次刷新记入新轮的 `controls`，分类为 `directories`。它不增加用户输入，也不授予权限。中途插入关闭事件、记录错位或权限不一致时，读取器保留原检查点，等待核对。

## 同一轮中的工作区指引刷新

**3.3.21 同回合工作区指引刷新。** Codex 在同一轮内重新加载 `AGENTS.md` 时，可能用用户角色传送工作区指引。读取器只在已核实本轮输入回执后识别这种刷新。它核对宿主来源、工作区和轮次，要求 `agents_md.instructions` 与紧随其后的 `world_state` 增量中 `state.agents_md.text` 的正文一致，并检查顺序和时间。宿主可以省略 `model_search_state`。正文相似的普通用户消息仍按用户输入核对。

刷新记录连同原始位置进入 `controls`，供接续方复核。中断恢复、容量重试、线程消息和 Goal 续作时，已核实的刷新仍是宿主记录。它不增加用户输入，也不改变写权、暂停或未决操作。后续用户输入须单独匹配 Hook 回执。轮次矛盾、时间缺失或早于刷新时，保留原检查点等待核对。

3.3.20 可能拒读包含这类刷新的新检查点。若需兼容旧版，请保留原检查点和输入回执，在隔离副本上验证新旧读取结果，再决定是否切换。

## 线程间消息之后的首次用户输入

开始交接前先核接班方是否已有可信输入依据、是否需要首次绑定。若接班方只有转发消息，可以在已获准范围内查证原件、分工和未决事项。需要首次绑定才能执行的动作继续由原端保全，优先在原任务内恢复，或使用确实支持该动作且已获准的移交路径。不要为了生成回执而让用户再发一句。仅有启动标签、缺少对应消息或完成记录都不能建立输入来源。

桌面收到另一条线程发来的消息后，用户可能在同一轮稍后输入。读取器核对宿主的 `app_tool_send_message` 启动记录，将每条线程消息与同一会话、轮次中紧随其后的完成事件配对，再按输入 Hook 回执匹配用户消息。发送方附带的文字只属于通信记录。仅有通信记录时，首次绑定仍需等待真实用户输入。

保留游标从轮次上下文开始。再次读取时，读取器会重核已验证前缀的摘要、消息归属及配对关系。首次搜索仍使用原有 16 MiB 上限。

如果首次绑定前又收到插话，先对账也可以保留这次读到的开头依据。`nativeInputReconciliation.originOpening` 将它与原始输入、对账前的回执和本次游标一起校验。再次对账时重读相邻记录，首次绑定时转入检查点。旧回执只有游标时，不用后来出现的设置补造早期依据。

容量核对时，用户消息的开始事件可能先于委派回合的上下文到达，完成事件也可能夹在别的上下文中。先按会话和回合保留条目标识，待本回合上下文给出根回合再按原顺序核对。其他根回合的同号完成事件不能解除在途状态。同一回合的根发生冲突时保留未知。容量可读时仍需单独核实输入来源。若初查已读不到原权限且没有留存依据，不能凭剩余容量补认来源。

3.3.25 开发版兼容完成事件省略 `kind` 或明确标为 `delegation`。若真人输入后宿主压缩了同一委派轮次，先查原权限和相邻的设置、启动记录。按原回合与根回合分别核对归属，并逐项比对压缩前最后一条用量、完整环境、上下文、设置、用量报告和完成事件。压缩响应编号单独核对。缺证或错配时保留恢复来源。

此路径可在 `originOpening` 中保留 `delegationPermissionsSha256`，仅供同一来源重读时比较权限。旧读取器可能拒读带此字段的检查点。升级或回退前保留原件，在隔离副本核回。这个摘要不授予权限，不能放行重启、变更写者或恢复容量估算。

## 宿主已批准命令前缀目录

自 3.3.19 起，运行时在活跃同轮已匹配人类Hook输入之后，识别记录序号及UTC时间有效、`full=false`且只有`state.permissions.approved_command_prefixes`的已观察形状。列表、每项参数数组和参数字符串均非空。目录的时间顺序须与人类输入、后续结束及新轮边界相符。后续普通人类输入须有可核UTC时间且不早于该目录，同一时间有效；已匹配Hook和待显式对账的来源记录均适用。额外权限字段、混合段、其他控制和无法核实身份或时序的记录仍保留为未知。

记录的偏移和摘要进入原有游标和`controls`，标记为`host-approved-prefix-directory-requires-review`。身份复查按原记录和轮次验证已匹配的人类Hook。前缀值留在宿主来源，调用者仍需核对相关动作的当前实际权限和用户授权。后到增量使旧游标失效。输入定位、执行归属、暂停和并发读取继续由原有保护负责。

## bind：每次完整绑定当前合同

五字段每次必填且不默认继承：`result` 是当前受托、待实现的完整目标及范围；`inputs` 是完整受保护输入列表（无保护输入时 `[]` 合法）；`outputs` 是完整非空输出谓词列表；`nextAction` 是具体下一动作；`canContinue` 兼容保留为当前安全且已授权工作是否仍可进行的判断记录，不触发新回合或执行。输入与输出合计最多 100 项；path-only 输出仅检查文件，精确要求用 sha256 或 JSON Pointer 值谓词表达。[绑定字段](../plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs#L91-L100)、[绑定校验](../plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs#L670-L705)。

`result` 跨工作段保留总体目标；阶段成果、版本和 CI 进度放在 `nextAction`、必要的 `unresolved` 及有来源的结果记录中。必要重绑或恢复时核对这些字段是否仍服务同一目标；局部工序完成或局部等待只影响其依赖，不替代完整目标，也不阻断独立可做工作。目标确因实际用户决定或已授权范围变化而改变时，核实依据和影响后修订；文字变化本身既不证明也不否定授权。运行时只保存正文，不判断目标语义。

以下模板只生成 MCP tools/call 的 params，不连接、不调用工具、不自动判断 permission。`latest` 必须是真实最新 inspect 结果的 structuredContent（或宿主规范化结果中已解析的同一对象）；所有文字、路径、布尔判断由接入者按当前任务证据填入。准备参数后若输入或状态变化，重新 inspect 并审查。禁止用本指南里的占位名称当任务事实。

```js
function bindParams(latest, absoluteWorkspace, reviewedContract) {
  const snapshot = latest.checkpoint.snapshot;
  return {name: "manage_task_state", arguments: {
    cwd: absoluteWorkspace, action: "bind",
    epoch: snapshot.epoch, expectedRevision: snapshot.revision,
    result: reviewedContract.result,
    inputs: reviewedContract.inputs,
    outputs: reviewedContract.outputs,
    nextAction: reviewedContract.nextAction,
    canContinue: reviewedContract.canContinue
  }};
}
```

`reviewedContract` 必须含已审查的全部五字段：inputs 是完整相对路径列表（确认无保护输入才填 []），outputs 是完整非空谓词列表。模板逐项选取字段；既有变更所需的可选修订字段按下文实际审核后添加到 arguments。既有绑定重新提交仍需五字段。`canContinue: false` 适用于等待必要用户观察、决定、授权或外部条件；未完成项目或 mode=active 不足以支持 true。false 不表示完成、取消或用户 pause，也不阻止后续用户输入。[可行性记录语义](../plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs)。

保存合同的 `checkpoint.inputs` 含 `{path, observed}` 指纹对象；重绑参数 `inputs` 则只接受相对路径字符串。核对保护和变更处置后取各项 path，不直接把保存的对象列表作为参数，也不省略已有保护。首次绑定的 snapshot 可为 mode=unbound、revision=0、checkpoint=null；仍须有真实输入及可用恢复标志，再提交完整的新合同。

修订输出谓词需 `revisionReason`；变更或移除旧输入需每个受影响输入的 `inputRevisions: [{path, observed, reason}]`，observed 精确匹配当前 inspection.inputs[].current 指纹；不存在文件为 `{present:false}`，存在文件为 `{present:true, sha256}`。初始绑定或新增保护不需此处分；额外/重复处分会失败。核对实际用户决定和受影响范围，再提交完整合同。[输入修订](../runtime/task-checkpoint.cjs)、[合同修订](../runtime/task-checkpoint.cjs)。

<a id="retained-unresolved"></a>

解除暂停和改动约定是两个决定。获准恢复时，用 `resumeReason` 说明授权依据。
若同时删除或改写原未决项，或变更输出检查，另填 `revisionReason` 说明改动。
仅追加新事项无需为此提交修改理由。只改约定不会解除暂停。
从 dev.20 起，`manage_task_state` 的工具说明也列出了这两个字段的用途。[核稿实测](../research/evaluations/accord-toggle-v1.md#partial-choice-3321)

省略 `unresolved` 时继承旧未决条件，显式列表按受审决定替换它们。常规上限为 32 项。原生中断首次恢复保留旧未决和后来核到的中断效果。若结果超过 32 项，仍可在已完整复核并绑定的同一回执上通过 `bind` 提交原合同和有据减项。填 `revisionReason`，逐项保留未查清的效果。暂停和保护输入随合同保留。

回退 3.3.19 时，超过 32 项的检查点会被旧版拒读。减到 32 项及以下后，分别核实旧版检查点读取与实际续绑。长转录仍受旧版 32 MiB 读取上限约束。任何未决均阻止 `verified-local` 和成功退役。已暂停的任务在实际获得恢复授权时才可用 `resumeReason` 解除。输入丢失或恢复隔离须沿相应的原生恢复路径核对。[未决与恢复规则](../runtime/task-checkpoint.cjs)

3.3.20 接受明确的受保护输入修订后，在成功绑定回执提供
`observation.reviewAffectedWork`。同一活跃目标的 `nextAction` 与未决项集合同时变化时，
也会提示复核。精简成功回执保留该提示。查看输入修订、应用图相关输出和具体谓词，
核对哪些结果实际受影响并按授权修正。暂停和未知效果依原状态处理。

<a id="checkpoint-control-review"></a>

从 `3.3.21-dev.5` 起，同一转录文件的普通或长输入 `bind` 成功后，若能连续核对上次检查点以来的记录，`observation.reviewAffectedWork` 还会提示新增的工作区指引、环境日期和命令前缀清单。每类给出数量和首条来源的定位与摘要，保留已有提示，省略命令和指引正文。用 `inspect_task_state` 搭配 `includeNativeInputs: true` 核对各条来源，再判断哪些工作受影响。

同一段记录再次绑定时不重复提示。换文件或缺少可比游标时，不按字节位置推断新增记录。暂停也可能推进游标，没有提示不能证明历史已审完。清单本身不授予执行权限，暂停、未决效果和写权按原条件处理。

<a id="native-input-reconciliation"></a>

## reconcile-input：审查来源后对账并重绑

当返回 `native-input-reconciliation-required` 时，以同一工作区调用 `inspect_task_state` 并传 `includeNativeInputs: true`。核对实际 root/turn、宿主、输入依据、待处理记录、来源及覆盖；按需读取原始内容并审查用户意图和授权。没有可信来源、可用 cursor 或受支持内容时保持未决。上文超长回退须先取得完整证据，不把省略列表当空值。

3.3.20 在原生来源可核时，会用已绑定合同的历史锚点核对同一任务的多轮输入。停用或重装期间漏收的消息可能因此出现在 `pendingInputs`。用原件对账后重新核对原合同。对账本身不解除暂停或丢弃未决效果。跨普通轮次完整核验并成功绑定后，运行时可在检查点保存下一轮用的锚点。同轮核验仍沿用当时的锚点。锚点或字节覆盖无法核验时，保留未决并沿原恢复路径处理。[重装实测](operations/PLAN-v3.3.md#r182-work) · [跨轮核验](operations/PLAN-v3.3.md#r183-work)

在 3.3.20 中，对已有合同和有效输入回执，`bind` 可在 15 秒内从原始锚点流式核验最多 96 MiB，请求可取消。[开发版对已绑定长回合的处理](#active-growth-3321)。首次恢复保留原目标、输入、输出、`canContinue`、暂停及既有未决项。回执已绑定后，可按[未决处置条件](#retained-unresolved)另行提交有据减项。运行时逐次核对回合衔接、模型、权限和输入回执。若宿主重新载入工作区指引，保留两处原件以供核其影响。缺少可核的衔接时，检查点保留原修订。[主线程九回合的读取记录](operations/PLAN-v3.3.md#r227-input-recovery)

同一回合的 `bind` 返回 `native-input-content-coverage-unknown` 时，先查看完整响应。仅凭这个原因无法判断能否补读，也无法断定附件超限。

- **有审阅定位。** 从 `structuredContent.nativeInputEvidence` 取 `cursor` 和 `enrichments`。仅审阅返回的来源范围。沿用同一 `expectedReceiptEpoch`，按各页游标及原始记录定位逐项读 `sourcePart`。如有下一页，把首个 `next` 原样传给 `read_task_input` 的 `reviewPage`，之后沿用 `structuredContent.input.mediaReview.next`。核完原件后用审阅游标调用 `reconcile-input`，再按新 epoch 复查当前输入和原合同并重绑。
- **没有可用定位。** 核对来源、格式和[每条消息的附件总量](#png-budget)。覆盖不明时保留原检查点、暂停和未明效果，停住依赖该输入的动作。条件未变时不重复绑定。

r213 也能从已绑定的长检查点恢复紧邻的下一次普通根回合。如果原生记录能证明前一回合结束、同模型的新回合启动及其工作目录，读取器可沿原锚点核对新输入。新回合内出现压缩时，还须核对恢复前后的权限、线程设置和压缩完成记录。消息标记属于另一回合、原记录缺失或附件尚待审阅时，应保留相应的未决状态。[实测与已知边界](operations/PLAN-v3.3.md#current-work)

r228 也能识别已核对的午夜日期更新和桌面客户端更新中断。旧回合缺少完成记录时，需由同一原生记录中的连续序号、原设置、更新事件、宿主通知和新输入回执共同定位两端。成功绑定后，检查点的 `unresolved` 会保留旧回合的来源区间及待核调用，后续普通绑定沿用该项。只在核清具体目标后处置对应效果。若记录不全或无法保存新增的未决项，维持原检查点。[读取与绑定实测](operations/PLAN-v3.3.md#r227-input-recovery)

<a id="active-growth-3321"></a>

**3.3.21-dev.15 同一文件的长回合。** 先在原任务调用 `inspect_task_state(includeNativeInputs=true)`。回执与检查点相符时，仍要看 `nativeInputEvidence.latestInputReconciled` 和 `latestNativeInputsComplete`。只有前者为真，不能断定已经检查到当前输入的末尾。

对已绑定、可核对的原生输入，读取器从原起点复算已保存的摘要，再连续检查新增记录。每段最多 96 MiB，完整范围最多 256 MiB，仍受 15 秒和取消条件限制。超过第一段时，要有同一回合的完整压缩记录，逐项核对模型、权限、设置、顺序和完成时间。读取器保留前段未结的工具调用，不从压缩后的摘要推断操作结果。

进入紧邻的普通新回合后，按原任务约定提交 `bind`。只有旧回合已结束、新输入能独立定位且新范围不超过 96 MiB，才可把起点移到新回合。持久模式下区分首次启用和刷新时限。新回合若被中断，按回执复核恢复过程。图片仍需逐项读取和对账。对同一超长回合的只读复核不会移动起点。缺少切点或仍超限时保留上次检查点、暂停、未决事项及原写权，不重复提交相同请求。

<a id="persistent-reader-3323"></a>

**两轮都说过同一句话。** 保存前要把输入所属的会话、回合和原始消息对上。新版记录有开场设置却缺启动、旧轮未正常结束又无恢复依据，或输入标明其他回合时，保留原检查点，等原件能核清后再继续。没有目录通知也要核。旧格式可以只留上下文，已写明的归属仍须一致。自动推进中收到的补充、容量不足后的重试和中断后的接续，分别按相应的记录核对。迟到的命令报告仍归原轮。

**同一轮里资料重复出现。** 逐项核对输入的类型、来源和保留副本。开场记录分开报告模式时，合看设置与启动记录。技能或工具通知要与本轮相应的目录信息对得上。旧格式可以省略可选信息。子轮沿用父轮的根编号时，后来的记录省略编号也不能改换归属。见[输入来源](../research/evaluations/accord-toggle-v1.md#ownership-3323)。

由 Goal 发起的新根回合没有父轮。若接在上一轮之后，直接父轮可能是子轮。能看到与本次开场相邻的结束记录时，核对直接父轮和原来的根轮。缺少前驱记录时，不据此推定父轮就是根轮。

输入前可以紧邻重述一致的上下文。输入后再出现同一轮上下文，需要相应的宿主重建依据。带序号的普通回合要核对重建标记、完整状态、上下文、设置、用量和完成事件。核对权限时保留先前的依据。发现矛盾，即使暂时没有下一条输入，也不能据此保存。待核输入仍可显示，原检查点、暂停和未决事项继续保留。保存时若从紧邻的普通新回合开始定位，须用该回合自己的开场和设置核对重建。随新起点保留的权限摘要只供比较，不授予权限。若同一开场明确列出两份不一致的停用插件清单，先停止保存。开场过长，后续从新位置读不全时，保留原起点。完整核读并确认下一轮可独立核实后，才可前移起点。首次长续绑先保留原约定，核实保存后再单独提交更正。见[后续更正](../research/evaluations/accord-toggle-v1.md#next-correction-3323)与[开场和重建对照](../research/evaluations/accord-toggle-v1.md#opening-rebuild-3323)。

Codex 有一种[首轮开场](../research/evaluations/accord-toggle-v1.md#initial-directory-3323)会在完整目录里记录技能正文。0.156.0 实测样本没有逐项来源字段，0.179.0 样本则须核对每项来源。只有从文件开头读全记录，才能用同一轮的完整目录核对技能正文、无额外批准前缀的权限说明和本地环境。版本号本身不足以确认。若中间另有用户输入或声明互相矛盾，保留收据。正常退出时，未绑定任务、没有待核输入且两次核对都完整的这类收据可以清理。已绑定或中断的任务仍保留。

对于这种首轮开场，新保存的输入记录从会话文件开头起算。短读和长读都会核对通知及目录的原始字节，即使两者被同步替换也能发现。开场占用既有额度，可能更早转入长读或到达恢复上限。旧检查点仍按原来记录的范围核实。

**3.3.23 持久模式的开场刷新。** 32 MiB 常规范围内也要把开场通知、对应状态与当前回合核成一组。完整配对可以接续。技能和工具一起通知时，要同时核对两项目录。多条工具更新可对应一次目录变更。但两份技能通知不能共用同一份技能目录。单独的工具通知同样要核对所属回合。独立的 `additional_tools` 项本身没有回合编号，按开场次序和配套目录核对。旧轮结束前出现的工具项不据此移入新轮。两轮之间的非空开发者消息如已标出类型，须逐项对应正文。仅有时限通知、类型缺项或嵌套、错轮或截断时，保留未知。技能来源无法确定是哪类开场通知时，也要暂停依赖它的判断。新回合已经开始，旧回合又缺少结束记录，不能把新目录挂到旧回合。中断后有完整恢复依据时，按恢复记录核对归属。轮中更新与重启另按各自的证据核验。

旧轮模式只出现在启动记录时，可以复用已经读到的连续文件头。若启动记录落在文件头与起点之间的未读区，不能拿新轮设置补齐。此时保留原检查点与未明影响，按上文的长记录核对条件处理。常规读取、分段与总读取上限不变。

<a id="persistent-reader-3322"></a>

**3.3.22-dev.1 开发验证。** 桌面持久模式可能在回合设置和开始事件中报告协作模式，原始 `turn_context` 没有这一项。读取器只在用户正常发起回合、相邻记录能互证时采用这个模式。它核对会话、模型、推理强度、权限、序号和时间，保留原始上下文供重建比对。命令会话与 Skill 同时刷新时，还要对上时限通知和对应的目录变化。缺失、矛盾或多出的未识别字段都可能中止这条路径。

常规核验从起点读取最多 32 MiB。进入长读取后，即使尚未达到 96 MiB，紧邻的新回合满足上面的独立定位条件且权限基线可核时，也可以在续绑时前移起点。首次长续绑保留原约定和未决项。随后用原生入口再次核对输入完整性、上下文、暂停与成品，再按实际结果更新已解决的事项。读取器不会因前移起点自动消除未决项。只读查看不移动起点，保存也不转移写权。见[桌面原件与对照](../research/evaluations/accord-toggle-v1.md#persistent-reader-3322)。

<a id="persistent-restart-3322"></a>

**3.3.22-dev.2 开发验证。** 持久模式下，Codex 桌面可能在旧回合结束前退出，重开时只有 `resume_interrupted_task`，没有单独的中断通知。读取器从已核起点比对保存的前缀、设置、命令会话与工具目录，检查恢复顺序。若用户在权限上下文重建前已发来消息，须等原生完整记录能核实权限和指引后再确认。缺少必要记录或内容不符时，保留原检查点。不能补造中断通知，或把恢复消息算作新的用户许可。

- 先用 `inspect_task_state(includeNativeInputs=true)` 查到末尾。逐条核实原消息和收据，再查中断前操作的实际结果。即使所有调用都有回复，仍要在目标处核对写入、审批与资源占用。
- 长读取也可用 `pause` 保存暂停原因。使用当前收据和预期修订，提交前再次复核。暂停保留原核验起点，下一次续绑仍须检查其后的变化。
- 首次长续绑保留原约定。已绑定的同一收据覆盖超过 32 MiB 且任务仍可继续时，如需更新已核成品的 SHA-256，单独提交 `bind`，在 `revisionReason` 说明依据。保持原输入、输出顺序、路径、其他检查条件和未决项。输入须未变，新摘要必须匹配文件。不得同时处理新中断、替换输入或借此解除暂停。

**3.3.22-dev.3 · 重启后在原处续做。** 在一个真实桌面任务里，3.3.21 的首次续绑报告 `native-input-current-turn-conflict`，原修订未变。使用刚取得的原生调用观察，由工作区源码调用长读取接口，复核到 21 条记录且无待对账输入。第一次续绑保留 16 条未决和原来的 3 项输出检查，登记 3 份输入的变动，另存 3 条进展及 1 条待核中断。第二次另核原路径与文件内容，只刷新 3 份成果的摘要，20 条未决仍在。

已装实例能读回新修订和匹配的文件，但独立查询最新输入仍报 `native-input-control-unrecognized`。这证明[源码调用者](#source-caller-3322)能接续本例。旧实例能读存量检查点，不足以说明它能解读后来所有宿主记录。

<a id="continued-input-3322"></a>

**3.3.22-dev.5 · 重启后又收到补充。** 原始起点可能仍在被中断的回合。先核当前回合的输入回执与此前保存的完整区段，区分同一回合的补充和紧邻的新回合。核过图片后也要对上原始输入。只有证据完整才分段续核，仍适用每段 96 MiB、总计 256 MiB、15 秒和取消限制。

暂停保留原起点，不消费其后的输入。已有检查点若跨段，已核实的前段也可用于按原约定登记确实变化的输入，或按上面的条件单独更新成品摘要。两项不能合在一次提交。保留原暂停和未决影响，回读输入、成品和新修订。缺失回执、原件改变或超限时保留最后一次成功的检查点，查清原因后再继续。[本机失败与复核记录](../research/evaluations/accord-toggle-v1.md#continued-input-3322)。

**3.3.22-dev.7 · 补充跨过换轮。** 重启后收到的同轮补充尚未单独绑定，又进入紧邻的新回合时，从已核边界检查两边的每条输入。旧起点仍在被中断的回合时，还要核对封存记录与对应的 Hook 回执。不能把中间插入的陌生回合并入，也不能用换轮后的最后一条覆盖前面的补充。

若中断恢复使未决超过 32 项，按上面的 `bind` 条件单独减项。长记录可复用经验证的前段。在 `unresolved` 中列出保留项，用 `revisionReason` 说明核查依据，回读修订、剩余未决和暂停状态。未核清的影响继续保留。

**3.3.22 · 暂停时遇到附图。** 立即停下受影响的工作。若返回待核图像或写入结果未知，先查 `inspect_task_state`。按回执逐项核图并用 `reconcile-input` 对齐输入。仍处于活动状态时，用最新的 `epoch` 和 `expectedRevision` 重试 `pause`。回读确认已暂停后再续绑。已暂停就保留原状态。

核对迟到的命令报告时，按回合起止秒检查命令启动毫秒所在的秒，并检查记录顺序。结束事件可以晚写，写入时间不能延长原回合。报告到达时间也不能证明操作成功。

**3.3.22-dev.9 · 暂停后跨过多轮讨论。** 若旧轮最后一条补充尚未绑定，先从已核的原生回执逐条核对它和后续回合。每次换轮都要对上原始顺序、设置、权限和对应输入。同页换轮时，旧轮关闭后才到的命令完成记录，须能归回原线程和原回合，启动时间也须在该轮内。跨页时，若只能核实旧轮有过活动，保留该项未决。两种情况下都要单独核对业务效果。

只有末轮能独立定位时才前移起点。首次长续绑保留暂停。重新查看 `inspect_task_state`，确认回执、修订、原约定与未决项，再按用户已给出的条件决定是否通过 `resumeReason` 解除这一次暂停。条件尚未满足就保留暂停。遇到日期更新或再次中断，核对配套的宿主记录。缺失或相互矛盾时保留原检查点。见[跨轮实例](operations/ACCEPTANCE-v3.3.md#r309-3322)。

<a id="desktop-restart-3321"></a>

**3.3.21-dev.18 · 应用更新打断长任务。** 桌面应用可能自动恢复会话，却没有新的用户消息。agent 可用 `inspect_task_state(includeNativeInputs=true)` 核对。若返回 `native-input-update-review-required`，先按 `interruption` 的位置查清中断前做了什么。写过文件就核对成品，发起过远端操作就查询目标。仅凭工具回复无法确认结果。

此时保留原写者、暂停和未决项。读取器不提供可用于绑定的游标。宿主更新时限或列出已批准的命令前缀都不增加任务权限。等下一条正常消息到达，再核对原件与回执，按原约定续绑。核对失败时保留原件，继续处理与未知效果无关的工作。用户无需为了这项检查重发需求。

从 dev.19 起，用户也可以在自动恢复的回合里直接补充要求。完成上下文重建后，读取器逐条核对原消息、宿主完成记录和 Hook 回执。连续收到多条消息时，从第一条开始读，用最后一条确认当前输入。缺少配对记录时保留原检查点。即使续绑成功，agent 仍需按原暂停条件和权限核对中断前操作的实际结果。

<a id="restart-origin-3321"></a>

3.3.21 在首次续绑后仍核对同一重启回合的追加消息、宿主完成记录和 Hook。缺少配对、内容矛盾或权限变化时，保留原检查点与暂停。旧格式若缺少重启摘要，封存的重建完成记录只会触发更严格的核验。无法证明重启归属时，新增工具目录刷新仍可能中止续绑。正常结束后，下一回合按自己的来源核对。

**更新后继续同一回合。** 从 3.3.21-dev.21 起，如果保留的原页从重启后的上下文开始，读取器会核对回合归属、重启原因、权限、设置和完整重建记录。只有已经封存的原件能为旧检查点补足缺少的归属依据。新增的 `originPermissions.restartSha256` 只用于核对同一起点。连续续绑保留首次封存范围，增长段内核实的完整重建可以延长读取，单段上限仍为 96 MiB。

**回退前先试读。** 请 agent 在隔离副本里用目标版本核对完整输入、暂停和未决项并验证续绑。含上述新字段的检查点在 3.3.20、dev.19 和 dev.20 上都有无法续绑的实测。即使能看到“已暂停”，也要核实原消息。试读不通过时留在可恢复的版本，保留相配的检查点、回执和原页，不删字段，不覆盖新输入。

在恢复到兼容版本前，避免让旧版接收新输入。若已发生，保留失败标记，由 agent 核对最新回执与原消息，按受支持的入口补录和对账。在 dev.20 拒收新输入的隔离试验中，短记录能在新版完成对账，长记录补录后仍缺核对游标。遇到这种情况保留原暂停和未决项，只继续不依赖该输入的工作。不要重发已执行的操作。

**3.3.22 开发版 · 收到选择答复。** 先核原问题、实际答复者、所选项和适用范围。输入已接上只说明能继续核对。按 [App Server](https://developers.openai.com/codex/app-server/) 的约定，问答可能超时自动结束。来源不明时保留未决。恢复任务时分开核[本人发起、任务委托和工具许可](operations/ACCEPTANCE-v3.3.md#confirmation-3322)，沿用仍有效的授权，不重发已拒绝的操作。

<a id="turn-reply-3321"></a>

**3.3.21-dev.16 · 工作中途收到补充。** 同一回合里，用户可以继续发消息、确认选择或补图。用当前回执核对 `inspect_task_state` 返回的输入。即使内容完整，只要 `currentInputReconciled` 为假，检查点就还没接上这次补充。

如有图片，用同一回执的 `read_task_input` 读完各部分。核对原件后以本次游标调用 `reconcile-input`，再用返回的新回执、原修订号和原任务约定 `bind`。复查回执、内容覆盖、暂停和未决事项。用户无需为这几步重发消息。若先前回合结束前还有补充，原件须能证明归属、时间、顺序及关闭记录。换到新起点后，旧定位符不能用来重读起点之前的图片。

`originWindow` 随检查点保存，用于区分最后一个 Hook 和图片核对后生成的回执。首次封存的短范围保持固定。旧版可读的短图片检查点沿用 v1 格式。旧版可能读不完扩展后的范围，回退前保留匹配的检查点、回执和原件，必要时用兼容版本继续。不要删字段或用旧状态覆盖新消息。

<a id="same-file-renewal"></a>

**用旧封存段内的起点续绑。** 已有新回执、需调用 `renew-input-origin` 时，先核剩余范围。仅在已核实仍是同一原生文件时，用当前字节数减去旧证明的 `cursor.endOffset`。新增量**达到或超过 96 MiB** 时，跳过这次续绑。新起点必须严格早于旧封存末端，余段一定会超限。新增量较小仍需查证可用起点。仅凭超限错误无法推算新增量。保留原检查点、暂停、未决操作和写权。此计算只适用于在旧段内换起点。它不覆盖[已有证明的活跃回合](#active-growth-3321)或跨文件分页，也不能证明旧内容完整。

原锚至今超过 96 MiB、封存末端至今不足 96 MiB 时，可用当前回执 epoch 和检查点修订调用 `manage_task_state(action="renew-input-origin")`。读取器先从文件尾部按需核对当前原生根、模型及工作目录，最多取 16 MiB。它在同一文件快照上复核旧检查点已封存的范围，最多 96 MiB。旧段读取和重验各一次，加上独立的尾部观察与两次 64 KiB 文件头，单次最多读取 208 MiB 加 128 KiB 原生文件数据。当前根或独立起点无法核实时保留原修订。

成功后检查点修订加一，保留旧检查点摘要、暂停和未决效果。用新修订按原合同调用 `bind` 以核对当前输入。有图片时按需审阅并 `reconcile-input`，带回新收据继续绑定。文件分页后以已采纳的原件为准。已退役前缀的核验时点为首次事务，后续仍会检查当前有效封存、原件身份及长度。

遇到原生分页回退，且已分别核到被移出当前历史的单次中断输入和不同的当前输入时，状态返回 `nativeInputEvidence.rotationReview`。用其中两条 `inputIndex` 和同一 `expectedReceiptEpoch` 逐条调用 `read_task_input`。先理解两份原件对当前任务的影响，保留原授权、暂停和未决效果。随后按原合同调用 `bind`，将 `rotationReview.discardedInput.recordSha256` 作为 `reviewedDiscardedInputSha256` 传入。运行时在落盘前核对两份来源。先前输入、当前输入、权限状态和效果各自以其依据为准。出现旧回合工具执行、权限变更或来源不完整时，继续持有相关未决。[分页续绑与实测](operations/PLAN-v3.3.md#current-work)

如果分页后已经发生多个普通回合，`inspect_task_state` 可以返回 `nativeInputEvidence.adoptedReview`。核对父段回读、被回退的原文（如有）、新段从 `firstInput.inputIndex` 到 `latestInput.inputIndex` 的收据和受影响的目标。用同一收据与修订调用 `bind`，传入 `reviewedAdoptedHistorySha256` 与原合同。起点移到当前原生回合，检查点保留暂停、输出谓词和原未决项。保护文件已经变化时，用现有 `inputRevisions` 明确核对变更。输入缺失、最新回合再添输入、原件变化或被回退的回合可能已有动作时，续绑须重新核实。该操作更新检查点输入依据。交权与源端释放仍通过各自的写者核验。

多次分页后，已保存的检查点页与当前页之间可以隔着若干中间页。只要中间页按线程链连续，`adoptedReview` 就会逐页核对，并在 `pages` 中返回只读的公开摘要：角色（`intermediate` 或 `current`）、`sourceId`、`headSha256`、`inputCount`；中间页另有 `endOffset`、`endOrdinal` 和 `prefixSha256`，每页都带 `precedingDiscardedSha256`，即其前一页切点之后被回退尾部的摘要。摘要不含本机路径，`pageCount` 给出页数，`reviewedAdoptedHistorySha256` 覆盖整条链。逐页核对 `history_base` 的线程、序号和字节切点，文件身份互不重复，同一页内用户输入、宿主完成记录与 Hook 收据一一对应。旧检查点页上尚未封存的普通新增输入也会逐条核对用户输入项、`UserMessage` 完成项与本会话 Hook 三元组。每一页只读至自己的切点，单页仍受既有长读取上限约束，不会把整条链当作一次读取；中间页与当前页会同步核销所有未配对的 `UserMessage` 完成项或本会话输入 Hook。只含页头与设置记录的中间页没有用户回合，不消费收据；其设置记录须与此前上下文的执行标识、工作目录、协作模式和权限一致，并成为下一页首个回合上下文必须满足的设置，不豁免连续性核对。链长上限为 16 页、累计 256 MiB、日期跨度 14 天，页面发现整条链至多遍历 50,000 个目录条目。累计字节按实际读取量计量：页头、当前页收据扫描、保留页重核、被回退尾部与逐页读取都计入。读取按 1 MiB 分块，块间检查取消与期限并让出事件循环，每页最多 250,000 行，超限即停止读取。每个切点之后被替换的尾部另行核对，非空时占用一条已放弃回合的收据；其中仍无法归因的工具效果（无论是否存在工具输出）沿现有 `unresolved` 作用域保留在检查点与 `adoptedReview.discardedTailEffects` 中，不把工具输出存在当作外部效果已证，也不自动重放已核实写入，允许可独立验证的后续工作继续推进。遇到未识别控制、权限变更或未决容量超限时仍拒绝，检查点保持原样。缺页、重名页、顺序错乱、序号不连续、切点落在记录内部、尾部超过 1 MiB 或链超限时，状态给出 `native-adopted-page-missing`、`native-adopted-page-ambiguous`、`native-adopted-chain-invalid` 或 `native-adopted-chain-limit-exceeded`，不提供 `adoptedReview`，检查点保持原样。对于只含 `task_started`、可选 `generic.turn_aborted` 与 `turn_aborted(interrupted)` 的输入前中止尾部（无用户输入、完成项、Hook 或工具调用，且无对应冻结回执），运行时先按宿主边界识别并保留其原始切点、区间摘要及后续收据归属，不消费下一条冻结回执；后续页仍保留 `edit_user_message` 衔接资格。整条页链中带宿主拒绝或错误终止状态的已关闭回合（含被替换尾部与较早保留回合）会沿现有 `unresolved` 作用域与 `adoptedReview.terminatedTurns` 保留原拒绝结果与待核效果，同时允许依据最新已核输入继续独立可验证的工作。后继页在首个 `turn_context` 之前出现的 `thread_settings_applied`、`world_state` 全量权限快照及宿主开发者消息，亦核对会话与回合身份、与前页设置的连续性及与首个上下文的一致性。取消与期限检查同时覆盖当前页提前收据定位、日期目录遍历、大页按行拆分扫描，以及检查点提交前最后一次来源与失败标记回读之后。非采纳的分页回退（`rotationReview`）仍只接受直接前驱。

工具请求落在检查点切点前、回执落在切点后时，按同一回合和调用标识核对。正常结束时仍未收到回执的请求，以及回合关闭后宿主补发的工具完成记录，都会在绑定时留下待核效果。超过可保存的未决明细上限时保留原检查点。首个回合上下文前的环境变更也核对本地工作目录。历史回合中的手动或自动容量重试（`capacity_retry_manual` / `capacity_retry_automatic`）仅在前驱以 `task_complete(server_overloaded)` 关闭、设置与权限连续、且上下文前控制记录及宿主 Hook/用户回执均逐一核实时纳入页链。

<a id="parent-range-3321"></a>

**跨页恢复先看受限的是哪一段。** 查询 `inspect_task_state(includeNativeInputs=true)` 不会提交新检查点。先看 `nativeInputEvidence`，若需核对前驱页，同时看 `adoptedAncestorUnavailableReason`。没有 `adoptedReview` 时保留原检查点、暂停、未决效果和写权。可独立核实的工作仍可继续。

从 `3.3.21-dev.7` 起，若原页在检查点之后刷新了工作区指引，读取器会核对活动回合中的宿主消息与紧邻的状态记录。预览和附件回读使用同一组输入回执。按 `adoptedReview.reviewAffectedWork` 提示核对原记录和受影响的工作。刷新本身不授权新任务或命令。

- **保存检查点的原页。** `3.3.21-dev.8` 只能一次读完。从 `3.3.21-dev.9` 起，若返回 `native-adopted-parent-step-required`，用当前回执和检查点修订调用 `manage_task_state(action="renew-input-origin")`。第一次若只返回 `receiptLocatedOnly`，表示找到了当前回执，下一步应出现 `parentProgress`。按 `verifiedSegments`、`verifiedBytes` 和 `verifiedInputs` 看进度。原页完成后继续核对后续页，直到顶层 `complete` 为真。[实测与限制](../research/evaluations/accord-toggle-v1.md#segmented-parent-3321)
- **没有可用的切点。** 每步最多读 96 MiB。第一段须覆盖原检查点已核范围，只在能保留完整回合及其中断恢复关系的位置切分。若返回 `native-adopted-parent-range-exceeded` 或 `native-adopted-parent-row-limit-exceeded`，当前范围无法切分或已超过 250,000 行。停止相同重试，保留原件和未决项，避免让用户重述历史。
- **权限和其他宿主信息一起更新。** 若原页或后续页遇到无法核实的混合命令前缀更新，`native-adopted-permission-delta-unverified` 提示先单独核实相关权限。没有新证据时停止重试。保留暂停和未决项。目录更新不授予新权限。
- **中间页和当前页。** 冷读受单页和整链预算约束。遇到 `native-adopted-chain-limit-exceeded` 时，若原页已可核验，可尝试 `manage_task_state(action="renew-input-origin")`。从 64 MiB 起寻找已闭合的回合边界，单次扫描上限为 96 MiB。链长、日期跨度和来源一致性要求仍然适用。
- **同一回合跨过扫描上限。** 从 `3.3.21-dev.11` 起，若已结束的历史回合含有重复的压缩历史，读取器可先记录一段原始字节范围和摘要。下一步继续核实完整回合，按原始位置和摘要检查用户输入、设置、暂停和中断。可从 `observation.successorProgress` 看进度。只有进度推进才继续，不能确认边界或仍超限时保留检查点。当前仍在执行的回合不能当作已结束处理。

从 `3.3.21-dev.12` 起，同一模型连续使用持续模式时，宿主更新本轮时限可以单独附带 Skill 目录变化。读取器会核对同轮通知和状态增量。另行配对的目录更新可以保留。若缺少对应记录，或有未核实的权限变化，则保留原检查点。升级后首次续查要按新规则重新核验旧缓存，用户无需重发输入。

分步核验把进度保存在独立的私有缓存中，绑定文件身份、`headSha256`、收据摘要和检查点状态哈希。它不会替换正式检查点或结清未决项。只在进度推进时续查。遇到来源变化或停滞先查原因。缓存失效时，查询和 `bind` 回到冷读限制，分步核验从失配处重查。缓存损坏时返回 `invalid-adopted-chain-proof`。

**恢复中仍有新记录写入。** 如果两步之间只追加了同一回合的普通工具结果，已核进度可复用。读取过程中原件变化时，本步可能返回 `native-input-evidence-changed`。先重查输入回执、检查点修订和来源。确认只是追加且依据仍匹配后，才从已核范围继续。新输入、权限变化和未决写入须各自核实。不要为补记录重放操作。

**中断后的新委托。** 从 `3.3.21-dev.10` 起，读到中断通知后，若后续记录显示独立的用户输入或队列回合，读取器可以在中断处切分。下一段仍要验证新回合的身份、设置、权限和原始输入。真正的 `resume_interrupted_task` 与原中断一起核对。上一次未收到结果的操作继续保留，不能据此推定已成功或已取消。[对照](../research/evaluations/accord-toggle-v1.md#interrupted-parent-3321)

**同一句话多次出现。** 即使正文一样，消息、原始来源和回执也要指向同一次输入。原页、后续页和单条回执查找都要核实这一点。升级后，旧策略生成的分段缓存需要按新规则重新核验。沿用检查点和回执，按上面的步骤重新读取即可，无需用户重发消息。

绑定后可再查 `inspect_task_state(includeNativeInputs=true)`。若当前回合已有匹配的输入证明，详细查询可在长读上限内从同一起点复核。分别查看修订号、`currentInputReconciled`、`nativeInputEvidence`、暂停与未决操作。进度消息、目录刷新和工具回执都不能证明下游工作已完成。

当 `observation.complete` 为真时，重新查询并核对 `adoptedReview`、原始输入及相关效果，再按当前回执与修订绑定。查询与绑定会复核已验页面的文件身份和 64 KiB 页头。分步核验和多页绑定在最后的状态回读后处理已到达的取消，复核提交依据。若绑定返回 `observation.adoptedProofCleanup="pending"`，检查点已提交，只有缓存清理待核，后续绑定或退役会再次处理。不要为清理缓存而重放写入。

<a id="live-page-growth"></a>

**核对期间聊天仍有输出。** 从 `3.3.21-dev.13` 起，活动页相对缓存追加至多 16 MiB 时，读取器先核对文件身份，再逐段重算摘要。已核前缀和暂存窗口的复核合计最多 1 GiB。闭合段复用 1 MiB 缓冲区，暂存窗口仍可占用至多 64 MiB。冷读整链的 256 MiB 和分步扫描的 96 MiB 上限不变。旧版新读与重读合计最多 256 MiB。

全链核清后，同一活跃回合中连续的普通输出可以沿用原审阅摘要。用量记录若带模型名，必须与当前模型相符。时钟和命令状态提示要核对宿主来源、回合和内容。新的浏览器上下文要连同对应目录核验。首次跨页绑定时，若从当前回合锚点到页尾超过 96 MiB，续核将返回 `native-input-recovery-range-exceeded`。此时不能沿用旧摘要绑定。若无法定位回执、复核超限或进度不再前移，保留原件和未决项，停止相同重试。

从 `3.3.21-dev.11` 起，已结束的历史回合和当前回合都可审阅受支持的图文输入。原始正文和 PNG 与宿主完成项、Hook 回执配对后，`adoptedReview.mediaSources` 给出附件组的游标和摘要。用同一 `expectedReceiptEpoch`，按每组游标发 `read_task_input(reviewPage={evidenceCursor, recordIndex: 0})` 取定位，再用 `sourcePart` 逐项读取文字和 PNG 原件。读回会复核原记录摘要。图像来自原始记录，完成项里的本地路径仅供显示。绑定后只在同一文件、页头和已核范围内沿用图片定位。核清相关原件后，用当前审阅摘要续绑并保留尚未核实的效果。

每个中断回合或被替换尾部保留至多 128 KiB 的 UTF-8 调用定位和摘要，为每条请求预留回复描述符的空间。同一回合最多允许 64 条请求同时待答，封存切点两侧合计。组合明细超过 MCP 响应上限时，`adoptedReview.callDetails` 标为 `omitted-bounded-result`。按返回的 `detailRead.request` 只读回取完整描述符，按调用顺序分段查核。该请求校验检查点、回执、祖先游标和整条审阅摘要。仍待核实的业务效果继续留在原作用域。

历史自动恢复回合可在同一物理页内与明确的中断前驱衔接。跨分段时重读并核对前驱终止记录。后到的用户输入仍须与完成项和 Hook 收据配对。宿主后来给出的拒绝结果和待核工具效果随审阅保留。页切点前的同作用域设置通过已有校验后传给下一页。遇到被替换尾部时，先保存已核页的证明，再审尾部。

新回合在首个上下文前发生压缩时，核对其内嵌用量与同页上一个正常结束回合的原始用量记录。新回合的设置、权限快照、协作模式及压缩完成项各自与宿主记录核对。跨分段时按原记录的字节区间和摘要重新读取用量。已证实过载后的重试可携带同一条宿主消息中的 Skill、协作模式和工具目录，三个来源分别核对。

旧工具的终止回执只说明运行状态。已知无副作用的调用可从待查范围移出。对有可查询目标的动作，优先按原操作 ID、Git ref 或已知内容摘要回读。仅当查询覆盖原操作且旧请求已经无法落地时，才可判定效果缺席。在检查点保留仍无法确认的目标与依据，继续可独立完成的工作。通过现有合同修订记录核销证据。交接中的不确定写入通过所属操作的 `reconcile-target` 核对。[目标回读与交接](architecture.md)

原端已核完材料，但在切换写入权限时叫停，先核对 `inspect` 返回的 `targetReconciliationBasis`。在旧进程正常退出、新进程尚未启动的间隙，要有 `intake-closed` 记录，且连接、退出凭据和最后一次只读回执都得对上。替代进程已接通时，另查两个不同连接及各自正常退出的凭据。恢复请求如已收到答复，核对请求、目标和实际策略。启动或恢复的结果仍不明时，不能重发或结案。确认没有业务续作后，还要独立核查效果、暂停和现行授权，按[持有原写权时的对账方法](../plugins/yiyuan-accord-codex/skills/deliver-demand-driven-outcome/references/native-handoff.md#stopped-policy-review)处理。这一步不把写权交给接班人。

**原端暂停时，回执可能已经到了。** 先查原连接上的 `turn/start` 和同一回合的完成通知。启动时还在执行，后来完成，两个结果可以相容。启动已报失败却又报成功，或需要人答复的请求还在等，就保留待查。只读收件和补交即使赶在暂停前完成，也不改变暂停决定。接班人已能写入时，还要查 `stoppedTurn` 和 `pendingEffect`，分别说明接到了什么、哪些影响尚未核实。

**接班会话有了新动静。** 关闭输入后仍要读完宿主输出，分别查退出状态和 `receiverCheck`。`unchanged` 只说明这段观察没有发现变化。核对新旧记录中的消息编号、原文、答复和工具结果。同一编号下答复已经变过，即使新读的两份记录一致，也不能据此放行。空页和新连接都不能说明断线期间无人更正。只暂停受影响的操作，查已写入的结果和当前写者，其他工作继续。还有影响决定的缺口时，只问缺的那一点。

对账读取期间收到变化或无法核实完整通知时，查看 `receiverInterruption`，按 `priorRecordSha256` 找上次记录。重新 `inspect`，用新的 `targetReconciliationBasis` 复核。记录中有此中断、接班会话变动导致的暂停，或已记录的接收检查未通过时，在 `effectSourceRef` 指向的同一份效果清单中填写 `receiverChangeSourceRef`。它指向本次核实变化的依据，须独立读原件，不能凭填了引用就认定事实。再核两次读取之间及关闭时的通知，仍有变化就保留待查状态。

从开发候选 r191 起，如果当前普通输入已经保存到检查点，读取起点仍在较早轮次，根聊天可以显式查询 `includeNativeInputs: true`。核对会话、工作区以及当前轮次和模型后，读取器能沿原起点流式复核输入，并用 `read_task_input` 的 `sourcePart` 重读已审附件。记录与收据保持匹配时，`bind` 可继续保存原合同。MCP 摘要超过 128 KiB 时，原样使用返回的 `detailRead.request`。该只读请求绑定运行时版本、检查点摘要和原件游标，完整详情的返回上限为 8 MiB。超时、超出读取范围或原件已变时，保留相应未决项。[跨轮核验记录](operations/PLAN-v3.3.md#r191-work)

r192 也处理当前轮次在保存检查点后收到的新普通输入。显式状态查询会核对旧前缀、轮次、模型及新增输入的顺序。查询只读。保存进度时，须用最新收据和原修订执行 `bind`。如果新输入带有待审附件，按原部件读取，使用返回的游标显式 `reconcile-input`，再持新收据保存。此前的暂停及未决责任继续有效。[新收据与附件实例](operations/PLAN-v3.3.md#r192-work)

`read_task_input` 可用该观察的 `nativeInputEvidence.cursor`，结合记录的 `recordOffset`、`recordSha256` 和有序 part 的索引读取 `sourcePart`。必须提供同次 `snapshot.epoch` 作为 `expectedReceiptEpoch`，不能同时传 `index`。文本按 Unicode 字符分页，`maxChars` 默认 4000、最大 16000，后续使用返回的 `next`。

<a id="png-budget"></a>

**每次读一张，按消息合计。** 同一条原生消息内，所有内嵌 PNG 经 Base64 解码后的文件字节合计最多 8 MiB。这个上限与回执文件的大小限制分别核算。读取器临时返回选中的图，不读取包装路径或抓取远程 URL。读取、字节覆盖、理解和授权分别判断。读取不写回执，也不解除隔离。[读取接口](../plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs) · [计量实现](../plugins/yiyuan-accord-codex/runtime/codex-context.cjs) · [单条与多条消息对照](../research/evaluations/accord-toggle-v1.md#png-budget-3322)

从开发版 r190 起，普通文字轮次沿用同一输入起点和会话原件时，已核过的附件可以直接复用。运行时按来源、记录偏移、原始摘要和各部件核对。若整份观察为 `observed` 且 `latestNativeInputsComplete` 为真，客户端可按当前 epoch 和 revision 续绑已有合同。同一张图作为新消息再次发送时，按新记录核对。旧附件从有效核验范围内消失或内容改变时，依赖它的续绑须等待原件核清。暂停和未决事项随原合同保留。[跨轮续绑的回归和桌面实测](operations/PLAN-v3.3.md#r190-work)

下列参数模板使用普通 `inspect_task_state` 返回的游标。同轮长输入使用上段的绑定或媒体审阅游标。

```js
function sourcePartParams(latest, absoluteWorkspace, reviewedRecord, partIndex) {
  const snapshot = latest.checkpoint.snapshot;
  return {name: "read_task_input", arguments: {
    cwd: absoluteWorkspace, expectedReceiptEpoch: snapshot.epoch,
    sourcePart: {evidenceCursor: snapshot.nativeInputEvidence.cursor,
      recordOffset: reviewedRecord.recordOffset,
      recordSha256: reviewedRecord.recordSha256, partIndex}
  }};
}

function reconcileInputParams(latest, absoluteWorkspace) {
  const snapshot = latest.checkpoint.snapshot;
  return {name: "manage_task_state", arguments: {
    cwd: absoluteWorkspace, action: "reconcile-input",
    epoch: snapshot.epoch, expectedRevision: snapshot.revision,
    evidenceCursor: snapshot.nativeInputEvidence.cursor
  }};
}
```

仅在实际审查完待处理输入及覆盖、权限和身份后提交对账；适配器从原生调用元数据取得身份，继续检查轮次、来源与 cursor，不能由参数伪造。它写入本任务输入回执并生成新 epoch，不写业务文件、不触发执行，也不解除 pause、恢复标志或水印。成功后重新 inspect，按新 epoch 和最新 revision 审查并完整 bind 上述五字段；旧合同不会自动重绑。失败或传输不确定时先核对后态，不能盲目重试。对账不证明语义理解、用户授权或完成。[对账实现](../plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs)。

## pause：保存暂停及未完成条件

pause 需要已有 checkpoint、当前 epoch/revision 及非空 reason；写 mode=paused、revision 加一并保留合同。先确认当前暂停决定和责任，不把等待观察时的 canContinue=false 自动解释成用户暂停。[pause](../runtime/task-checkpoint.cjs)。

```js
function pauseParams(latest, absoluteWorkspace, verifiedPauseReason) {
  const snapshot = latest.checkpoint.snapshot;
  return {name: "manage_task_state", arguments: {
    cwd: absoluteWorkspace, action: "pause",
    epoch: snapshot.epoch, expectedRevision: snapshot.revision,
    reason: verifiedPauseReason
  }};
}
```

## retire：有证据及授权才移除本任务状态

调用者先核对真实目标完成证据，以及当前仍适用的用户授权与宿主批准；同一目标、范围内未撤销的既有授权继续有效，无须重复确认。管理器只核当前输入、非paused状态、本地谓词及未决条件；`verified-local` 不证明目标语义或外部验收。

显式用户取消另需已核实的取消决定，并提交 `disposition: "user-cancelled"` 与非空 reason；字段仍是调用者声明。无 checkpoint 时只退役 receipt：先确认 snapshot.mode=unbound、revision=0、`needsNativeReplay=false`、`needsResumeReconciliation=false`，当前输入已协调，再提供非空 reason。只移除本任务 checkpoint/receipt 状态，不写业务输出。[退役实现](../runtime/task-checkpoint.cjs)、[限制](../runtime/task-checkpoint.cjs)。

3.3.9修订另保存每会话的最小 `retired-input-ack.json`，只包含已经确认的失败generation，不保留原输入、目标或会话正文；后续输入成功发布后移除。共享失败水位继续保留，新generation、其它会话及未确认失败仍需恢复，旧运行时不识别该确认，不能保证混合版本采用。退役后的无当前输入状态可能返回 `native-user-input-receipt-missing`；这不要求重建已完成任务，后续正常输入由宿主入口进入。确认写入、删除或后置校验失败须补偿原确认及缺失文件；补偿失败保留持久隔离，隔离也无法写入则保留输入锁。`recover-lock(input)`仍须证明原所有者已退出；没有收据时也要先发布新会话失败水位，成功后才能释放锁，随后使用fresh status的实际token恢复，不能假定为null。代码、合成验证和实际安装采用分开核验。

```js
function retireParams(latest, absoluteWorkspace) {
  const snapshot = latest.checkpoint.snapshot;
  return {name: "manage_task_state", arguments: {
    cwd: absoluteWorkspace, action: "retire",
    epoch: snapshot.epoch, expectedRevision: snapshot.revision
  }}; // 正常已有 checkpoint 退役；其他分支按上文补声明/理由
}
```

## 回查：区分未请求与效果未知

原生输入核验的内建来源失败带 `nativeInputDiagnostic`，可随 `native-input-evidence-unavailable` 或原生续轮关联的 `native-call-turn-conflict` 返回；仅身份不符、缺少证明等未产生具体读源原因的拒绝不补造诊断。`stage` 为 `initial-validation`（首次核验）或 `commit-recheck`（状态提交/退役前复核），`readerReason` 为有限的内建来源原因；未知值统一为 `reader-reason-unavailable`。例如来源在读取后变化可得到 `transcript-path-changed-after-read`。helper 保留原退出码和错误行，并另输出一行同名 JSON；MCP 保留原 reason/isError/effect。任意异常属性、原始文本、路径和输入不会作为这些字段反射。没有该字段不等于核验成功，也不能猜测失败阶段。

`transcript-path-changed-after-read`表示读取后路径或文件身份快照未保持一致；快照也包含大小和修改时间，因此它不单独证明路径被替换。正常追加也可能触发该原因。`transcript-changed-during-read`表示同一文件描述符在读取前后发生变化，不能把读取所得内容视为稳定原件。当前实现仅对读取后变化的一类完整、同源、非控制追加作一次有界一致重读，校验旧内容、文件身份和新增记录；读取中变化、文件替换、未知控制或不满足条件的追加仍保持未知。该区别见[来源读取实现](../plugins/yiyuan-accord-codex/runtime/codex-context.cjs)及[边界回归](../tests/product/test_codex_context.py)。

这些信息用于定位被拒边界，不授予重试、恢复、放宽防护或新的权限；仍须核对实际输入、来源和操作后态。已有授权下，可在来源稳定后取得新观察；对效果未知的写入须先核后态，不自动重放。先前失败保留原时点，后来读取成功也不证明其根因。此修正不宣称已找出全部历史失败的触发原因，也不启用日志观察器。`inspect_task_state` 的运行时指纹包含 `manageTaskState` 和 `nativeInputDiagnostic`，可核本次改变的已加载函数；它们仍不覆盖闭包、常量、整个软件包或其它进程。

bind 缺参时返回 `invalid-task-state-binding`、requiredFields/missingFields 及
`effect: "not-requested"`。原生输入守卫认定在检查点发表前拒绝的 bind 也返回这一效果。
其他执行异常可能返回 `effect: "unknown-check-post-state"`，包括已发表后丢失回执。
同一原生根任务两次用等价 bind 遇到读取后变化时，第二次拒绝可带 `recoveryHint`。
先用同一工作区的只读状态检查核输入、修订与实际后态，再决定是否重绑。
待核的依据只约束相关动作。成功但细节超长时，回读完整合同。[状态接口](../runtime/native-state-mcp.cjs)

宿主拒绝可能发生在 adapter 前；按实际 disposition 保留未完成工作，不能换策略或路线绕过拒绝。App Server 的工具错误有结果，宿主拒绝无结果；其规范化结果不重复原始 MCP isError。管理记录、原生 metadata、工具 annotations、原因文字及本地谓词均不证明 permission、当前意图、写者所有权、接管或外部验收。[架构：调用身份与效果边界](architecture.md#current-candidate-and-scoped-connections)。

本指南的模板用于构造参数。各版本实际接入、普通模型行为及正式验收按其原件核对。[当前验证范围](operations/PLAN-v3.3.md#current-work) · [验收判据](operations/ACCEPTANCE-v3.3.md)
