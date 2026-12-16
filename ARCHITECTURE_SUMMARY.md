# Legal Intake 제출용 아키텍처

```text
[Input / React]
       |
       v
+-- NVIDIA OpenShell (NemoClaw) / Web sandbox ---------+
| Spring: authentication, request policy, intake API  |
+-----------------------------------------------------+
       |
       : planned server-to-server AI route
       v
+-- NVIDIA OpenShell (NemoClaw) / AI sandbox ----------+
| FastAPI: PII masking + prompt-injection checks      |
|       |                                             |
|       v                                             |
| Intake/guidance backend --> fake LLM --> checks     |
|       : planned RAG retrieval + ontology + real LLM |
+-----------------------------------------------------+
       |
       v
[Checked output]
```

1. **입력 통제** — Spring은 권한과 요청 정책을 적용한다. FastAPI는 기존 입력 정책과 개인정보 마스킹을 안내 생성 전에 적용한다.
2. **실행 격리** — 두 OpenShell 샌드박스는 기본 외부 통신을 차단하고, 비루트 사용자로 읽기 전용 앱과 임시 쓰기 경로만 사용한다.
3. **출력 보호** — FastAPI는 생성 응답을 검사하고 지원되는 개인정보 패턴을 마스킹한다. 현재 래퍼는 독립 시연용이며 Spring에서 FastAPI로의 호출과 RAG·실제 모델 경로는 별도 연결이 필요하다.
