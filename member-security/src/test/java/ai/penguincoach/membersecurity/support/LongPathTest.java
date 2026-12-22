package ai.penguincoach.membersecurity.support;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** The event row has a 300-character path column; a longer path must still get a plain 401. */
@SpringBootTest
@AutoConfigureMockMvc
class LongPathTest {
    @Autowired MockMvc mvc;

    @Test
    void long_unknown_path_is_401() throws Exception {
        mvc.perform(get("/api/" + "a".repeat(1000))).andExpect(status().isUnauthorized());
    }
}
