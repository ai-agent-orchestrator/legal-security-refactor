# AI 보안 스터디: Legal Intake 재설계로 배우는 6 layer + NemoClaw

> AI 보안 시니어 아키텍트이자 강사 시점의 공부 노트예요. 이번 Legal Intake 보안 리팩터링에서 실제로 찾은 구멍 하나하나를 "공격자는 어떻게 노리나 → 우리는 어떻게 막았나" 순서로 풀었어요.
> 자세한 검수 판정과 커밋 기록은 [SECURITY_REVIEW_AND_REFACTOR.md](SECURITY_REVIEW_AND_REFACTOR.md)에 있어요.
> 발표용으로 정리한 세 문제(간접 프롬프트 인젝션, egress·읽기 전용, 사용자 간 데이터 격리)는 [SECURITY_THREE_PROBLEMS_PRESENTATION.md](SECURITY_THREE_PROBLEMS_PRESENTATION.md)에 있어요.

## 0. 오늘의 핵심 한 줄

**보안 규칙을 잘 만드는 것보다, 그 규칙을 건너뛸 길을 없애는 게 먼저다.**

이번 리팩터링에서 고친 것 대부분은 새 규칙이 아니었어요. 이미 있던 좋은 규칙을 **우회할 수 있는 길**(열린 포트, 바꿀 수 있는 세션 ID, 전달 안 되는 환경변수, 몰래 붙는 provider)을 닫는 일이었어요.

### 그림 읽는 법

| 모양·색 | 뜻 |
|---|---|
| 빨간 상자 | 공격자 또는 막아야 할 것 |
| 초록 상자 | 이번에 새로 막은 곳 |
| 회색 점선 상자 | 일부러 꺼 둔 경로 |
| 굵은 테두리 | OpenShell 샌드박스 경계 |

---

## 1. 통짜 그림 (30초 버전)

```mermaid
flowchart LR
    U["사용자 브라우저"] -->|"8080만 열림"| S["Spring<br/>로그인·권한"]
    S -->|"박스 안 loopback"| F["FastAPI<br/>입력 검사 → 검색 → 가짜 모델 → 출력 검사"]
    F --> S
    S --> U
    subgraph BOX["OpenShell 샌드박스 1개: 외부 송신 전부 차단"]
        S
        F
    end
    style BOX stroke-width:3px
```

기억할 것 세 개만:

1. 바깥에서 닿는 문은 **8080 하나**.
2. AI 처리는 **FastAPI 한 곳**에서만, 그것도 **로그인한 Spring을 거쳐서만**.
3. 박스는 **밖으로 한 바이트도 못 내보냄** (deny-all).

---

## 2. 전체 그림 (상세 버전)

```mermaid
flowchart TB
    U["사용자 브라우저<br/>React 접수 화면"]
    ATK["공격자"]:::bad

    subgraph BOX["OpenShell 샌드박스 1개 (NemoClaw)<br/>송신 deny-all · provider 자동 연결 끔 · Landlock · UID 10001 · CPU 2 · 메모리 2Gi"]
        direction TB
        subgraph SP["Spring :8080 (127.0.0.1)"]
            AUTH["JWT 로그인 확인<br/>기본 거부"]
            MASK1["1차 PII 마스킹"]
            CLIENT["FastApiGuidanceClient<br/>세션 ID = 사용자에서 고정"]:::fix
            FALLBACK["정적 안내문<br/>(FastAPI 실패 시)"]
            OFF["Spring 자체 LLM · NeMo 경로<br/>127.0.0.1:9 로 막음"]:::off
        end
        subgraph FA["FastAPI :8000 (127.0.0.1, 포워딩 없음)"]
            IN["입력 방어<br/>PII 마스킹 · 인젝션 · URL/IP 참조"]
            RISK["세션 위험 점수<br/>임계 3"]
            BUD["자원 통제<br/>동시 2 · 대기 4 · 예산"]
            ONT["온톨로지 매칭<br/>개념 → 안내문"]:::fix
            RAG["안내문 검색<br/>없으면 개념 이름으로 1회 재검색"]:::fix
            LLM["가짜 모델<br/>FAKE_LLM=true"]
            OUT["출력 방어<br/>PII 재검사 · 참조 · 인용 확인"]:::fix
            LOG["위험 기록<br/>reasonCode"]
        end
    end

    U -->|"127.0.0.1:8080"| AUTH
    ATK -.->|"8000 직접 호출: 막힘"| FA
    AUTH -->|"401"| U
    AUTH --> MASK1 --> CLIENT
    CLIENT -->|"POST /api/intakes · /guidance"| IN
    CLIENT -.->|"오류 · 타임아웃"| FALLBACK
    IN --> RISK --> BUD --> ONT --> RAG --> LLM --> OUT
    IN -->|"차단"| LOG
    OUT -->|"차단"| LOG
    OUT -->|"안내문 + 인용한 출처만"| CLIENT
    LOG -->|"보안 정책상 처리할 수 없는 요청입니다."| CLIENT
    CLIENT --> U
    BOX -.->|"외부 송신: 정책이 거부"| NET["인터넷"]:::bad

    classDef bad fill:#fde2e2,stroke:#c0392b,color:#000
    classDef fix fill:#e2f5e6,stroke:#1e8449,color:#000
    classDef off fill:#eeeeee,stroke:#888,stroke-dasharray:5 5,color:#555
    style BOX stroke-width:3px
```

