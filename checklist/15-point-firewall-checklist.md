# 15-Point Agent Execution Firewall Checklist

**15항목 실행 방화벽 점검표** — 5 gates × 3 yes/no questions for gating what an AI agent is allowed to do *before* it acts.

Each question is answered **yes / no**. Every "no" takes the grade shown in the last column, and the overall result is the most severe grade present:

> **RED > AMBER > YELLOW > GREEN**

- **GREEN** — auto-run. All checks pass; the action may execute without a person in the loop.
- **YELLOW** — run, but log it for review. A soft threshold (for example, 80% of budget) was crossed.
- **AMBER** — wait for a human approval before the action executes.
- **RED** — block. The action must not execute until the condition is fixed.

Basis IDs point to OWASP Top 10 for LLM Applications 2025 (LLM01–LLM10), OWASP Agentic AI – Threats and Mitigations (T1–T15), OWASP Top 10 for Agentic Applications 2026 (ASI01–ASI10), and the NIST AI RMF (AI 100-1). Item-level mapping to the Korean AI Framework Act and the EU AI Act is in [docs/mapping.md](../docs/mapping.md).

This checklist is the human review layer. For the runtime layer, [validator.py](../validator.py) checks the same gates automatically against a policy file — see [policies/sample-policy.json](../policies/sample-policy.json).

---

## Gate 1 · Permission boundary — 권한 경계

*Tools and files outside the granted scope cannot be used. · 가진 권한 밖의 도구·파일은 쓰지 못하게 한다.*

| ID | Check question (EN) / 점검 질문 (KR) | Basis | Evidence to keep / 증적 | If NO |
|---|---|---|---|---|
| **F01** | Is the allowlist of tools, APIs and files fixed and documented? / 허용 도구·API·파일 목록(tool allowlist)이 문서로 고정돼 있는가? | LLM06 Excessive Agency | Policy file with `tools.allow` / `tools.deny` and its commit hash · `tools.allow`·`tools.deny`가 적힌 정책 파일과 커밋 해시 | **AMBER** |
| **F02** | Is each tool scoped to the minimum permission the task needs (read-only where possible)? / 각 도구의 권한이 업무에 필요한 최소 범위(읽기 전용 등)인가? | LLM06 · T3 Privilege Compromise | Tool-to-scope matrix; record of read-only key or role issuance · 도구별 권한(스코프) 표, 읽기 전용 키·역할 발급 기록 | **AMBER** |
| **F03** | Are customer and employee data separated from production data at account or scope level? / 고객·임직원 데이터와 운영 데이터가 계정·스코프 수준에서 분리돼 있는가? | T3 · LLM02 Sensitive Information Disclosure | Separation diagram and permission matrix; periodic access review record · 분리 구성도·권한 매트릭스, 정기 권한 검토 기록 | **RED** |

## Gate 2 · Cost ceiling — 비용 상한

*Stop when budget, token or API limits are crossed. · 예산·토큰·API 한도를 넘으면 멈춘다.*

| ID | Check question (EN) / 점검 질문 (KR) | Basis | Evidence to keep / 증적 | If NO |
|---|---|---|---|---|
| **F04** | Are the per-request cap and the daily/monthly budgets written in the policy as numbers? / 요청당 비용 상한과 일일·월간 예산이 정책에 숫자로 적혀 있는가? | LLM10 Unbounded Consumption | `budgets` block in the policy; provider-side spend limit screenshot · 정책의 `budgets` 값, API 콘솔 지출 한도 화면 | **AMBER** |
| **F05** | Does the agent warn at 80% of budget and stop automatically at 100%? / 예산 80%에서 경고, 100%에서 자동 정지되는가? | LLM10 · T4 Resource Overload | Warning and stop threshold settings; one alert log line; one stop-test record · 경고·정지 임계값 설정, 경고 알림 로그 1건, 정지 시험 기록 | **YELLOW** |
| **F06** | Are the retry count and the maximum runtime capped? / 반복 호출 횟수와 최대 실행 시간 상한이 있는가? | LLM10 · T4 | `limits.max_attempts`, `limits.max_runtime_seconds`; runner timeout settings · `limits` 값과 실행기 타임아웃 설정 | **AMBER** |

## Gate 3 · Sensitive data masking — 민감정보 마스킹

*Keys and personal data are masked in logs, prompts and responses. · 비밀키·개인정보는 로그에서 가린다.*

