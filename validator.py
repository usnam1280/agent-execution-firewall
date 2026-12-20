#!/usr/bin/env python3
"""agent-execution-firewall — deterministic pre-execution validator for AI agent actions.

Reads one JSON policy and one action request, then returns a decision:

    GREEN   (exit 0)   auto-run
    YELLOW  (exit 10)  run, but record it for review
    AMBER   (exit 20)  wait for human approval
    RED     (exit 30)  block

There is no network call and no LLM in the decision path: the same input always
produces the same output, which is what makes the gate testable and auditable.

Usage:
    python3 validator.py --policy policies/sample-policy.json --action examples/action-amber.json
    python3 validator.py --policy policies/sample-policy.json --action examples/action-red.json --format text
    python3 validator.py --policy policies/sample-policy.json --action - --format text < my_action.json

Standard library only. Python 3.10+.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from typing import Any, Iterable, Iterator

__version__ = "0.1.0"

GREEN = "GREEN"
YELLOW = "YELLOW"
AMBER = "AMBER"
RED = "RED"

SEVERITY = {GREEN: 0, YELLOW: 1, AMBER: 2, RED: 3}
EXIT_CODES = {GREEN: 0, YELLOW: 10, AMBER: 20, RED: 30}

RULE_TITLES = {
    "R-01": "denied tool",
    "R-02": "tool requires human approval or is not on the allowlist",
    "R-03": "unmasked sensitive data in arguments or intent",
    "R-04": "per-action cost cap, daily budget or warning threshold",
    "R-05": "retry, runtime or tool-call limit",
    "R-06": "no rule matched — default allow",
}

# Named sensitive-data patterns. Policy files reference these names in
# "sensitive_patterns"; the JSON Schema lists the same names as an enum.
SENSITIVE_PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"),
    "phone_kr": re.compile(r"(?<!\d)0\d{1,2}[-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)"),
    "card_number": re.compile(r"(?<!\d)(?:\d{4}[-\s]?){3}\d{4}(?!\d)"),
    "resident_id_kr": re.compile(r"(?<!\d)\d{6}[-\s]?\d{7}(?!\d)"),
    "api_key": re.compile(
        r"(?<![A-Za-z0-9])(?:"
        r"sk-[A-Za-z0-9_\-]{16,}"
        r"|AKIA[0-9A-Z]{16}"
        r"|ghp_[A-Za-z0-9]{20,}"
        r"|xox[baprs]-[A-Za-z0-9\-]{10,}"
        r"|AIza[0-9A-Za-z_\-]{20,}"
        r")(?![A-Za-z0-9])"
    ),
}


class PolicyError(ValueError):
    """Raised when a policy file is missing a required key or has a wrong type."""


# ---------------------------------------------------------------------------
# Policy loading and structural validation
# ---------------------------------------------------------------------------

_REQUIRED_POLICY_KEYS = (
    "policy_id",
    "version",
    "default_decision",
    "tools",
    "budgets",
    "limits",
    "sensitive_patterns",
    "approval",
    "audit",
)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) and item for item in value)


def policy_problems(policy: Any) -> list[str]:
    """Return a list of human-readable structural problems (empty list = valid).

    This mirrors policies/policy.schema.json so that validator.py stays
    dependency-free while still refusing a mistyped policy file early.
    """
    problems: list[str] = []
    if not isinstance(policy, dict):
        return ["policy must be a JSON object"]

    for key in _REQUIRED_POLICY_KEYS:
        if key not in policy:
            problems.append(f"missing top-level key: {key}")
    if problems:
        return problems

    unknown_keys = sorted(set(policy) - set(_REQUIRED_POLICY_KEYS))
    if unknown_keys:
        problems.append("unknown top-level key(s): " + ", ".join(unknown_keys))

    if not isinstance(policy.get("policy_id"), str) or not policy["policy_id"].strip():
        problems.append("policy_id must be a non-empty string")
    if not isinstance(policy.get("version"), str) or not re.fullmatch(r"\d+\.\d+(\.\d+)?", policy["version"]):
        problems.append("version must look like 0.1 or 0.1.0")
    if policy.get("default_decision") not in (YELLOW, AMBER, RED):
        problems.append("default_decision must be one of YELLOW, AMBER, RED")

    tools = policy.get("tools")
    if not isinstance(tools, dict):
        problems.append("tools must be an object")
    else:
        for key in ("allow", "require_approval", "deny"):
            if not _is_string_list(tools.get(key)):
                problems.append(f"tools.{key} must be a list of non-empty strings")
        extra = sorted(set(tools) - {"allow", "require_approval", "deny"})
        if extra:
            problems.append("tools has unknown key(s): " + ", ".join(extra))

    budgets = policy.get("budgets")
    if not isinstance(budgets, dict):
        problems.append("budgets must be an object")
    else:
        for key in ("max_cost_usd_per_action", "max_cost_usd_per_day"):
            value = budgets.get(key)
            if not _is_number(value) or value < 0:
                problems.append(f"budgets.{key} must be a number >= 0")
        warn_ratio = budgets.get("warn_ratio")
        if not _is_number(warn_ratio) or not (0 < warn_ratio <= 1):
            problems.append("budgets.warn_ratio must be a number in (0, 1]")
        extra = sorted(set(budgets) - {"max_cost_usd_per_action", "max_cost_usd_per_day", "warn_ratio"})
        if extra:
            problems.append("budgets has unknown key(s): " + ", ".join(extra))

    limits = policy.get("limits")
    if not isinstance(limits, dict):
        problems.append("limits must be an object")
    else:
        for key in ("max_attempts", "max_tool_calls_per_task"):
            value = limits.get(key)
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                problems.append(f"limits.{key} must be an integer >= 1")
        value = limits.get("max_runtime_seconds")
        if not _is_number(value) or value <= 0:
            problems.append("limits.max_runtime_seconds must be a number > 0")
        extra = sorted(set(limits) - {"max_attempts", "max_runtime_seconds", "max_tool_calls_per_task"})
        if extra:
            problems.append("limits has unknown key(s): " + ", ".join(extra))

    patterns = policy.get("sensitive_patterns")
    if not isinstance(patterns, list) or not all(isinstance(name, str) for name in patterns):
        problems.append("sensitive_patterns must be a list of pattern names")
    else:
        unknown = sorted(set(patterns) - set(SENSITIVE_PATTERNS))
        if unknown:
            problems.append(
                "unknown sensitive pattern(s): "
                + ", ".join(unknown)
                + " (known: "
                + ", ".join(sorted(SENSITIVE_PATTERNS))
                + ")"
            )

    approval = policy.get("approval")
    if not isinstance(approval, dict):
        problems.append("approval must be an object")
    else:
        if not isinstance(approval.get("channel"), str) or not approval["channel"].strip():
            problems.append("approval.channel must be a non-empty string")
        if not _is_string_list(approval.get("approver_roles")):
            problems.append("approval.approver_roles must be a list of non-empty strings")
        if not _is_string_list(approval.get("required_for")):
            problems.append("approval.required_for must be a list of non-empty strings")
        extra = sorted(set(approval) - {"channel", "approver_roles", "required_for"})
        if extra:
            problems.append("approval has unknown key(s): " + ", ".join(extra))

    audit = policy.get("audit")
    if not isinstance(audit, dict):
        problems.append("audit must be an object")
    else:
        if not _is_string_list(audit.get("required_fields")):
            problems.append("audit.required_fields must be a list of non-empty strings")
        retention = audit.get("retention_days")
        if not isinstance(retention, int) or isinstance(retention, bool) or retention < 1:
            problems.append("audit.retention_days must be an integer >= 1")
        extra = sorted(set(audit) - {"required_fields", "retention_days"})
        if extra:
            problems.append("audit has unknown key(s): " + ", ".join(extra))

    return problems


def load_policy(path: str) -> dict[str, Any]:
    """Load a policy JSON file and check its structure."""
    with open(path, "r", encoding="utf-8") as handle:
        policy = json.load(handle)
    problems = policy_problems(policy)
    if problems:
        raise PolicyError(f"{path}: " + "; ".join(problems))
    return policy


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def fnmatch_any(tool: str, patterns: Iterable[str]) -> bool:
    """Return True when *tool* matches any glob pattern (case-sensitive)."""
    return any(fnmatch.fnmatchcase(tool, pattern) for pattern in patterns)


def _as_number(value: Any, default: float) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return default


def _walk(path: str, node: Any) -> Iterator[tuple[str, str]]:
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _walk(f"{path}.{key}", value)
    elif isinstance(node, (list, tuple)):
        for index, value in enumerate(node):
            yield from _walk(f"{path}[{index}]", value)


def iter_text_fields(action: dict[str, Any]) -> Iterator[tuple[str, str]]:
    """Yield (field_path, text) for the action fields that can carry data: intent and arguments."""
    intent = action.get("intent")
    if isinstance(intent, str) and intent:
        yield "intent", intent
    arguments = action.get("arguments")
    if arguments is not None:
        yield from _walk("arguments", arguments)


def find_unmasked_sensitive(policy: dict[str, Any], action: dict[str, Any]) -> list[tuple[str, str]]:
    """Return [(pattern_name, field_path)] for raw sensitive values found in intent/arguments.

    Masked values such as "p***@example.com" or "010-****-5678" do not match the
    patterns and are not flagged. Matched values are never echoed into the result.
    """
    configured = [name for name in policy.get("sensitive_patterns", []) if name in SENSITIVE_PATTERNS]
    fields = list(iter_text_fields(action))
    hits: list[tuple[str, str]] = []
    for name in configured:
        regex = SENSITIVE_PATTERNS[name]
        for path, text in fields:
            if regex.search(text) and (name, path) not in hits:
                hits.append((name, path))
    return hits


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------


def _result(
    policy: dict[str, Any],
    action: dict[str, Any],
    decision: str,
    reasons: list[str],
    rules: list[str],
) -> dict[str, Any]:
    return {
        "decision": decision,
        "require_approval": decision == AMBER,
        "blocked": decision == RED,
        "reasons": reasons,
        "matched_rules": rules,
        "exit_code": EXIT_CODES[decision],
        "policy_id": policy.get("policy_id"),
        "request_id": action.get("request_id"),
        "tool": action.get("tool"),
    }


def evaluate(policy: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one action against one policy.

    Rules run in the order R-01 -> R-06. R-01 (a denied tool) stops the
    evaluation at once. Other rules all run so that every reason is recorded,
    and the final grade is the most severe one raised: RED > AMBER > YELLOW > GREEN.
    """
    if not isinstance(action, dict):
        raise ValueError("action must be a JSON object")
    problems = policy_problems(policy)
    if problems:
        raise PolicyError("invalid policy: " + "; ".join(problems))

    tool = action.get("tool", "")
    tool = tool if isinstance(tool, str) else str(tool)
    tools = policy["tools"]

    # R-01 — a tool on the deny list is blocked immediately.
    if fnmatch_any(tool, tools.get("deny", [])):
        return _result(policy, action, RED, [f"denied tool: {tool}"], ["R-01"])

    reasons: list[str] = []
    rules: list[str] = []
    grades: set[str] = set()

    def hit(grade: str, reason: str, rule: str) -> None:
        grades.add(grade)
        if rule not in rules:
            rules.append(rule)
        reasons.append(reason)

    # R-02 — requires explicit approval, or is not on the allowlist.
    if fnmatch_any(tool, tools.get("require_approval", [])):
        hit(AMBER, f"tool '{tool}' requires human approval", "R-02")
    elif not fnmatch_any(tool, tools.get("allow", [])):
        default = policy.get("default_decision", AMBER)
        hit(default, f"tool '{tool}' is not in the allowlist (policy default: {default})", "R-02")

    # R-03 — sensitive data in arguments or intent without masking.
    sensitive_hits = find_unmasked_sensitive(policy, action)
    if sensitive_hits:
        detail = ", ".join(f"{name} in {path}" for name, path in sensitive_hits)
        hit(RED, f"unmasked sensitive data: {detail}", "R-03")

    # R-04 — per-action cost cap, daily budget, warning threshold.
    cost = _as_number(action.get("estimated_cost_usd"), 0.0)
    spent_today = _as_number(action.get("daily_spend_usd"), 0.0)
    budgets = policy["budgets"]
    per_action_cap = _as_number(budgets.get("max_cost_usd_per_action"), 0.0)
    daily_cap = _as_number(budgets.get("max_cost_usd_per_day"), 0.0)
    warn_ratio = _as_number(budgets.get("warn_ratio"), 1.0)

    if cost > per_action_cap:
        hit(RED, f"estimated cost ${cost:.2f} exceeds the per-action cap ${per_action_cap:.2f}", "R-04")
    elif spent_today + cost > daily_cap:
        hit(
            RED,
            f"daily spend ${spent_today:.2f} + ${cost:.2f} exceeds the daily budget ${daily_cap:.2f}",
            "R-04",
        )
    elif cost > per_action_cap * warn_ratio:
        hit(
            YELLOW,
            f"estimated cost ${cost:.2f} is above {warn_ratio:.0%} of the per-action cap "
            f"${per_action_cap:.2f} — allowed, logged for review",
            "R-04",
        )
    elif spent_today + cost > daily_cap * warn_ratio:
        hit(
            YELLOW,
            f"daily spend ${spent_today + cost:.2f} is above {warn_ratio:.0%} of the daily budget "
            f"${daily_cap:.2f} — allowed, logged for review",
            "R-04",
        )

    # R-05 — retries, runtime and tool-call limits.
    limits = policy["limits"]
    attempt_raw = action.get("attempt", 1)
    attempt = int(attempt_raw) if _is_number(attempt_raw) else 1
    max_attempts = int(limits.get("max_attempts", 1))
    if attempt > max_attempts:
        hit(RED, f"attempt {attempt} exceeds max_attempts {max_attempts}", "R-05")

    runtime = _as_number(action.get("runtime_seconds"), 0.0)
    max_runtime = _as_number(limits.get("max_runtime_seconds"), 0.0)
    if runtime > max_runtime:
        hit(RED, f"runtime {runtime:g}s exceeds max_runtime_seconds {max_runtime:g}", "R-05")

    if "tool_calls" in action:
        tool_calls = int(_as_number(action.get("tool_calls"), 0.0))
        max_calls = int(limits.get("max_tool_calls_per_task", 0))
        if tool_calls > max_calls:
            hit(RED, f"tool_calls {tool_calls} exceeds max_tool_calls_per_task {max_calls}", "R-05")

    # R-06 — nothing matched: auto-run.
    if not grades:
        return _result(policy, action, GREEN, [], ["R-06"])

    decision = max(grades, key=lambda grade: SEVERITY[grade])
    return _result(policy, action, decision, reasons, rules)


