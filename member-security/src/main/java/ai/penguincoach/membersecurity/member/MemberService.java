package ai.penguincoach.membersecurity.member;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Set;
import java.util.regex.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class MemberService {
    private static final Pattern USERNAME = Pattern.compile("[a-z0-9_]{3,30}");
    private static final Set<String> RESERVED_NAMES = Set.of("admin", "user", "user2", "lawyer", "lawyer2");

    private final LegalMemberRepository members;
    private final PasswordEncoder encoder;
    private final TransactionTemplate transaction;
    private final int maxMembers;
    private final boolean publicSignup;

    public MemberService(LegalMemberRepository members, PasswordEncoder encoder,
                         PlatformTransactionManager manager,
                         @Value("${legal.member.max-members:1000}") int maxMembers,
                         @Value("${legal.auth.public-signup:false}") boolean publicSignup) {
        if (maxMembers < 1 || maxMembers > 1000) {
            throw new IllegalArgumentException("Member limit must be between 1 and 1000");
        }
        this.members = members;
        this.encoder = encoder;
        this.transaction = new TransactionTemplate(manager);
        this.maxMembers = maxMembers;
        this.publicSignup = publicSignup;
    }

    // Serialize signups through commit so concurrent requests share the same member cap.
    public synchronized SignupResponse signup(String username, String rawPassword) {
        // A small firm's accounts are made by its administrator. Public signup is a lab switch only.
        if (!publicSignup) {
            throw new SignupError(HttpStatus.FORBIDDEN, "SIGNUP_DISABLED");
        }
        return create(username, rawPassword, MemberRole.USER);
    }

    /** Administrator path: any role, same name and password rules and the same member cap. */
    public synchronized SignupResponse create(String username, String rawPassword, MemberRole role) {
        if (!USERNAME.matcher(username).matches()) {
            throw new SignupError(HttpStatus.BAD_REQUEST, "USERNAME_INVALID");
        }
        if (rawPassword.codePointCount(0, rawPassword.length()) < 12) {
            throw new SignupError(HttpStatus.BAD_REQUEST, "PASSWORD_TOO_SHORT");
        }
        if (rawPassword.getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new SignupError(HttpStatus.BAD_REQUEST, "PASSWORD_TOO_LONG");
        }
        return transaction.execute(status -> {
            if (RESERVED_NAMES.contains(username) || members.existsByUsername(username)) {
                throw new SignupError(HttpStatus.CONFLICT, "USERNAME_TAKEN");
            }
            if (members.count() >= maxMembers) {
                throw new SignupError(HttpStatus.SERVICE_UNAVAILABLE, "MEMBER_LIMIT");
            }
            members.save(new LegalMember(username, encoder.encode(rawPassword), role, Instant.now()));
            return new SignupResponse(username, role.name());
        });
    }

    /** Disabling takes effect at once: login is refused and existing tokens stop working. */
    public void setEnabled(String username, boolean enabled) {
        transaction.executeWithoutResult(status -> {
            LegalMember member = members.findForUpdateByUsername(username)
                    .orElseThrow(() -> new SignupError(HttpStatus.NOT_FOUND, "MEMBER_NOT_FOUND"));
            member.setEnabled(enabled);
        });
    }

    public java.util.List<MemberSummary> list() {
        return transaction.execute(status -> members.findAll().stream()
                .map(member -> new MemberSummary(member.getUsername(), member.getRole().name(),
                        member.isEnabled(), member.getCreatedAt()))
                .toList());
    }

    public record SignupResponse(String username, String role) {}

    public record MemberSummary(String username, String role, boolean enabled, Instant createdAt) {}

    static final class SignupError extends RuntimeException {
        private final HttpStatus status;

        SignupError(HttpStatus status, String code) {
            super(code);
            this.status = status;
        }

        HttpStatus status() {
            return status;
        }
    }
}