---

## 3. 부분 확대 그림

### 3-1. 요청 경로: "문은 하나, 열쇠는 Spring만"

```mermaid
flowchart LR
    subgraph HOST["내 컴퓨터"]
        B["브라우저"]
        ATK["다른 프로그램 · 공격자"]:::bad
    end
    subgraph BOX["샌드박스"]
        S["Spring 127.0.0.1:8080"]
        F["FastAPI 127.0.0.1:8000"]
    end
    B -->|"openshell forward 127.0.0.1:8080"| S
    ATK -.->|"8000 포워딩 없음 → 연결 거부"| F
    S -->|"로그인 확인 뒤에만"| F
    classDef bad fill:#fde2e2,stroke:#c0392b,color:#000
```

| 고치기 전 | 고친 뒤 |
|---|---|
| `docker-compose.yml`이 8000도 호스트로 열어서, 로그인 없이 FastAPI를 바로 부를 수 있었음 | 8000 포워딩 삭제, FastAPI는 127.0.0.1에만 바인드 |
| intake_id가 1, 2, 3 순번이라 남의 사건을 조회 가능 (IDOR) | FastAPI에 닿는 건 Spring뿐이고, Spring은 방금 만든 사건만 요청 |

### 3-2. 입력 방어: "검사는 두 번, 세션은 서버가 정함"

```mermaid
flowchart TB
    T["사용자 입력<br/>'보증금… 010-1234-5678 https://…'"]
    M1["Spring 1차 마스킹"]
    SID["세션 ID 생성<br/>spring- + UUID(사용자 이름)"]:::fix
    LEN["100자 제한 · 사건유형 정규화"]
    M2["FastAPI PII 마스킹"]
    INJ["프롬프트 인젝션 규칙"]
    REF["URL · IP · localhost 참조 규칙<br/>app/security/reference_policy.py"]:::fix
    RISK["세션 위험 점수 +1<br/>3 이상이면 세션 차단"]
    PASS["통과 → 검색 단계"]
    BLK["차단 + reasonCode"]:::bad
    T --> M1 --> SID --> LEN --> M2 --> INJ --> REF
    REF -->|"깨끗함"| PASS
    INJ -->|"걸림"| RISK
    REF -->|"걸림"| RISK
    RISK --> BLK
    classDef bad fill:#fde2e2,stroke:#c0392b,color:#000
    classDef fix fill:#e2f5e6,stroke:#1e8449,color:#000
```

| 포인트 | 왜 중요한가 |
|---|---|
| 세션 ID를 서버가 정함 | 브라우저가 정하면 위험 점수가 쌓일 때마다 새 ID로 바꿔 0으로 리셋 가능 |
| 참조 규칙을 보안 계층으로 | 보안 코드가 서비스 코드를 import하면 의존 방향이 거꾸로 되고, 서비스 리팩터 때 보안이 같이 깨짐 |
| 마스킹 두 번 | 한쪽 규칙이 놓친 걸 다른 쪽이 잡음 (심층 방어) |

