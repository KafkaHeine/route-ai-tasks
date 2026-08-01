#!/usr/bin/env python3
"""Discover, rank, and safely invoke the user's subscribed model CLIs."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


PROVIDERS = ("codex", "grok", "kimi", "antigravity")

PROVIDER_CANDIDATES = {
    "codex": [
        "codex",
        str(Path.home() / "AppData/Roaming/npm/codex.cmd"),
        str(Path.home() / "AppData/Roaming/npm/codex"),
        "/Applications/ChatGPT.app/Contents/Resources/codex",
    ],
    "grok": [
        "grok",
        str(Path.home() / ".grok/bin/grok.exe"),
        str(Path.home() / ".grok/bin/grok"),
    ],
    "kimi": [
        "kimi",
        str(Path.home() / ".kimi-code/bin/kimi.exe"),
        str(Path.home() / ".kimi-code/bin/kimi"),
    ],
    "antigravity": [
        "agy",
        str(Path.home() / "AppData/Local/agy/bin/agy.exe"),
        str(Path.home() / "AppData/Local/agy/bin/agy"),
        str(Path.home() / ".local/bin/agy"),
    ],
    # Prefer CLI binary on Windows; GUI codexbar.exe does not emit usage JSON.
    "codexbar": [
        "codexbar-cli",
        "codexbar-cli.exe",
        str(Path.home() / "AppData/Local/Programs/CodexBar/codexbar-cli.exe"),
        "codexbar",
        str(Path.home() / "AppData/Local/Programs/CodexBar/codexbar.exe"),
        "/opt/homebrew/bin/codexbar",
        "/usr/local/bin/codexbar",
    ],
}

VERSION_ARGS = {
    "codex": ["--version"],
    "grok": ["--version"],
    "kimi": ["--version"],
    "antigravity": ["--version"],
}

DEFAULT_MODELS = {
    "codex": "gpt-5.6-terra",
    "grok": "grok-4.5",
    "kimi": "kimi-code/k3-256k",
    "antigravity": "gemini-3.6-flash-medium",
}

CURRENT_ROUTE_MODELS = {
    "codex": (
        "gpt-5.6-sol",
        "gpt-5.6-terra",
        "gpt-5.6-luna",
    ),
    "grok": ("grok-4.5",),
    "kimi": (
        "kimi-code/k3-256k",
        "kimi-code/k3",
        "kimi-code/kimi-for-coding",
        "kimi-code/kimi-for-coding-highspeed",
    ),
    "antigravity": (
        "gemini-3.6-flash-low",
        "gemini-3.6-flash-medium",
        "gemini-3.6-flash-high",
        "gemini-3.5-flash-low",
        "gemini-3.5-flash-medium",
        "gemini-3.5-flash-high",
        "gemini-3.1-pro-low",
        "gemini-3.1-pro-high",
        "claude-sonnet-4-6",
        "claude-opus-4-6-thinking",
        "gpt-oss-120b-medium",
    ),
}

CODEX_EFFORTS = {
    "gpt-5.6-sol": ("low", "medium", "high", "xhigh", "max", "ultra"),
    "gpt-5.6-terra": ("low", "medium", "high", "xhigh", "max", "ultra"),
    "gpt-5.6-luna": ("low", "medium", "high", "xhigh", "max"),
}

TAG_KEYWORDS = {
    "code": (
        "代码",
        "编程",
        "程序",
        "开发",
        "实现",
        "bug",
        "debug",
        "修复",
        "测试",
        "编译",
        "重构",
        "仓库",
        "脚本",
        "终端",
        "code",
        "coding",
        "repository",
        "repo",
        "terminal",
        "implementation",
        "migration",
    ),
    "local_repo": (
        "这个仓库",
        "当前仓库",
        "本地文件",
        "本地项目",
        "运行测试",
        "修改文件",
        "working tree",
        "this repo",
        "local repo",
        "run tests",
    ),
    "hard": (
        "复杂",
        "困难",
        "疑难",
        "高难度",
        "深度",
        "重大",
        "关键",
        "hard",
        "complex",
        "difficult",
        "critical",
        "deep reasoning",
    ),
    "deep_code": (
        "根因",
        "跨仓库",
        "跨文件",
        "大型代码库",
        "疑难 bug",
        "安全审查",
        "代码审查",
        "长时间 agent",
        "root cause",
        "cross-repo",
        "large codebase",
        "critical review",
        "security review",
        "long-horizon",
    ),
    "architecture": (
        "架构",
        "系统设计",
        "技术方案",
        "迁移方案",
        "architecture",
        "system design",
        "technical design",
    ),
    "algorithm": (
        "算法",
        "数学",
        "科学推理",
        "科研",
        "性能工程",
        "gpu kernel",
        "compiler",
        "algorithm",
        "mathematics",
        "scientific",
        "optimization",
    ),
    "frontend": (
        "前端",
        "网页",
        "页面",
        "ui",
        "ux",
        "react",
        "vue",
        "css",
        "frontend",
        "web app",
    ),
    "design": (
        "视觉完成度",
        "设计感",
        "动效",
        "动画",
        "3d",
        "交互设计",
        "还原设计",
        "polish",
        "visual design",
        "animation",
        "interactive",
    ),
    "x_research": (
        "x.com",
        "twitter",
        "推特",
        "x 上",
        "x上",
        "x 平台",
        "x平台",
        "社交媒体舆情",
        "social sentiment",
    ),
    "current": (
        "最新",
        "实时",
        "今天",
        "刚刚",
        "新闻",
        "热点",
        "近期",
        "current",
        "latest",
        "breaking",
        "today",
        "news",
    ),
    "research": (
        "调研",
        "研究",
        "搜集资料",
        "查证",
        "资料综合",
        "research",
        "investigate",
        "source",
    ),
    "critique": (
        "反驳",
        "批判",
        "反例",
        "质疑",
        "红队",
        "第二意见",
        "critique",
        "counterexample",
        "red team",
        "adversarial",
    ),
    "chinese_docs": (
        "中文",
        "长文",
        "笔录",
        "访谈",
        "合同",
        "中文报告",
        "中文论文",
        "中文写作",
        "中文资料",
        "chinese",
    ),
    "long_context": (
        "长上下文",
        "长文档",
        "多份文档",
        "大量资料",
        "数百页",
        "巨型仓库",
        "long context",
        "long document",
        "large document",
        "many documents",
    ),
    "image": (
        "图片",
        "图像",
        "截图",
        "照片",
        "图表",
        "ocr",
        "image",
        "screenshot",
        "diagram",
        "chart",
    ),
    "video": (
        "视频",
        "录屏",
        "影片",
        "video",
        "screen recording",
    ),
    "audio": (
        "音频",
        "录音",
        "语音",
        "audio",
        "recording",
    ),
    "simple": (
        "简单",
        "小改",
        "单文件",
        "机械",
        "批量",
        "格式化",
        "提取",
        "分类",
        "补全",
        "routine",
        "simple",
        "small fix",
        "single file",
        "extract",
        "classify",
        "autocomplete",
    ),
    "speed": (
        "快",
        "快速",
        "速度优先",
        "低延迟",
        "马上",
        "highspeed",
        "fast",
        "quick",
        "latency",
    ),
    "quality": (
        "质量优先",
        "最高质量",
        "一次做对",
        "严谨",
        "quality first",
        "best quality",
        "most accurate",
    ),
    "quota": (
        "节省额度",
        "省额度",
        "额度优先",
        "成本优先",
        "quota",
        "cost efficient",
        "save credits",
    ),
    "second_opinion": (
        "独立意见",
        "第二意见",
        "交叉验证",
        "对照答案",
        "second opinion",
        "independent review",
        "cross-check",
    ),
    "tool_heavy": (
        "大量工具",
        "反复测试",
        "长编译",
        "shell 密集",
        "mcp",
        "tool-heavy",
        "long compile",
        "many tool calls",
    ),
    "multiagent": (
        "多代理",
        "多智能体",
        "多个 agent",
        "multi-agent",
        "multiagent",
    ),
    "compatibility": (
        "兼容性",
        "回归比较",
        "3.5",
        "compatibility",
        "regression comparison",
    ),
}


def resolve_executable(provider: str) -> str | None:
    for candidate in PROVIDER_CANDIDATES[provider]:
        # bare name without path separators
        bare = ("/" not in candidate) and (os.sep not in candidate)
        if bare and not candidate.lower().endswith((".exe", ".cmd", ".bat")):
            resolved = shutil.which(candidate)
            if resolved:
                return resolved
            continue

        path = Path(candidate).expanduser()
        if path.is_file():
            return str(path)

        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    return None


def run_capture(
    command: list[str],
    *,
    cwd: str | None = None,
    input_text: str | None = None,
    timeout: int = 20,
    env_updates: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = None
    if env_updates:
        env = os.environ.copy()
        env.update(env_updates)
    return subprocess.run(
        command,
        cwd=cwd,
        input=input_text,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
        env=env,
    )


def _discover_codex_models() -> tuple[list[dict[str, Any]], str]:
    cache_path = Path.home() / ".codex/models_cache.json"
    if not cache_path.is_file():
        return [], "models-cache-missing"
    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [], "invalid-models-cache"
    rows = payload.get("models") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return [], "invalid-models-cache"
    models: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict) or row.get("visibility") == "hide":
            continue
        model_id = row.get("slug")
        if not isinstance(model_id, str):
            continue
        effort_rows = row.get("supported_reasoning_levels")
        efforts = []
        if isinstance(effort_rows, list):
            efforts = [
                item["effort"]
                for item in effort_rows
                if isinstance(item, dict) and isinstance(item.get("effort"), str)
            ]
        models.append(
            {
                "id": model_id,
                "displayName": row.get("display_name"),
                "description": row.get("description"),
                "contextTokens": row.get("context_window"),
                "efforts": efforts,
            }
        )
    return models, str(cache_path)


def _discover_grok_models(executable: str) -> tuple[list[dict[str, Any]], str]:
    try:
        result = run_capture([executable, "models"], timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return [], "models-command-failed"
    text = "\n".join((result.stdout, result.stderr))
    found: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^\s*(?:\*\s*)?(grok-[A-Za-z0-9._-]+)", line)
        if match and match.group(1) not in found:
            found.append(match.group(1))
    return (
        [
            {
                "id": model_id,
                "efforts": ["low", "medium", "high"],
                "reasoning": "always-on",
            }
            for model_id in found
        ],
        "grok models",
    )


def _discover_kimi_models(executable: str) -> tuple[list[dict[str, Any]], str]:
    try:
        result = run_capture(
            [executable, "provider", "list", "--json"], timeout=15
        )
    except (OSError, subprocess.TimeoutExpired):
        return [], "provider-list-failed"
    try:
        payload = json.loads(result.stdout)
    except (json.JSONDecodeError, TypeError):
        return [], "invalid-provider-list-json"
    rows = payload.get("models") if isinstance(payload, dict) else None
    if not isinstance(rows, dict):
        return [], "invalid-provider-list-json"
    models: list[dict[str, Any]] = []
    for alias, row in rows.items():
        if not isinstance(alias, str) or not isinstance(row, dict):
            continue
        efforts: list[str] = []
        if alias.endswith("/k3") or alias.endswith("/k3-256k"):
            efforts = ["low", "high", "max"]
        models.append(
            {
                "id": alias,
                "upstreamModel": row.get("model"),
                "contextTokens": row.get("max_context_size")
                or row.get("maxContextSize"),
                "capabilities": row.get("capabilities") or [],
                "efforts": efforts,
                "reasoning": (
                    "configurable"
                    if efforts
                    else "always-on"
                ),
            }
        )
    return models, "kimi provider list --json"


def _discover_antigravity_models(
    executable: str,
) -> tuple[list[dict[str, Any]], str]:
    try:
        result = run_capture([executable, "models"], timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return [], "models-command-failed"
    known = set(CURRENT_ROUTE_MODELS["antigravity"])
    found: list[str] = []
    for line in result.stdout.splitlines():
        model_id = line.strip()
        if model_id in known and model_id not in found:
            found.append(model_id)
    models = []
    for model_id in found:
        effective_effort = None
        suffix = model_id.rsplit("-", 1)[-1]
        if suffix in {"low", "medium", "high"}:
            effective_effort = suffix
        elif model_id.startswith("claude-"):
            effective_effort = "antigravity-managed-thinking"
        elif model_id == "gpt-oss-120b-medium":
            effective_effort = "medium"
        models.append(
            {
                "id": model_id,
                "effectiveEffort": effective_effort,
            }
        )
    return models, "agy models"


def discover_provider_models(
    provider: str, executable: str
) -> tuple[list[dict[str, Any]], str]:
    if provider == "codex":
        return _discover_codex_models()
    if provider == "grok":
        return _discover_grok_models(executable)
    if provider == "kimi":
        return _discover_kimi_models(executable)
    if provider == "antigravity":
        return _discover_antigravity_models(executable)
    return [], "unsupported-provider"


def _doctor_provider(provider: str) -> tuple[str, dict[str, Any]]:
    executable = resolve_executable(provider)
    item: dict[str, Any] = {
        "available": bool(executable),
        "executable": executable,
        "version": None,
        "models": [],
        "modelsSource": None,
    }
    if not executable:
        return provider, item
    try:
        result = run_capture(
            [executable, *VERSION_ARGS[provider]], timeout=8
        )
        version_text = (result.stdout or result.stderr).strip().splitlines()
        item["version"] = version_text[0] if version_text else None
    except (OSError, subprocess.TimeoutExpired):
        pass
    models, source = discover_provider_models(provider, executable)
    item["models"] = models
    item["modelsSource"] = source
    return provider, item


def doctor() -> dict[str, Any]:
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=len(PROVIDERS)
    ) as executor:
        rows = executor.map(_doctor_provider, PROVIDERS)
        providers = dict(rows)
    providers["codexbar"] = {
        "available": bool(resolve_executable("codexbar")),
        "executable": resolve_executable("codexbar"),
    }
    return {"providers": providers}


def collect_windows(usage: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse CodexBar usage windows (camelCase or snake_case)."""

    def _used_percent(window: dict[str, Any]) -> float | None:
        for key in ("usedPercent", "used_percent"):
            value = window.get(key)
            if isinstance(value, (int, float)):
                return float(value)
        return None

    def _resets_at(window: dict[str, Any]) -> Any:
        return window.get("resetsAt", window.get("resets_at"))

    def _is_informational(window: dict[str, Any]) -> bool:
        return bool(window.get("isInformational", window.get("is_informational")))

    windows: list[dict[str, Any]] = []
    for key in ("primary", "secondary", "model_specific", "modelSpecific"):
        window = usage.get(key)
        if not isinstance(window, dict):
            continue
        used = _used_percent(window)
        if used is None or _is_informational(window):
            continue
        windows.append(
            {
                "name": key,
                "remainingPercent": round(100 - used, 2),
                "resetsAt": _resets_at(window),
            }
        )

    extras = usage.get("extraRateWindows", usage.get("extra_rate_windows"))
    if isinstance(extras, list):
        for extra in extras:
            if not isinstance(extra, dict):
                continue
            window = extra.get("window")
            if not isinstance(window, dict):
                continue
            used = _used_percent(window)
            if used is None or _is_informational(window):
                continue
            windows.append(
                {
                    "name": extra.get("title")
                    or extra.get("id")
                    or "extra",
                    "remainingPercent": round(100 - used, 2),
                    "resetsAt": _resets_at(window),
                }
            )
    return windows


