# 남은 작업 현황 (2026-12-16)

코드는 [`night/legal-1217`](https://github.com/ai-agent-orchestrator/legal-security-refactor/tree/night/legal-1217) 브랜치에 있고 `main`에는 아직 병합하지 않았습니다. 이 문서는 A안의 검수와 남은 검증을 정리합니다.

## 원래 남은 일 대비 ([최종 설계·개발계획서](FINAL_DEVELOPMENT_PLAN.md) 5-2)

| 원래 남은 일 | 상태 |
|---|---|
| 1. 6 layer 튜닝 (R1~R8) | 완료 |
| 2. 주민번호·카드 검사 보강 | 안 하기로 결정 |
| 3. 회원 DB | 완료 (L-01~L-03) |
| 4. OpenShell 실측 | 스크립트만 있음 (L-12), 실행 남음 |

## 앞으로 할 일

| 항목 | 필요한 것 |
|---|---|
| `main` 병합 | 검수와 승인 |
| OpenShell 실측 (`sh openshell/verify.sh`) | Docker, OpenShell (Windows는 WSL2) |
| NemoClaw 적용 | A안 실행 구성 및 검수 기준 확인 ([6 layer 튜닝 계획서](SIX_LAYER_TUNING_PLAN.md) 7·8장) |
