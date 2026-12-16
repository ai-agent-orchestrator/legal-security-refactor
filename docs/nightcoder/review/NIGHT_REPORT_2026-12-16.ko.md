# NIGHT_REPORT 2026-12-16

## 브랜치
| 브랜치 | HEAD SHA | push |
|---|---|---|
| night/legal-1217 (보고서 커밋 직전) | 9881ed1de390244fd4911984e433afd093538746 | 완료 |

## 단위별
| ID | 결과 | 커밋 SHA | CI |
|---|---|---|---|
| L-00 | 통과 | 9574484907ef764d0fbe577277641a6e48286aa2 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49737618911) |
| L-01 | 통과 | 7a45c5682efb640b732157926995fd60b7e440e8 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49738740582) |
| L-02 | 통과 | 670b0b559306d118b10eb91bf30241adacbd498b | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49739592464) |
| L-03 | 통과 | 29f0e78faa743d33101d1e98ff1331fd4c38af09 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49740550099) |
| L-04 | 통과 | a37e133d2fa4c743ff887e1865757e89eb05ec30 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49742136992) |
| L-05 | 통과 | 1042fdb4e4ebd75ca5bf8e49c819b4f4afb783f2 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49743273662) |
| L-06 | 통과 | 5da9c84ea23ad785b2a2506262dd713f3f65dfc6 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49743869197) |
| L-07 | 통과 | 00e20532551bff4273ede010b9ec1d3b8a1cc9ea | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49745874222) |
| L-08 | 통과 | ca11d0bb2e94fc5d74f370931ffbc7504ffffe9c | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49746924239) |
| L-09 | 통과 | 426e5940d81a7eac0f376e6b13f590894a59bf67 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49749513469) |
| L-10 | 통과 | e242c7741ebf5da6ff63c43c634841357a6287b5 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49750203815) |
| L-11 | 통과 | 3e78ce44bba4f7d12b9ead4d5b34ebd9feb8dac7 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49750878848) |
| L-12 | 통과 | 9cc5defb46d866cc03da17438581639387c7decc | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49752279861) |
| L-13 | 통과 | 9881ed1de390244fd4911984e433afd093538746 | [success](https://github.com/ai-agent-orchestrator/legal-security-refactor/actions/runs/49752809857) |

## 숫자 (마지막 CI와 로컬 출력)
| 항목 | 시작 → 끝 |
|---|---|
| FastAPI pytest | 216 → 216 passed |
| integrations unittest | 27 → 58 |
| openshell (체크아웃 전체) | 4 → 13 |
| Spring Gradle | CI BUILD SUCCESSFUL (L-09 뒤 수 미집계, L-07에서 305) |

## 명세 대비 차이
| 항목 | 한 것 | 결정 ID |
|---|---|---|
| L-10 | session_actions.py에 GRAY_ZONE_ATTACK 추가, 분류기에는 가린 문장만 전달 | D-L8 |
| L-11 | 새 정책 2개는 네트워크 전부 차단 | D-L9 |
| L-12 | 정책 확인은 policy add --dry-run 대신 policy get base/full 비교 | 없음 |
| L-13 | FROM·COPY 외부 이미지 6곳 고정 (계획의 7곳 중 하나는 내부 단계) | 없음 |
| L-09~L-13 | Claude 작성, Codex 꼬리말 없음 | 없음 |

## 낮 작업·미검증
| 항목 | 상태 |
|---|---|
| sh openshell/verify.sh | 실행 안 함 |
| 박스 2개 통신 문법 | 실측 필요 |
| 실제 모델 1회 호출 | 비용 승인 뒤 |
| Dependabot | 기본 브랜치에 병합돼야 동작, COPY --from 이미지는 수동 갱신 |
| Claude 검수·병합 | L-09~L-13은 작성자가 Claude라 독립 검수 필요 |