def quota_state(
    remaining: float | None,
    *,
    cli_available: bool = True,
) -> str:
    if not cli_available:
        return "unavailable"
    if remaining is None:
        return "unknown"
    if remaining <= 5:
        return "critical"
    if remaining <= 20:
        return "low"
    return "ok"


def summarize_windows(windows: list[dict[str, Any]]) -> dict[str, Any]:
    remaining = min(
        (
            float(window["remainingPercent"])
            for window in windows
            if isinstance(window.get("remainingPercent"), (int, float))
        ),
        default=None,
    )
    return {
        "state": quota_state(remaining),
        "remainingPercent": remaining,
        "windows": windows,
    }


def quota_families(
    provider: str, windows: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    if provider != "antigravity":
        return {"all": summarize_windows(windows)}

    def _name(window: dict[str, Any]) -> str:
        return str(window.get("name", "")).casefold()

    gemini = [
        window for window in windows if _name(window).startswith("gemini")
    ]
    claude_gpt = [
        window
        for window in windows
        if (
            "claude" in _name(window)
            or "gpt-oss" in _name(window)
            or "claude/gpt" in _name(window)
        )
    ]
    return {
        "gemini": summarize_windows(gemini),
        "claude-gpt": summarize_windows(claude_gpt),
    }



def _load_grok_auth_key() -> tuple[str | None, str | None]:
    """Return (access_token_or_key, user_id) for Grok CLI billing.

    Sources (first hit wins):
    1. ~/.grok/auth.json  (Grok Build / grok login)
    2. Hermes auth.json xai-oauth tokens (same OAuth client/scope on this machine)
    """
    # 1) Grok CLI auth store
    grok_auth = Path.home() / ".grok" / "auth.json"
    if grok_auth.is_file():
        try:
            payload = json.loads(grok_auth.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = None
        if isinstance(payload, dict):
            for value in payload.values():
                if not isinstance(value, dict):
                    continue
                key = value.get("key") or value.get("access_token")
                if isinstance(key, str) and key:
                    user_id = value.get("user_id") or value.get("principal_id")
                    return key, user_id if isinstance(user_id, str) else None

    # 2) Hermes xAI OAuth (Windows setups often keep a fresher token here)
    hermes_candidates = [
        Path.home() / "AppData/Local/hermes/auth.json",
        Path(os.environ.get("LOCALAPPDATA", "")) / "hermes" / "auth.json",
    ]
    for auth_path in hermes_candidates:
        if not auth_path.is_file():
            continue
        try:
            payload = json.loads(auth_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        providers = payload.get("providers") if isinstance(payload, dict) else None
        if not isinstance(providers, dict):
            continue
        xai = providers.get("xai-oauth")
        if not isinstance(xai, dict):
            continue
        tokens = xai.get("tokens") if isinstance(xai.get("tokens"), dict) else {}
        key = tokens.get("access_token") or xai.get("access_token")
        if isinstance(key, str) and key:
            return key, None
    return None, None


def _query_grok_weekly_billing(timeout: int = 20) -> dict[str, Any] | None:
    """Read SuperGrok weekly included usage via Grok CLI billing API.

    CodexBar often cannot read Grok cookies on Windows (Chrome ABE). The Grok
    CLI token path exposes weekly creditUsagePercent with Build/Chat split.
    """
    import urllib.error
    import urllib.request

    token, user_id = _load_grok_auth_key()
    if not token:
        return None

    headers = {
        "Authorization": f"Bearer {token}",
        "X-XAI-Token-Auth": "xai-grok-cli",
        "Accept": "application/json",
        "User-Agent": "route-ai-tasks/routerctl",
        "x-grok-client-mode": "cli",
        "x-grok-client-version": "routerctl",
    }
    if user_id:
        headers["x-userid"] = user_id

    url = "https://cli-chat-proxy.grok.com/v1/billing?format=credits"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None

    config = payload.get("config") if isinstance(payload, dict) else None
    if not isinstance(config, dict):
        return None

    credit_used = config.get("creditUsagePercent")
    if not isinstance(credit_used, (int, float)):
        return None

    remaining = round(max(0.0, 100.0 - float(credit_used)), 2)
    period = (
        config.get("currentPeriod")
        if isinstance(config.get("currentPeriod"), dict)
        else {}
    )
    resets_at = period.get("end") or config.get("billingPeriodEnd")

    windows: list[dict[str, Any]] = [
        {
            "name": "weekly-included",
            "remainingPercent": remaining,
            "resetsAt": resets_at,
            "usedPercent": float(credit_used),
        }
    ]

    products = config.get("productUsage")
    if isinstance(products, list):
        for row in products:
            if not isinstance(row, dict):
                continue
            product = str(row.get("product") or "product")
            used = row.get("usagePercent")
            if not isinstance(used, (int, float)):
                continue
            windows.append(
                {
                    "name": product,
                    "remainingPercent": round(max(0.0, 100.0 - float(used)), 2),
                    "resetsAt": resets_at,
                    "usedPercent": float(used),
                }
            )

    prepaid = config.get("prepaidBalance")
    on_demand_used = config.get("onDemandUsed")
    extra: dict[str, Any] = {
        "source": "grok-cli-billing",
        "periodType": period.get("type"),
        "periodStart": period.get("start") or config.get("billingPeriodStart"),
        "periodEnd": resets_at,
        "creditUsagePercent": float(credit_used),
        "prepaidBalance": (
            prepaid.get("val") if isinstance(prepaid, dict) else prepaid
        ),
        "onDemandUsed": (
            on_demand_used.get("val")
            if isinstance(on_demand_used, dict)
            else on_demand_used
        ),
    }

    cli_available = bool(resolve_executable("grok"))
    state = quota_state(remaining, cli_available=cli_available)
    return {
        "provider": "grok",
        "state": state,
        "eligible": cli_available and state != "critical",
        "cliAvailable": cli_available,
        "reason": None,
        "remainingPercent": remaining,
        "windows": windows,
        "quotaFamilies": {"all": summarize_windows(windows)},
        "details": extra,
    }


def _unknown_status(
    provider: str,
    cli_available: bool,
    reason: str,
    *,
    state: str = "unknown",
) -> dict[str, Any]:
    return {
        "provider": provider,
        "state": state,
        "eligible": cli_available and state != "critical",
        "cliAvailable": cli_available,
        "reason": reason,
        "remainingPercent": None,
        "windows": [],
        "quotaFamilies": {},
    }


def _query_provider_status_once(
    provider: str, timeout: int
) -> dict[str, Any]:
    executable = resolve_executable("codexbar")
    cli_available = bool(resolve_executable(provider))
    if not executable:
        if provider == "grok":
            grok = _query_grok_weekly_billing(timeout=timeout)
            if grok:
                return grok
        return _unknown_status(
            provider, cli_available, "codexbar-not-installed"
        )
    try:
        result = run_capture(
            [
                executable,
                "usage",
                "--provider",
                provider,
                "--format",
                "json",
            ],
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        status = _unknown_status(provider, cli_available, "codexbar-timeout")
        if provider == "grok":
            grok = _query_grok_weekly_billing(timeout=timeout)
            if grok:
                return grok
        return status
    except OSError:
        status = _unknown_status(
            provider, cli_available, "codexbar-execution-error"
        )
        if provider == "grok":
            grok = _query_grok_weekly_billing(timeout=timeout)
            if grok:
                return grok
        return status

    try:
        payload = json.loads(result.stdout)
        item = payload[0] if isinstance(payload, list) and payload else payload
    except (json.JSONDecodeError, TypeError):
        status = _unknown_status(
            provider, cli_available, "invalid-codexbar-json"
        )
        if provider == "grok":
            grok = _query_grok_weekly_billing(timeout=timeout)
            if grok:
                return grok
        return status

    if not isinstance(item, dict):
        item = {}

    err = item.get("error")
    if isinstance(err, dict):
        status = _unknown_status(
            provider,
            cli_available,
            err.get("kind") or err.get("code") or "provider-error",
            state="error",
        )
        if provider == "grok":
            grok = _query_grok_weekly_billing(timeout=timeout)
            if grok:
                return grok
        return status
    if isinstance(err, str) and err.strip():
        short = err.strip().splitlines()[0][:120]
        status = _unknown_status(
            provider, cli_available, short or "provider-error", state="error"
        )
        if provider == "grok":
            grok = _query_grok_weekly_billing(timeout=timeout)
            if grok:
                return grok
        return status

    usage = item.get("usage") if isinstance(item.get("usage"), dict) else {}
    windows = collect_windows(usage)
    summary = summarize_windows(windows)

    if provider == "grok" and not windows:
        grok = _query_grok_weekly_billing(timeout=timeout)
        if grok:
            return grok

    state = quota_state(
        summary["remainingPercent"], cli_available=cli_available
    )
    return {
        "provider": provider,
        "state": state,
        "eligible": cli_available and state != "critical",
        "cliAvailable": cli_available,
        "reason": None,
        "remainingPercent": summary["remainingPercent"],
        "windows": windows,
        "quotaFamilies": quota_families(provider, windows),
    }


def query_provider_status(provider: str, timeout: int) -> dict[str, Any]:
    result = _query_provider_status_once(provider, timeout)
    transient_reasons = {
        "codexbar-timeout",
        "codexbar-execution-error",
        "invalid-codexbar-json",
    }
    reason = result.get("reason") or ""
    retry = result.get("state") == "error" or result.get(
        "reason"
    ) in transient_reasons or (
        isinstance(reason, str) and "cookie" in reason.casefold()
    )
    if retry:
        result = _query_provider_status_once(provider, timeout)
    if (
        provider == "grok"
        and result.get("remainingPercent") is None
        and result.get("state") in {"unknown", "error"}
    ):
        grok = _query_grok_weekly_billing(timeout=timeout)
        if grok:
            return grok
    return result


def status(timeout: int) -> dict[str, Any]:
    with concurrent.futures.ThreadPoolExecutor(
        max_workers=len(PROVIDERS)
    ) as executor:
        future_by_provider = {
            provider: executor.submit(
                query_provider_status, provider, timeout
            )
            for provider in PROVIDERS
        }
        providers = [
            future_by_provider[provider].result() for provider in PROVIDERS
        ]
    return {"providers": providers}


def classify_task(task: str, priority: str) -> dict[str, Any]:
    lowered = task.casefold()
    matches: dict[str, list[str]] = {}
    for tag, keywords in TAG_KEYWORDS.items():
        hit = [
            keyword
            for keyword in keywords
            if keyword.casefold() in lowered
        ]
        if hit:
            matches[tag] = hit
    tags = set(matches)
    weak_simple_terms = {
        "提取",
        "分类",
        "格式化",
        "extract",
        "classify",
    }
    heavy_tags = {
        "video",
        "audio",
        "long_context",
        "hard",
        "tool_heavy",
    }
    if (
        "simple" in tags
        and heavy_tags & tags
        and set(matches["simple"]) <= weak_simple_terms
    ):
        tags.remove("simple")
        del matches["simple"]
    if priority in {"quality", "speed", "quota"}:
        tags.add(priority)
    return {
        "tags": sorted(tags),
        "matches": matches,
        "priority": priority,
    }


def _candidate(
    provider: str,
    model: str,
    *,
    score: float,
    effort: str | None,
    effective_effort: str,
) -> dict[str, Any]:
    return {
        "provider": provider,
        "model": model,
        "effort": effort,
        "effectiveEffort": effective_effort,
        "score": score,
        "reasons": [],
        "eligible": True,
    }


def _add(
    candidate: dict[str, Any],
    condition: bool,
    points: float,
    reason: str,
) -> None:
    if condition:
        candidate["score"] += points
        if reason not in candidate["reasons"]:
            candidate["reasons"].append(reason)


def codex_effort(model: str, tags: set[str]) -> str:
    if model == "gpt-5.6-luna":
        return "low" if {"speed", "simple"} & tags else "medium"
    if model == "gpt-5.6-terra":
        return "high" if {"hard", "deep_code", "quality"} & tags else "medium"
    if {"multiagent", "quality"} <= tags or {
        "deep_code",
        "quality",
    } <= tags:
        return "max"
    if "deep_code" in tags:
        return "xhigh"
    if {"hard", "architecture", "algorithm"} & tags:
        return "high"
    return "medium"


def grok_effort(tags: set[str]) -> str:
    if {"hard", "deep_code", "quality", "multiagent"} & tags:
        return "high"
    if {"simple", "speed"} & tags and not {
        "research",
        "current",
        "x_research",
    } & tags:
        return "low"
    return "medium"


def kimi_effort(model: str, tags: set[str]) -> tuple[str | None, str]:
    if model.endswith("/k3") or model.endswith("/k3-256k"):
        if {"deep_code", "algorithm", "multiagent"} & tags or {
            "hard",
            "quality",
        } <= tags:
            return "max", "max"
        if {"simple", "speed"} & tags and "hard" not in tags:
            return "low", "low"
        return "high", "high"
    return None, "always-on-thinking"


def model_candidates(profile: dict[str, Any]) -> list[dict[str, Any]]:
    tags = set(profile["tags"])
    candidates: list[dict[str, Any]] = []

    for model, base in (
        ("gpt-5.6-sol", 0),
        ("gpt-5.6-terra", 2),
        ("gpt-5.6-luna", 0),
    ):
        effort = codex_effort(model, tags)
        item = _candidate(
            "codex",
            model,
            score=base,
            effort=effort,
            effective_effort=effort,
        )
        if model == "gpt-5.6-sol":
            _add(item, "code" in tags, 6, "frontier agentic coding")
            _add(item, "local_repo" in tags, 5, "local repo and terminal fit")
            _add(item, "hard" in tags, 5, "hard reasoning")
            _add(item, "deep_code" in tags, 8, "deep codebase work")
            _add(item, "architecture" in tags, 5, "architecture")
            _add(item, "algorithm" in tags, 6, "technical reasoning")
            _add(item, "frontend" in tags, 4, "frontend implementation")
            _add(item, "quality" in tags, 4, "quality priority")
            _add(item, "simple" in tags, -3, "overpowered for simple work")
            _add(item, "speed" in tags, -4, "depth costs latency")
            _add(item, "quota" in tags, -3, "quota-heavy tier")
        elif model == "gpt-5.6-terra":
            _add(item, "code" in tags, 7, "balanced coding")
            _add(item, "local_repo" in tags, 5, "local repo and terminal fit")
            _add(item, "hard" in tags, 3, "higher effort available")
            _add(item, "deep_code" in tags, 3, "balanced codebase work")
            _add(item, "architecture" in tags, 3, "technical design")
            _add(item, "frontend" in tags, 4, "frontend implementation")
            _add(item, "simple" in tags, 2, "efficient everyday tier")
            _add(item, "speed" in tags, 1, "balanced latency")
            _add(item, "quality" in tags, 1, "balanced quality")
            _add(item, "quota" in tags, 2, "quota-efficient relative to Sol")
        else:
            _add(item, "code" in tags, 4, "fast coding")
            _add(item, "local_repo" in tags, 4, "local repo and terminal fit")
            _add(item, "simple" in tags, 8, "small scoped work")
            _add(item, "speed" in tags, 8, "latency priority")
            _add(item, "quota" in tags, 5, "quota-efficient tier")
            _add(item, "frontend" in tags, 2, "fast frontend edits")
            _add(item, "hard" in tags, -6, "not the depth-first tier")
            _add(item, "deep_code" in tags, -6, "not for deepest code work")
            _add(item, "quality" in tags, -2, "speed-first tier")
        if {"video", "audio"} & tags:
            item["eligible"] = False
            item["reasons"].append("required modality unsupported by route")
        candidates.append(item)

    grok = _candidate(
        "grok",
        "grok-4.5",
        score=-1,
        effort=grok_effort(tags),
        effective_effort=grok_effort(tags),
    )
    _add(grok, "x_research" in tags, 14, "native real-time X search")
    _add(grok, "current" in tags, 9, "live web research with search")
    _add(grok, "research" in tags, 6, "multi-step research")
    _add(grok, "critique" in tags, 6, "adversarial critique")
    _add(grok, "code" in tags, 5, "strong agentic engineering")
    _add(grok, "hard" in tags, 4, "always-on reasoning")
    _add(grok, "deep_code" in tags, 6, "long-horizon engineering")
    _add(grok, "long_context" in tags, 4, "large context envelope")
    _add(grok, "tool_heavy" in tags, 4, "Grok Build tool harness")
    _add(grok, "speed" in tags, 1, "fast decode")
    _add(grok, "simple" in tags, -3, "reasoning cannot be disabled")
    if {"video", "audio"} & tags and "x_research" not in tags:
        grok["eligible"] = False
        grok["reasons"].append("native video/audio input unsupported")
    candidates.append(grok)

    for model, base in (
        ("kimi-code/k3-256k", -1),
        ("kimi-code/k3", -3),
        ("kimi-code/kimi-for-coding", -2),
        ("kimi-code/kimi-for-coding-highspeed", -5),
    ):
        effort, effective = kimi_effort(model, tags)
        item = _candidate(
            "kimi",
            model,
            score=base,
            effort=effort,
            effective_effort=effective,
        )
        if model.endswith("/k3-256k"):
            _add(item, "chinese_docs" in tags, 8, "Chinese synthesis")
            _add(item, "long_context" in tags, 7, "dense long-context work")
            _add(item, "code" in tags, 5, "flagship agentic coding")
            _add(item, "hard" in tags, 5, "K3 reasoning")
            _add(item, "deep_code" in tags, 6, "long-horizon coding")
            _add(item, "frontend" in tags, 7, "vision-in-loop frontend")
            _add(item, "image" in tags, 5, "image input")
            _add(item, "quality" in tags, 3, "flagship quality")
            _add(item, "quota" in tags, 4, "half-quota K3 route")
            _add(item, "simple" in tags, 1, "K3 low effort available")
            if "video" in tags:
                item["eligible"] = False
                item["reasons"].append("K3-256K has no video input")
        elif model.endswith("/k3"):
            _add(item, "chinese_docs" in tags, 6, "Chinese synthesis")
            _add(item, "long_context" in tags, 5, "long-context work")
            _add(item, "code" in tags, 5, "flagship agentic coding")
            _add(item, "hard" in tags, 5, "K3 reasoning")
            _add(item, "deep_code" in tags, 6, "long-horizon coding")
            _add(item, "frontend" in tags, 6, "vision-in-loop frontend")
            _add(item, "image" in tags, 5, "image input")
            _add(item, "video" in tags, 10, "K3 video input")
            _add(item, "quality" in tags, 3, "flagship quality")
            _add(item, "quota" in tags, -4, "uses more quota than K3-256K")
        elif model.endswith("/kimi-for-coding-highspeed"):
            _add(item, "code" in tags, 5, "routine coding")
            _add(item, "simple" in tags, 6, "bounded coding task")
            _add(item, "speed" in tags, 10, "5–6x faster model generation")
            _add(item, "frontend" in tags, 3, "coding model")
            _add(item, "video" in tags, 2, "video-capable K2.7 fallback")
            _add(item, "chinese_docs" in tags, 2, "Chinese developer UX")
            _add(item, "quota" in tags, -7, "about 3x quota use")
            _add(item, "tool_heavy" in tags, -5, "tools are not accelerated")
            _add(item, "hard" in tags, -2, "K3 is stronger for hard work")
        else:
            _add(item, "code" in tags, 6, "routine coding")
            _add(item, "simple" in tags, 6, "single-file and routine work")
            _add(item, "quota" in tags, 6, "quota-efficient coding")
            _add(item, "speed" in tags, 1, "less reasoning than prior K2")
            _add(item, "frontend" in tags, 3, "full-stack coding coverage")
            _add(item, "video" in tags, 2, "video-capable K2.7 fallback")
            _add(item, "chinese_docs" in tags, 2, "Chinese developer UX")
            _add(item, "hard" in tags, -2, "K3 is stronger for hard work")
        if "audio" in tags:
            item["eligible"] = False
            item["reasons"].append("native audio input not exposed")
        if {"image", "video"} & tags:
            item["score"] -= 4
            item["reasons"].append(
                "routerctl Kimi handoff is text-only; media needs direct client"
            )
        candidates.append(item)

    for model, base in (
        ("gemini-3.6-flash-low", -1),
        ("gemini-3.6-flash-medium", 1),
        ("gemini-3.6-flash-high", -2),
        ("gemini-3.5-flash-low", -8),
        ("gemini-3.5-flash-medium", -7),
        ("gemini-3.5-flash-high", -8),
        ("gemini-3.1-pro-low", -4),
        ("gemini-3.1-pro-high", -3),
        ("claude-sonnet-4-6", 0),
        ("claude-opus-4-6-thinking", -5),
        ("gpt-oss-120b-medium", -7),
    ):
        if model.startswith("gemini-"):
            suffix = model.rsplit("-", 1)[-1]
            effort = None
            effective = suffix
        elif model.startswith("claude-"):
            effort = None
            effective = "antigravity-managed-thinking"
        else:
            effort = None
            effective = "medium"
        item = _candidate(
            "antigravity",
            model,
            score=base,
            effort=effort,
            effective_effort=effective,
        )
        multimodal = bool({"image", "video", "audio"} & tags)
        if model == "gemini-3.6-flash-low":
            _add(item, "code" in tags, 3, "fast agentic coding")
            _add(item, multimodal, 6, "native multimodal input")
            _add(item, "frontend" in tags, 3, "fast UI implementation")
            _add(item, "simple" in tags, 8, "small scoped task")
            _add(item, "speed" in tags, 9, "lowest thinking latency")
            _add(item, "quota" in tags, 4, "lower thinking cost")
            _add(item, "hard" in tags, -6, "may under-explore hard work")
            _add(item, "quality" in tags, -3, "latency-first effort")
        elif model == "gemini-3.6-flash-medium":
            _add(item, "code" in tags, 5, "workhorse agentic coding")
            _add(item, multimodal, 8, "native image/video/audio/PDF")
            _add(item, "frontend" in tags, 4, "strong UI implementation")
            _add(item, "current" in tags, 3, "search-capable harness")
            _add(item, "research" in tags, 3, "multistep knowledge work")
            _add(item, "hard" in tags, 3, "balanced reasoning")
            _add(item, "speed" in tags, 2, "fast workhorse")
            _add(item, "quota" in tags, 2, "token-efficient workhorse")
        elif model == "gemini-3.6-flash-high":
            _add(item, "code" in tags, 6, "complex agentic coding")
            _add(item, multimodal, 8, "hard multimodal reasoning")
            _add(item, "frontend" in tags, 5, "complex UI implementation")
            _add(item, "hard" in tags, 7, "higher reasoning depth")
            _add(item, "deep_code" in tags, 5, "long tool-chain work")
            _add(item, "architecture" in tags, 4, "planning and validation")
            _add(item, "quality" in tags, 4, "quality priority")
            _add(item, "speed" in tags, -3, "higher first-token latency")
            _add(item, "quota" in tags, -2, "more reasoning/tool calls")
        elif model.startswith("gemini-3.5-flash"):
            _add(item, "compatibility" in tags, 12, "3.6 regression fallback")
            _add(item, multimodal, 4, "native multimodal fallback")
            _add(item, "code" in tags, 2, "stable agentic fallback")
            _add(item, "speed" in tags and model.endswith("-low"), 3, "fast fallback")
        elif model == "gemini-3.1-pro-low":
            _add(item, "algorithm" in tags, 7, "Pro reasoning")
            _add(item, "architecture" in tags, 6, "bounded architecture work")
            _add(item, "frontend" in tags, 5, "creative UI concepts")
            _add(item, "design" in tags, 5, "creative interaction")
            _add(item, multimodal, 3, "native multimodal input")
            _add(item, "speed" in tags, 1, "lower Pro effort")
        elif model == "gemini-3.1-pro-high":
            _add(item, "code" in tags, 5, "advanced implementation")
            _add(item, "hard" in tags, 6, "deep reasoning")
            _add(item, "algorithm" in tags, 12, "algorithm/science strength")
            _add(item, "architecture" in tags, 10, "architecture and migration")
            _add(item, "frontend" in tags, 6, "creative interactive UI")
            _add(item, "design" in tags, 8, "3D/animation/novel interaction")
            _add(item, "research" in tags, 6, "research-to-code")
            _add(item, multimodal, 5, "deep multimodal reasoning")
            _add(item, "quality" in tags, 5, "quality priority")
            _add(item, "speed" in tags, -6, "deep Pro latency")
            _add(item, "quota" in tags, -4, "depth-first route")
        elif model == "claude-sonnet-4-6":
            _add(item, "code" in tags, 7, "strong balanced coding")
            _add(item, "frontend" in tags, 12, "production frontend polish")
            _add(item, "design" in tags, 10, "layout and animation quality")
            _add(item, "hard" in tags, 4, "stable agent planning")
            _add(item, "deep_code" in tags, 5, "large-repo follow-through")
            _add(item, "image" in tags, 4, "vision/PDF input")
            _add(item, "quality" in tags, 3, "fewer false completions")
            _add(item, "speed" in tags, 2, "balanced Claude tier")
            if {"video", "audio"} & tags:
                item["eligible"] = False
                item["reasons"].append("native video/audio unsupported")
        elif model == "claude-opus-4-6-thinking":
            _add(item, "code" in tags, 7, "deep codebase reasoning")
            _add(item, "hard" in tags, 6, "depth-first reasoning")
            _add(item, "deep_code" in tags, 12, "hardest refactor/review/debug")
            _add(item, "architecture" in tags, 6, "careful planning")
            _add(item, "multiagent" in tags, 10, "sustained multi-agent plan")
            _add(item, "long_context" in tags, 6, "long-context follow-through")
            _add(item, "frontend" in tags, 4, "complex interactive builds")
            _add(item, "image" in tags, 3, "vision/PDF input")
            _add(item, "quality" in tags, 7, "critical correctness")
            _add(item, "simple" in tags, -6, "overpowered for simple work")
            _add(item, "speed" in tags, -10, "slow depth-first route")
            _add(item, "quota" in tags, -7, "quota-heavy route")
            if {"video", "audio"} & tags:
                item["eligible"] = False
                item["reasons"].append("native video/audio unsupported")
        else:
            _add(item, "second_opinion" in tags, 14, "independent text route")
            _add(item, "critique" in tags, 4, "independent reasoning")
            _add(item, "code" in tags, 3, "text/code tool use")
            _add(item, "algorithm" in tags, 5, "STEM reasoning")
            _add(item, "quota" in tags, 2, "bounded fallback")
            _add(item, "current" in tags, -6, "older knowledge cutoff")
            _add(item, "chinese_docs" in tags, -3, "mostly-English training")
            if multimodal:
                item["eligible"] = False
                item["reasons"].append("text-only model")
        candidates.append(item)

    if "local_repo" in tags:
        for item in candidates:
            if item["provider"] != "codex":
                item["score"] -= 2
                item["reasons"].append("external context-switch overhead")
    return candidates


def route_quota(
    provider_status: dict[str, Any], provider: str, model: str
) -> dict[str, Any]:
    if not provider_status.get("cliAvailable"):
        return {"state": "unavailable", "remainingPercent": None}
    if provider != "antigravity":
        return {
            "state": provider_status.get("state", "unknown"),
            "remainingPercent": provider_status.get("remainingPercent"),
            "reason": provider_status.get("reason"),
        }
    family = (
        "gemini"
        if model.startswith("gemini-")
        else "claude-gpt"
    )
    families = provider_status.get("quotaFamilies")
    if isinstance(families, dict):
        item = families.get(family)
        if isinstance(item, dict):
            return {
                "family": family,
                "state": item.get("state", "unknown"),
                "remainingPercent": item.get("remainingPercent"),
            }
    return {
        "family": family,
        "state": "unknown",
        "remainingPercent": None,
        "reason": "quota-family-missing",
    }


def recommend(task: str, timeout: int, priority: str) -> dict[str, Any]:
    profile = classify_task(task, priority)
    candidates = model_candidates(profile)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        doctor_future = executor.submit(doctor)
        status_future = executor.submit(status, timeout)
        discovery = doctor_future.result()
        provider_status_rows = status_future.result()["providers"]

    provider_status = {
        item["provider"]: item for item in provider_status_rows
    }
    provider_discovery = discovery["providers"]
    quota_adjustment = {
        "ok": 2,
        "unknown": 1,
        "error": 0,
        "low": -3,
        "critical": -100,
        "unavailable": -100,
    }

    for item in candidates:
        provider = item["provider"]
        discovered = provider_discovery.get(provider, {})
        discovered_models = {
            row.get("id")
            for row in discovered.get("models", [])
            if isinstance(row, dict)
        }
        if not discovered.get("available"):
            item["eligible"] = False
            item["reasons"].append("provider CLI unavailable")
        elif discovered_models and item["model"] not in discovered_models:
            item["eligible"] = False
            item["reasons"].append("model not exposed by local CLI")
        elif not discovered_models:
            item["score"] -= 1
            item["reasons"].append("model availability unknown")

        quota = route_quota(
            provider_status[provider], provider, item["model"]
        )
        item["quota"] = quota
        item["score"] += quota_adjustment.get(quota["state"], 0)
        if quota["state"] in {"critical", "unavailable"}:
            item["eligible"] = False
            item["reasons"].append(
                f"quota/availability is {quota['state']}"
            )
        elif quota["state"] == "low":
            item["reasons"].append("quota is low")
        elif quota["state"] in {"unknown", "error"}:
            item["reasons"].append("quota is unknown")

    ranking = sorted(
        candidates,
        key=lambda item: (
            not item["eligible"],
            -float(item["score"]),
            item["provider"] != "codex",
            item["provider"],
            item["model"],
        ),
    )
    eligible = [item for item in ranking if item["eligible"]]
    selected = eligible[0] if eligible else ranking[0]

    profile_tags = set(profile["tags"])

    def compact(item: dict[str, Any]) -> dict[str, Any]:
        requires_web = (
            item["provider"] == "grok"
            and bool({"current", "x_research"} & profile_tags)
        )
        needs_kimi_media_handoff = (
            item["provider"] == "kimi"
            and bool({"image", "video"} & profile_tags)
        )
        compacted = {
            "provider": item["provider"],
            "model": item["model"],
            "effort": item["effort"],
            "effectiveEffort": item["effectiveEffort"],
            "score": round(float(item["score"]), 2),
            "eligible": item["eligible"],
            "quota": item["quota"],
            "reasons": item["reasons"][:6],
        }
        if requires_web:
            compacted["requiresWeb"] = True
            compacted["requiredAskArgs"] = ["--allow-web"]
        if needs_kimi_media_handoff:
            compacted["handoff"] = (
                "routerctl Kimi invocation is text-only; use a direct Kimi "
                "client attachment or textualize the media first"
            )
        return compacted

    return {
        "selected": compact(selected),
        "selectedProvider": selected["provider"],
        "taskProfile": profile,
        "ranking": [compact(item) for item in ranking[:8]],
        "note": (
            "Deterministic fallback. The skill should apply semantic judgment, "
            "privacy checks, and actual attachment/context size before dispatch."
        ),
    }


def normalize_model(
    provider: str,
    model: str | None,
    discovered_models: list[dict[str, Any]],
) -> str:
    requested = model or DEFAULT_MODELS[provider]
    available = {
        row.get("id")
        for row in discovered_models
        if isinstance(row, dict) and isinstance(row.get("id"), str)
    }
    if requested in available:
        return requested
    if provider == "kimi" and not requested.startswith("kimi-code/"):
        qualified = f"kimi-code/{requested}"
        if qualified in available:
            return qualified
    if available:
        raise ValueError(
            f"model '{requested}' is not available for {provider}; "
            f"available: {', '.join(sorted(available))}"
        )
    if requested in CURRENT_ROUTE_MODELS[provider]:
        return requested
    raise ValueError(
        f"could not verify model '{requested}' for {provider}"
    )


def normalize_effort(
    provider: str,
    model: str,
    effort: str | None,
    discovered_models: list[dict[str, Any]],
) -> str | None:
    if provider == "codex":
        available = CODEX_EFFORTS.get(model)
        if available is None:
            row = next(
                (
                    item
                    for item in discovered_models
                    if item.get("id") == model
                ),
                {},
            )
            dynamic = row.get("efforts")
            available = tuple(dynamic) if isinstance(dynamic, list) else ()
        default = (
            "low"
            if model == "gpt-5.6-luna"
            else "medium"
        )
        selected = effort or default
        if selected not in available:
            raise ValueError(
                f"effort '{selected}' is not available for {model}; "
                f"available: {', '.join(available)}"
            )
        return selected
    if provider == "grok":
        selected = effort or "medium"
        if selected not in {"low", "medium", "high"}:
            raise ValueError(
                "Grok 4.5 effort must be low, medium, or high"
            )
        return selected
    if provider == "kimi":
        is_k3 = model.endswith("/k3") or model.endswith("/k3-256k")
        if not is_k3:
            if effort is not None:
                raise ValueError(
                    "Kimi K2.7 Thinking is always on; omit --effort"
                )
            return None
        selected = effort or "high"
        if selected not in {"low", "high", "max"}:
            raise ValueError(
                "Kimi K3 effort must be low, high, or max"
            )
        return selected
    if provider == "antigravity":
        suffix = model.rsplit("-", 1)[-1]
        if model.startswith("gemini-") and suffix in {
            "low",
            "medium",
            "high",
        }:
            if effort is not None and effort != suffix:
                raise ValueError(
                    f"{model} already encodes effort '{suffix}'; "
                    f"do not request '{effort}'"
                )
            return suffix
        if model == "gpt-oss-120b-medium":
            if effort is not None and effort != "medium":
                raise ValueError(
                    "gpt-oss-120b-medium already encodes medium effort"
                )
            return "medium"
        if effort is not None and effort not in {
            "low",
            "medium",
            "high",
        }:
            raise ValueError(
                "Antigravity CLI effort must be low, medium, or high"
            )
        return effort
    raise ValueError(f"unsupported provider: {provider}")


def build_ask_command(
    provider: str,
    executable: str,
    model: str,
    effort: str | None,
    prompt: str,
    timeout: int,
    allow_web: bool,
) -> tuple[list[str], str | None, dict[str, str]]:
    if provider == "codex":
        command = [
            executable,
            "exec",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--model",
            model,
        ]
        if effort:
            command.extend(
                ["--config", f'model_reasoning_effort="{effort}"']
            )
        command.append("-")
        return command, prompt, {}
    if provider == "grok":
        command = [
            executable,
            "--single",
            prompt,
            "--output-format",
            "plain",
            "--permission-mode",
            "plan",
            "--no-subagents",
            "--model",
            model,
        ]
        if effort:
            command.extend(["--reasoning-effort", effort])
        if not allow_web:
            command.append("--disable-web-search")
        return command, None, {}
    if provider == "kimi":
        read_only_prompt = (
            "你是只读顾问。不要调用工具，不要修改、创建或删除任何文件；"
            "只分析下面的任务并给出文本答复。\n\n"
            f"{prompt}"
        )
        command = [
            executable,
            "--model",
            model,
            "--prompt",
            read_only_prompt,
            "--output-format",
            "text",
        ]
        env_updates = {}
        if effort:
            env_updates["KIMI_MODEL_THINKING_EFFORT"] = effort
        return command, None, env_updates
    if provider == "antigravity":
        command = [
            executable,
            "--model",
            model,
            "--print",
            prompt,
            "--output-format",
            "text",
            "--mode",
            "plan",
            "--print-timeout",
            f"{timeout}s",
        ]
        if (
            effort
            and model.startswith("claude-")
        ):
            command.extend(["--effort", effort])
        return command, None, {}
    raise ValueError(f"unsupported provider: {provider}")


def ask(
    provider: str,
    model: str | None,
    effort: str | None,
    prompt: str,
    cwd: str,
    timeout: int,
    dry_run: bool,
    allow_web: bool,
) -> int:
    executable = resolve_executable(provider)
    if not executable:
        print(
            json.dumps(
                {"error": "provider-cli-unavailable", "provider": provider},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2
    discovered_models, source = discover_provider_models(
        provider, executable
    )
    try:
        selected_model = normalize_model(
            provider, model, discovered_models
        )
        selected_effort = normalize_effort(
            provider, selected_model, effort, discovered_models
        )
    except ValueError as error:
        print(
            json.dumps(
                {
                    "error": "invalid-route",
                    "provider": provider,
                    "message": str(error),
                    "modelsSource": source,
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2

    command, input_text, env_updates = build_ask_command(
        provider,
        executable,
        selected_model,
        selected_effort,
        prompt,
        timeout,
        allow_web,
    )
    if dry_run:
        redacted = [
            "<prompt>" if prompt in arg else arg
            for arg in command
        ]
        print(
            json.dumps(
                {
                    "provider": provider,
                    "model": selected_model,
                    "effort": selected_effort,
                    "executable": executable,
                    "mode": (
                        "instruction-only/isolated-cwd"
                        if provider == "kimi"
                        else "plan/read-only"
                    ),
                    "promptChars": len(prompt),
                    "command": redacted,
                    "environmentOverrides": env_updates,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    isolated_cwd: tempfile.TemporaryDirectory[str] | None = None
    run_cwd = cwd
    if provider == "kimi":
        isolated_cwd = tempfile.TemporaryDirectory(
            prefix="route-ai-kimi-"
        )
        run_cwd = isolated_cwd.name
    try:
        result = run_capture(
            command,
            cwd=run_cwd,
            input_text=input_text,
            timeout=timeout + 15,
            env_updates=env_updates,
        )
    except subprocess.TimeoutExpired:
        print(
            json.dumps(
                {
                    "error": "provider-timeout",
                    "provider": provider,
                    "model": selected_model,
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 124
    finally:
        if isolated_cwd is not None:
            isolated_cwd.cleanup()
    output = result.stdout.strip()
    if output:
        print(output)
    elif result.returncode == 0:
        print(
            json.dumps(
                {
                    "error": "empty-provider-output",
                    "provider": provider,
                    "model": selected_model,
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 3
    if result.returncode != 0:
        error_line = result.stderr.strip().splitlines()
        print(
            json.dumps(
                {
                    "error": "provider-failed",
                    "provider": provider,
                    "model": selected_model,
                    "exitCode": result.returncode,
                    "message": (
                        error_line[-1][:500] if error_line else None
                    ),
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
    return result.returncode


def emit(data: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    print(json.dumps(data, ensure_ascii=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Discover, recommend, and invoke exact subscribed-model routes."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor_parser = subparsers.add_parser("doctor")
    doctor_parser.add_argument("--json", action="store_true")

    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--json", action="store_true")
    status_parser.add_argument("--timeout", type=int, default=12)

    recommend_parser = subparsers.add_parser("recommend")
    recommend_parser.add_argument("--task", required=True)
    recommend_parser.add_argument("--json", action="store_true")
    recommend_parser.add_argument("--timeout", type=int, default=8)
    recommend_parser.add_argument(
        "--priority",
        choices=("balanced", "quality", "speed", "quota"),
        default="balanced",
    )

    ask_parser = subparsers.add_parser("ask")
    ask_parser.add_argument(
        "--provider",
        required=True,
        choices=PROVIDERS,
    )
    ask_parser.add_argument("--model")
    ask_parser.add_argument("--effort")
    ask_parser.add_argument("--prompt")
    ask_parser.add_argument("--cwd", default=os.getcwd())
    ask_parser.add_argument("--timeout", type=int, default=240)
    ask_parser.add_argument("--dry-run", action="store_true")
    ask_parser.add_argument(
        "--allow-web",
        action="store_true",
        help=(
            "Allow Grok's own web tools; disabled by default for reliable "
            "headless output."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.command == "doctor":
        emit(doctor(), args.json)
        return 0
    if args.command == "status":
        emit(status(max(1, args.timeout)), args.json)
        return 0
    if args.command == "recommend":
        emit(
            recommend(
                args.task,
                max(1, args.timeout),
                args.priority,
            ),
            args.json,
        )
        return 0
    if args.command == "ask":
        prompt = args.prompt
        if prompt is None:
            prompt = sys.stdin.read()
        prompt = prompt.strip()
        if not prompt:
            print("prompt is required", file=sys.stderr)
            return 2
        cwd = os.path.abspath(os.path.expanduser(args.cwd))
        if not os.path.isdir(cwd):
            print(f"cwd does not exist: {cwd}", file=sys.stderr)
            return 2
        return ask(
            args.provider,
            args.model,
            args.effort,
            prompt,
            cwd,
            max(10, args.timeout),
            args.dry_run,
            args.allow_web,
        )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
