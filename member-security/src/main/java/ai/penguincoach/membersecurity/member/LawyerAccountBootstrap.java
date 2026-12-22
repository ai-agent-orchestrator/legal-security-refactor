package ai.penguincoach.membersecurity.member;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class LawyerAccountBootstrap implements ApplicationRunner {
    private static final Logger log = LoggerFactory.getLogger(LawyerAccountBootstrap.class);
    private final LegalMemberRepository members;
    private final PasswordEncoder encoder;
    private final Clock clock;
    private final String username;
    private final String password;

    public LawyerAccountBootstrap(LegalMemberRepository members, PasswordEncoder encoder, Clock clock,
                                  @Value("${legal.lawyer.username:lawyer}") String username,
                                  @Value("${legal.lawyer.password:}") String password) {
        this.members = members;
        this.encoder = encoder;
        this.clock = clock;
        this.username = username;
        this.password = password;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (password.isBlank()) {
            log.info("lawyer account not created");
            return;
        }
        if (password.codePointCount(0, password.length()) < 12
                || password.getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new IllegalStateException("Lawyer password does not meet length requirements");
        }
        if (!members.existsByUsername(username)) {
            members.save(new LegalMember(username, encoder.encode(password), MemberRole.LAWYER, clock.instant()));
        }
    }
}
