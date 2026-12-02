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
        "invocationPolicy": "explicit_authorization_required" if disable_auto else "auto_eligible",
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


def build_host_selection_catalog(
    cartridges: Sequence[Mapping[str, Any]],
    *,
    include_protected: bool = True,
) -> list[dict[str, Any]]:
    """为宿主原生语义选通构建精简卡带目录，保留显式授权边界，不做跨语种硬编码词表替换。"""
    catalog: list[dict[str, Any]] = []
    for item in cartridges:
        disabled_auto = bool(item.get("disableModelInvocation"))
        if disabled_auto and not include_protected:
            continue
        catalog.append(
            {
                "name": str(item.get("name", "")),
                "description": str(item.get("description", "")),
                "disableModelInvocation": disabled_auto,
                "invocationPolicy": str(
                    item.get(
                        "invocationPolicy",
                        "explicit_authorization_required" if disabled_auto else "auto_eligible",
                    )
                ),
                "authorizationRequired": disabled_auto,
                "bytes": int(item.get("bytes", 0)),
                "sha256": str(item.get("sha256", "")),
                "path": str(item.get("path", "")),
            }
        )
    catalog.sort(key=lambda entry: str(entry["name"]).lower())
    return catalog


def load_verified_cartridge_original(
    cartridge: Mapping[str, Any],
    *,
    selected_by: str,
    authorization_basis: str,
) -> dict[str, Any]:
    """只读加载并校验已选卡带原件，按 SHA-256 核验磁盘内容后返回可审计交接载荷。"""
    raw_path = str(cartridge.get("path", ""))
    expected_sha = str(cartridge.get("sha256", ""))
    if not raw_path:
        return {
            "name": str(cartridge.get("name", "")),
            "selectedBy": selected_by,
            "authorizationBasis": authorization_basis,
            "loadedOriginalPath": "",
            "originalSha256": None,
            "originalBytes": 0,
            "originalVerified": False,
            "observedEffect": "original_path_missing",
            "originalContent": None,
        }

    path = Path(raw_path)
    try:
        raw_bytes = path.read_bytes()
    except OSError:
        return {
            "name": str(cartridge.get("name", "")),
            "selectedBy": selected_by,
            "authorizationBasis": authorization_basis,
            "loadedOriginalPath": path.as_posix(),
            "originalSha256": None,
            "originalBytes": 0,
            "originalVerified": False,
            "observedEffect": "original_missing_or_unreadable",
            "originalContent": None,
        }

    actual_sha = sha256(raw_bytes).hexdigest()
    verified = (not expected_sha) or (actual_sha == expected_sha)
    return {
        "name": str(cartridge.get("name", "")),
        "selectedBy": selected_by,
        "authorizationBasis": authorization_basis,
        "loadedOriginalPath": path.as_posix(),
        "originalSha256": actual_sha,
        "originalBytes": len(raw_bytes),
        "originalVerified": verified,
        "observedEffect": "verified_original_loaded" if verified else "sha256_mismatch",
        "originalContent": raw_bytes.decode("utf-8", errors="replace") if verified else None,
    }


