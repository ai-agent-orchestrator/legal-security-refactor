package ai.penguincoach.membersecurity.member;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.ObjectMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {"spring.jpa.show-sql=false", "legal.auth.public-signup=true",
        "spring.datasource.url=jdbc:h2:mem:no_default_accounts_test"})
@AutoConfigureMockMvc
class NoDefaultAccountsTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    @Test
    void well_known_logins_are_refused_401() throws Exception {
        Map<String, String> demos = Map.of("admin", "admin123", "user", "user123",
                "user2", "user2123", "lawyer", "lawyer123", "lawyer2", "lawyer2123");
        for (var demo : demos.entrySet()) {
            request("/api/auth/login", demo.getKey(), demo.getValue()).andExpect(status().isUnauthorized());
        }
    }

    @Test
    void signup_and_login_work() throws Exception {
        request("/api/auth/signup", "switch_user", "test-password-1").andExpect(status().isCreated());
        request("/api/auth/login", "switch_user", "test-password-1").andExpect(status().isOk())
                .andExpect(jsonPath("$.role").value("ROLE_USER"));
    }

    private ResultActions request(String path, String username, String password) throws Exception {
        return mvc.perform(post(path).contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(Map.of("username", username, "password", password))));
    }
}
