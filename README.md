<img width="1672" height="941" alt="legal-intake-system-concept" src="https://github.com/user-attachments/assets/3e350db7-088e-4c09-8f66-a504c6b38880" />

<!-- docs:start -->
## 문서 진행표

| 순서 | 종류 | 문서 (최신) | 버전 | 마지막 날짜 | 핵심 내용 요약 |
|---|---|---|---|---|---|
| 1 | 개발계획서 | [최종 설계·개발계획서](docs/FINAL_DEVELOPMENT_PLAN.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/FINAL_DEVELOPMENT_PLAN.md) | 2026-12-16 | Cathy가 처음 쓴 최종 설계·개발계획서를 리팩터링 결과로 고친 판. 목표와 기준선(430dee4 → 5f44701), OpenShell 박스 하나 실행 설계, 재사용 코드, 6 layer와 격리, 남은 일 우선순위 |
| 2 | 개발계획서 | [6 layer 튜닝·리팩토링 계획서](docs/SIX_LAYER_TUNING_PLAN.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SIX_LAYER_TUNING_PLAN.md) | 2026-12-16 | 6 layer 세부 수치(정규식, 위험 점수, 타임아웃, 예산)를 실측해 쓸모있는 것·튜닝할 것·고칠 것을 고름. R1~R11 개발 계획과 기대 효과, NemoClaw 최소 코딩안 vs 최소 과부하 상용안, 붙였을 때 최선의 세팅 |
| 3 | 개발 결과 | [6 layer 튜닝 A안 개발 결과](docs/SIX_LAYER_TUNING_RESULT.md) | v1 | 2026-12-16 | 계획서 A안(R1~R8)을 개발한 결과. 오탐 11/40→0/40, 누락 12/30→0/30, 출력 오탐 4/4→0/4, 잠금 15분(마지막 사건부터), 감사 JSON, Spring 35초. 고친 파일·시험 결과·넣지 않은 것과 이유 |
| 4 | 검수 | [보안 검수와 NemoClaw 리팩터링안](docs/SECURITY_REVIEW_AND_REFACTOR.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_REVIEW_AND_REFACTOR.md) | 2026-12-16 | 과제 보안 검수 결과(차단 결함 4개 포함), 6 layer 장단점, NemoClaw 리팩터링안과 최종안, 판단 근거, 항목별로 어떻게 고쳤는지(파일·커밋), 고정 admin 계정 수정 |
| 5 | 보안 평가 | [security-audit 평가와 가드레일 추천](docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_AUDIT_AND_GUARDRAILS_REVIEW.md) | 2026-12-16 | security-audit-skill 기준 평가 결과, spring-ai-privacy-guardrails에서 더하거나 바꿀 것 추천, 검수 문서 수정 제안, /security 스킬 실용성 평가 |
| 6 | 발표자료 | [보안 문제 세 가지 발표자료](docs/SECURITY_THREE_PROBLEMS_PRESENTATION.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_THREE_PROBLEMS_PRESENTATION.md) | 2026-12-16 | 간접 프롬프트 인젝션, 샌드박스 외부 송신·읽기 전용, 사용자 간 데이터 격리를 문제 → 원리 → 우리 설계 → 해결 → 증거 순으로 정리하고 검증 질문에 답함 |
| 7 | 공부자료 | [AI 보안 스터디 가이드](docs/SECURITY_STUDY_GUIDE.md) | [v1](https://github.com/ai-agent-orchestrator/legal-security-refactor/blob/e52df34/docs/SECURITY_STUDY_GUIDE.md) | 2026-12-16 | 강사 시점 공부 노트. 재설계 보안 흐름도(간단한 한 장, 전체, 부분 확대), 리팩토링 이유와 방법 요약표, 항목별 자세한 설명 |
<!-- docs:end -->