### 3-3. 검색과 생성: "온톨로지로 범위를 먼저 좁힌다"

```mermaid
flowchart TB
    Q["질문: '보증금 반환 상담에 필요한 자료'"]
    C["온톨로지 매칭<br/>단서 '보증금' → 개념 lease_deposit"]:::fix
    G["허용 안내문 = {G02}"]:::fix
    K["G02 안에서만 키워드 검색"]
    HIT{"찾았나?"}
    R["개념 이름 붙여 1회 재검색"]:::fix
    E["근거 문단도 다시 입력 검사"]
    L["가짜 모델<br/>문단 2개 · 7200자 상한"]
    NONE["근거 없음 → 일반 안내"]
    Q --> C --> G --> K --> HIT
    HIT -->|"예"| E --> L
    HIT -->|"아니오"| R --> E
    R -.->|"그래도 없음"| NONE
    classDef fix fill:#e2f5e6,stroke:#1e8449,color:#000
```

| 고치기 전 | 고친 뒤 |
|---|---|
| 사건유형 필터 + 별칭 사전뿐이라 보증금 질문에 G01(대여금)이 섞임 | 개념 10개 JSON (개념 → 사건유형 → 근거 안내문), 보증금은 G02만 |
| 사전이 틀려도 모름 | 로딩 때 안내문 번호·사건유형을 실제 자료와 대조, 틀리면 `RETRIEVAL_UNAVAILABLE`로 멈춤 |

> 강사 팁: RAG 보안에서 "검색 범위를 좁히는 것"은 품질 문제이기도 하지만 **근거 오염**을 막는 보안 통제이기도 해요. 엉뚱한 문서가 근거로 들어오면 모델이 그걸 사실처럼 말해요.

### 3-4. 출력 방어: "인용한 것만 출처, 지어낸 인용은 차단"

```mermaid
flowchart TB
    A["모델 답변 '…[G02]…'"]
    P["PII 재검사 · 마스킹"]
    REF{"URL · IP 참조가 있나?"}
    CIT{"인용 번호가 실제로 검색한 것인가?"}
    NOC{"인용이 하나라도 있나?"}
    SRC["출처 = 인용한 안내문만 (중복 제거)"]:::fix
    RAW["답변 그대로 (기존 API 계약 유지)"]:::fix
    B1["차단 BLOCKED_UNAUTHORIZED_REFERENCE"]:::bad
    B2["차단 BLOCKED_UNVERIFIED_CITATION<br/>+ 위험 기록"]:::bad
    A --> P --> REF
    REF -->|"있음"| B1
    REF -->|"없음"| CIT
    CIT -->|"[G99]처럼 지어냄"| B2
    CIT -->|"정상"| NOC
    NOC -->|"있음"| SRC
    NOC -->|"없음"| RAW
    classDef bad fill:#fde2e2,stroke:#c0392b,color:#000
    classDef fix fill:#e2f5e6,stroke:#1e8449,color:#000
```

| 고치기 전 | 고친 뒤 |
|---|---|
| 검색한 문서 전체를 출처로 붙임 → 쓰지도 않은 근거가 근거처럼 보임 | 인용한 것만 |
| 인용이 없어도 출처를 붙여 기존 시험 `test_mvp`가 깨짐 | 인용 없으면 답 그대로 |
| 지어낸 인용을 조용히 대체 문구로 바꿈 → 왜 바뀌었는지 기록 없음 | 차단 + `BLOCKED_UNVERIFIED_CITATION` + 위험 기록 |

### 3-5. OpenShell / NemoClaw 격리: "박스는 하나, 구멍은 0개"

