package ai.penguincoach.membersecurity.security;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.List;
import java.util.function.Predicate;

public class JwtAuthenticationFilter extends OncePerRequestFilter {

    private static final String PREFIX = "Bearer ";
    private final JwtTokenProvider tokenProvider;
    private final Predicate<String> disabledUser;

    public JwtAuthenticationFilter(JwtTokenProvider tokenProvider) {
        this(tokenProvider, username -> false);
    }

    /** disabledUser is asked on every request, so disabling an account also ends its open tokens. */
    public JwtAuthenticationFilter(JwtTokenProvider tokenProvider, Predicate<String> disabledUser) {
        this.tokenProvider = tokenProvider;
        this.disabledUser = disabledUser;
    }

    @Override
    protected boolean shouldNotFilterAsyncDispatch() {
        // Restore JWT authentication when an SSE response is dispatched for completion.
        return false;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain
    ) throws ServletException, IOException {
        String header = request.getHeader(HttpHeaders.AUTHORIZATION);

        if (header != null && header.startsWith(PREFIX)) {
            try {
                Claims claims = tokenProvider.parse(header.substring(PREFIX.length()));
                String username = claims.getSubject();
                String role = claims.get("role", String.class);
                if (username == null || disabledUser.test(username)) {
                    SecurityContextHolder.clearContext();
                    filterChain.doFilter(request, response);
                    return;
                }

                var authentication = UsernamePasswordAuthenticationToken.authenticated(
                        username,
                        null,
                        List.of(new SimpleGrantedAuthority(role))
                );
                SecurityContextHolder.getContext().setAuthentication(authentication);
            } catch (JwtException | IllegalArgumentException ignored) {
                // SecurityConfig turns the unauthenticated request into a JSON 401 response.
                SecurityContextHolder.clearContext();
            }
        }

        filterChain.doFilter(request, response);
    }
}
