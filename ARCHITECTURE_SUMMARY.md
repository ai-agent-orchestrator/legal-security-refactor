# Legal Intake 제출용 아키텍처

```text
[Input / React]
       |
       v
+-- NVIDIA OpenShell (NemoClaw) / one sandbox ---------+
| Spring :8080 (forwarded): authentication, intake API |
|       :                                              |
|       | loopback call to 127.0.0.1:8000 (receipt)    |
|       v                                              |
| FastAPI :8000 (loopback only): PII masking +         |
|   prompt-injection checks --> fake LLM --> checks    |
|       ontology search; real LLM off (fake model)     |
+------------------------------------------------------+
       |
       v
[Checked output]
```

1. **입력 통제** — Spring은 권한과 요청 정책을 적용한다. FastAPI는 기존 입력 정책과 개인정보 마스킹을 안내 생성 전에 적용한다.
2. **실행 격리** — OpenShell 샌드박스 하나가 두 서비스를 함께 실행한다. 외부 통신을 차단하고 provider 자동 연결을 끄며 CPU·메모리를 제한한다. 호스트에는 Spring 8080만 열고, 비루트 사용자로 읽기 전용 앱과 임시 쓰기 경로만 사용한다.
3. **출력 보호** — FastAPI는 생성 응답을 검사하고 지원되는 개인정보 패턴을 마스킹한다. Spring의 접수 결과 화면은 같은 샌드박스의 FastAPI를 loopback으로 불러 안내 문구를 받는다. 실제 모델 경로는 비용 때문에 꺼 두었다.
