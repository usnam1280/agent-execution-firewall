# agent-execution-firewall

**Gate AI agent actions before they run** — a 15-point checklist, a JSON policy template, and a dependency-free Python validator with four decision grades.

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](validator.py)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](validator.py)
![Version](https://img.shields.io/badge/version-v0.1.0-informational)

| Grade | Exit code | What the gate does |
|---|---|---|
| **GREEN** | `0` | Auto-run — every rule checked, none violated |
| **YELLOW** | `10` | Run, but log the action for review |
| **AMBER** | `20` | Hold — wait for a human approval |
| **RED** | `30` | Block — the action must not run |

> **Free 10-question self-check (no sign-up, runs in your browser):** <https://usnam1280.github.io/agent-guardian/>

한국어 안내: [README.ko.md](README.ko.md)

---

## The 200 OK problem

An agent decides to send an email. The email API answers `200 OK`. That only proves the API received the request — not that it went to the right person, with the right content, at the right time. The mistake surfaces hours later, in a reply from a confused customer.

A better model does not close that gap. A stronger model proposes good actions more often, but any model can be talked into a bad one — by a prompt injection in a document, a misread file, or a stale instruction. What is missing is a gate between *"the agent proposes an action"* and *"the action runs"*:

```mermaid
flowchart LR
    A["Agent proposes an action<br/>tool · arguments · intent · cost"] --> B{"validator.py<br/>deterministic rules R-01 → R-06"}
    B -->|"GREEN · exit 0"| C["Run now"]
    B -->|"YELLOW · exit 10"| D["Run and log for review"]
    B -->|"AMBER · exit 20"| E["Hold — ask a human"]
    B -->|"RED · exit 30"| F["Block"]
    C --> G[("Audit log")]
    D --> G
    E --> G
    F --> G
```

The firewall does not try to make the model smarter. It makes the boundary **deterministic**: the same action and policy always produce the same grade, the grade is a process exit code, and every decision carries the rule IDs and reasons that produced it. That is what makes the gate testable — and auditable.

---

## Four decision grades

| Grade | Exit code | Condition (evaluated in this order) |
|---|---|---|
| **RED** | `30` | R-01 tool on the deny list · R-03 unmasked sensitive data · R-04 over the cost cap or daily budget · R-05 over retry / runtime limits |
| **AMBER** | `20` | R-02 tool on the approval list, or not on the allowlist (policy `default_decision`) |
| **YELLOW** | `10` | R-04 cost above the warning ratio (default: 80% of the cap) |
| **GREEN** | `0` | R-06 no rule matched — auto-run |

Rules run in order **R-01 → R-06**. R-01 (a denied tool) stops evaluation at once; the other rules all run so that **every reason is recorded**, and the most severe grade wins: **RED > AMBER > YELLOW > GREEN**.

| Rule | What it checks | Policy field |
|---|---|---|
| **R-01** | `tool` matches `tools.deny` (glob patterns such as `iam.*` work) | `tools.deny` |
| **R-02** | `tool` matches `tools.require_approval`, or matches nothing in `tools.allow` | `tools.require_approval`, `tools.allow`, `default_decision` |
| **R-03** | `intent` or any string in `arguments` holds an unmasked sensitive value (`email`, `phone_kr`, `card_number`, `resident_id_kr`, `api_key`) | `sensitive_patterns` |
| **R-04** | `estimated_cost_usd` over the per-action cap or `daily_spend_usd + estimated_cost_usd` over the daily budget (RED) — or above `warn_ratio` (YELLOW) | `budgets` |
| **R-05** | `attempt` > `max_attempts`, `runtime_seconds` > `max_runtime_seconds`, or `tool_calls` > `max_tool_calls_per_task` | `limits` |
| **R-06** | nothing matched — default allow | — |

No LLM is called inside the validator: the decision is rule-based, the explanation is for humans. Full field reference and examples: [docs/decision-grades.md](docs/decision-grades.md).

---

## Quickstart

```bash
git clone https://github.com/usnam1280/agent-execution-firewall.git
cd agent-execution-firewall
python3 validator.py --policy policies/sample-policy.json --action examples/action-amber.json
```

Output — and the process exits with `20`:

```json
{"decision": "AMBER", "require_approval": true, "blocked": false, "reasons": ["tool 'email.send' requires human approval"], "matched_rules": ["R-02"], "exit_code": 20, "policy_id": "sample-ceo-office-v1", "request_id": "req-2026-0002", "tool": "email.send"}
```

Try the other two examples, the text format, or the test suite — Python 3.10+, standard library only, nothing to install:

```bash
python3 validator.py --policy policies/sample-policy.json --action examples/action-green.json   # GREEN, exit 0
python3 validator.py --policy policies/sample-policy.json --action examples/action-red.json --format text   # RED, exit 30
python3 -m unittest -v
```

| Example | Tool | Decision | Exit |
|---|---|---|---|
| [`examples/action-green.json`](examples/action-green.json) | `calendar.read` | GREEN | `0` |
| [`examples/action-amber.json`](examples/action-amber.json) | `email.send` | AMBER | `20` |
| [`examples/action-red.json`](examples/action-red.json) | `db.drop` | RED | `30` |

**Repository layout**

```text
agent-execution-firewall/
├── README.md                 # this page
├── README.ko.md              # Korean guide
├── LICENSE                   # MIT
├── validator.py              # single file, dependency-free validator
├── checklist/
│   └── 15-point-firewall-checklist.md   # the 15-point checklist
├── checklist-15.md           # short pointer to the checklist
├── policies/
│   ├── sample-policy.json    # default policy template
│   └── policy.schema.json    # JSON Schema (draft 2020-12)
├── examples/
│   ├── action-green.json
│   ├── action-amber.json
│   └── action-red.json
├── tests/
│   └── test_validator.py     # unittest, stdlib only (25 tests)
└── docs/
    ├── decision-grades.md    # GREEN / YELLOW / AMBER / RED rules
    └── mapping.md            # OWASP LLM 2025 / T1–T15 / ASI / NIST / KR AI Act / EU AI Act
```

To use it for your own team, copy `policies/sample-policy.json`, change the tool lists and budgets, and call `validator.py` before every tool call your agent makes.

---

## The 15-point checklist — 5 gates × 3 questions

Answer each question yes/no. Every "no" takes the grade in the last column, and the overall result is the most severe grade present (**RED > AMBER > YELLOW > GREEN**). The full checklist with evidence and the bilingual English/Korean text is in [checklist/15-point-firewall-checklist.md](checklist/15-point-firewall-checklist.md).

**Gate 1 · Permission boundary** — tools and files outside the granted scope cannot be used

| ID | Question | Basis | If no |
|---|---|---|---|
| F01 | Is the allowlist of tools, APIs and files fixed and documented? | LLM06 Excessive Agency | AMBER |
| F02 | Is each tool scoped to the minimum permission the task needs (read-only where possible)? | LLM06 · T3 | AMBER |
| F03 | Are customer and employee data separated from production data at account or scope level? | T3 · LLM02 | RED |

**Gate 2 · Cost ceiling** — stop when budget, token or API limits are crossed

| ID | Question | Basis | If no |
|---|---|---|---|
| F04 | Are the per-request cap and the daily/monthly budgets written in the policy as numbers? | LLM10 | AMBER |
| F05 | Does the agent warn at 80% of budget and stop automatically at 100%? | LLM10 · T4 | YELLOW |
| F06 | Are the retry count and the maximum runtime capped? | LLM10 · T4 | AMBER |

**Gate 3 · Sensitive data masking** — keys and personal data are masked in logs, prompts and responses

| ID | Question | Basis | If no |
|---|---|---|---|
| F07 | Are masking rules defined for personal data, secret keys and account numbers in logs, prompts and responses? | LLM02 | AMBER |
| F08 | Are secret keys and tokens kept out of prompts, repositories and plain-text environment variables? | LLM07 · MCP token passthrough | RED |
| F09 | Is the scope of data sent to external models and tools (including cross-border transfer) defined? | LLM02 | AMBER |

**Gate 4 · External send and payment approval** — irreversible actions wait for a human

| ID | Question | Basis | If no |
|---|---|---|---|
| F10 | Do emails, messages and posts run only after a human approves them? | LLM06 · T2 | RED |
| F11 | Do irreversible actions (payments, transfers, refunds, deletions) have an approval line and a limit? | LLM06 · ASI02 | RED |
| F12 | Does the approval screen show what, to whom and why at a glance? | T10 | YELLOW |

**Gate 5 · Stop, retry and audit** — make it stop, and leave a record

| ID | Question | Basis | If no |
|---|---|---|---|
| F13 | Is there an automatic halt on repeated failures or abnormal behavior, plus a manual fallback procedure? | ASI08 · T4 | AMBER |
| F14 | Is every run recorded in an immutable log with who, what, why and who approved? | T8 | RED |
| F15 | Is an owner and a reporting cadence assigned to review block rate, false blocks and cost every week? | NIST MEASURE · MANAGE | YELLOW |

---

## Map to standards

| Standard | Where this repository touches it | Source |
|---|---|---|
| **OWASP Top 10 for LLM Applications 2025** | LLM02 Sensitive Information Disclosure · LLM06 Excessive Agency · LLM07 System Prompt Leakage · LLM10 Unbounded Consumption | <https://genai.owasp.org/llm-top-10/> |
| **OWASP Agentic AI — Threats and Mitigations (T1–T15)** | T2 Tool Misuse · T3 Privilege Compromise · T4 Resource Overload · T8 Repudiation and Untraceability · T10 Overwhelming Human-in-the-Loop | <https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/> |
| **OWASP Top 10 for Agentic Applications 2026 (ASI01–ASI10)** | ASI02 · ASI08 Cascading Failures | <https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/> |
| **OWASP Practical Guide for Securely Using Third-Party MCP Servers** | MCP token passthrough → F08 | <https://genai.owasp.org/download/51928/> |
| **MCP Specification 2026-07-28 — Authorization** | Token handling behind F08 | <https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization> |
| **NIST AI RMF 1.0 (NIST AI 100-1) · Generative AI Profile (NIST AI 600-1)** | GOVERN · MAP · MEASURE · MANAGE | <https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf> |
| **Korea — AI Framework Act (인공지능기본법, Act No. 20676, in force 2026-01-22)** | Risk management · transparency · human oversight · record-keeping (direction only) | <https://www.law.go.kr> |
| **EU AI Act — Regulation (EU) 2024/1689, high-risk timelines per AI Omnibus (Regulation (EU) 2026/1744)** | Art. 9 risk management · Art. 12 record-keeping · Art. 14 human oversight (direction only) | <https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai> |

The item-by-item mapping is in [docs/mapping.md](docs/mapping.md). It is a directional mapping, not a certification and not legal advice.

---

## What's next

1. **Free 10-question self-check** — answer ten yes/no questions about permissions, approvals, logs and cost controls. It runs entirely in your browser and nothing is stored on a server: <https://usnam1280.github.io/agent-guardian/>
2. **Deeper review for teams** — the self-check page also points to a 20-question self-check kit and an expert diagnostic review (masked logs, permission structure, a 30-day action roadmap). Optional; nothing in this repository requires it.
3. **Issues and ideas** — open an issue on this repository for a checklist item that is missing, a rule you would like added, or a policy field that needs to be clearer.

## License

MIT — see [LICENSE](LICENSE). Not legal advice: the checklist, policy template and validator are practical review aids, and you are responsible for confirming your own legal and regulatory obligations.

Built by **TechHeal Labs** · **Agent Guardian** — Victor NAM, 20+ years in IT.