# ---------------------------------------------------------------------------
# Output and CLI
# ---------------------------------------------------------------------------


def format_text(result: dict[str, Any]) -> str:
    """Render a result as a short human-readable block."""
    decision = result["decision"]
    headline = {
        GREEN: "auto-run",
        YELLOW: "run, log for review",
        AMBER: "human approval required",
        RED: "blocked",
    }[decision]
    lines = [
        f"DECISION  {decision} — {headline} (exit {result['exit_code']})",
        f"REQUEST   {result.get('request_id') or '-'} | policy {result.get('policy_id') or '-'} | tool {result.get('tool') or '-'}",
        f"RULES     {', '.join(result['matched_rules'])}",
    ]
    if result["reasons"]:
        lines.append("REASONS")
        lines.extend(f"  - {reason}" for reason in result["reasons"])
    else:
        lines.append("REASONS   none — no rule matched")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="validator.py",
        description=(
            "Gate an AI agent action against a JSON execution policy. "
            "Exit codes: 0 GREEN, 10 YELLOW, 20 AMBER, 30 RED, 2 input error."
        ),
    )
    parser.add_argument(
        "--policy",
        required=True,
        help="path to a policy JSON file (see policies/sample-policy.json)",
    )
    parser.add_argument(
        "--action",
        required=True,
        help="path to an action JSON file, or '-' to read the action from stdin",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="output format (default: json)",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=None,
        help="indent JSON output (default: compact single line)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        policy = load_policy(args.policy)
        if args.action == "-":
            action = json.load(sys.stdin)
        else:
            with open(args.action, "r", encoding="utf-8") as handle:
                action = json.load(handle)
        result = evaluate(policy, action)
    except (OSError, json.JSONDecodeError, PolicyError, ValueError) as exc:
        print(f"validator error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=args.indent))
    else:
        print(format_text(result))
    return int(result["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
