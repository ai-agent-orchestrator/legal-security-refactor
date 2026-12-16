| 날짜 | 단위 | 막힘/결정 | 선택지 | 끼워질 파일·함수 |
|---|---|---|---|---|
| 2026-12-16 | L-04 | 기존 시험에서 `spent`를 Decimal 속성으로 사용 | 기존 속성 유지, 예약 포함 합계는 `spent_today(owner)`. 호출자 전환은 별도 결정 | `app/security/budget_store.py`의 `BudgetStore` |
| 2026-12-16 | L-07 | Redis Lua 예산 금액 정밀도 | Redis는 기본 꺼짐. 선택 시 한도는 10억분의 1달러 단위로 내림, 예약·청구는 올림. 더 정밀한 금액 표현은 별도 결정 | `app/security/redis_stores.py`의 `_money_units` |
