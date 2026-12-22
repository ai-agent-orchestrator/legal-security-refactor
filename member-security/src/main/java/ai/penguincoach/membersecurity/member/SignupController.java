package ai.penguincoach.membersecurity.member;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import ai.penguincoach.membersecurity.member.MemberService.SignupError;
import ai.penguincoach.membersecurity.member.MemberService.SignupResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/auth")
public class SignupController {
    private final MemberService members;

    public SignupController(MemberService members) {
        this.members = members;
    }

    @PostMapping("/signup")
    public ResponseEntity<SignupResponse> signup(@Valid @RequestBody SignupRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(members.signup(request.username(), request.password()));
    }

    @ExceptionHandler(SignupError.class)
    public ResponseEntity<Map<String, String>> handleSignupError(SignupError error) {
        return ResponseEntity.status(error.status()).body(Map.of("code", error.getMessage()));
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record SignupRequest(@NotBlank String username, @NotBlank String password) {}
}
