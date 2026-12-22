package ai.penguincoach.membersecurity.member;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import ai.penguincoach.membersecurity.member.MemberService.MemberSummary;
import ai.penguincoach.membersecurity.member.MemberService.SignupError;
import ai.penguincoach.membersecurity.member.MemberService.SignupResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Firm administrator screens: create accounts (any role), list them, disable and enable them.
 * The /api/admin/** rule in SecurityConfig limits every route here to ADMIN.
 */
@RestController
@RequestMapping("/api/admin/members")
public class MemberAdminController {
    private final MemberService members;

    public MemberAdminController(MemberService members) {
        this.members = members;
    }

    @GetMapping
    public List<MemberSummary> list() {
        return members.list();
    }

    @PostMapping
    public ResponseEntity<SignupResponse> create(@Valid @RequestBody CreateRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(members.create(request.username(), request.password(), request.role()));
    }

    @PostMapping("/{username}/disable")
    public ResponseEntity<Void> disable(@PathVariable String username) {
        members.setEnabled(username, false);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/{username}/enable")
    public ResponseEntity<Void> enable(@PathVariable String username) {
        members.setEnabled(username, true);
        return ResponseEntity.noContent().build();
    }

    @ExceptionHandler(SignupError.class)
    public ResponseEntity<Map<String, String>> handle(SignupError error) {
        return ResponseEntity.status(error.status()).body(Map.of("code", error.getMessage()));
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record CreateRequest(@NotBlank String username, @NotBlank String password, @NotNull MemberRole role) {}
}
