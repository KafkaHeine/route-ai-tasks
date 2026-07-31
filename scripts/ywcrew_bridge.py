"""Pure helpers for bridging ``routerctl`` to the ywcrew 0.1.x CLI.

This module deliberately does not discover executables, start subprocesses, or
change ywcrew configuration.  Callers are responsible for resolving a trusted
absolute path to the ywcrew executable and for transporting the returned task
specification as UTF-8 JSON on stdin.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping, Sequence
from typing import Any


_PROVIDER_TO_BACKEND = {
    "codex": "codex",
    "grok": "grok",
    "kimi": "kimi",
    "antigravity": "agy",
    # Accept ywcrew's native spelling at this low-level boundary while keeping
    # the public provider name canonical in returned records.
    "agy": "agy",
}
_BACKEND_TO_PROVIDER = {
    "codex": "codex",
    "grok": "grok",
    "kimi": "kimi",
    "agy": "antigravity",
}
_EFFORTS = {"low", "medium", "high"}
_MODES = {"read-only", "edit"}
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
_SAFE_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_WINDOWS_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")
_WINDOWS_DRIVE_PATH = re.compile(r"^[A-Za-z]:")
_MAX_PROMPT_CHARS = 1_000_000
_MAX_FILES = 256
_MAX_PANEL_MEMBERS = 2
_MAX_RESULT_IDS = 32

_BRIEFING = (
    "Delegated by route-ai-tasks. The delegate has no parent-chat context; "
    "use only this objective and the supplied project files."
)
_OUTPUT_CONTRACT = (
    "Return a concise conclusion, evidence with relative file paths and line "
    "numbers where applicable, confidence, and explicit uncertainties."
)

__all__ = [
    "provider_to_backend",
    "parse_member",
    "build_task_spec",
    "validate_backend_route",
    "build_submit_command",
    "parse_submit_output",
    "build_result_command",
]


def provider_to_backend(provider: str) -> str:
    """Map a route-ai-tasks provider name to a ywcrew backend name."""

    if not isinstance(provider, str) or not provider.strip():
        raise ValueError("provider is required")
    normalized = provider.strip().casefold()
    try:
        return _PROVIDER_TO_BACKEND[normalized]
    except KeyError as error:
        supported = "codex, grok, kimi, antigravity"
        raise ValueError(
            f"unsupported provider '{provider}'; expected one of: {supported}"
        ) from error


def parse_member(member: str) -> dict[str, str | None]:
    """Parse ``provider[:model[:effort]]`` for router-managed panels.

    Native ywcrew panels cannot encode per-member effort.  ``routerctl`` uses
    the third slot by submitting exact single-member runs concurrently.
    """

    if not isinstance(member, str) or not member.strip():
        raise ValueError("panel member is required")
    text = member.strip()
    if text.count(":") > 2:
        raise ValueError(
            f"invalid panel member '{member}'; "
            "expected provider[:model[:effort]]"
        )
    parts = text.split(":")
    provider_text = parts[0]
    backend = provider_to_backend(provider_text)
    provider = _BACKEND_TO_PROVIDER[backend]
    model: str | None = None
    effort: str | None = None
    if len(parts) >= 2:
        model = parts[1].strip()
        if not model:
            raise ValueError(
                f"invalid panel member '{member}'; model cannot be empty"
            )
        _validate_identifier(model, field="model")
    if len(parts) == 3:
        effort = _normalize_effort(parts[2])
    return {
        "provider": provider,
        "backend": backend,
        "model": model,
        "effort": effort,
    }


def build_task_spec(
    *,
    provider: str | None,
    model: str | None,
    effort: str | None,
    prompt: str,
    cwd: str | os.PathLike[str],
    files: Sequence[str] = (),
    mode: str = "read-only",
    strict: bool = False,
    panel: bool = False,
) -> dict[str, Any]:
    """Build a ywcrew TaskSpec without submitting it.

    For a panel, route selection belongs in ``--members`` and the returned task
    JSON intentionally omits ``backend``, ``model``, and ``effort``.
    """

    if not isinstance(prompt, str):
        raise ValueError("prompt must be a string")
    objective = prompt.strip()
    if len(objective) < 20:
        raise ValueError(
            "prompt must contain at least 20 characters for ywcrew's objective"
        )
    if len(objective) > _MAX_PROMPT_CHARS:
        raise ValueError(
            f"prompt exceeds the {_MAX_PROMPT_CHARS}-character safety limit"
        )

    if mode not in _MODES:
        raise ValueError("mode must be 'read-only' or 'edit'")
    if not isinstance(strict, bool):
        raise ValueError("strict must be a boolean")
    if not isinstance(panel, bool):
        raise ValueError("panel must be a boolean")
    if strict and mode != "read-only":
        raise ValueError("strict is only valid with mode='read-only'")
    if panel and mode != "read-only":
        raise ValueError("ywcrew panel only supports mode='read-only'")

    normalized_cwd = _normalize_cwd(cwd)
    normalized_files = _normalize_files(files)
    includes = [item for item in normalized_files if not item.startswith("!")]
    if strict and not includes:
        raise ValueError("strict read-only dispatch requires at least one file glob")

    if panel:
        if provider is not None or model is not None or effort is not None:
            raise ValueError(
                "panel task JSON cannot contain provider, model, or effort; "
                "put routes in panel members"
            )
    else:
        if provider is None:
            raise ValueError("provider is required for a single dispatch")
        backend = provider_to_backend(provider)
        if model is not None:
            _validate_identifier(model, field="model")
        if effort is not None:
            effort = _normalize_effort(effort)

    constraints = (
        "Read-only: do not modify, create, or delete files, and do not run "
        "commands with side effects."
        if mode == "read-only"
        else (
            "Implementation is authorized only inside ywcrew's isolated git "
            "worktree; return a patch and validation evidence."
        )
    )
    if strict:
        constraints += (
            " Strict isolation is required: inspect only the supplied file "
            "whitelist and request more context instead of escaping it."
        )

    task: dict[str, str] = {
        "briefing": _BRIEFING,
        "objective": objective,
        "constraints": constraints,
        "output_contract": _OUTPUT_CONTRACT,
    }
    if normalized_files:
        task["locations"] = "Relevant cwd-relative globs: " + ", ".join(
            normalized_files
        )

    spec: dict[str, Any] = {
        "mode": mode,
        "strict": strict,
        "task": task,
        "files": normalized_files,
        "cwd": normalized_cwd,
    }
    if not panel:
        spec["backend"] = backend
        if model is not None:
            spec["model"] = model
        if effort is not None:
            spec["effort"] = effort
    return spec


def validate_backend_route(
    backends: str | Sequence[Mapping[str, Any]],
    *,
    provider: str,
    model: str | None = None,
    effort: str | None = None,
) -> dict[str, Any]:
    """Validate one exact route against ``ywcrew backends`` output.

    Empty model inventories are treated as unknown (with a warning), because
    ywcrew 0.1.x can have a stale or non-enumerable cache and passes explicit
    models through.  A non-empty inventory that contradicts the request is a
    hard error so the caller can use its direct ``ask`` path instead.

    The returned ``effort`` is the value safe to place in TaskSpec.  For Agy
    models whose suffix already encodes effort, it is ``None`` and
    ``effectiveEffort`` records the encoded value.
    """

    rows = _parse_backends(backends)
    backend = provider_to_backend(provider)
    canonical_provider = _BACKEND_TO_PROVIDER[backend]
    row = next(
        (
            item
            for item in rows
            if isinstance(item.get("backend"), str)
            and item["backend"].strip().casefold() == backend
        ),
        None,
    )
    if row is None:
        raise ValueError(
            f"ywcrew backend '{backend}' is absent; use the direct ask path"
        )
    if row.get("enabled") is not True:
        raise ValueError(
            f"ywcrew backend '{backend}' is disabled; use the direct ask path "
            "or enable it explicitly outside routerctl"
        )

    warnings: list[str] = []
    auth = row.get("auth")
    if auth == "unauthenticated":
        raise ValueError(
            f"ywcrew backend '{backend}' is unauthenticated; log in before dispatch"
        )
    if auth not in {"ok", "unknown", None}:
        raise ValueError(
            f"ywcrew backend '{backend}' returned invalid auth state: {auth!r}"
        )
    if auth != "ok":
        warnings.append(
            f"ywcrew reports auth={auth or 'unknown'} for backend {backend}"
        )

    if model is not None:
        _validate_identifier(model, field="model")
    requested_effort = (
        _normalize_effort(effort) if effort is not None else None
    )
    if requested_effort is not None and row.get("supportsEffort") is not True:
        raise ValueError(
            f"ywcrew backend '{backend}' does not support effort; "
            "use the direct ask path or omit effort"
        )

    models_raw = row.get("models", [])
    if not isinstance(models_raw, list):
        raise ValueError(f"ywcrew backend '{backend}' has an invalid models list")
    model_rows: list[Mapping[str, Any]] = []
    for item in models_raw:
        if not isinstance(item, Mapping) or not isinstance(item.get("id"), str):
            raise ValueError(
                f"ywcrew backend '{backend}' has an invalid model record"
            )
        model_rows.append(item)

    embedded_effort: str | None = None
    lookup_model = model
    if backend == "agy" and model is not None:
        lookup_model, embedded_effort = _decompose_agy_model(model)
        if (
            embedded_effort is not None
            and requested_effort is not None
            and requested_effort != embedded_effort
        ):
            raise ValueError(
                f"model '{model}' already encodes effort '{embedded_effort}', "
                f"which conflicts with '{requested_effort}'"
            )
        if model.startswith("claude-") and requested_effort is not None:
            raise ValueError(
                f"Antigravity Claude model '{model}' does not expose effort; "
                "omit effort"
            )

    matched: Mapping[str, Any] | None = None
    if model is not None:
        matched = next(
            (
                item
                for item in model_rows
                if item["id"] == model or item["id"] == lookup_model
            ),
            None,
        )
        if model_rows and matched is None:
            available = ", ".join(sorted(item["id"] for item in model_rows))
            raise ValueError(
                f"model '{model}' is not exposed by ywcrew backend '{backend}'; "
                f"available: {available}. Use the direct ask path for an exact "
                "locally verified model"
            )
        if not model_rows:
            warnings.append(
                f"ywcrew returned no model inventory for {backend}; "
                f"passing through explicit model '{model}'"
            )

    task_effort = requested_effort
    effective_effort = embedded_effort or requested_effort
    if embedded_effort is not None:
        task_effort = None

    if matched is not None and effective_effort is not None:
        efforts = matched.get("efforts", [])
        if not isinstance(efforts, list) or not all(
            isinstance(item, str) for item in efforts
        ):
            raise ValueError(
                f"model '{matched['id']}' has an invalid efforts list"
            )
        if not efforts:
            raise ValueError(
                f"model '{model}' does not expose effort in ywcrew; "
                "use the direct ask path or omit effort"
            )
        if effective_effort not in efforts:
            available_efforts = ", ".join(efforts)
            raise ValueError(
                f"effort '{effective_effort}' is unavailable for model "
                f"'{model}'; available: {available_efforts}"
            )

    if model is None and requested_effort is not None:
        default_model = row.get("defaultModel")
        if not isinstance(default_model, str) or not default_model:
            raise ValueError(
                f"cannot safely apply effort '{requested_effort}' without an "
                f"explicit model for backend '{backend}'"
            )

    return {
        "provider": canonical_provider,
        "backend": backend,
        "model": model,
        "effort": task_effort,
        "effectiveEffort": effective_effort,
        "auth": auth or "unknown",
        "warnings": warnings,
    }


def build_submit_command(
    ywcrew_executable: str | os.PathLike[str],
    *,
    panel_members: str | Sequence[str] | None = None,
) -> list[str]:
    """Build ``ywcrew run`` or ``ywcrew panel`` argv.

    The task JSON is intentionally absent from argv and must be sent on stdin.
    """

    executable = _trusted_executable(ywcrew_executable)
    if panel_members is None:
        return [executable, "run", "--stdin"]

    if isinstance(panel_members, str):
        member_values: Sequence[Any] = panel_members.split(",")
    elif isinstance(panel_members, Sequence):
        member_values = panel_members
    else:
        raise ValueError(
            "panel_members must be a comma-list or a sequence of members"
        )
    raw_members: list[str] = []
    for item in member_values:
        if not isinstance(item, str):
            raise ValueError("every panel member must be a string")
        if item.strip():
            raw_members.append(item.strip())
    if len(raw_members) < 2:
        raise ValueError("panel requires at least two members")
    if len(raw_members) > _MAX_PANEL_MEMBERS:
        raise ValueError(
            f"panel is limited to {_MAX_PANEL_MEMBERS} members by routing policy"
        )

    encoded: list[str] = []
    for raw in raw_members:
        member = parse_member(raw)
        if member["effort"] is not None:
            raise ValueError(
                "native ywcrew panel cannot encode per-member effort; "
                "routerctl must submit exact single-member runs"
            )
        value = str(member["backend"])
        if member["model"] is not None:
            value += f":{member['model']}"
        if value in encoded:
            raise ValueError(f"duplicate panel member '{raw}'")
        encoded.append(value)
    return [
        executable,
        "panel",
        "--stdin",
        "--members",
        ",".join(encoded),
    ]


def parse_submit_output(stdout: str, *, panel: bool = False) -> dict[str, Any]:
    """Parse and validate stdout from ``ywcrew run`` or ``ywcrew panel``."""

    data = _parse_json_object(stdout, label="ywcrew submit output")
    if panel:
        raw_panel = data.get("panel")
        if not isinstance(raw_panel, list) or not raw_panel:
            raise ValueError("ywcrew panel output contains no dispatched runs")
        entries: list[dict[str, str]] = []
        seen_ids: set[str] = set()
        for item in raw_panel:
            if not isinstance(item, Mapping):
                raise ValueError("ywcrew panel output has an invalid member record")
            member = _require_nonempty_string(item, "member")
            run_id = _require_run_id(item.get("runId"))
            thread_id = _require_nonempty_string(item, "threadId")
            if run_id in seen_ids:
                raise ValueError(f"ywcrew panel output repeats runId '{run_id}'")
            seen_ids.add(run_id)
            entries.append(
                {"member": member, "runId": run_id, "threadId": thread_id}
            )

        skipped_raw = data.get("skipped", [])
        if not isinstance(skipped_raw, list):
            raise ValueError("ywcrew panel output has an invalid skipped list")
        skipped: list[dict[str, str]] = []
        for item in skipped_raw:
            if not isinstance(item, Mapping):
                raise ValueError("ywcrew panel output has an invalid skipped record")
            skipped.append(
                {
                    "member": _require_nonempty_string(item, "member"),
                    "reason": _require_nonempty_string(item, "reason"),
                }
            )
        return {
            "panel": entries,
            "runIds": [item["runId"] for item in entries],
            "skipped": skipped,
        }

    run_id = _require_run_id(data.get("runId"))
    thread_id = _require_nonempty_string(data, "threadId")
    warnings_raw = data.get("warnings", [])
    if not isinstance(warnings_raw, list) or not all(
        isinstance(item, str) for item in warnings_raw
    ):
        raise ValueError("ywcrew run output has an invalid warnings list")
    return {
        "runId": run_id,
        "threadId": thread_id,
        "warnings": list(warnings_raw),
    }


def build_result_command(
    ywcrew_executable: str | os.PathLike[str],
    run_ids: str | Sequence[str],
    *,
    wait: bool = False,
    timeout: int = 600,
) -> list[str]:
    """Build argv for immediate or waiting ``ywcrew result`` collection."""

    executable = _trusted_executable(ywcrew_executable)
    ids = [run_ids] if isinstance(run_ids, str) else list(run_ids)
    if not ids:
        raise ValueError("at least one runId is required")
    if len(ids) > _MAX_RESULT_IDS:
        raise ValueError(
            f"at most {_MAX_RESULT_IDS} runIds can be collected at once"
        )
    normalized_ids = [_require_run_id(item) for item in ids]
    if len(set(normalized_ids)) != len(normalized_ids):
        raise ValueError("runIds must be unique")
    if not isinstance(wait, bool):
        raise ValueError("wait must be a boolean")
    if isinstance(timeout, bool) or not isinstance(timeout, int):
        raise ValueError("timeout must be an integer number of seconds")
    if timeout < 1 or timeout > 3600:
        raise ValueError("timeout must be between 1 and 3600 seconds")

    command = [executable, "result", *normalized_ids]
    if wait:
        command.extend(["--wait", "--timeout", str(timeout)])
    return command


def _validate_identifier(value: str, *, field: str) -> None:
    if (
        not isinstance(value, str)
        or not value
        or not _SAFE_ID.fullmatch(value)
    ):
        raise ValueError(
            f"{field} must contain only letters, numbers, '.', '_', '-', or '/'"
        )


def _normalize_effort(effort: str) -> str:
    if not isinstance(effort, str):
        raise ValueError("effort must be a string")
    normalized = effort.strip().casefold()
    if normalized not in _EFFORTS:
        raise ValueError(
            "ywcrew effort must be low, medium, or high; use the direct ask "
            "path for xhigh/max/ultra or provider-specific levels"
        )
    return normalized


def _normalize_cwd(cwd: str | os.PathLike[str]) -> str:
    try:
        raw = os.fspath(cwd)
    except TypeError as error:
        raise ValueError("cwd must be a path") from error
    if not raw or "\x00" in raw:
        raise ValueError("cwd must be a non-empty path")
    return os.path.abspath(os.path.expanduser(raw))


def _normalize_files(files: Sequence[str]) -> list[str]:
    if isinstance(files, (str, bytes)) or not isinstance(files, Sequence):
        raise ValueError("files must be a sequence of cwd-relative globs")
    if len(files) > _MAX_FILES:
        raise ValueError(f"files is limited to {_MAX_FILES} globs")
    normalized: list[str] = []
    for item in files:
        if not isinstance(item, str):
            raise ValueError("every files entry must be a string")
        glob = item.strip()
        if not glob or "\x00" in glob:
            raise ValueError("files entries cannot be empty or contain NUL")
        body = glob[1:] if glob.startswith("!") else glob
        if not body:
            raise ValueError("an exclusion glob must contain a path pattern")
        if (
            os.path.isabs(body)
            or _WINDOWS_ABSOLUTE.match(body)
            or _WINDOWS_DRIVE_PATH.match(body)
            or body.startswith(("/", "\\\\", "~"))
        ):
            raise ValueError(f"file glob must be cwd-relative: {glob}")
        if ".." in re.split(r"[\\/]+", body):
            raise ValueError(f"file glob cannot escape cwd: {glob}")
        normalized.append(glob)
    return normalized


def _parse_backends(
    backends: str | Sequence[Mapping[str, Any]],
) -> list[Mapping[str, Any]]:
    raw: Any = backends
    if isinstance(backends, str):
        try:
            raw = json.loads(backends.lstrip("\ufeff").strip())
        except json.JSONDecodeError as error:
            raise ValueError(
                f"ywcrew backends returned invalid JSON: {error.msg}"
            ) from error
    if isinstance(raw, (str, bytes)) or not isinstance(raw, Sequence):
        raise ValueError("ywcrew backends output must be a JSON array")
    rows = list(raw)
    if not all(isinstance(item, Mapping) for item in rows):
        raise ValueError("ywcrew backends output contains a non-object record")
    return rows


def _decompose_agy_model(model: str) -> tuple[str, str | None]:
    if not re.match(r"^(?:gemini|gpt-oss)-", model, re.IGNORECASE):
        return model, None
    for effort in sorted(_EFFORTS, key=len, reverse=True):
        suffix = f"-{effort}"
        if model.endswith(suffix):
            return model[: -len(suffix)], effort
    return model, None


def _trusted_executable(executable: str | os.PathLike[str]) -> str:
    try:
        raw = os.fspath(executable)
    except TypeError as error:
        raise ValueError("ywcrew executable must be a path") from error
    if not raw or "\x00" in raw:
        raise ValueError("ywcrew executable must be a non-empty path")
    if not (os.path.isabs(raw) or _WINDOWS_ABSOLUTE.match(raw)):
        raise ValueError(
            "ywcrew executable must be a trusted absolute path resolved by "
            "routerctl"
        )
    return os.path.abspath(raw) if os.path.isabs(raw) else raw


def _parse_json_object(stdout: str, *, label: str) -> dict[str, Any]:
    if not isinstance(stdout, str) or not stdout.strip():
        raise ValueError(f"{label} is empty")
    if len(stdout) > 1_000_000:
        raise ValueError(f"{label} exceeds the 1 MB safety limit")
    try:
        data = json.loads(stdout.lstrip("\ufeff").strip())
    except json.JSONDecodeError as error:
        raise ValueError(f"{label} is invalid JSON: {error.msg}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be a JSON object")
    return data


def _require_nonempty_string(
    mapping: Mapping[str, Any], field: str
) -> str:
    value = mapping.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"ywcrew output is missing non-empty '{field}'")
    return value


def _require_run_id(value: Any) -> str:
    if (
        not isinstance(value, str)
        or not value
        or not _SAFE_RUN_ID.fullmatch(value)
    ):
        raise ValueError("ywcrew output contains an invalid runId")
    return value
