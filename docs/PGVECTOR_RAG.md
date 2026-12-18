# A안 pgvector RAG 학습 프로필

이 프로필은 공개·합성 자료를 위한 단일 DB 실습이다. 브라우저용 Spring 앱과 분리해
A안의 FastAPI 접수·안내 경로를 로컬에서 실행한다. 문서와 청크는 Postgres 볼륨에
저장된다. 사건 접수 저장소는 기준 엔진의 동작을 따른다.

```powershell
docker compose --profile pgvector up --build -d
```

[로컬 Swagger](http://127.0.0.1:8000/docs)에서 아래 순서로 호출한다.

1. `POST /api/rag/documents`로 텍스트를 올린다. `id`를 생략하면 새 UUID가 생긴다.
   동일한 UUID로 다시 올리면 해당 문서와 청크를 트랜잭션에서 교체한다.
2. `POST /api/intakes`에 합성 접수 정보를 등록한다. 검색 범위는 업로드의
   `category`와 접수의 `caseType`으로 일치시킨다.
3. 반환된 ID로 `POST /api/intakes/{id}/guidance`를 호출한다. 검색된 청크는
   기존 A안 프롬프트의 `references` 배열에 들어가며, 기존 인용 검증을 거친다.

업로드 예제

```json
{
  "filename": "합성-임대차.txt",
  "category": "CIVIL",
  "source_type": "synthetic",
  "text": "임대차가 종료된 날짜를 계약서에서 확인한다.\n\n보증금 이체 내역과 반환 요청 기록을 준비한다."
}
```

접수 예제

```json
{"clientName":"합성 의뢰인","caseType":"CIVIL","coreStatement":"전세 보증금 반환을 상담하고 싶습니다."}
```

기본값은 API 키 없이 연결을 확인하는 1536차원 해시 임베딩과 A안 모의 모델이다.
의미 검색 비교에는 아래처럼 실제 임베딩 공급자를 선택하고 자료를 다시 등록한다.
각 검색은 자기 임베딩 모델로 생성된 자료를 조회한다. 실제 LLM까지 시험하려면
`RAG_FAKE_LLM=false`로 설정한다. 실서비스 공급자를 켜면 합성·공개 텍스트가 해당
API로 전송된다. 이 프로필에는 비공개 사건 자료를 넣지 않는다.

```powershell
$env:RAG_EMBEDDING_MODEL = 'text-embedding-3-small'
$env:OPENAI_API_KEY = '<your-key>'
$env:RAG_FAKE_LLM = 'false'
docker compose --profile pgvector up -d
```

## 검증

빌드 중 청킹·벡터 검증 및 프롬프트 연결 단위 테스트를 실행한다. 실제 Postgres를
사용하는 테스트는 기본 해시 모드에서 다음으로 실행한다.

```powershell
docker compose --profile pgvector exec -e RAG_TEST_PGVECTOR=1 pgvector-app /opt/legal/venv/bin/python -m unittest discover -s /tmp/pgvector-tests
```

`001_init.sql`은 PostgreSQL이 새 볼륨을 처음 초기화할 때 실행된다. DB 포트는
호스트에 게시하지 않는다. 종료는 `docker compose --profile pgvector down`을
사용하며 데이터 볼륨은 유지된다.
