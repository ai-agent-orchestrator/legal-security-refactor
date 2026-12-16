# Claude 병합 검수용 소스

비교 대상은 제출판 기준 `430dee462ff8e85bf3735c56f5338d83039e5ceb`와 이후 Claude 변경 브랜치다. 이번 브랜치의 변경분은 `reference-sources/` 아래에 있다. 원본 28개는 바이트 단위로 복사했으며, 배치 후 원본 Git blob SHA와 일치하는지 확인했다. [출처와 고정 커밋 목록](SOURCES.tsv) · [현재 구현 및 빌드 기준](https://github.com/ai-agent-orchestrator/homework-legal-security/tree/codex/agentic-rag) · [통과한 GitHub Actions](https://github.com/ai-agent-orchestrator/homework-legal-security/actions/runs/49697085156)

| 참고 위치 | 비교할 항목 |
| --- | --- |
| `legal-intake-fastapi-lab/` | 직접 패치하는 정책 어댑터와 안내 서비스, 기존 의존성·DTO·라우터·세션·예산·모델 계층 및 현재 빌드가 읽는 합성 가이드 10개 |
| `legal-ai-intake-system/` | 기존 React의 요청·응답 계약과 Spring의 접수 컨트롤러 |
| `langchain-rag-research-agent/` | 후속 온톨로지 작업의 규칙 분류, 키워드 처리, 검색 근거 판정 참고부 |
| `langsmith-multi-agent-nemoclaw/` | 실험에 참고한 공개 시점의 워커 정책 |
| `AI-agents-for-cybersecurity/` | 검색 분기·도구 구성·문서 문맥·질의 변환·분할의 [선별 코드](AI-agents-for-cybersecurity/EXCERPTS.md)와 BSD 3-Clause 원문 |

`SOURCES.tsv`에서 `exact`는 원본과 같은 Git blob, `excerpt`는 선별 코드의 출처를 뜻한다. BSD 라이선스 표시는 해당 교육용 발췌에 적용된다. 나머지 공개 원본의 저장소별 권리·이용 조건은 해당 원본을 따른다.

## Claude 변경분을 병합하기 전

현재 저장소의 별도 체크아웃에서 다음 비교를 진행한다. 예시의 `origin/claude/review-fix`를 실제 Claude 변경 브랜치로 바꾼다.

```bash
git fetch origin
baseline=origin/codex/agentic-rag
candidate=origin/claude/review-fix
git diff --name-status "$baseline...$candidate"
git diff --check "$baseline...$candidate"
git merge-tree --write-tree "$baseline" "$candidate"
```

`git merge-tree`는 실제 병합 없이 텍스트 충돌을 확인한다. 호환성 판정은 별도로 진행한다. 후보 브랜치에서 Spring 보안 경로, React API 계약, FastAPI 응답 형식, 검색 출처, 예산 정산, OpenShell 기본 차단의 변경 여부를 확인한다. [Git merge-tree 문서](https://git-scm.com/docs/git-merge-tree) · [Claude 검수 계획서](https://github.com/ai-agent-orchestrator/homework-legal-security/blob/codex/additional-rag-plan/CLAUDE_REVIEW_PLAN.md)

후보가 기존 FastAPI 핀을 유지하고 패치를 변경했다면 이 참고 체크아웃에서 다음 명령으로 패치 적용 가능 여부를 먼저 확인한다. FastAPI 핀이 변경된 경우 새 핀의 원본에서 같은 검사를 한다.

```bash
git show "${candidate}:integrations/legal_rag.patch" |
  git apply --check --directory=reference-sources/legal-intake-fastapi-lab -
```

후보 브랜치의 별도 체크아웃에서 `docker compose --profile image-build config --quiet`와 `docker compose --profile image-build build`를 실행한다. 기존 차단·마스킹·출처 테스트를 다시 확인하고, Spring→FastAPI 연결에 변경이 있으면 검수계획서의 권한·실패 응답·브라우저 E2E 항목을 다시 시험한다. 실제 병합 대상은 Claude 변경 브랜치와 제출 구현 브랜치다. [Git apply 문서](https://git-scm.com/docs/git-apply)
