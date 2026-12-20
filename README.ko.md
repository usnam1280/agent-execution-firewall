# agent-execution-firewall

**AI 에이전트가 일하기 전에 멈추게 하는 실행 방화벽** — 15항목 점검표, 정책 JSON 템플릿, 의존성 없는 Python 검증기(4등급 판정)를 담은 공개 저장소입니다.

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](validator.py)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](validator.py)
![Version](https://img.shields.io/badge/version-v0.1.0-informational)

| 등급 | Exit code | 판정이 하는 일 |
|---|---|---|
| **GREEN** | `0` | 자동 실행 — 모든 규칙을 검사했고 위반 없음 |
| **YELLOW** | `10` | 실행하되, 기록을 남겨 검토 |
| **AMBER** | `20` | 대기 — 사람 승인을 받은 뒤 실행 |
| **RED** | `30` | 차단 — 실행하지 않음 |

> **무료 10문항 자가진단 (가입 없이 브라우저에서만 계산):** <https://usnam1280.github.io/agent-guardian/>

English README: [README.md](README.md)

---

## 왜 필요한가 — '200 OK' 문제

에이전트가 고객에게 메일을 보내기로 합니다. 메일 API는 `200 OK`를 돌려줍니다. 하지만 `200 OK`는 API가 요청을 **받았다**는 뜻일 뿐, 맞는 사람에게 맞는 내용으로 보냈다는 뜻이 아닙니다. 잘못된 발송은 몇 시간 뒤 고객의 답장으로 드러납니다.

모델을 더 좋게 바꾸는 것으로는 이 틈이 메워지지 않습니다. 좋은 모델은 좋은 행동을 더 자주 제안하지만, 문서 속 프롬프트 인젝션·잘못 읽은 파일·오래된 지시 하나로 나쁜 행동을 제안할 수도 있습니다. 빠져 있는 것은 **"에이전트가 행동을 제안하는 순간"과 "그 행동이 실행되는 순간" 사이의 관문**입니다.

```mermaid
flowchart LR
    A["에이전트가 행동 제안<br/>tool · arguments · intent · cost"] --> B{"validator.py<br/>결정적 규칙 R-01 → R-06"}
    B -->|"GREEN · exit 0"| C["지금 실행"]
    B -->|"YELLOW · exit 10"| D["실행 + 검토용 기록"]
    B -->|"AMBER · exit 20"| E["대기 — 사람 승인"]
    B -->|"RED · exit 30"| F["차단"]
    C --> G[("감사 로그")]
    D --> G
    E --> G
    F --> G
```

이 방화벽은 모델을 똑똑하게 만들려 하지 않습니다. 대신 경계를 **결정적(deterministic)** 으로 만듭니다. 같은 행동과 같은 정책이면 언제나 같은 등급이 나오고, 등급이 곧 프로세스 종료 코드이며, 판정마다 근거 규칙 ID와 사유가 함께 남습니다. 그래서 테스트가 되고, 감사가 됩니다.

---

## 4등급 판정 모델

| 등급 | Exit code | 조건 (아래 순서대로 평가) |
|---|---|---|
| **RED** | `30` | R-01 차단 도구 · R-03 마스킹 없는 민감정보 · R-04 요청 상한·일일 예산 초과 · R-05 재시도·실행시간 상한 초과 |
| **AMBER** | `20` | R-02 승인 필요 도구, 또는 허용 목록에 없는 도구(정책 `default_decision`) |
| **YELLOW** | `10` | R-04 비용이 경고 비율(기본 80%)을 초과 |
| **GREEN** | `0` | R-06 해당 규칙 없음 — 자동 실행 |

규칙은 **R-01 → R-06** 순서로 돕니다. R-01(차단 도구)은 즉시 평가를 멈추고, 나머지 규칙은 **모든 사유를 기록**하기 위해 끝까지 검사합니다. 최종 등급은 가장 무거운 것 하나입니다: **RED > AMBER > YELLOW > GREEN**.

| 규칙 | 검사 내용 | 정책 필드 |
|---|---|---|
| **R-01** | `tool`이 `tools.deny`에 일치(glob 패턴 `iam.*` 지원) | `tools.deny` |
| **R-02** | `tool`이 `tools.require_approval`에 일치하거나 `tools.allow` 어디에도 없음 | `tools.require_approval`, `tools.allow`, `default_decision` |
| **R-03** | `intent` 또는 `arguments`의 문자열에 마스킹 안 된 민감정보(`email`, `phone_kr`, `card_number`, `resident_id_kr`, `api_key`) | `sensitive_patterns` |
| **R-04** | `estimated_cost_usd`가 요청 상한 초과 또는 `daily_spend_usd + estimated_cost_usd`가 일일 예산 초과(RED) — 경고 비율 초과(YELLOW) | `budgets` |
| **R-05** | `attempt` > `max_attempts`, `runtime_seconds` > `max_runtime_seconds`, `tool_calls` > `max_tool_calls_per_task` | `limits` |
| **R-06** | 일치하는 규칙 없음 — 기본 허용 | — |

검증기 안에서는 LLM을 부르지 않습니다. **판정은 규칙이 하고, 설명은 사람에게 합니다.** 필드 설명과 예시는 [docs/decision-grades.md](docs/decision-grades.md)에 있습니다.

---

## Quickstart (3줄)

```bash
git clone https://github.com/usnam1280/agent-execution-firewall.git
cd agent-execution-firewall
python3 validator.py --policy policies/sample-policy.json --action examples/action-amber.json
```

출력은 아래와 같고, 프로세스는 `20`으로 종료합니다.

```json
{"decision": "AMBER", "require_approval": true, "blocked": false, "reasons": ["tool 'email.send' requires human approval"], "matched_rules": ["R-02"], "exit_code": 20, "policy_id": "sample-ceo-office-v1", "request_id": "req-2026-0002", "tool": "email.send"}
```

다른 예시 세 건, 텍스트 출력, 테스트 실행 — Python 3.10 이상, 표준 라이브러리만 쓰므로 설치할 것이 없습니다.

```bash
python3 validator.py --policy policies/sample-policy.json --action examples/action-green.json   # GREEN, exit 0
python3 validator.py --policy policies/sample-policy.json --action examples/action-red.json --format text   # RED, exit 30
python3 -m unittest -v
```

| 예시 파일 | 도구 | 등급 | Exit |
|---|---|---|---|
| [`examples/action-green.json`](examples/action-green.json) | `calendar.read` | GREEN | `0` |
| [`examples/action-amber.json`](examples/action-amber.json) | `email.send` | AMBER | `20` |
| [`examples/action-red.json`](examples/action-red.json) | `db.drop` | RED | `30` |

**저장소 구조**

```text
agent-execution-firewall/
├── README.md                 # 영문 안내
├── README.ko.md              # 이 문서
├── LICENSE                   # MIT
├── validator.py              # 단일 파일, 의존성 없는 검증기
├── checklist/
│   └── 15-point-firewall-checklist.md   # 15항목 점검표
├── checklist-15.md           # 점검표 안내 포인터
├── policies/
│   ├── sample-policy.json    # 기본 정책 템플릿
│   └── policy.schema.json    # JSON Schema (draft 2020-12)
├── examples/
│   ├── action-green.json
│   ├── action-amber.json
│   └── action-red.json
├── tests/
│   └── test_validator.py     # unittest, 표준 라이브러리만 (25개 테스트)
└── docs/
    ├── decision-grades.md    # GREEN / YELLOW / AMBER / RED 규칙
    └── mapping.md            # OWASP LLM 2025 / T1–T15 / ASI / NIST / AI 기본법 / EU AI Act
```

팀에 적용할 때는 `policies/sample-policy.json`을 복사해 도구 목록과 예산만 바꾸고, 에이전트가 도구를 호출하기 전에 `validator.py`를 부르면 됩니다.

---

## 15항목 점검표 — 5개 관문 × 3문항

각 문항은 예/아니오. '아니오'는 마지막 열의 등급을 받고, 종합 등급은 그중 가장 무거운 것입니다(**RED > AMBER > YELLOW > GREEN**). 증적 예시와 영·한 병기 본문은 [checklist/15-point-firewall-checklist.md](checklist/15-point-firewall-checklist.md)에 있습니다.

**관문 1 · 권한 경계** — 가진 권한 밖의 도구·파일은 쓰지 못하게 한다

| ID | 점검 질문 | 근거 표준 | 미준수 시 |
|---|---|---|---|
| F01 | 허용 도구·API·파일 목록(tool allowlist)이 문서로 고정돼 있는가? | LLM06 Excessive Agency | AMBER |
| F02 | 각 도구의 권한이 업무에 필요한 최소 범위(읽기 전용 등)인가? | LLM06 · T3 | AMBER |
| F03 | 고객·임직원 데이터와 운영 데이터가 계정·스코프 수준에서 분리돼 있는가? | T3 · LLM02 | RED |

**관문 2 · 비용 상한** — 예산·토큰·API 한도를 넘으면 멈춘다

| ID | 점검 질문 | 근거 표준 | 미준수 시 |
|---|---|---|---|
| F04 | 요청당 비용 상한과 일일·월간 예산이 정책에 숫자로 적혀 있는가? | LLM10 | AMBER |
| F05 | 예산 80%에서 경고, 100%에서 자동 정지되는가? | LLM10 · T4 | YELLOW |
| F06 | 반복 호출 횟수와 최대 실행 시간 상한이 있는가? | LLM10 · T4 | AMBER |

**관문 3 · 민감정보 마스킹** — 비밀키·개인정보는 로그에서 가린다

| ID | 점검 질문 | 근거 표준 | 미준수 시 |
|---|---|---|---|
| F07 | 로그·프롬프트·응답의 개인정보·비밀키·계좌번호 마스킹 규칙이 있는가? | LLM02 | AMBER |
| F08 | 비밀키·토큰이 프롬프트·저장소·환경변수에 평문으로 남지 않는가? | LLM07 · MCP token passthrough | RED |
| F09 | 외부 모델·도구로 나가는 데이터 범위(국외 이전 포함)가 정해져 있는가? | LLM02 | AMBER |

**관문 4 · 외부 발송·결제 승인 게이트** — 되돌릴 수 없는 일은 사람이 승인한다

| ID | 점검 질문 | 근거 표준 | 미준수 시 |
|---|---|---|---|
| F10 | 메일·메시지·게시물 등 외부 발송은 사람 승인 뒤에만 실행되는가? | LLM06 · T2 | RED |
| F11 | 결제·송금·환불·삭제 등 되돌릴 수 없는 행동에 승인선·한도가 있는가? | LLM06 · ASI02 | RED |
| F12 | 승인 화면에 무엇을·누구에게·왜(목적)가 한눈에 보이는가? | T10 | YELLOW |

**관문 5 · 중단·재시도·감사** — 멈추게 하고, 기록을 남긴다

| ID | 점검 질문 | 근거 표준 | 미준수 시 |
|---|---|---|---|
| F13 | 연속 실패·이상 행동 시 자동 중단과 수동 전환 절차가 있는가? | ASI08 · T4 | AMBER |
| F14 | 모든 실행이 '누가·무엇을·왜·누가 승인했나'까지 불변 로그로 남는가? | T8 | RED |
| F15 | 주 1회 차단율·오차단·비용을 점검하는 담당자와 보고 주기가 정해져 있는가? | NIST MEASURE · MANAGE | YELLOW |

---

## 표준 매핑

| 표준 | 이 저장소와 닿는 지점 | 원문 |
|---|---|---|
| **OWASP Top 10 for LLM Applications 2025** | LLM02 · LLM06 · LLM07 · LLM10 | <https://genai.owasp.org/llm-top-10/> |
| **OWASP Agentic AI — Threats and Mitigations (T1–T15)** | T2 · T3 · T4 · T8 · T10 | <https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/> |
| **OWASP Top 10 for Agentic Applications 2026 (ASI01–ASI10)** | ASI02 · ASI08 Cascading Failures | <https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/> |
| **OWASP Practical Guide for Securely Using Third-Party MCP Servers** | MCP token passthrough → F08 | <https://genai.owasp.org/download/51928/> |
| **MCP Specification 2026-07-28 — Authorization** | F08 뒤의 토큰 처리 | <https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization> |
| **NIST AI RMF 1.0 (NIST AI 100-1) · Generative AI Profile (NIST AI 600-1)** | GOVERN · MAP · MEASURE · MANAGE | <https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf> |
| **인공지능기본법 (법률 제20676호, 2026-01-22 시행)** | 위험 관리 · 투명성 · 사람의 감독 · 기록 보존 (방향 매핑) | <https://www.law.go.kr> |
| **EU AI Act — Regulation (EU) 2024/1689 (고위험 의무 시점은 AI Omnibus Regulation (EU) 2026/1744 반영)** | Art. 9 · Art. 12 · Art. 14 (방향 매핑) | <https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai> |

항목별 매핑표는 [docs/mapping.md](docs/mapping.md)에 있습니다. 방향성 매핑이며 인증이나 법률 자문이 아닙니다.

---

## 다음 단계

1. **무료 10문항 자가진단** — 권한·승인·로그·비용 통제를 열 문항으로 점검합니다. 답변은 브라우저에서만 계산되고 서버에 저장되지 않습니다: <https://usnam1280.github.io/agent-guardian/>
2. **팀을 위한 상세 진단** — 자가진단 페이지에서 20문항 자가진단 키트와 전문가 진단(마스킹 로그·권한 구조 검토 → 진단 리포트·우선 조치·30일 로드맵)을 안내합니다. 선택 사항이며, 이 저장소를 쓰는 데 필요하지는 않습니다.
3. **이슈·제안** — 빠진 점검 항목, 추가했으면 하는 규칙, 더 명확해야 할 정책 필드를 이 저장소의 이슈로 남겨 주세요.

## 라이선스

MIT — [LICENSE](LICENSE) 참조. 이 저장소의 점검표·정책 템플릿·검증기는 실무 검토를 돕는 도구이며 법률 자문이 아닙니다. 구체적인 법적·규제상 의무는 별도로 확인해야 합니다.

Built by **TechHeal Labs** · **Agent Guardian** — 남우석(Victor NAM), IT 경력 20년 이상.
