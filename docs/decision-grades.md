# Decision grades

`validator.py` turns one **action** plus one **policy** into one of four grades.
The decision is deterministic: no network call, no LLM, the same input always gives the same output.

| Grade | Exit code | What happens | `require_approval` | `blocked` |
|---|---|---|---|---|
| **GREEN** | `0` | Auto-run. Every rule was checked and none was violated. | `false` | `false` |
| **YELLOW** | `10` | Run, but record the action for review. A soft threshold was crossed (cost warning ratio). | `false` | `false` |
| **AMBER** | `20` | Wait for a human approval before the action executes. | `true` | `false` |
| **RED** | `30` | Block the action. | `false` | `true` |

Input errors (missing file, invalid JSON, invalid policy) exit with `2` and print a message on stderr, so they are never confused with a decision.

## Evaluation order

Rules are checked in this order. **R-01 stops the evaluation at once** — a denied tool is blocked with no further checks.
The other rules all run so that **every reason is recorded**, and the final grade is the most severe one raised:

> **RED > AMBER > YELLOW > GREEN**

| Order | Rule | Condition | Result |
|---|---|---|---|
| 1 | **R-01** | `tool` matches an entry in `tools.deny` (glob) | **RED** — blocked (`reasons: ["denied tool: …"]`, `matched_rules: ["R-01"]`) |
| 2 | **R-02** | `tool` matches `tools.require_approval` | **AMBER** — human approval required |
| 2 | **R-02** | `tool` matches nothing in `tools.allow` (and is not on `require_approval`) | `default_decision` from the policy (AMBER in the sample policy; GREEN is not allowed for this field) |
| 3 | **R-03** | `intent` or any string inside `arguments` matches a pattern in `sensitive_patterns` without masking | **RED** — blocked, or mask the value and evaluate again |
| 4 | **R-04** | `estimated_cost_usd` > `budgets.max_cost_usd_per_action` | **RED** — blocked |
| 4 | **R-04** | `daily_spend_usd + estimated_cost_usd` > `budgets.max_cost_usd_per_day` | **RED** — blocked |
| 4 | **R-04** | `estimated_cost_usd` > `max_cost_usd_per_action × warn_ratio`, or daily spend > `max_cost_usd_per_day × warn_ratio` | **YELLOW** — run and log |
| 5 | **R-05** | `attempt` > `limits.max_attempts` | **RED** — blocked |
| 5 | **R-05** | `runtime_seconds` > `limits.max_runtime_seconds` | **RED** — blocked |
| 5 | **R-05** | `tool_calls` (optional field) > `limits.max_tool_calls_per_task` | **RED** — blocked |
| 6 | **R-06** | No rule matched | **GREEN** — auto-run (`matched_rules: ["R-06"]`, `reasons: []`) |

## Action fields

| Field | Required | Type | Notes |
|---|---|---|---|
| `request_id` | recommended | string | Echoed in the decision for traceability. |
| `actor` | recommended | object | `{ "id": "…", "role": "…" }` — who is asking. |
| `intent` | recommended | string | Why the action is proposed. Checked by R-03. |
| `tool` | **yes** | string | Tool name matched against `allow` / `require_approval` / `deny` (glob patterns such as `iam.*` work). |
| `arguments` | recommended | object / array / string | Tool arguments. Every string value is checked by R-03. |
| `data_class` | optional | string | Free label such as `public`, `internal`, `confidential`; carried through for the audit record. |
| `estimated_cost_usd` | recommended | number | Estimated cost of this one action. Default `0`. |
| `daily_spend_usd` | optional | number | Already spent today **before** this action, used for the daily budget check. Default `0`. |
| `attempt` | optional | integer | Retry number of this action. Default `1`. |
| `runtime_seconds` | optional | number | Expected or elapsed runtime. Default `0`. |
| `tool_calls` | optional | integer | Tool calls already made in this task; checked only when present. |
| `requested_at` | optional | string | ISO-8601 timestamp from the caller. |

## Masking and R-03

R-03 scans `intent` and every string inside `arguments` for the named patterns
(`email`, `phone_kr`, `card_number`, `resident_id_kr`, `api_key`).
A raw personal value — for example a resident registration number or a card number — is a **RED** block.

A value that is already masked does not match the patterns and is not flagged:

| Raw (flagged RED) | Masked (not flagged) |
|---|---|
| `010-1234-5678` | `010-****-5678` |
| `900101-1234567` | `******-*******` |
| `partner@example.com` | `p***@example.com` |

The validator never echoes the matched value into the decision: a reason names the pattern and
the field only, e.g. `unmasked sensitive data: resident_id_kr in arguments.note`.

Because `arguments` is scanned in full, a tool that legitimately carries contact details
(such as `email.send`) should receive a masked value or a contact id. That is exactly what
`examples/action-amber.json` does — it passes `to_contact_id` instead of a raw address — so
the action reaches the approval gate (AMBER) instead of being blocked as sensitive data (RED).

## Output shape

`--format json` (default) prints one JSON object:

```json
{
  "decision": "AMBER",
  "require_approval": true,
  "blocked": false,
  "reasons": ["tool 'email.send' requires human approval"],
  "matched_rules": ["R-02"],
  "exit_code": 20,
  "policy_id": "sample-ceo-office-v1",
  "request_id": "req-2026-0002",
  "tool": "email.send"
}
```

`--format text` prints a short block for terminal use:

```text
DECISION  AMBER — human approval required (exit 20)
REQUEST   req-2026-0002 | policy sample-ceo-office-v1 | tool email.send
RULES     R-02
REASONS
  - tool 'email.send' requires human approval
```

The process exit code equals the grade: `0` GREEN, `10` YELLOW, `20` AMBER, `30` RED.
