# Mapping to standards

**방향성 매핑(directional mapping)** — this page shows where each of the 15 checklist items lands in current AI-security and AI-governance references. It is not a certification and not legal advice. Standard IDs were checked on **2026-12-20**; verify against the source documents before relying on them in a compliance review.

## Standards referenced

| Short name | Document | Version / date | Source |
|---|---|---|---|
| OWASP LLM 2025 | OWASP Top 10 for LLM Applications | Version 2025 | <https://genai.owasp.org/llm-top-10/> |
| Agentic AI Threats | OWASP Agentic AI – Threats and Mitigations (T1–T15) | v1.1, 2025-12 | <https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/> |
| OWASP Agentic Apps 2026 | OWASP Top 10 for Agentic Applications 2026 (ASI01–ASI10) | 2025-12-09 | <https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/> |
| OWASP MCP Guide | A Practical Guide for Securely Using Third-Party MCP Servers | 2025 | <https://genai.owasp.org/download/51928/> |
| MCP Spec | MCP Specification — Authorization, Security Best Practices | 2026-07-28 | <https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization> |
| NIST AI RMF | AI Risk Management Framework 1.0 (NIST AI 100-1) and Generative AI Profile (NIST AI 600-1) | 2023-01 / 2024-07 | <https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf> · <https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf> |
| KR AI 기본법 | 인공지능 발전과 신뢰 기반 조성 등에 관한 기본법 (Act No. 20676) · 시행령 (대통령령 제36053호) | 공포 2025-01-21 · 시행 2026-01-22 | <https://www.law.go.kr> |
| EU AI Act | Regulation (EU) 2024/1689; high-risk timelines per AI Omnibus Regulation (EU) 2026/1744 (Annex III 2027-12-02 · Annex I 2028-08-02) | 2024-08-01 발효 | <https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai> |

## Item-level mapping

| ID | Gate | OWASP LLM 2025 | Agentic AI Threats | OWASP Agentic Apps 2026 | NIST AI RMF | KR AI 기본법 (방향) | EU AI Act (방향) |
|---|---|---|---|---|---|---|---|
| F01 | 1 · Permission boundary | LLM06 Excessive Agency | T2 Tool Misuse | ASI02 | GOVERN · MAP | 위험 관리(고영향 AI 해당 시) | Art. 9 risk management |
| F02 | 1 · Permission boundary | LLM06 | T3 Privilege Compromise | — | GOVERN · MAP | 위험 관리 · 접근권한 통제 | Art. 9 · Art. 15 |
| F03 | 1 · Permission boundary | LLM02 · LLM06 | T3 | — | GOVERN · MAP | 위험 관리 | Art. 9 · Art. 10 |
| F04 | 2 · Cost ceiling | LLM10 Unbounded Consumption | — | — | MANAGE | — | — |
| F05 | 2 · Cost ceiling | LLM10 | T4 Resource Overload | — | MANAGE | — | — |
| F06 | 2 · Cost ceiling | LLM10 | T4 | — | MANAGE | — | — |
| F07 | 3 · Masking | LLM02 Sensitive Information Disclosure | — | — | MEASURE · MANAGE | 투명성 · 위험 관리 | Art. 10 · Art. 12 |
| F08 | 3 · Masking | LLM07 System Prompt Leakage | MCP token passthrough (OWASP MCP Guide) | — | GOVERN · MANAGE | 위험 관리 · 안전성 | Art. 12 · Art. 15 |
| F09 | 3 · Masking | LLM02 | — | — | MAP · GOVERN | 위험 관리(국외 이전 포함) | Art. 10 · Art. 26 |
| F10 | 4 · Approval gate | LLM06 | T2 | ASI02 | MANAGE | 사람의 감독 | Art. 14 human oversight |
| F11 | 4 · Approval gate | LLM06 | T2 | ASI02 | MANAGE | 사람의 감독 | Art. 14 · Art. 26 |
| F12 | 4 · Approval gate | LLM06 | T10 Overwhelming Human-in-the-Loop | — | GOVERN | 사람의 감독 · 투명성 | Art. 13 · Art. 14 |
| F13 | 5 · Stop, retry, audit | LLM10 | ASI08 Cascading Failures · T4 | ASI08 | MANAGE | 위험 관리 · 안전성 | Art. 14 · Art. 15 |
| F14 | 5 · Stop, retry, audit | — | T8 Repudiation and Untraceability | — | MEASURE · MANAGE | 기록 보존 · 투명성 | Art. 12 record-keeping |
| F15 | 5 · Stop, retry, audit | — | — | — | MEASURE · MANAGE | 위험 관리(사후 점검) | Art. 17 · Art. 72 |