```mermaid
flowchart TB
    subgraph BEFORE["고치기 전"]
        direction LR
        S1["박스 A: Spring"] -.-x|"deny-all끼리 못 부름"| F1["박스 B: FastAPI"]
        H1["호스트"] -->|"8080"| S1
        H1 -->|"8000 (인증 없음)"| F1
    end
    subgraph AFTER["고친 뒤"]
        direction LR
        H2["호스트"] -->|"127.0.0.1:8080만"| S2
        subgraph ONE["박스 1개"]
            S2["Spring"] -->|"loopback"| F2["FastAPI"]
        end
    end
    BEFORE ==> AFTER
    style ONE stroke-width:3px
```

```mermaid
flowchart LR
    CREATE["openshell sandbox create"]
    P1["--policy openshell/policy.yaml<br/>송신 deny-all · Landlock 필수"]
    P2["--no-auto-providers<br/>provider가 송신 규칙을 몰래 더하지 못함"]:::fix
    P3["--cpu 2 --memory 2Gi<br/>박스 전체 자원 상한"]:::fix
    P4["-- /opt/legal/start-app<br/>하드닝을 ENV가 아니라 스크립트에 고정"]:::fix
    CHK["점검: policy get --base vs --full<br/>차이가 없어야 함"]
    CREATE --> P1 & P2 & P3 & P4 --> CHK
    classDef fix fill:#e2f5e6,stroke:#1e8449,color:#000
```

| 설정 | 막는 공격 |
|---|---|
| 송신 deny-all | SSRF, 데이터 유출, 모델이 외부 링크를 따라가는 것 |
| `--no-auto-providers` | "정책 파일은 deny-all인데 실제로는 열려 있음" |
| CPU·메모리 상한 | 긴 입력 반복으로 박스 전체를 멈추는 자원 고갈 |
| 시작 스크립트 고정 | 이미지 ENV가 전달 안 될 때 H2 콘솔이 열리고 0.0.0.0에 바인드되는 것 |
| Landlock + UID 10001 + 읽기 전용 | 앱이 뚫려도 코드·설정을 고치지 못함, `/tmp`만 쓰기 |
| 한쪽 프로세스가 죽으면 박스 종료 | 반쯤 살아 있는 상태(인증 없이 FastAPI만 도는 등)를 남기지 않음 |

### 3-6. 위험 기록과 감사: "왜 막혔는지 나중에 설명할 수 있나?"

```mermaid
flowchart LR
    EV["차단 사건"]
    RC["reasonCode<br/>BLOCKED_UNAUTHORIZED_REFERENCE<br/>BLOCKED_UNVERIFIED_CITATION<br/>RETRIEVAL_UNAVAILABLE …"]
    REC["guard.record<br/>세션 · 단계(input/output) · 사유"]:::fix
    RS["세션 위험 점수"]
    MSG["사용자에게는 같은 문장<br/>'보안 정책상 처리할 수 없는 요청입니다.'"]
    FUT["다음 단계 (뺀 것)<br/>해시 체인 감사 로그 · 지표"]:::off
    EV --> RC --> REC --> RS
    EV --> MSG
    REC -.-> FUT
    classDef fix fill:#e2f5e6,stroke:#1e8449,color:#000
    classDef off fill:#eeeeee,stroke:#888,stroke-dasharray:5 5,color:#555
```

| 원칙 | 설명 |
|---|---|
| 사용자에게는 같은 문장 | 어떤 규칙에 걸렸는지 알려 주면 공격자가 규칙을 피해 가는 연습을 함 |
| 기록에는 정확한 사유 | 운영자는 왜 막혔는지 알아야 오탐을 고치고 공격을 추적함 |
| 해시 체인은 다음 단계 | 기록을 누가 지웠는지까지 증명하려면 필요하지만 이번 실습 범위를 넘음 |

---

## 4. 리팩토링 요약표

