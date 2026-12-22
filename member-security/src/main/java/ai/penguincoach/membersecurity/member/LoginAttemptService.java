package ai.penguincoach.membersecurity.member;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LoginAttemptService {
    private static final int MAX_FAILURES = 5;
    private static final Duration LOCK_DURATION = Duration.ofMinutes(15);
    private final LegalMemberRepository members;
    private final Clock clock;

    public LoginAttemptService(LegalMemberRepository members, Clock clock) {
        this.members = members;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public boolean isLocked(String username) {
        return members.findByUsername(username)
                .map(member -> member.isLoginLockedAt(clock.instant()))
                .orElse(false);
    }

    @Transactional
    public void onFailure(String username) {
        members.findForUpdateByUsername(username).ifPresent(member -> {
            Instant now = clock.instant();
            if (member.isLoginLockedAt(now)) {
                return;
            }
            int failures = member.loginFailures() + 1;
            if (failures >= MAX_FAILURES) {
                member.setLoginState(0, now.plus(LOCK_DURATION));
            } else {
                member.setLoginState(failures, null);
            }
        });
    }

    @Transactional
    public void onSuccess(String username) {
        members.findForUpdateByUsername(username).ifPresent(member -> {
            // Another request may establish a lock while the password is being verified.
            if (member.isLoginLockedAt(clock.instant())) {
                throw new BadCredentialsException("Bad credentials");
            }
            member.setLoginState(0, null);
        });
    }
}
