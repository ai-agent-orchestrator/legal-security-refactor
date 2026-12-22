package ai.penguincoach.membersecurity.member;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.node.ObjectNode;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {"spring.jpa.show-sql=false", "legal.auth.public-signup=true"})
@AutoConfigureMockMvc
class LoginLockoutTest {
    private static final String USERNAME = "lock_test";
    private static final String PASSWORD = "secure-test-password";

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired LegalMemberRepository members;
    @Autowired MutableClock clock;

    @BeforeEach
    void reset() {
        members.deleteAll();
        clock.now = Instant.parse("2026-12-16T12:00:00Z");
    }

    @Test
    void five_failures_lock_correct_password_401() throws Exception {
        signup();
        failures(USERNAME, 5);
        login(USERNAME, PASSWORD).andExpect(status().isUnauthorized());
    }

    @Test
    void lock_expires_after_15_minutes() throws Exception {
        signup();
        failures(USERNAME, 5);
        clock.now = clock.now.plus(Duration.ofMinutes(15)).plusSeconds(1);
        login(USERNAME, PASSWORD).andExpect(status().isOk());
    }

    @Test
    void success_resets_counter() throws Exception {
        signup();
        failures(USERNAME, 4);
        login(USERNAME, PASSWORD).andExpect(status().isOk());
        failures(USERNAME, 4);
        login(USERNAME, PASSWORD).andExpect(status().isOk());
    }

    @Test
    void unknown_username_creates_no_row() throws Exception {
        failures("unknown_account", 5);
        assertThat(members.count()).isZero();
    }

    @Test
    void locked_response_equals_wrong_password_response() throws Exception {
        signup();
        ObjectNode wrong = bodyOf(login(USERNAME, "wrong").andExpect(status().isUnauthorized()));
        failures(USERNAME, 4);
        ObjectNode locked = bodyOf(login(USERNAME, PASSWORD).andExpect(status().isUnauthorized()));
        assertThat(locked).isEqualTo(wrong);
    }

    private void signup() throws Exception {
        request("/api/auth/signup", USERNAME, PASSWORD).andExpect(status().isCreated());
    }

    private void failures(String username, int count) throws Exception {
        for (int i = 0; i < count; i++) {
            login(username, "wrong").andExpect(status().isUnauthorized());
        }
    }

    private ResultActions login(String username, String password) throws Exception {
        return request("/api/auth/login", username, password);
    }

    private ResultActions request(String path, String username, String password) throws Exception {
        return mvc.perform(post(path).contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(Map.of("username", username, "password", password))));
    }

    private ObjectNode bodyOf(ResultActions action) throws Exception {
        var response = action.andReturn().getResponse();
        ObjectNode body = (ObjectNode) json.readTree(response.getContentAsByteArray());
        assertThat(body.remove("traceId")).isNotNull();
        assertThat(body.remove("timestamp")).isNotNull();
        return body;
    }

    @TestConfiguration
    static class TestClock {
        @Bean
        @Primary
        MutableClock mutableClock() {
            return new MutableClock();
        }
    }

    static class MutableClock extends Clock {
        Instant now = Instant.EPOCH;

        @Override
        public Instant instant() {
            return now;
        }

        @Override
        public ZoneId getZone() {
            return ZoneOffset.UTC;
        }

        @Override
        public Clock withZone(ZoneId zone) {
            return Clock.tick(Clock.fixed(now, zone), Duration.ZERO);
        }
    }
}