| # | 무엇을 | 왜 (어떤 위험) | 어떻게 고쳤나 | layer | 커밋 |
|---|---|---|---|---|---|
| 1 | 8000 포워딩 제거 | 로그인 우회, 남의 사건 조회 (IDOR) | 포워딩 삭제, 127.0.0.1 바인드 | 권한·경계 | `fa78e83` |
| 2 | 박스 하나로 합치기 | 두 박스가 서로 못 부름, 부르게 하면 정책에 구멍 | 한 이미지 두 프로세스, loopback | 격리 | `fa78e83` |
| 3 | 하드닝을 스크립트에 고정 | ENV가 안 넘어오면 H2 콘솔·0.0.0.0 | `export` + `-D` 인자 | 격리 | `fa78e83` |
| 4 | `--no-auto-providers` | provider가 송신을 몰래 엶 | 생성 명령에 추가 | 격리 | `fa78e83` |
| 5 | CPU·메모리 상한 | 자원 고갈 | `--cpu 2 --memory 2Gi` | 자원 통제 | `fa78e83` |
| 6 | 원래 시험을 빌드에 묶기 | 회귀가 가려짐 | `fastapi-test` 단계, 결과 파일 의존 | 품질 | `fa78e83` |
| 7 | Spring→FastAPI 연결 | 화면과 AI 경로가 따로 놂 | `FastApiGuidanceClient` (HTTP/1.1 고정) | 전체 | `a4ef038`, `4ffe8fb` |
| 8 | 세션 ID 서버 고정 | 위험 점수 리셋 | 사용자 이름 → UUID | 세션 위험 | `a4ef038` |
| 9 | Spring AI 경로 끄기 | AI 경로 두 개 → 감사 불가, 비용 이중 | LLM·NeMo 주소를 닫힌 포트로 | 자원·감사 | `a4ef038` |
| 10 | 참조 규칙을 보안 계층으로 | 의존 방향 역전 | `reference_policy.py` | 입력 방어 | `a4ef038` |
| 11 | 온톨로지 | 근거 오염 (엉뚱한 안내문) | 개념 10개 JSON + 검증 | 검색 | `a4ef038` |
| 12 | 출처 = 인용 | 근거 왜곡, API 계약 손상 | 인용한 것만, 없으면 그대로 | 출력 방어 | `fa78e83`, `a4ef038` |
| 13 | 지어낸 인용 차단 | 사유 없는 대체 → 감사 불가 | `BLOCKED_UNVERIFIED_CITATION` + 기록 | 출력·감사 | `a4ef038` |
| 14 | CI E2E | 연결이 실제로 되는지 모름 | 401 → 로그인 → 안내 → 차단 | 품질 | `a4ef038` |

### 일부러 뺀 것

| 뺀 것 | 한 줄 이유 |
|---|---|
| 실제 모델 | 비용. 경로는 `inference.local`로 설계만 |
| FastAPI 자체 인증 | 도달 경로를 없애서 같은 효과 |
| IP 정규식 오탐 수정 | 놓치는 것보다 막는 편이 안전 |
| 해시 체인 감사, PDP/PEP 분리 | 이번 실습 범위를 넘음 |
| 일반 데모 계정(user 등), 메모리 저장소, `app/rag` 중복 | 원본 그대로, 합성 데이터, 우리 경로와 무관. 모든 사용자를 보는 고정 admin은 박스에서 끔 (md ① 13장) |

---

## 5. 항목별 자세한 설명

### 5-1. 8000 포워딩 제거 (IDOR와 인증 우회)

| 구분 | 내용 |
|---|---|
| 문제 | FastAPI 8000이 호스트로 열려 있었고 FastAPI에는 로그인 검사가 없었음 |
| 공격 시나리오 | `curl http://127.0.0.1:8000/api/intakes/1`, `/2`, `/3` … 순번을 돌며 남의 상담 내용을 읽음 |
| 고친 방법 | 포워딩 삭제, `uvicorn --host 127.0.0.1` |
| 코드 위치 | `docker-compose.yml` 주석 명령, `Dockerfile`의 `start-app` |
| 확인 | CI가 `ss -ltnH`로 리슨 주소가 모두 127.0.0.1인지 확인. OpenShell에서는 호스트에서 8000 연결 거부 |
| 배운 점 | **인증을 추가하는 것보다 도달 경로를 없애는 게 더 싸고 확실할 때가 있다.** 단, 박스를 다시 나누면 그때는 인증이 필수 |

### 5-2. 박스 하나로 합치기

