# 云端编程宿主可行性与零 Hook / 零服务器成本替代路径审计（2026-12-02 修订）

> 所属分支：`exp/cloud-portable-bundle`（基于 `integration/meta-guidance-20261201` `c0fa435e`）
>
> 定位：独立探索原型，不阻塞 `3.3.20` 正式发版，不修改现行 `main` 与 `plugins/yiyuan-accord-codex/`。所有未来演进结论只保留为现有单一未来计划（[PLAN-v3.3.md](../../docs/operations/PLAN-v3.3.md)）的候选输入，不另设第二份未来计划文档。

## 1. 现行五个已适配宿主的元指导投递与云端入口盘点（3.3.20 范围）

严格区分 **`3.3.20` 本期五个已适配宿主**与后续候选宿主：

1. **ChatGPT / Codex（已就绪，PR #12 `c0fa435e`）**：本地通过 `accord-hook.cjs` 在 6 类事件自动注入定稿英文元指导；管理员 MCP 工具 Hook 适用于启用相关策略的 Work Cloud 本机访问及 dots（[OpenAI Hooks](https://learn.chatgpt.com/docs/hooks#mcp-tool-hooks)）；默认无原生 Hook 的 **Codex Cloud** 沙盒已在 `646e6567` 实测可消费根 `AGENTS.md` 与 `tools/accord_cloud_guard.py`（但会话中无 Accord 专属 Hook/MCP）。
2. **Claude Code（Hook 1,800 B 上限 / 云端单仓有 `SessionStart`）**：本地桌面 Hook 硬上限 `1,800` 字节，无法内联 `5.6 KB` 元指导原文，需依赖按需读取或 `@AGENTS.md` 引用；云端（`Claude Code on the Web`）在单仓云会话支持 `SessionStart`，主要限制在 Anthropic 托管多仓会话及项目内云线程（[Claude 云环境](https://code.claude.com/docs/en/cloud-environments#limitations-in-cloud-sessions)）；其仓库级原生 Skill 目录为 `.claude/skills`（[Claude Skills](https://code.claude.com/docs/en/skills#choose-where-skills-load)），本便携包在开启 `--include-claude-md` 时同步提供 `.claude/skills/` 镜像接线。
3. **Google Antigravity（本地插件待后续内联 / Remote Agents 已单列实测）**：现行本地包 `rules/AGENTS.md` 仍为引用而非全文内联；云端侧应独立列出 **Antigravity Remote Agents**（[Google Remote Agents](https://antigravity.google/docs/remote-agents)，已用 `agy 1.5.22` 在 `646e6567` 完成同源脚本与样本复核）；另注 **Jules** 已于 11 月 11 日起转为只读归档（[Jules 公告](https://jules.google/docs/changelog/2026-10-29)）。
4. **Pi（仅本地扩展，无云端托管入口）**：[scripts/build_pi_extension.py](../../scripts/build_pi_extension.py) 已直接内置 `FOUNDATION_SOURCE`，不涉及云端替换链路。
5. **DeepSeek Harness（纳入 3.3.20 五宿主实测口径）**：已有 Web / WebSocket 本地承载实测记录（见 [多宿主适配边界](2026-11-19-multi-host-adapter-boundaries.md) 第 429–521 行），其本地入口与后续跨宿主映射沿用开放文本规范并保留各自的隔离实证。

## 2. 主流云端执行入口与零服务器成本边界矩阵

| 云端宿主形态 | 仓库常驻入口 | 仓库级原生 Skill 路径 | Hook / MCP 实测约束与官方边界 |
| --- | --- | --- | --- |
| **OpenAI Codex Cloud / Work Cloud** | `AGENTS.md` | `.agents/skills/` | 默认云端沙盒实测（`646e6567`）无 Accord Hook 与本地 MCP；Work Cloud 本机访问及 dots 按策略适用管理员 MCP Hook（[OpenAI 文档](https://learn.chatgpt.com/docs/hooks#mcp-tool-hooks)） |
| **Claude Code on the Web** | `CLAUDE.md`（`@AGENTS.md`） | `.claude/skills/`、`.agents/skills/` | 单仓云会话支持 `SessionStart`，多仓云会话与项目云线程存在官方限制（[Claude 文档](https://code.claude.com/docs/en/cloud-environments#limitations-in-cloud-sessions)）；服务连接器走平台侧 MCP |
| **GitHub Copilot Coding Agent** | `.github/copilot-instructions.md`、`AGENTS.md` | `.github/skills/`、`.agents/skills/` | **支持仓库 `.github/hooks` 下的 `preToolUse` 决策控制**（[GitHub Hooks 文档](https://docs.github.com/en/copilot/reference/hooks-reference#pretooluse-decision-control)）；无本地桌面私有通道 |
| **Google Antigravity Remote Agents** | `AGENTS.md` | `.agents/skills/` | 已实测显式 `accord_cloud_guard.py` 建锚/核验/阻断退出码（`0 / 0 / 2`）；受隔离沙盒网络限制时外部仓库拉取可能不可用，需由工作区随包自带守护脚本 |

## 3. 零服务器成本条件下的替代链路与诚实开放边界

项目当前与可预期阶段均坚持 **零云端服务器长期运维成本（不自建远程 MCP 托管服务，也不把服务器租用费转嫁给用户）**。在这一约束下，本原型采用 [scripts/build_cloud_portable_bundle.py](../../scripts/build_cloud_portable_bundle.py) 与 [scripts/accord_cloud_guard.py](../../scripts/accord_cloud_guard.py) 提供可证明有效的替代闭环，并显式标明无法等价覆盖的开放边界：

1. **首轮规则投递**：`AGENTS.md`（不超过 `8,500 B`）直接内联定稿英文元指导与中文原本相对链接，存在用户团队 `AGENTS.md` 时先验清单与所有权、写入 `AGENTS.accord.md` 并保持同版本幂等；*开放问题*：无原生压缩 Hook 的云端超长会话中后段仍缺自动重注能力。
2. **渐进式能力发现**：同源发布 `.agents/skills/`（并在需要 Claude 兼容时补充 `.claude/skills/`）及完整 `native-capabilities.md`、`.accord/LICENSE`、`.accord/NOTICE`。
3. **提交前确定性防线**：`accord_cloud_guard.py --mode staged` 在 `pre-commit` 直接核对 **Git 暂存区索引对象（`git show :<path>`）**，避免部分暂存导致的核验与提交错位；同时支持 `--mode working-tree`（CI / 显式检查），将受保护目标与已登记 `recordedEffects` 一并纳入门禁退出码；*开放问题*：未启用 `.github/hooks/preToolUse` 且无原生 `PreToolUse` Hook 的云沙盒仍无法实现回合中途写盘前拦截。
4. **最坏条件单模型盲审**：`blind-review-packet` 原文保留 `diff_text` 与受保护摘要，剥离对话历史并强制区分 `Proof Track`（实证）与 `Foresight Track`（前瞻假设），具体接收与裁决由冷窗口审阅方完成。
