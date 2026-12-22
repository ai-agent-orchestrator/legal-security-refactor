package ai.penguincoach.membersecurity.member;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Creates the firm administrator from LEGAL_ADMIN_PASSWORD (and LEGAL_ADMIN_USERNAME, default firm_admin).
 * The administrator then makes every other account; public signup stays off.
 */
@Component
public class AdminAccountBootstrap implements ApplicationRunner {
    private static final Logger log = LoggerFactory.getLogger(AdminAccountBootstrap.class);
    private static final Pattern USERNAME = Pattern.compile("[a-z0-9_]{3,30}");
    private final LegalMemberRepository members;
    private final PasswordEncoder encoder;
    private final Clock clock;
    private final String username;
    private final String password;

    public AdminAccountBootstrap(LegalMemberRepository members, PasswordEncoder encoder, Clock clock,
                                 @Value("${legal.admin.username:firm_admin}") String username,
                                 @Value("${legal.admin.password:}") String password) {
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
            log.info("administrator account not created");
            return;
        }
        if (!USERNAME.matcher(username).matches() || "admin".equals(username)) {
            throw new IllegalStateException("Administrator username must be 3-30 of a-z, 0-9, _ and not admin");
        }
        if (password.codePointCount(0, password.length()) < 12
                || password.getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new IllegalStateException("Administrator password does not meet length requirements");
        }
        if (!members.existsByUsername(username)) {
            members.save(new LegalMember(username, encoder.encode(password), MemberRole.ADMIN, clock.instant()));
        }
    }
}
