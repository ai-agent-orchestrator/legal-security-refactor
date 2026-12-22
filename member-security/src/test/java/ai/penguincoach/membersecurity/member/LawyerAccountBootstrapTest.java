package ai.penguincoach.membersecurity.member;

import java.time.Clock;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.DefaultApplicationArguments;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(properties = {"legal.lawyer.password=lawyer-test-password",
        "spring.jpa.show-sql=false", "spring.datasource.url=jdbc:h2:mem:lawyer_bootstrap_test"})
class LawyerAccountBootstrapTest {
    @Autowired LegalMemberRepository members;
    @Autowired MemberService signup;
    @Autowired PasswordEncoder encoder;
    @Autowired Clock clock;

    @Test
    void password_set_creates_lawyer_role() {
        LegalMember lawyer = members.findByUsername("lawyer").orElseThrow();
        assertThat(lawyer.getRole()).isEqualTo(MemberRole.LAWYER);
        assertThat(encoder.matches("lawyer-test-password", lawyer.getPasswordHash())).isTrue();
    }

    @Test
    void password_empty_creates_nothing() {
        bootstrap("no_lawyer", "").run(new DefaultApplicationArguments());
        assertThat(members.existsByUsername("no_lawyer")).isFalse();
    }

    @Test
    void password_11_chars_fails_startup() {
        assertThatThrownBy(() -> bootstrap("short_lawyer", "a".repeat(11))
                .run(new DefaultApplicationArguments())).isInstanceOf(IllegalStateException.class);
        assertThat(members.existsByUsername("short_lawyer")).isFalse();
    }

    @Test
    void existing_member_not_overwritten() {
        signup.create("existing_user", "test-password-1", MemberRole.USER);
        bootstrap("existing_user", "lawyer-test-password").run(new DefaultApplicationArguments());
        LegalMember member = members.findByUsername("existing_user").orElseThrow();
        assertThat(member.getRole()).isEqualTo(MemberRole.USER);
        assertThat(encoder.matches("test-password-1", member.getPasswordHash())).isTrue();
    }

    private LawyerAccountBootstrap bootstrap(String username, String password) {
        return new LawyerAccountBootstrap(members, encoder, clock, username, password);
    }
}
