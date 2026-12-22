# member-security

[한국어](README.ko.md)

> **Partial release.** This module is one part of a larger Legal AI service. The rest of the service is developed privately and is not in this repository.

Account and access security for a small law office, cut out of a larger Legal AI service so it can be read, built and tested on its own. Java 21, Spring Boot 4.1, virtual threads.

| What it does | Where | Test |
| --- | --- | --- |
| Default-deny API routes: a new endpoint stays closed until it is listed, and the build fails if one is forgotten | `config/SecurityConfig` | `SecurityRouteInventoryTest` |
| Login lockout: 5 failures, 15 minutes. A locked account answers exactly like a wrong password | `member/LoginAttemptService` | `LoginLockoutTest` |
| Disabling a member ends tokens that were already issued | `security/JwtAuthenticationFilter`, `member/DisabledMembers` | `MemberAdminTest` |
| No built-in accounts or default keys. The first administrator comes from the environment; public signup is off | `member/AdminAccountBootstrap` | `NoDefaultAccountsTest`, `MemberAdminTest` |
| Password rules that respect bcrypt's 72-byte limit; a role sent in a signup body is ignored | `member/MemberService` | `MemberSignupTest` |
| Client for an AI service: https required off-host, idempotency key forwarded, empty result on failure so the caller can fall back | `legal/FastApiGuidanceClient` | `FastApiGuidanceClientTest` |

```sh
sh ./gradlew build          # JDK 21; H2 in memory, no external service

export JWT_SECRET="$(openssl rand -base64 32)"
export LEGAL_ADMIN_PASSWORD='choose-12-or-more'
sh ./gradlew bootRun
```

```text
Controller  ->  Service  ->  Repository (JPA)
                         ->  Adapter (AI service over HTTP)
```

**Limits.** H2 in memory for the demo. The member cap is enforced inside one server process. The AI client is included as an adapter with tests; no controller here calls it.

Designed and directed by Cathy, developed together with Claude.
