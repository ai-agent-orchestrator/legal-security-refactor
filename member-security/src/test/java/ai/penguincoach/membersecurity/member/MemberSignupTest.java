package ai.penguincoach.membersecurity.member;

import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.ObjectMapper;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {"legal.member.max-members=2", "spring.jpa.show-sql=false", "legal.auth.public-signup=true"})
@AutoConfigureMockMvc
class MemberSignupTest {
    private static final String PASSWORD = "test-password-1";

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired LegalMemberRepository members;
    @Autowired PasswordEncoder encoder;

    @BeforeEach
    void clearMembers() {
        members.deleteAll();
    }

    @Test
    void signup_returns_201_user_role_and_login_works() throws Exception {
        signup("new_user", PASSWORD).andExpect(status().isCreated())
                .andExpect(jsonPath("$.username").value("new_user"))
                .andExpect(jsonPath("$.role").value("USER"));
        login("new_user", PASSWORD).andExpect(status().isOk())
                .andExpect(jsonPath("$.role").value("ROLE_USER"))
                .andExpect(jsonPath("$.accessToken").isNotEmpty());
    }

    @Test
    void password_11_chars_400_12_chars_201() throws Exception {
        signup("new_user", "a".repeat(11)).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("PASSWORD_TOO_SHORT"));
        signup("new_user", "a".repeat(12)).andExpect(status().isCreated());
    }

    @Test
    void password_over_72_bytes_400() throws Exception {
        signup("new_user", "가".repeat(25)).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("PASSWORD_TOO_LONG"));
        signup("new_user", "가".repeat(24)).andExpect(status().isCreated());
    }

    @Test
    void invalid_username_400() throws Exception {
        signup("new-user", PASSWORD).andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("USERNAME_INVALID"));
    }

    @Test
    void duplicate_username_409() throws Exception {
        signup("new_user", PASSWORD).andExpect(status().isCreated());
        signup("new_user", PASSWORD).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("USERNAME_TAKEN"));
    }

    @Test
    void common_names_reserved_409() throws Exception {
        for (String username : new String[]{"admin", "user", "user2", "lawyer", "lawyer2"}) {
            signup(username, PASSWORD).andExpect(status().isConflict())
                    .andExpect(jsonPath("$.code").value("USERNAME_TAKEN"));
        }
    }

    @Test
    void role_in_body_is_ignored() throws Exception {
        request("/api/auth/signup", Map.of("username", "new_user", "password", PASSWORD, "role", "ADMIN"))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.role").value("USER"));
        login("new_user", PASSWORD).andExpect(jsonPath("$.role").value("ROLE_USER"));
    }

    @Test
    void password_stored_as_bcrypt_not_raw() throws Exception {
        signup("new_user", PASSWORD).andExpect(status().isCreated());
        String hash = members.findByUsername("new_user").orElseThrow().getPasswordHash();
        assertThat(hash).startsWith("$2").isNotEqualTo(PASSWORD);
        assertThat(encoder.matches(PASSWORD, hash)).isTrue();
    }

    @Test
    void member_limit_503() throws Exception {
        signup("new_user", PASSWORD).andExpect(status().isCreated());
        signup("other_user", PASSWORD).andExpect(status().isCreated());
        signup("last_user", PASSWORD).andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.code").value("MEMBER_LIMIT"));
        assertThat(members.count()).isEqualTo(2);
    }

    private ResultActions signup(String username, String password) throws Exception {
        return request("/api/auth/signup", Map.of("username", username, "password", password));
    }

    private ResultActions login(String username, String password) throws Exception {
        return request("/api/auth/login", Map.of("username", username, "password", password));
    }

    private ResultActions request(String path, Map<String, String> body) throws Exception {
        return mvc.perform(post(path).contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(body)));
    }
}