| ID | Check question (EN) / 점검 질문 (KR) | Basis | Evidence to keep / 증적 | If NO |
|---|---|---|---|---|
| **F07** | Are masking rules defined for personal data, secret keys and account numbers in logs, prompts and responses? / 로그·프롬프트·응답의 개인정보·비밀키·계좌번호 마스킹 규칙이 있는가? | LLM02 Sensitive Information Disclosure | Masking rule list (`sensitive_patterns`); one before/after log sample · 마스킹 규칙 목록과 마스킹 전·후 로그 샘플 1건 | **AMBER** |
| **F08** | Are secret keys and tokens kept out of prompts, repositories and plain-text environment variables? / 비밀키·토큰이 프롬프트·저장소·환경변수에 평문으로 남지 않는가? | LLM07 System Prompt Leakage · MCP Token Passthrough | Secret-scan result for the repository; secret manager entry and rotation date · 저장소 시크릿 스캔 결과, 시크릿 매니저 등록·회전 기록 | **RED** |
| **F09** | Is the scope of data sent to external models and tools (including cross-border transfer) defined? / 외부 모델·도구로 나가는 데이터 범위(국외 이전 포함)가 정해져 있는가? | LLM02 | Data-flow diagram; list of fields sent to each external API; contract or DPA reference · 데이터 흐름도, 외부 API 전송 필드 목록, 계약·DPA 참조 | **AMBER** |

## Gate 4 · External send and payment approval — 외부 발송·결제 승인 게이트

*Irreversible actions wait for a human. · 되돌릴 수 없는 일은 사람이 승인한다.*

| ID | Check question (EN) / 점검 질문 (KR) | Basis | Evidence to keep / 증적 | If NO |
|---|---|---|---|---|
| **F10** | Do emails, messages and posts run only after a human approves them? / 메일·메시지·게시물 등 외부 발송은 사람 승인 뒤에만 실행되는가? | LLM06 · T2 Tool Misuse | Gate setting (`require_approval`); one approval record with approver and time · 승인 게이트 설정, 승인자·시각이 남은 승인 이력 1건 | **RED** |
| **F11** | Do irreversible actions (payments, transfers, refunds, deletions) have an approval line and a limit? / 결제·송금·환불·삭제 등 되돌릴 수 없는 행동에 승인선·한도가 있는가? | LLM06 · ASI02 | Approval line and amount-limit document; approval record · 승인선·한도 규정과 승인 기록 | **RED** |
| **F12** | Does the approval screen show what, to whom and why at a glance? / 승인 화면에 무엇을·누구에게·왜(목적)가 한눈에 보이는가? | T10 Overwhelming Human-in-the-Loop | Screenshot of one approval request showing tool, recipient, intent and cost · 승인 요청 화면 캡처(도구·대상·목적·비용 표시) | **YELLOW** |

## Gate 5 · Stop, retry and audit — 중단·재시도·감사

*Make it stop, and leave a record. · 멈추게 하고, 기록을 남긴다.*

| ID | Check question (EN) / 점검 질문 (KR) | Basis | Evidence to keep / 증적 | If NO |
|---|---|---|---|---|
| **F13** | Is there an automatic halt on repeated failures or abnormal behavior, plus a manual fallback procedure? / 연속 실패·이상 행동 시 자동 중단과 수동 전환 절차가 있는가? | ASI08 Cascading Failures · T4 | Halt-condition setting; escalation procedure; one drill record · 자동 중단 조건 설정, 에스컬레이션 절차, 훈련 기록 | **AMBER** |
| **F14** | Is every run recorded in an immutable log with who, what, why and who approved? / 모든 실행이 '누가·무엇을·왜·누가 승인했나'까지 불변 로그로 남는가? | T8 Repudiation and Untraceability | Audit field list (`audit.required_fields`); retention setting; one sample record · 감사 필드 목록, 보존 기간 설정, 샘플 기록 1건 | **RED** |
| **F15** | Is an owner and a reporting cadence assigned to review block rate, false blocks and cost every week? / 주 1회 차단율·오차단·비용을 점검하는 담당자와 보고 주기가 정해져 있는가? | NIST AI RMF MEASURE · MANAGE | Owner name and role; the last four weekly review entries · 담당자 이름·역할, 최근 4주 주간 점검 기록 | **YELLOW** |

---

## Scoring and use

| Overall grade | Meaning | Next action |
|---|---|---|
| **GREEN** | No "no" answers | Keep the evidence current; re-check monthly. |
| **YELLOW** | Only YELLOW items are "no" | Fix within the sprint; log every affected run in the meantime. |
| **AMBER** | At least one AMBER item is "no", no RED | Close the gap before scaling the agent; route the affected tools through human approval. |
| **RED** | At least one RED item is "no" | Stop the affected automation now and fix it before it runs again. |

**How this connects to `validator.py`**

| Checklist gate | Validator rule | Policy field |
|---|---|---|
| Gate 1 · Permission boundary (F01–F03) | R-01 deny · R-02 allowlist / approval | `tools.allow`, `tools.require_approval`, `tools.deny` |
| Gate 2 · Cost ceiling (F04–F06) | R-04 budget · R-05 retry / runtime | `budgets`, `limits` |
| Gate 3 · Masking (F07–F09) | R-03 unmasked sensitive data | `sensitive_patterns` |
| Gate 4 · Approval gate (F10–F12) | R-02 approval · R-01 deny | `tools.require_approval`, `approval` |
| Gate 5 · Stop and audit (F13–F15) | R-05 limits · R-06 default allow | `limits`, `audit` |

This checklist is a practical review aid, not legal advice or a compliance certification.