`—` means the standard does not address the item directly. ASI columns list only the entries this repository cites explicitly; the full OWASP Top 10 for Agentic Applications 2026 has ten categories (ASI01–ASI10).

## Reading the mapping

- **OWASP LLM06 Excessive Agency** is the anchor for Gates 1 and 4: an agent with more functionality, permissions or autonomy than the task needs is the root cause behind tool misuse and unsupervised sends. LLM10 Unbounded Consumption anchors the cost and retry ceilings (Gate 2); LLM02 and LLM07 anchor masking (Gate 3).
- **Agentic AI Threats** names the failure modes directly: T2 Tool Misuse, T3 Privilege Compromise, T4 Resource Overload, T8 Repudiation and Untraceability, T10 Overwhelming Human-in-the-Loop.
- **NIST AI RMF** functions are GOVERN, MAP, MEASURE and MANAGE. Gate 5 maps to MEASURE · MANAGE (monitoring, review and response), not to a one-time checklist.
- **KR AI 기본법** (in force 2026-01-22) and the **EU AI Act** are mapped at direction level: risk management, transparency, human oversight, record-keeping. A deployer's concrete obligations depend on the use case (for example, whether the system is 고영향 AI or high-risk), so confirm article-level duties with counsel.

## Why "execution firewall" and not "better prompts"

Most LLM security controls try to influence the model's output (system prompts, filters, guardrails on text). This repository sits one layer later: **at the tool-call boundary**, where a proposed action becomes a call to an API that has real effects. The API will answer `200 OK` whether or not the recipient, amount or data was right — which is why the decision has to be taken by deterministic rules before the call goes out.

- Prompt injection is the trigger (LLM01); the damage is done through excessive agency (LLM06) and tool misuse (T2).
- The fix is a policy check that a reviewer can read: `policies/sample-policy.json` plus `validator.py` plus the audit fields in `audit.required_fields`.

## Every item to a policy field

| Item | Policy field | Validator rule |
|---|---|---|
| F01 | `tools.allow`, `tools.deny` | R-01, R-02 |
| F02 | `tools.allow` (least-privilege tool names) · `approval.approver_roles` | R-02 |
| F03 | Separate policies / accounts per data domain | R-01, R-02 |
| F04 | `budgets.max_cost_usd_per_action`, `budgets.max_cost_usd_per_day` | R-04 |
| F05 | `budgets.warn_ratio` | R-04 (YELLOW / RED) |
| F06 | `limits.max_attempts`, `limits.max_runtime_seconds`, `limits.max_tool_calls_per_task` | R-05 |
| F07 | `sensitive_patterns` | R-03 |
| F08 | `sensitive_patterns` (`api_key`) · secret manager outside the policy | R-03 |
| F09 | `sensitive_patterns`, `data_class` | R-03 |
| F10 | `tools.require_approval`, `approval.required_for` | R-02 |
| F11 | `tools.require_approval`, `budgets`, `tools.deny` | R-01, R-02, R-04 |
| F12 | `approval.channel`, `approval.approver_roles` | R-02 |
| F13 | `limits`, `tools.deny` | R-05, R-01 |
| F14 | `audit.required_fields`, `audit.retention_days` | every result carries `request_id`, `tool`, `decision`, `matched_rules`, `reasons`, `exit_code` |
| F15 | review cadence is an operating process item | — |

## Further reading (cited in the sources above)

- OpenTelemetry GenAI semantic conventions (`gen_ai.*`) — the logging format behind Gate 5: <https://opentelemetry.io/docs/specs/semconv/gen-ai/>
