package ai.penguincoach.membersecurity.member;

import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.ObjectMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** Public signup is off; the firm administrator makes and disables accounts. */
@SpringBootTest(properties = {"spring.jpa.show-sql=false",
        "legal.admin.password=admin-test-password-1"})
@AutoConfigureMockMvc
class MemberAdminTest {
    private static final String PASSWORD = "lawyer-test-password-1";

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired LegalMemberRepository members;

    @BeforeEach
    void keepOnlyAdministrator() {
        members.findAll().stream().filter(member -> member.getRole() != MemberRole.ADMIN).forEach(members::delete);
    }

    @Test
    void public_signup_is_off_by_default() throws Exception {
        mvc.perform(post("/api/auth/signup").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsBytes(Map.of("username", "walk_in", "password", PASSWORD))))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value("SIGNUP_DISABLED"));
    }

    @Test
    void administrator_creates_disables_and_enables_a_lawyer() throws Exception {
        String admin = token("firm_admin", "admin-test-password-1");
        mvc.perform(post("/api/admin/members").header("Authorization", "Bearer " + admin)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsBytes(Map.of("username", "kim_lawyer", "password", PASSWORD,
                                "role", "LAWYER"))))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.role").value("LAWYER"));
        String lawyer = token("kim_lawyer", PASSWORD);
        mvc.perform(get("/api/me").header("Authorization", "Bearer " + lawyer)).andExpect(status().isOk());

        // A lawyer cannot manage accounts.
        mvc.perform(get("/api/admin/members").header("Authorization", "Bearer " + lawyer))
                .andExpect(status().isForbidden());

        mvc.perform(post("/api/admin/members/kim_lawyer/disable").header("Authorization", "Bearer " + admin))
                .andExpect(status().isNoContent());
        // The token issued before the change stops working, and a new login is refused like a bad password.
        mvc.perform(get("/api/me").header("Authorization", "Bearer " + lawyer)).andExpect(status().isUnauthorized());
        login("kim_lawyer", PASSWORD).andExpect(status().isUnauthorized());

        mvc.perform(post("/api/admin/members/kim_lawyer/enable").header("Authorization", "Bearer " + admin))
                .andExpect(status().isNoContent());
        login("kim_lawyer", PASSWORD).andExpect(status().isOk());
    }

    private String token(String username, String password) throws Exception {
        var body = login(username, password).andExpect(status().isOk()).andReturn().getResponse()
                .getContentAsString();
        return json.readTree(body).get("accessToken").asString();
    }

    private ResultActions login(String username, String password) throws Exception {
        return mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(Map.of("username", username, "password", password))));
    }
}
