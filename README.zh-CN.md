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

YIYUAN Accord 是开源的人与 AI 协作系统。它的目标是让你直接说想完成什么，由 AI 助手与宿主共同理解需求、选择能力、推进任务并核对结果。你不必先研究宿主的设置、选项、模型、工具和工作流程，再亲自把它们组织起来。

Accord 的通用设计不绑定某一家模型厂商或宿主。**当前发行提供 ChatGPT/Codex 适配。** 桌面 Codex、本地 Work、CLI、IDE 与 Remote 的具体入口条件见[用户指南](docs/user-guide.md#当前入口与运行条件)。源码还包含可独立构建的 Claude Code 适配，已在 CLI 和 Windows 桌面 Code 入口实测。[Claude 实测记录](research/reviews/2026-11-19-multi-host-adapter-boundaries.md#r131-adaptation)

## 如何工作

以写一张首用排障卡为例，看看你、Accord 和宿主怎么配合。

```mermaid
flowchart TD
    U["你提出目标<br/>一张首用排障卡"] --> A["助手按 Accord 指引<br/>理清要求，选用工具"]
    A -- 条件齐备 --> H["助手用宿主工具<br/>查资料，写卡片"]
    H --> V["助手核对卡片<br/>步骤和出处"]
    V -- 符合要求 --> R["你收到卡片<br/>附出处和适用范围"]
    V -- 需要调整 --> A
    A -. 有需要时 .-> Q["你做决定或授权"]
    Q -. 收到决定 .-> A
```

你把目标交给正在使用的助手。它可以直接用宿主工具，第三方 Skill 和管理工具都是可选的。如果一个已启用的工作流通常需要点名，3.3.19 可以为助手准备调用内容。助手要能把它发给目标任务，再核实工作流确已加载、用在了成品上。安装扩展或需要新授权时由你决定。需求变化或工作中断后，助手还要核对哪些要求和成果依然有效。[3.3.19 的调用条件](https://github.com/yiheng8023/YIYUAN-Accord/blob/f9eae894ca87f188cf39dff250a0e2b100070f62/plugins/yiyuan-accord-codex/skills/coordinate-capabilities/references/native-capabilities.md#discover-and-prepare) · [用户指南](docs/user-guide.md#原理与进阶阅读) · [开发者架构图](docs/architecture.md#design-to-host)

## 它要解决什么问题

- **工具很多，却需要你自己调度。** 让助手按任务发现和协调宿主、Accord 及第三方能力，处理必要设置与依赖；只有确需你决定、授权或本人操作时才打扰你。
- **需求改了，旧成果没有跟上。** 跟进补充和调整，修正受影响的工作，保留仍然有效的要求与成果。
- **重复碰壁，仍沿原路重试。** 帮助助手核对以往经验是否适用，区分有效排查与无进展的重复，并在换路后继续核验结果。
- **中断后，要重新交代一遍。** 在宿主支持的流程中保留目标、进度和未完事项，为继续工作提供恢复依据。
- **做了很多，却难以判断是否完成。** 按约定核对成果、实际影响和收尾情况，说明剩余问题。

在 Codex CLI 0.170 上，两组各运行一次，都交付了可用的排障卡，人工补救均为零。

**交付耗时**

- 仅用宿主 · `█████████▏` 33.1 秒
- 启用 Accord 3.3.17 · `████████████` 43.8 秒

**累计 token（含缓存输入）**

- 仅用宿主 · `███████████▌` 174,296
- 启用 Accord 3.3.17 · `████████████` 182,445

启用 Accord 的卡把安装、启用、信任和加载四项检查放在了一起。这次交付多用 10.7 秒和 8,149 个 token。[查看两组结果和受测条件](research/evaluations/accord-toggle-v1.md#first-use-card-comparison-0170)

## 开始使用

正式版本见 [Releases](https://github.com/yiheng8023/YIYUAN-Accord/releases/latest)。通过 Codex CLI 或 ChatGPT 桌面端安装。可在支持的 Codex 入口使用，也可在由本机编排并执行任务的本地 Work 会话中使用。请确保宿主能运行兼容 Node（当前受测推荐为 Node 24）。普通使用不需要 Python。Python 徽章标明仓库开发支持 3.13–3.15。CI 按操作系统配置了七种版本组合，以 3.15 为验证基准。参见[贡献指南](CONTRIBUTING.md)。

1. **登记插件来源。** 下方 CLI 命令添加已发布的 3.3.19 来源。安装 3.3.18 可用[已核验的 3.3.18 说明](https://github.com/yiheng8023/YIYUAN-Accord/blob/53a0adbd4da924eb438b673125080347f24ff6b2/README.zh-CN.md#开始使用)。

   ```sh
   codex plugin marketplace add yiheng8023/YIYUAN-Accord --ref refs/tags/v3.3.19
   ```

2. **安装并启用 Accord。** 确认宿主允许使用插件后，在 CLI 的 `/plugins` 中选择来源，安装 **YIYUAN Accord**，然后对已安装项按 `Space` 启用。桌面端可在插件目录中安装，再在实际使用的范围内启用。
3. **首次安装及更新后，手动允许 Hook。** Hook 让宿主能在特定事件发生时调用插件，例如在任务开始时调用它。在实测桌面端，首次安装和每次更新后，打开「设置 → 钩子 → YIYUAN Accord」，或点击输入框旁的钩子图标，审阅后点击界面显示的「允许」或「信任」，两种文案都是对该 Hook 的一次确认。CLI 可用 `/hooks` 审阅当前定义。[安装与核验说明](docs/user-guide.md)
4. **新建任务，直接描述目标。** 例如：“帮我完成这件事；中途有变化时，继续修正受影响的工作，并在交付前检查结果。”

**安装、启用、Hook 信任和实际加载缺一不可。** 完整步骤、安装请求模板及未生效排查见[用户指南](docs/user-guide.md#中文使用指南)，IDE、Work 与 Remote 的加载路线分别见[具体入口条件](docs/user-guide.md#当前入口与运行条件)。

## 使用前需要知道

- 你的模型、推理强度和使用限制继续有效；Accord 不能越过宿主权限、替你启用已关闭的功能，也不要求先重置现有环境。子代理是可选能力。
- Accord 不训练模型、不扩大上下文，也不自动增加对话回合。长程运行仍使用宿主能力并遵循你的选择。
- 启用输入 Hook 后，根任务输入会保留在本机用于恢复，可能包含敏感文字；退出会话不一定立即删除。见[隐私与保存](docs/user-guide.md#输入保存与隐私)。
- 额外协调可能增加上下文、耗时和计算开销。已有验收和 CI 各有适用范围，不能替代普通使用中的收益对照。见[版本与证据](docs/user-guide.md#版本与证据)。

## 进一步了解与参与

[用户指南](docs/user-guide.md#中文使用指南) · [设计与当前计划](docs/operations/PLAN-v3.3.md) · [验收依据](docs/operations/ACCEPTANCE-v3.3.md) · [接续与历史导航](docs/operations/CONTINUATION.md) · [更新日志](CHANGELOG.md)

开发、评估和维护检查见[贡献指南](CONTRIBUTING.md)；遇到问题可以先用自己的话说明期望和实际结果，见[支持说明](SUPPORT.md#支持说明)。请勿公开凭据或私密会话原文，安全问题按[安全政策](SECURITY.md)报告。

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

社区支持按 [SUPPORT.md](SUPPORT.md) 尽力提供。
