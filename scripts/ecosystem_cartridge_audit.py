"""第三方生态卡带只读发现、弱依赖路由与 < 1,000 tokens 常驻上下文税审计器（EXP-4）。

本模块将 Accord 定位为跨宿主中立治理与协同底座，把第三方 Skill（如领域的工程/写作卡带）视为可插拔弱依赖：
1. 纯标准库只读解析第三方 Skill 的 YAML frontmatter，绝不改写上游源文件；
2. 完整遵守原作者的 `disable-model-invocation: true` 边界，默认零自动侵入，仅按显式指定或高 VOI 门控按需路由，且严格限制单次装载上限；
3. 当本机未安装任何第三方卡带或目录不可读时，无感静默回退到宿主原生能力（weak-dependency fallback）；
4. 提供保守双语 token 估算器与只读 `< 1,000` tokens 常驻上下文税审计器，对存量超标入口输出只读审计告警而不强改实现。
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Mapping, Sequence


CARTRIDGE_SCHEMA = "yiyuan.accord.ecosystem_cartridges.v1"
CONTEXT_TAX_SCHEMA = "yiyuan.accord.context_tax_audit.v1"

_CJK_RE = re.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]")
_TOKEN_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
_DEFAULT_MAX_LOADED = 2


def _extract_frontmatter_lines(raw_text: str) -> list[str] | None:
    lines = raw_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    collected: list[str] = []
    for line in lines[1:]:
        if line.strip() in ("---", "..."):
            return collected
        collected.append(line)
    return None


def _strip_yaml_quotes(value: str) -> str:
    stripped = value.strip()
    if len(stripped) >= 2 and (
        (stripped.startswith('"') and stripped.endswith('"'))
        or (stripped.startswith("'") and stripped.endswith("'"))
    ):
        return stripped[1:-1]
    return stripped


def parse_skill_frontmatter(skill_md_path: str | Path) -> dict[str, Any]:
    """纯标准库只读解析 SKILL.md 的 YAML frontmatter 元数据（零外部依赖，绝不写文件）。"""
    path = Path(skill_md_path)
    raw_bytes = path.read_bytes()
    text = raw_bytes.decode("utf-8", errors="replace")
    fm_lines = _extract_frontmatter_lines(text)

    meta: dict[str, str] = {}
    if fm_lines is not None:
        current_key: str | None = None
        block_lines: list[str] = []

        def _flush_block() -> None:
            nonlocal current_key, block_lines
            if current_key is not None and block_lines:
                meta[current_key] = " ".join(part.strip() for part in block_lines if part.strip())
            current_key = None
            block_lines = []

        for line in fm_lines:
            if current_key is not None and (line.startswith(" ") or line.startswith("\t") or not line.strip()):
                if line.strip():
                    block_lines.append(line.strip())
                continue
            _flush_block()
            if ":" not in line or line.lstrip().startswith("#"):
                continue
            key_part, val_part = line.split(":", 1)
            key = key_part.strip()
            val = val_part.strip()
            if val in (">", "|", ">-", "|-"):
                current_key = key
                block_lines = []
            else:
                meta[key] = _strip_yaml_quotes(val)
        _flush_block()

    disable_raw = str(meta.get("disable-model-invocation", "")).strip().lower()
    disable_auto = disable_raw in ("true", "yes", "1")
    skill_name = meta.get("name") or path.parent.name
    description = meta.get("description", "")

    return {
        "name": skill_name,
        "description": description,
        "disableModelInvocation": disable_auto,
        "invocationPolicy": "explicit_or_voi_gated" if disable_auto else "auto_eligible",
        "bytes": len(raw_bytes),
        "sha256": sha256(raw_bytes).hexdigest(),
        "path": path.as_posix(),
        "hasFrontmatter": fm_lines is not None,
    }


def discover_cartridges(skill_roots: Sequence[str | Path]) -> dict[str, Any]:
    """跨根目录只读扫描可用第三方 Skill 卡带；若目录缺失则安全回退宿主原生能力。"""
    cartridges: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    scanned_roots: list[str] = []
    missing_roots: list[str] = []
    unreadable_roots: list[str] = []

    for raw_root in skill_roots:
        root = Path(raw_root)
        root_str = root.as_posix()
        try:
            if not root.exists() or not root.is_dir():
                missing_roots.append(root_str)
                continue
            children = sorted(root.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            unreadable_roots.append(root_str)
            continue

        scanned_roots.append(root_str)
        for child in children:
            if not child.is_dir():
                continue
            skill_md = child / "SKILL.md"
            try:
                if not skill_md.is_file():
                    continue
                entry = parse_skill_frontmatter(skill_md)
            except OSError:
                unreadable_roots.append(skill_md.as_posix())
                continue
            name = str(entry["name"])
            if name in seen_names:
                continue
            seen_names.add(name)
            entry["rootDirectory"] = root_str
            cartridges.append(entry)

    cartridges.sort(key=lambda item: str(item["name"]).lower())
    return {
        "schema": CARTRIDGE_SCHEMA,
        "readOnlyVerified": True,
        "fallbackMode": "host_native",
        "cartridgeCount": len(cartridges),
        "scannedRoots": scanned_roots,
        "missingRoots": missing_roots,
        "unreadableRoots": unreadable_roots,
        "cartridges": cartridges,
    }


def _tokenize_keywords(text: str) -> set[str]:
    lowered = text.lower()
    words = {tok for tok in _TOKEN_WORD_RE.findall(lowered) if len(tok) >= 2}
    cjk_chars = _CJK_RE.findall(text)
    words.update(cjk_chars)
    for idx in range(max(0, len(cjk_chars) - 1)):
        words.add(cjk_chars[idx] + cjk_chars[idx + 1])
    return words


def route_cartridge_for_task(
    task_summary: str,
    cartridges: Sequence[Mapping[str, Any]],
    *,
    explicit_skill: str | None = None,
    voi_score: float = 0.0,
    allow_voi_escalation: bool = False,
    max_loaded: int = _DEFAULT_MAX_LOADED,
) -> dict[str, Any]:
    """按需弱依赖路由第三方卡带：尊重 disable-model-invocation、严控加载数量并支持无卡带静默降级。"""
    if max_loaded <= 0:
        raise ValueError("max_loaded must be positive")
    if not (0.0 <= float(voi_score) <= 1.0):
        raise ValueError("voi_score must be between 0.0 and 1.0")

    if not cartridges:
        return {
            "selectedCartridges": [],
            "skippedProtectedCartridges": [],
            "fallbackMode": "host_native",
            "reason": "no_third_party_cartridges_available",
        }

    explicit_norm = explicit_skill.strip().lower() if explicit_skill else None
    task_tokens = _tokenize_keywords(task_summary)

    scored: list[tuple[int, str, Mapping[str, Any]]] = []
    skipped_protected: list[str] = []

    for item in cartridges:
        name = str(item.get("name", ""))
        desc = str(item.get("description", ""))
        disabled_auto = bool(item.get("disableModelInvocation"))
        is_explicit_match = explicit_norm is not None and name.lower() == explicit_norm

        if disabled_auto and not is_explicit_match:
            if not (allow_voi_escalation and float(voi_score) >= 0.70):
                skipped_protected.append(name)
                continue

        if is_explicit_match:
            scored.append((1000, name, item))
            continue

        item_tokens = _tokenize_keywords(f"{name} {desc}")
        overlap = len(task_tokens & item_tokens)
        if overlap > 0 and float(voi_score) >= 0.30:
            scored.append((overlap, name, item))

    scored.sort(key=lambda tup: (-tup[0], tup[1].lower()))
    selected = [
        {
            "name": str(item["name"]),
            "score": score,
            "invocationPolicy": str(item.get("invocationPolicy", "auto_eligible")),
            "disableModelInvocation": bool(item.get("disableModelInvocation")),
            "bytes": int(item.get("bytes", 0)),
        }
        for score, _name, item in scored[:max_loaded]
    ]

    if not selected:
        return {
            "selectedCartridges": [],
            "skippedProtectedCartridges": sorted(skipped_protected),
            "fallbackMode": "host_native",
            "reason": "no_eligible_cartridge_matched_or_voi_below_threshold",
        }

    return {
        "selectedCartridges": selected,
        "skippedProtectedCartridges": sorted(skipped_protected),
        "fallbackMode": "cartridge_augmented",
        "reason": "matched_within_tax_budget",
    }


def estimate_tokens_conservative(text: str) -> int:
    """保守双语 Token 估算器（确定性上界启发式：CJK 字符按 1.5 tokens，其余字符按每 3.5 字符 1 token）。"""
    if not text:
        return 0
    cjk_count = len(_CJK_RE.findall(text))
    non_cjk_count = max(0, len(text) - cjk_count)
    return int(math.ceil(cjk_count * 1.5) + math.ceil(non_cjk_count / 3.5))


def audit_context_tax(
    entries: Sequence[Mapping[str, Any]],
    *,
    resident_budget_tokens: int = 1000,
) -> dict[str, Any]:
    """对常驻启动指令/配置文件执行只读上下文税审计（默认红线 <= 1,000 tokens）。"""
    if resident_budget_tokens <= 0:
        raise ValueError("resident_budget_tokens must be positive")

    audited_entries: list[dict[str, Any]] = []
    missing_entries: list[str] = []
    total_bytes = 0
    total_tokens = 0

    for entry in entries:
        label = str(entry.get("label", entry.get("path", "<inline>")))
        if "text" in entry and entry["text"] is not None:
            text = str(entry["text"])
            byte_len = len(text.encode("utf-8"))
        elif "path" in entry and entry["path"] is not None:
            file_path = Path(str(entry["path"]))
            if not file_path.is_file():
                missing_entries.append(file_path.as_posix())
                continue
            raw_bytes = file_path.read_bytes()
            byte_len = len(raw_bytes)
            text = raw_bytes.decode("utf-8", errors="replace")
        else:
            raise ValueError(f"Context-tax entry {label!r} must provide either 'path' or 'text'")

        est_tokens = estimate_tokens_conservative(text)
        total_bytes += byte_len
        total_tokens += est_tokens
        audited_entries.append(
            {
                "label": label,
                "bytes": byte_len,
                "estimatedTokens": est_tokens,
            }
        )

    over_by = max(0, total_tokens - resident_budget_tokens)
    status = "within_budget" if over_by == 0 else "over_budget_audit_warning"

    return {
        "schema": CONTEXT_TAX_SCHEMA,
        "readOnlyAudit": True,
        "estimatorNote": "conservative_dual_script_upper_bound_heuristic",
        "residentBudgetTokens": resident_budget_tokens,
        "totalBytes": total_bytes,
        "totalEstimatedTokens": total_tokens,
        "overBudgetByTokens": over_by,
        "status": status,
        "missingEntries": missing_entries,
        "entries": audited_entries,
    }


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_disc = sub.add_parser("discover-cartridges", help="只读扫描本地第三方 Skill 卡带")
    p_disc.add_argument("--root", action="append", required=True, type=Path, help="要只读扫描的 Skill 根目录")
    p_disc.add_argument("--output", type=Path)

    p_route = sub.add_parser("route-cartridge", help="根据任务摘要与 VOI 门控按需路由卡带")
    p_route.add_argument("--task", required=True, help="任务需求摘要")
    p_route.add_argument("--root", action="append", required=True, type=Path)
    p_route.add_argument("--explicit-skill")
    p_route.add_argument("--voi", type=float, default=0.5)
    p_route.add_argument("--allow-voi-escalation", action="store_true")
    p_route.add_argument("--max-loaded", type=int, default=_DEFAULT_MAX_LOADED)

    p_tax = sub.add_parser("audit-tax", help="对指定常驻规则/上下文文件执行只读 <1K tokens 审计")
    p_tax.add_argument("--file", action="append", required=True, type=Path, help="常驻上下文文件路径")
    p_tax.add_argument("--budget", type=int, default=1000)
    p_tax.add_argument("--output", type=Path)

    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI 入口：只读发现生态卡带、执行边界化路由或运行 <1K tokens 常驻上下文税审计。"""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = _parse_args(argv)
    try:
        if args.command == "discover-cartridges":
            res = discover_cartridges(args.root)
            out = json.dumps(res, ensure_ascii=False, indent=2) + "\n"
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(out, encoding="utf-8")
            sys.stdout.write(out)
            return 0

        if args.command == "route-cartridge":
            disc = discover_cartridges(args.root)
            routed = route_cartridge_for_task(
                args.task,
                disc["cartridges"],
                explicit_skill=args.explicit_skill,
                voi_score=args.voi,
                allow_voi_escalation=args.allow_voi_escalation,
                max_loaded=args.max_loaded,
            )
            sys.stdout.write(json.dumps(routed, ensure_ascii=False, indent=2) + "\n")
            return 0

        if args.command == "audit-tax":
            entries = [{"label": p.name, "path": p} for p in args.file]
            audit = audit_context_tax(entries, resident_budget_tokens=args.budget)
            out = json.dumps(audit, ensure_ascii=False, indent=2) + "\n"
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(out, encoding="utf-8")
            sys.stdout.write(out)
            return 0
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