def route_cartridge_for_task(
    task_summary: str,
    cartridges: Sequence[Mapping[str, Any]],
    *,
    explicit_skill: str | None = None,
    host_selected_skills: Sequence[str] | None = None,
    authorized_protected_skills: Sequence[str] | None = None,
    voi_score: float = 0.0,
    allow_voi_escalation: bool = False,
    max_loaded: int = _DEFAULT_MAX_LOADED,
    load_originals: bool = False,
    include_selection_catalog: bool = True,
) -> dict[str, Any]:
    """按需弱依赖路由第三方卡带：支持宿主语义选通交接、严守显式授权门禁、按需加载并校验原件。"""
    if max_loaded <= 0:
        raise ValueError("max_loaded must be positive")
    if not (0.0 <= float(voi_score) <= 1.0):
        raise ValueError("voi_score must be between 0.0 and 1.0")

    catalog = build_host_selection_catalog(cartridges) if include_selection_catalog else []

    if not cartridges:
        return {
            "status": "no_cartridges_available",
            "selectedCartridges": [],
            "skippedProtectedCartridges": [],
            "authorizationRequiredCartridges": [],
            "selectionCatalog": catalog,
            "fallbackMode": "host_native",
            "reason": "no_third_party_cartridges_available",
        }

    host_decision_provided = host_selected_skills is not None
    explicit_norm = explicit_skill.strip().lower() if explicit_skill else None
    host_selected_norms: dict[str, int] = {}
    for idx, raw_name in enumerate(host_selected_skills or ()):
        norm = str(raw_name).strip().lower()
        if norm and norm not in host_selected_norms:
            host_selected_norms[norm] = idx
    authorized_norms = {
        str(raw_name).strip().lower()
        for raw_name in (authorized_protected_skills or ())
        if str(raw_name).strip()
    }
    task_tokens = _tokenize_keywords(task_summary)

    scored: list[tuple[int, str, str, str, Mapping[str, Any]]] = []
    recommended_hits: list[tuple[int, str, dict[str, Any]]] = []
    skipped_protected: list[str] = []
    authorization_required: list[str] = []

    for item in cartridges:
        name = str(item.get("name", ""))
        name_norm = name.lower()
        desc = str(item.get("description", ""))
        disabled_auto = bool(item.get("disableModelInvocation"))
        inv_policy = str(
            item.get(
                "invocationPolicy",
                "explicit_authorization_required" if disabled_auto else "auto_eligible",
            )
        )
        is_explicit_match = explicit_norm is not None and name_norm == explicit_norm
        is_authorized_protected = is_explicit_match or (name_norm in authorized_norms)
        is_host_selected = host_decision_provided and (name_norm in host_selected_norms)

        # 词面重合仅作为推荐候选线索，绝不越过宿主语义裁决直接进入实际加载集
        item_tokens = _tokenize_keywords(f"{name} {desc}")
        matched_tokens = sorted(task_tokens & item_tokens)
        overlap = len(matched_tokens)
        if overlap > 0 and float(voi_score) >= 0.30:
            recommended_hits.append(
                (
                    overlap,
                    name_norm,
                    {
                        "name": name,
                        "overlapScore": overlap,
                        "matchedTokens": matched_tokens,
                        "disableModelInvocation": disabled_auto,
                        "invocationPolicy": inv_policy,
                    },
                )
            )

        if disabled_auto and not is_authorized_protected:
            skipped_protected.append(name)
            if is_host_selected or (allow_voi_escalation and float(voi_score) >= 0.70):
                authorization_required.append(name)
            continue

        auth_basis = "explicit_skill" if is_explicit_match else (
            "explicit_authorized_protected" if disabled_auto else "auto_eligible"
        )

        if is_explicit_match:
            scored.append((2000, "explicit_skill", auth_basis, name, item))
            continue

        if is_host_selected:
            rank_score = max(1001, 1500 - host_selected_norms[name_norm])
            scored.append((rank_score, "host_semantic_selection", auth_basis, name, item))

    recommended_hits.sort(key=lambda tup: (-tup[0], tup[1]))
    recommended_candidates = [entry for _ov, _nm, entry in recommended_hits]

    scored.sort(key=lambda tup: (-tup[0], tup[3].lower()))
    selected: list[dict[str, Any]] = []
    for score, selected_by, auth_basis, _name, item in scored[:max_loaded]:
        disabled_auto = bool(item.get("disableModelInvocation"))
        entry: dict[str, Any] = {
            "name": str(item["name"]),
            "score": score,
            "selectedBy": selected_by,
            "authorizationBasis": auth_basis,
            "invocationPolicy": str(
                item.get(
                    "invocationPolicy",
                    "explicit_authorization_required" if disabled_auto else "auto_eligible",
                )
            ),
            "disableModelInvocation": disabled_auto,
            "bytes": int(item.get("bytes", 0)),
            "path": str(item.get("path", "")),
            "sha256": str(item.get("sha256", "")),
            "observedEffect": "metadata_selected_only",
        }
        if load_originals:
            loaded = load_verified_cartridge_original(
                item,
                selected_by=selected_by,
                authorization_basis=auth_basis,
            )
            entry.update(
                {
                    "loadedOriginalPath": loaded["loadedOriginalPath"],
                    "originalSha256": loaded["originalSha256"],
                    "originalBytes": loaded["originalBytes"],
                    "originalVerified": loaded["originalVerified"],
                    "originalContent": loaded["originalContent"],
                    "observedEffect": loaded["observedEffect"],
                }
            )
        selected.append(entry)

    if not selected:
        if include_selection_catalog and catalog and task_summary.strip() and not host_decision_provided and explicit_norm is None:
            return {
                "status": "host_semantic_selection_required",
                "selectedCartridges": [],
                "recommendedCandidates": recommended_candidates,
                "skippedProtectedCartridges": sorted(skipped_protected),
                "authorizationRequiredCartridges": sorted(authorization_required),
                "selectionCatalog": catalog,
                "fallbackMode": "delegate_to_host_semantic_selection",
                "reason": "lexical_candidates_advisory_only_await_host_semantic_selection",
            }
        return {
            "status": "no_cartridge_selected",
            "selectedCartridges": [],
            "recommendedCandidates": recommended_candidates,
            "skippedProtectedCartridges": sorted(skipped_protected),
            "authorizationRequiredCartridges": sorted(authorization_required),
            "selectionCatalog": catalog,
            "fallbackMode": "host_native",
            "reason": "host_selected_empty_set" if host_decision_provided else "no_eligible_cartridge_selected_or_authorization_missing",
        }

    return {
        "status": "cartridges_selected",
        "selectedCartridges": selected,
        "recommendedCandidates": recommended_candidates,
        "skippedProtectedCartridges": sorted(skipped_protected),
        "authorizationRequiredCartridges": sorted(authorization_required),
        "selectionCatalog": catalog,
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
    """对常驻启动指令/配置文件执行只读上下文税审计：loadedEvidence 仅证明加载而不替代真实 token 观测，严格区分零、部分观测、完整观测与估算。"""
    if resident_budget_tokens <= 0:
        raise ValueError("resident_budget_tokens must be positive")

    audited_entries: list[dict[str, Any]] = []
    missing_entries: list[str] = []
    resident_bytes = 0
    total_readable_bytes = 0
    source_file_estimate_total = 0
    projected_resident_total = 0
    resident_estimate_total = 0
    on_demand_source_estimate_total = 0
    observed_partial_total = 0
    active_entry_count = 0
    observed_active_count = 0
    loaded_evidence_count = 0

    for entry in entries:
        label = str(entry.get("label", entry.get("path", "<inline>")))
        loading_mode = str(entry.get("loadingMode", "resident")).strip() or "resident"
        if loading_mode not in ("resident", "on_demand"):
            raise ValueError(f"Unsupported loadingMode {loading_mode!r} for entry {label!r}")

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
        loaded_evidence = bool(entry.get("loadedEvidence"))
        explicit_obs = entry.get("observedInjectedTokens")

        if explicit_obs is not None:
            if isinstance(explicit_obs, bool) or not isinstance(explicit_obs, int) or explicit_obs < 0:
                raise ValueError(f"observedInjectedTokens must be a non-negative integer for entry {label!r}")
            entry_observed: int | None = explicit_obs
        else:
            entry_observed = None

        on_demand_loaded = loaded_evidence or (entry_observed is not None and entry_observed > 0)
        projected_tokens = est_tokens if (loading_mode == "resident" or on_demand_loaded) else 0

        total_readable_bytes += byte_len
        source_file_estimate_total += est_tokens
        projected_resident_total += projected_tokens
        if loading_mode == "resident":
            resident_estimate_total += est_tokens
            resident_bytes += byte_len
        else:
            on_demand_source_estimate_total += est_tokens
            if on_demand_loaded:
                resident_bytes += byte_len

        if loaded_evidence:
            loaded_evidence_count += 1
        if loading_mode == "resident" or loaded_evidence or entry_observed is not None:
            active_entry_count += 1
            if entry_observed is not None:
                observed_active_count += 1
                observed_partial_total += entry_observed

        audited_entries.append(
            {
                "label": label,
                "loadingMode": loading_mode,
                "bytes": byte_len,
                "estimatedTokens": projected_tokens,
                "sourceFileEstimateTokens": est_tokens,
                "projectedResidentEstimateTokens": projected_tokens,
                "observedInjectedTokens": entry_observed,
                "loadedEvidence": loaded_evidence,
            }
        )

    coverage_complete = len(missing_entries) == 0
    if observed_active_count == 0:
        observed_injected_out: int | None = None
        observed_partial_out: int | None = None
        injection_status = (
            "loaded_evidence_tokens_unknown" if loaded_evidence_count > 0 else "unobserved_source_estimate_only"
        )
        budget_eval_tokens = projected_resident_total
        budget_basis = "projected_resident_source_estimate"
    elif (not coverage_complete) or (observed_active_count < active_entry_count):
        observed_injected_out = None
        observed_partial_out = observed_partial_total
        injection_status = "partial_observation_unknown"
        budget_eval_tokens = projected_resident_total
        budget_basis = "projected_resident_source_estimate"
    else:
        observed_injected_out = observed_partial_total
        observed_partial_out = observed_partial_total
        injection_status = "observed_zero" if observed_partial_total == 0 else "observed_with_evidence"
        budget_eval_tokens = observed_partial_total
        budget_basis = "observed_injected_tokens"

    if not coverage_complete:
        over_by: int | None = None
        status = "incomplete_coverage_unknown"
    else:
        over_by = max(0, budget_eval_tokens - resident_budget_tokens)
        status = "within_budget" if over_by == 0 else "over_budget_audit_warning"

    return {
        "schema": CONTEXT_TAX_SCHEMA,
        "readOnlyAudit": True,
        "estimatorNote": "conservative_dual_script_upper_bound_heuristic",
        "residentBudgetTokens": resident_budget_tokens,
        "coverageComplete": coverage_complete,
        "totalBytes": resident_bytes,
        "totalReadableSourceBytes": total_readable_bytes,
        "totalEstimatedTokens": projected_resident_total,
        "sourceFileEstimateTokens": source_file_estimate_total,
        "projectedResidentEstimateTokens": projected_resident_total,
        "observedInjectedTokens": observed_injected_out,
        "observedInjectedPartialTokens": observed_partial_out,
        "injectionObservationStatus": injection_status,
        "budgetBasis": budget_basis,
        "residentEstimatedTokens": resident_estimate_total,
        "onDemandSourceEstimateTokens": on_demand_source_estimate_total,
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
    p_route.add_argument("--host-selected", action="append", default=None)
    p_route.add_argument("--host-selected-empty", action="store_true")
    p_route.add_argument("--authorize-skill", action="append", default=[])
    p_route.add_argument("--load-originals", action="store_true")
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
            host_selected_arg = (
                [] if (args.host_selected is None and args.host_selected_empty) else args.host_selected
            )
            routed = route_cartridge_for_task(
                args.task,
                disc["cartridges"],
                explicit_skill=args.explicit_skill,
                host_selected_skills=host_selected_arg,
                authorized_protected_skills=args.authorize_skill,
                voi_score=args.voi,
                allow_voi_escalation=args.allow_voi_escalation,
                max_loaded=args.max_loaded,
                load_originals=args.load_originals,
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
