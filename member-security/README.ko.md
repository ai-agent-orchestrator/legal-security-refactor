# member-security

[English](README.md)

> **일부 공개본입니다.** 더 큰 Legal AI 서비스의 한 부분만 담았습니다. 나머지는 비공개로 개발하며 이 저장소에 없습니다.

소규모 법률 사무소의 계정·접근 보안입니다. 더 큰 Legal AI 서비스에서 이 부분만 떼어, 혼자서 읽고 빌드하고 시험할 수 있게 했습니다. Java 21, Spring Boot 4.1, 가상 스레드.

| 하는 일 | 위치 | 시험 |
| --- | --- | --- |
| API는 기본 차단. 새 주소는 목록에 넣기 전까지 닫혀 있고, 빠뜨리면 빌드가 실패 | `config/SecurityConfig` | `SecurityRouteInventoryTest` |
| 로그인 5번 실패하면 15분 잠금. 잠긴 계정도 틀린 비밀번호와 똑같이 응답 | `member/LoginAttemptService` | `LoginLockoutTest` |
| 계정을 정지하면 이미 발급한 토큰도 바로 무효 | `security/JwtAuthenticationFilter`, `member/DisabledMembers` | `MemberAdminTest` |
| 내장 계정과 기본 키가 없음. 첫 관리자는 환경 변수로 만들고, 공개 가입은 꺼 둠 | `member/AdminAccountBootstrap` | `NoDefaultAccountsTest`, `MemberAdminTest` |
| bcrypt의 72바이트 한계를 지키는 비밀번호 규칙. 가입 요청에 넣은 역할은 무시 | `member/MemberService` | `MemberSignupTest` |
| AI 서비스 연결: 외부 주소는 https 필수, 중복 요청 방지 키 전달, 실패하면 빈 값을 돌려줘 기본 안내로 대체 가능 | `legal/FastApiGuidanceClient` | `FastApiGuidanceClientTest` |

```sh
sh ./gradlew build          # JDK 21. 메모리 H2 사용, 외부 서비스 없음

export JWT_SECRET="$(openssl rand -base64 32)"
export LEGAL_ADMIN_PASSWORD='12자 이상으로 정하기'
sh ./gradlew bootRun
```

```text
Controller  ->  Service  ->  Repository (JPA)
                         ->  Adapter (AI 서비스 HTTP 연결)
```

**한계.** 시연용 메모리 H2를 씁니다. 회원 수 상한은 서버 프로세스 하나 안에서만 지켜집니다. AI 연결은 시험이 있는 어댑터로만 넣었고, 여기서 호출하는 컨트롤러는 없습니다.

Cathy가 설계·지휘하고 Claude와 함께 개발했습니다.