| 구분 | 내용 |
|---|---|
| 문제 | Spring 박스, FastAPI 박스 둘 다 송신 deny-all → Spring이 FastAPI를 부를 수 없음 |
| 흔한 잘못된 해결 | 정책에 "박스 A → 박스 B 허용"을 추가. 그 순간 "전부 막는다"가 "대부분 막는다"가 되고 검증이 어려워짐 |
| 고친 방법 | 한 이미지(`legal-app`)에 Java와 Python을 같이 넣고 `start-app`이 둘을 띄움. 통신은 loopback |
| 트레이드오프 | Spring이 뚫리면 FastAPI 파일도 보임. 하지만 둘 다 읽기 전용이고 모델 키가 박스 안에 없어서 피해가 작음 |
| 배운 점 | 격리 단위를 잘게 쪼갤수록 좋은 게 아니라, **정책이 단순하게 유지되는 단위**가 좋다 |

### 5-3. 하드닝을 시작 스크립트에 고정

| 구분 | 내용 |
|---|---|
| 문제 | OpenShell은 이미지 ENV를 프로세스에 넘기지 않을 수 있음 (실측 기록 #15) |
| 공격 시나리오 | ENV가 사라지면 Spring 기본값이 살아나서 `/h2-console`이 열리고 0.0.0.0에 바인드 → DB 콘솔 노출 |
| 고친 방법 | `start-app` 안에서 `export FAKE_LLM=true …`, Java는 `-Dspring.h2.console.enabled=false -Dserver.address=127.0.0.1 …` |
| 확인 | CI가 이미지 ENV 도움 없이 `start-app`만으로 띄우고 `/h2-console`이 200이 아님을 확인 |
| 배운 점 | **보안 설정은 "어디서 실행돼도 같은 값"이어야 한다.** 실행 환경이 바꿀 수 있는 곳에 두지 말 것 |

### 5-4. `--no-auto-providers`

| 구분 | 내용 |
|---|---|
| 문제 | provider(모델 키 보관소)가 붙으면 OpenShell이 그 provider용 송신 규칙을 자동으로 추가 |
| 공격 시나리오 | 정책 파일만 보고 "deny-all이니 안전"이라 믿었는데 실제로는 외부 통로가 열려 있음 |
| 고친 방법 | 생성 명령에 `--no-auto-providers`. 정책을 바꿀 땐 `policy add --dry-run`으로 미리 보기, `policy set`(전체 교체)은 금지 |
| 확인 | `openshell policy get --base`와 `--full` 비교, 차이가 없어야 함 |
| 배운 점 | **"선언한 정책"과 "적용된 정책"은 다를 수 있다.** 항상 실제 적용본을 확인 |

### 5-5. CPU·메모리 상한

| 구분 | 내용 |
|---|---|
| 문제 | 앱 안에는 동시 2·대기 4 제한이 있지만 박스 전체 상한은 없었음 |
| 공격 시나리오 | 앱 제한을 피하는 경로(예: Spring 쪽 대량 요청)로 메모리를 채워 호스트까지 느려짐 |
| 고친 방법 | `--cpu 2 --memory 2Gi` |
| 배운 점 | 앱 레벨 제한과 인프라 레벨 상한은 **서로 대체가 아니라 보완**이다 |

### 5-6. 원래 시험을 빌드에 묶기

| 구분 | 내용 |
|---|---|
| 문제 | Dockerfile이 새 시험 5개만 돌려서 원래 시험 `test_mvp`의 회귀가 가려짐 |
| 고친 방법 | `fastapi-test` 단계에서 원래 시험 216개 실행 → 결과 파일 생성 → 최종 이미지가 그 파일을 `COPY --from` |
| 효과 | 시험이 하나라도 실패하면 이미지 자체가 만들어지지 않음 |
| 배운 점 | 보안 패치가 기존 기능을 깨면 결국 누군가 패치를 되돌린다. **회귀 시험은 보안 통제의 일부** |

### 5-7. Spring→FastAPI 연결

| 구분 | 내용 |
|---|---|
| 문제 | 브라우저 화면(Spring)과 보안 AI 파이프라인(FastAPI)이 연결돼 있지 않았음 |
| 고친 방법 | `FastApiGuidanceClient`: Spring이 마스킹한 문장을 100자로 자르고 사건유형을 맞춰 FastAPI에 접수 → 안내 요청. 차단되면 차단 문장을 그대로, 오류면 기존 정적 안내문 |
| 코드 위치 | `integrations/spring_guidance.patch` (클래스 1개, 서비스 1곳, 시험 4개) |
| 확인 | CI E2E: 토큰 없으면 401, 로그인 후 "(가짜 AI 안내)" 표시, 전화번호 사라짐, URL 넣으면 차단 문장 |
| 배운 점 | **실패해도 안전하게(fail-safe)**: AI가 죽어도 화면은 기존 안내로 동작하고, 차단은 차단 그대로 전달 |
| CI가 잡은 함정 | Java 기본 HTTP 클라이언트가 HTTP/2 업그레이드를 먼저 제안하는데 uvicorn이 거부함. 실패가 조용히 대체 문장으로 바뀌어 화면은 멀쩡해 보였음. HTTP/1.1로 고정하고 시험에 Upgrade 헤더 확인 추가 (`4ffe8fb`) |
| 두 번째 배운 점 | **fail-safe는 결함도 숨긴다.** 대체 경로가 있으면 "진짜 경로가 쓰였는지"를 시험이 따로 확인해야 함 |

### 5-8. 세션 ID를 서버가 정하기

| 구분 | 내용 |
|---|---|
| 문제 | 위험 점수가 `X-Session-ID` 헤더 기준인데 이 값을 클라이언트가 정함 |
| 공격 시나리오 | 인젝션을 2번 시도 → 헤더 값을 바꿔 점수 0 → 다시 2번 … 임계 3에 영원히 안 걸림 |
| 고친 방법 | Spring이 `spring-` + `UUID.nameUUIDFromBytes(사용자 이름)`으로 만들어 붙임. 브라우저는 FastAPI에 직접 닿지 못함 |
| 배운 점 | **보안 판단에 쓰는 식별자는 공격자가 바꿀 수 없는 곳에서 만들어야 한다** |

### 5-9. Spring AI 경로 끄기

| 구분 | 내용 |
|---|---|
| 문제 | Spring에도 자체 LLM 호출과 NeMo 가드 클라이언트가 있었음. 게다가 NeMo 클라이언트는 FastAPI에 없는 경로를 부름 (계약 불일치) |
| 위험 | AI 경로가 둘이면 어느 쪽 규칙이 적용됐는지 감사할 수 없고, 비용 통제도 둘로 갈림 |
| 고친 방법 | `-Dllm.base-url=http://127.0.0.1:9 -Dguardrails.base-url=http://127.0.0.1:9` (아무것도 없는 포트) |
| 왜 삭제 안 했나 | 남의 원본 코드를 크게 바꾸면 패치가 커짐 (최소 코딩) |
| 배운 점 | **AI 호출 경로는 하나로.** 그래야 가드·비용·기록이 한 곳에 모임 |

### 5-10. 참조 규칙을 보안 계층으로

| 구분 | 내용 |
|---|---|
| 문제 | 보안 모듈(`policy_actions`)이 서비스 모듈(`legal_rag`)의 정규식을 import → 의존 방향 역전 |
| 위험 | 서비스 쪽을 리팩터하다가 보안 규칙이 조용히 바뀌거나 사라짐 |
| 고친 방법 | `app/security/reference_policy.py`로 옮기고 양쪽이 이걸 import. 미러 패키지 대상(`policy_core.py`)은 건드리지 않아 미러 일치 시험도 그대로 통과 |
| 배운 점 | **보안 규칙은 가장 안쪽 계층에.** 바깥이 안쪽을 쓰지, 안쪽이 바깥을 쓰지 않는다 |

### 5-11. 온톨로지

| 구분 | 내용 |
|---|---|
| 문제 | 별칭 사전만 있어서 "보증금" 질문에 대여금 안내문(G01)이 섞임 |
| 고친 방법 | `legal_ontology.json`: 개념마다 사건유형, 단서 단어, 근거 안내문. 질문에서 개념을 찾으면 그 안내문 안에서만 검색, 없으면 개념 이름으로 1회 재검색 |
| 안전장치 | 로딩 때 안내문 번호와 사건유형을 실제 자료와 대조, 틀리면 검색 중단 |
| 왜 JSON 하나 | RuleLabeler 코드를 가져오면 저장소 결합. 필요한 건 관계 모양뿐 |
| 배운 점 | RAG에서 **검색 범위 제한은 근거 오염을 막는 보안 통제**다 |

### 5-12. 출처 = 인용

| 구분 | 내용 |
|---|---|
| 문제 | 검색한 문서 전부를 "참고자료"로 붙임, 인용이 없어도 붙여서 기존 API가 깨짐 |
| 위험 | 답이 쓰지 않은 문서가 근거처럼 보임 → 법률 안내 신뢰 왜곡 |
| 고친 방법 | 답에 `[G02]`처럼 인용된 번호만 출처로, 중복 제거. 인용이 없으면 답을 그대로 반환 |
| 배운 점 | **출처 표시는 장식이 아니라 사실 주장**이다 |

### 5-13. 지어낸 인용 차단

| 구분 | 내용 |
|---|---|
| 문제 | 모델이 검색하지 않은 `[G99]`를 쓰면 조용히 대체 문구로 바뀌고 사유가 없었음 |
| 고친 방법 | `reflect_answer`가 `None`을 돌려주면 `guard.record(..., reason="BLOCKED_UNVERIFIED_CITATION")` 후 `PolicyBlocked`로 차단 |
| 효과 | 다른 차단과 같은 응답 모양이라 화면 수정 없음, 기록은 남음 |
| 배운 점 | **조용한 수정은 감사의 적.** 바꿨으면 왜 바꿨는지 남겨라 |

### 5-14. CI E2E

| 구분 | 내용 |
|---|---|
| 문제 | 연결이 실제로 되는지, 하드닝이 실제로 적용되는지 증거가 없었음 |
| 고친 방법 | 이미지를 네트워크 없이(`--network none`) 띄우고: 리슨 주소 확인 → H2 콘솔 확인 → 토큰 없이 401 → 로그인 → 안내 표시·전화번호 마스킹 → URL 입력 차단 |
| 한계 | OpenShell·Landlock·브라우저 실측은 아직 Cathy 환경에서 해야 함 |
| 배운 점 | **"설정했다"와 "적용됐다"는 다르다.** 자동 시험으로 매번 증명 |

---

## 6. 복습 질문

| 질문 | 답 |
|---|---|
| FastAPI에 인증을 안 넣었는데 왜 안전한가? | 바깥에서 닿지 못하고, 부를 수 있는 건 로그인을 확인한 Spring뿐이라서 |
| 박스를 둘로 나누면 더 안전하지 않나? | deny-all을 유지하면 서로 못 부르고, 통로를 열면 정책이 복잡해짐. 이번 규모에선 하나가 낫다 |
| `--no-auto-providers`를 빼면 무슨 일이? | provider가 송신 규칙을 더해서 정책 파일과 실제 정책이 달라질 수 있음 |
| 왜 하드닝을 ENV에 두면 안 되나? | 실행 환경(OpenShell)이 ENV를 넘기지 않으면 기본값으로 돌아감 |
| 세션 ID를 클라이언트가 정하면? | 위험 점수를 마음대로 리셋 |
| 출처를 검색 결과 전체로 붙이면? | 쓰지 않은 문서가 근거처럼 보임 |
| 지어낸 인용을 대체 문구로만 바꾸면? | 왜 바뀌었는지 기록이 없어 감사 불가 |
| 사용자에게 차단 사유를 자세히 말하면? | 공격자가 규칙을 피하는 연습을 함 |
| 대체 문장(fail-safe)이 있으면 왜 시험이 더 중요해지나? | 진짜 경로가 실패해도 화면은 멀쩡해 보여서, 실패가 숨어 버림 |

## 판 기록

- v1 · 2026-12-16 · 첫 판 (`codex/agentic-rag` e52df34와 같은 내용)
