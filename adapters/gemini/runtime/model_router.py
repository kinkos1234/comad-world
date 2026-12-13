#!/usr/bin/env python3
"""Dynamic session-start model discovery and 3-Tier subagent router for Comad Gemini.

Queries the connected Antigravity Language Server (when ANTIGRAVITY_LS_ADDRESS and
ANTIGRAVITY_CSRF_TOKEN are present) to inspect live model availability, generation,
and remaining quota. Never pins static model versions in rules or skills.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request

MIN_HEALTHY_QUOTA = 0.08


def version_tuple(text):
    """Extract generation version tuple (e.g. 'Gemini 4' -> (4, 0), '5.5' -> (5, 5)), ignoring '120B' parameter counts."""
    cleaned = re.sub(r"\b\d+[BbMmKk]\b", "", text or "")
    match = re.search(r"(\d+)(?:\.(\d+))?", cleaned)
    if not match:
        return (0, 0)
    return (int(match.group(1)), int(match.group(2) or 0))


def effort_rank(text):
    lower = (text or "").lower()
    if "xhigh" in lower or "max" in lower:
        return 4
    if "high" in lower:
        return 3
    if "medium" in lower:
        return 2
    if "low" in lower:
        return 1
    return 2


def ls_post(address, token, method, payload=None):
    url = f"http://{address}/exa.language_server_pb.LanguageServerService/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload or {}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-codeium-csrf-token": token,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=2.5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def classify_candidate(label, model_id, tag_desc, provider):
    """Classify an available model into tier1 (deep), tier2 (workhorse), tier3 (routine), or cross_vendor."""
    name_text = f"{label} {model_id}".lower()
    full_text = f"{name_text} {tag_desc}".lower()
    if any(k in name_text for k in ("orchestrator", "image", "tab_", "sonar")):
        return None
    if provider and "GOOGLE" not in provider:
        return "cross_vendor"
    if any(k in name_text for k in ("claude", "gpt-", "openai", "anthropic")):
        return "cross_vendor"
    # Tier 3: speed/efficiency / flash-lite / hydrogen class
    if any(k in full_text for k in ("hydrogen", "flash-lite", "flash_lite", "flash lite", "speed and efficiency")):
        return "tier3_routine"
    # Tier 2: balanced reasoning & execution / neon / flash class
    if re.search(r"\b(neon|flash)\b", name_text):
        return "tier2_workhorse"
    # Tier 1: top frontier / advanced workflows / carbon / argon / pro / ultra class
    if re.search(r"\b(carbon|argon|pro|ultra)\b", name_text) or "advanced workflows" in full_text:
        return "tier1_deep"
    return "tier2_workhorse"


def parse_live_models(cascade_data, available_data):
    candidates = []
    seen_labels = set()

    for item in (cascade_data or {}).get("clientModelConfigs", []):
        label = item.get("label") or ""
        tag_title = item.get("tagTitle") or ""
        tag_desc = item.get("tagDescription") or ""
        if label:
            seen_labels.add(label)
        if not label or tag_title in ("Unavailable", "Notice") or "removed" in tag_desc.lower():
            continue
        quota_info = item.get("quotaInfo") or {}
        remaining = quota_info.get("remainingFraction")
        if remaining is None:
            continue
        model_id = (item.get("modelOrAlias") or {}).get("model") or label
        tier = classify_candidate(label, model_id, tag_desc, None)
        if not tier:
            continue
        candidates.append({
            "id": model_id,
            "label": label,
            "tier": tier,
            "remaining_quota": round(float(remaining), 4),
            "reset_time": quota_info.get("resetTime"),
            "version": list(version_tuple(label)),
            "effort": effort_rank(label),
            "healthy": float(remaining) >= MIN_HEALTHY_QUOTA,
        })

    models_map = ((available_data or {}).get("response") or {}).get("models") or {}
    for model_id, info in models_map.items():
        if not isinstance(info, dict):
            continue
        label = info.get("displayName") or ""
        if not label or label in seen_labels or model_id.endswith("-disabled"):
            continue
        quota_info = info.get("quotaInfo") or {}
        remaining = quota_info.get("remainingFraction")
        if remaining is None:
            continue
        tier = classify_candidate(label, model_id, "", info.get("modelProvider"))
        if not tier:
            continue
        candidates.append({
            "id": model_id,
            "label": label,
            "tier": tier,
            "remaining_quota": round(float(remaining), 4),
            "reset_time": quota_info.get("resetTime"),
            "version": list(version_tuple(label or model_id)),
            "effort": effort_rank(label or model_id),
            "healthy": float(remaining) >= MIN_HEALTHY_QUOTA,
        })

    return candidates


def select_best(candidates, tier_name, prefer_effort=3):
    pool = [c for c in candidates if c["tier"] == tier_name and c["healthy"]]
    if not pool:
        pool = [c for c in candidates if c["tier"] == tier_name]
    if not pool:
        return None
    # Sort by: healthy first, latest version tuple, closeness to preferred effort, remaining quota
    pool.sort(
        key=lambda c: (
            c["healthy"],
            tuple(c["version"]),
            -abs(c["effort"] - prefer_effort),
            c["remaining_quota"],
        ),
        reverse=True,
    )
    return pool[0]


def build_routing(candidates, session_model=None):
    t1 = select_best(candidates, "tier1_deep", prefer_effort=3)
    t2 = select_best(candidates, "tier2_workhorse", prefer_effort=3)
    t3 = select_best(candidates, "tier3_routine", prefer_effort=3)
    cv = select_best(candidates, "cross_vendor", prefer_effort=3)

    # Dynamic quota-aware parameter resolution for invoke_subagent / run_workflow
    t1_param = "pro"
    if t1 and not t1["healthy"] and (not t2 or t2["healthy"]):
        t1_param = "flash"

    t2_param = "flash"
    if t2 and not t2["healthy"] and (not t3 or t3["healthy"]):
        t2_param = "flash_lite"

    t3_param = "flash_lite"

    return {
        "schema_version": 1,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "session_model": session_model or "auto",
        "live_discovery": bool(candidates),
        "connected_model_count": len(candidates),
        "tiers": {
            "tier1_deep": {
                "subagent_model_param": t1_param,
                "active_model": t1["label"] if t1 else "Latest Connected Pro Tier (dynamic)",
                "remaining_quota": t1["remaining_quota"] if t1 else None,
                "roles": ["main-orchestrator", "nexus-architect", "volt-security-auditor", "nexus-debugger:escalation", "nexus-reviewer:high-risk"],
            },
            "tier2_workhorse": {
                "subagent_model_param": t2_param,
                "active_model": t2["label"] if t2 else "Latest Connected Flash Tier (dynamic)",
                "remaining_quota": t2["remaining_quota"] if t2 else None,
                "roles": ["research", "nexus-designer", "comad-sleep", "nexus-debugger:default", "nexus-reviewer:default", "comad-parallel:worker", "browser"],
            },
            "tier3_routine": {
                "subagent_model_param": t3_param,
                "active_model": t3["label"] if t3 else "Latest Connected Flash-Lite Tier (dynamic)",
                "remaining_quota": t3["remaining_quota"] if t3 else None,
                "roles": ["comment-sicko", "comad-routine", "run_workflow:bulk-sweep"],
            },
            "cross_vendor_panel": {
                "active_model": cv["label"] if cv else None,
                "remaining_quota": cv["remaining_quota"] if cv else None,
            },
        },
    }


def discover_and_cache(home=None, session_model=None, address=None, token=None):
    home = Path(home or os.environ.get("GEMINI_HOME", Path.home() / ".gemini")).expanduser().resolve()
    address = address or os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    token = token or os.environ.get("ANTIGRAVITY_CSRF_TOKEN")
    state_dir = home / ".comad/gemini"
    cache_path = state_dir / "model-routing-live.json"

    candidates = []
    if address and token:
        try:
            cascade = ls_post(address, token, "GetCascadeModelConfigData")
            available = ls_post(address, token, "GetAvailableModels")
            candidates = parse_live_models(cascade, available)
        except (OSError, ValueError, urllib.error.URLError):
            candidates = []

    if not candidates and cache_path.is_file() and cache_path.resolve().is_relative_to(home):
        try:
            cached = json.loads(cache_path.read_text())
            if isinstance(cached, dict) and "tiers" in cached:
                if session_model:
                    cached["session_model"] = session_model
                return cached
        except (OSError, ValueError):
            pass

    routing = build_routing(candidates, session_model=session_model)
    try:
        if state_dir.exists() or candidates:
            state_dir.mkdir(parents=True, exist_ok=True)
            if cache_path.parent.resolve().is_relative_to(home):
                cache_path.write_text(json.dumps(routing, ensure_ascii=False, indent=2) + "\n")
    except OSError:
        pass
    return routing


def summary_line(routing):
    tiers = routing.get("tiers", {})
    t1 = tiers.get("tier1_deep", {})
    t2 = tiers.get("tier2_workhorse", {})
    t3 = tiers.get("tier3_routine", {})

    def fmt(t):
        q = f", quota {int(round(t['remaining_quota'] * 100))}%" if isinstance(t.get("remaining_quota"), (int, float)) else ""
        return f"Model=\"{t.get('subagent_model_param')}\" → {t.get('active_model')}{q}"

    return (
        "Comad Dynamic Model Router (세션 실시간 모델 분장): "
        f"[Tier 1 고난도/설계/보안] {fmt(t1)} | "
        f"[Tier 2 주력 탐색/구현/검증] {fmt(t2)} | "
        f"[Tier 3 초경량 주석사냥/반복팬아웃] {fmt(t3)}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path(os.environ.get("GEMINI_HOME", Path.home() / ".gemini")))
    parser.add_argument("--session-model", default=None)
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    routing = discover_and_cache(args.home, session_model=args.session_model)
    if args.summary:
        print(summary_line(routing))
    else:
        print(json.dumps(routing, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
