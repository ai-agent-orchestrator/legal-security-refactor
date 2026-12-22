package ai.penguincoach.membersecurity.security;

import ai.penguincoach.membersecurity.member.LoginAttemptService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.DisabledException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final AuthenticationManager authenticationManager;
    private final JwtTokenProvider tokenProvider;
    private final LoginAttemptService loginAttempts;

    public AuthController(AuthenticationManager authenticationManager, JwtTokenProvider tokenProvider,
                          LoginAttemptService loginAttempts) {
        this.authenticationManager = authenticationManager;
        this.tokenProvider = tokenProvider;
        this.loginAttempts = loginAttempts;
    }

    @PostMapping("/login")
    public ResponseEntity<LoginResponse> login(@Valid @RequestBody LoginRequest request) {
        if (loginAttempts.isLocked(request.username())) {
            throw new BadCredentialsException("Bad credentials");
        }
        Authentication authentication;
        try {
            authentication = authenticationManager.authenticate(
                    UsernamePasswordAuthenticationToken.unauthenticated(request.username(), request.password()));
        } catch (BadCredentialsException error) {
            loginAttempts.onFailure(request.username());
            throw error;
        } catch (DisabledException disabled) {
            // A disabled account answers like a wrong password, so account state cannot be probed.
            throw new BadCredentialsException("Bad credentials");
        }
        loginAttempts.onSuccess(authentication.getName());

        String role = authentication.getAuthorities().stream()
                .findFirst()
                .orElseThrow()
                .getAuthority();

        return ResponseEntity.ok(new LoginResponse(
                tokenProvider.createToken(authentication.getName(), role),
                authentication.getName(),
                role
        ));
    }

    public record LoginRequest(
            @NotBlank String username,
            @NotBlank String password
    ) {
    }

    public record LoginResponse(String accessToken, String username, String role) {
    }
}
