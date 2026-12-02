# 云端编程宿主可行性与零 Hook / 零本地 MCP 替代路径审计（2026-12-02）

> 所属分支：`exp/cloud-portable-bundle`（基于 `integration/meta-guidance-20261201` `c0fa435e`）
>
> 定位：独立研究与原型实证，不修改现行 `main`（`950da0fb`）或 `plugins/yiyuan-accord-codex/`。

## 1. 四类主流云端宿主官方机制与约束矩阵

依据截至 `2026-12-02` 的公开官方文档与本仓库已适配构建器源码核对：

| 云端宿主形态 | 仓库常驻入口 | 按需 Skill 标准 | 初始化脚本 | 命令 Hook / 本地 stdio MCP 边界 |
| --- | --- | --- | --- | --- |
| **OpenAI Codex Cloud** | `AGENTS.md`（支持逐级覆盖；受上下文体积上限约束） | `.agents/skills/*/SKILL.md` | 云环境 Setup / Install Script（初始化阶段有条件联网，执行期通常断网或受域名白名单约束） | **无本机命令 Hook / 无桌面客户端桥接**；仅支持管理员级全局 MCP Hook 与受限远端配置 |
| **Claude Code on the Web** | `CLAUDE.md`（支持 `@AGENTS.md` 指针引用） | `.agents/skills/`、`.claude/skills/` | 云沙盒 Setup Script | 存在 `SessionStart` 异步时序竞争风险（可能早于 MCP 就绪触发）；仅限服务端配置型连接器，本机命令与终端交互受限 |
| **GitHub Copilot Coding Agent** | `.github/copilot-instructions.md`、`AGENTS.md` | `.github/skills/`、`.agents/skills/` | `.github/workflows/copilot-setup-steps.yml` | 无等价本地 `PreToolUse` / `Stop` Hook；依赖沙盒执行与 GitHub PR / Actions 门禁 |
| **Google Antigravity Cloud / Jules** | `AGENTS.md` | `.agents/skills/` | 仓库环境初始化脚本 | 云端异步沙盒以开放仓库标准和远程集成为主，无桌面语言服务与本地私钥通道 |

## 2. 零 Hook / 零本地 MCP 的四层等价与边界替身架构

为保证云端宿主与“单封闭宿主 + 单模型”最坏条件下仍能可用，本原型通过 [scripts/build_cloud_portable_bundle.py](../../scripts/build_cloud_portable_bundle.py) 与 [scripts/accord_cloud_guard.py](../../scripts/accord_cloud_guard.py) 将协作职责压缩为不依赖宿主私有扩展的四层开放标准映射：

| 原地本地能力 | 云端开放标准替身 | 实际落实载体 | 必须诚实保留的非等价边界 |
| --- | --- | --- | --- |
| **多事件 Hook 注入元指导** | 仓库级 Turn-0 指令注入 | 将 2026-12-01 定稿英文 `meta-guidance.md` 完整内联至 `AGENTS.md`（`< 8,500 B`；若用户已有 `AGENTS.md` 则无损写入 `AGENTS.accord.md`；可选 `CLAUDE.md` 仅放 `@AGENTS.md` 指针） | 云端无长对话压缩后 Hook 再次强制注入，极长会话后半段若超出窗口，无法替代原生 `compact` Hook |
| **内部能力检索工具** | 开放标准渐进式披露目录 | `.agents/skills/*/SKILL.md` 与 `references/meta-guidance*.md`（由宿主按需读取） | 依赖宿主对开放 Skill 目录的发现能力；不同宿主唤醒精度存在差异 |
| **`PreToolUse` 写盘前拦截与 `SHA-256` 账本** | Git / CI 边界确定性守卫 | `accord_cloud_guard.py` 生成 `< 4 KB` `cloud-anchor.json`，非破坏安装 `.git/hooks/pre-commit` 并在提交 / CI 阶段复核磁盘 `SHA-256`（`verify-guard`） | **无工具调用前实时拦截（`git_and_ci_boundary_only_no_pre_tool_hook`）**：只能阻止破坏性提交或合并入库，不能阻止会话中途在工作区产生的未提交覆写 |
| **本地 `spawn_agent` / 跨厂商互审** | 单模型硬清零盲审包 | `accord_cloud_guard.py blind-review-packet` 剥离对话过程与推理草稿，仅保留目标、暂停标记、受保护哈希与原始 Diff，要求以结构反转独立输出 `Proof Track`（实证）与 `Foresight Track`（前瞻假设） | 可消除同会话自回归路径锁定，但无法突破单一模型权重本身的知识硬缺口；缺少实证时必须显式保留未知 |

## 3. 现行四个已适配宿主的元指导投递盘点

在定稿元指导（PR #12 `c0fa435e`）之后，逐一检查仓库内已有四个本地宿主入口的实际装载情况：

1. **Codex（已就绪，PR #12 `c0fa435e`）**：通过 `plugins/yiyuan-accord-codex/runtime/accord-hook.cjs` 在 `startup` / `clear` / `resume` / `compact` / `fork` / `SubagentStart` 六种事件自动投递定稿英文 `meta-guidance.md` 原文，已实测去重且在 `AGENTS.md` 禁用时仍可独立交付。
2. **Pi（已内置，`scripts/build_pi_extension.py`）**：已直接读取 `FOUNDATION_SOURCE`（`product/skill-sources/meta-guidance.md`）内联编译进扩展模板，待合流 #12 基线即可同步定稿正文。
3. **Google Antigravity（待增强，`scripts/build_antigravity_plugin.py`）**：在 `integration/3.3.20-r225-combined-review` 中，其生成包内 `rules/AGENTS.md` 目前仅提示“复用规则或手动读取 `references/meta-guidance.md`”，**并未直接内联元指导全文**。一旦用户清空个人全局 `~/.gemini/` 下的元指导，新会话第 0 轮若模型未先读取该参考文件，将缺少全文约束。建议在 Codex 完成 #11/#12 集成协调后，于后续独立修订将 `meta-guidance.md` 直接嵌入插件 `rules/AGENTS.md`（合计约 `6.9 KB`，远低于单规则阈值）。
4. **Claude Code（存在 1,800 B 预算约束，`scripts/build_claude_plugin.py`）**：桌面 Hook 上下文硬上限为 `1,800` 字节，仅写入核心职责摘录并指引按需读取 `references/meta-guidance.md`，无法在 Hook 中直接塞入 `5.6 KB` 全文。在桌面或云端需要首轮全量生效且用户授权时，可配合本原型的 `--include-claude-md`（`@AGENTS.md`）投影，避免突破 Hook 预算门禁。

## 4. 对未来 8 项宿主候选题录的工程结论

对于 [PLAN-v3.3.md](../../docs/operations/PLAN-v3.3.md) 所列 Claude Code、Pi、OpenCode、Grok Build、Kimi Code CLI、ZCode 等支持 `AGENTS.md` + `.agents/skills/` 开放标准的宿主，**`3.3.20` 发布后无需从零重造专用重型运行时**——完全可以以本便携包为基础形态“极薄接入 + 最小实机真伪验收”（仅当宿主缺少特定边界保障时再按实证补薄片），从而将扩展成本与维护负担控制在极低水平。
