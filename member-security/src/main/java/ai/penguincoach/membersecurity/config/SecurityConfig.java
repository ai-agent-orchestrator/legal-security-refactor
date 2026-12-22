package ai.penguincoach.membersecurity.config;

import ai.penguincoach.membersecurity.member.DisabledMembers;
import ai.penguincoach.membersecurity.member.LegalMemberRepository;
import ai.penguincoach.membersecurity.member.MemberUserDetailsService;
import ai.penguincoach.membersecurity.support.SecurityMetricRecorder;
import ai.penguincoach.membersecurity.security.JwtAuthenticationFilter;
import ai.penguincoach.membersecurity.security.JwtJsonAccessDeniedHandler;
import ai.penguincoach.membersecurity.security.JwtJsonAuthenticationEntryPoint;
import ai.penguincoach.membersecurity.security.JwtTokenProvider;
import org.springframework.boot.security.autoconfigure.actuate.web.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SecurityConfig {

    /*
     * Application route policy. Every /api route must match one of the lists below (checked in the order used in
     * applicationSecurity, first match wins); anything else under /api is denied (401 anonymous / 403 signed-in),
     * so new endpoints are closed by default. SecurityRouteInventoryTest fails when a controller route is unlisted.
     * Actuator endpoints are handled by actuatorSecurity (ADMIN Basic) and are not listed here.
     */

    /** Anonymous POST: signup and login. */
    static final String[] PUBLIC_POST_APIS = {
            "/api/auth/login",
            "/api/auth/signup"
    };

    /** ADMIN (any method): member administration. */
    static final String[] ADMIN_APIS = {
            "/api/admin/**"
    };

    /** Any signed-in role. */
    static final String[] AUTHENTICATED_APIS = {
            "/api/me"
    };

    private final SecurityMetricRecorder securityMetricRecorder;
    private final JwtTokenProvider jwtTokenProvider;
    private final JwtJsonAuthenticationEntryPoint jwtAuthenticationEntryPoint;
    private final JwtJsonAccessDeniedHandler jwtAccessDeniedHandler;

    public SecurityConfig(SecurityMetricRecorder securityMetricRecorder,
                          JwtTokenProvider jwtTokenProvider,
                          JwtJsonAuthenticationEntryPoint jwtAuthenticationEntryPoint,
                          JwtJsonAccessDeniedHandler jwtAccessDeniedHandler) {
        this.securityMetricRecorder = securityMetricRecorder;
        this.jwtTokenProvider = jwtTokenProvider;
        this.jwtAuthenticationEntryPoint = jwtAuthenticationEntryPoint;
        this.jwtAccessDeniedHandler = jwtAccessDeniedHandler;
    }

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http,
                                         UrlBasedCorsConfigurationSource corsConfigurationSource) throws Exception {
        return http
                .securityMatcher(EndpointRequest.toAnyEndpoint())
                .cors(cors -> cors.configurationSource(corsConfigurationSource))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(EndpointRequest.to("health", "info")).permitAll()
                        .anyRequest().hasRole("ADMIN"))
                .httpBasic(Customizer.withDefaults())
                .exceptionHandling(exceptions -> exceptions
                        .authenticationEntryPoint((request, response, authException) -> {
                            securityMetricRecorder.recordAuthFailure(request);
                            response.setHeader("WWW-Authenticate", "Basic realm=\"actuator\"");
                            response.sendError(401, "Unauthorized actuator access");
                        })
                        .accessDeniedHandler((request, response, accessDeniedException) -> {
                            securityMetricRecorder.recordAccessDenied(request);
                            response.sendError(403, "Forbidden actuator access");
                        }))
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http,
                                            UrlBasedCorsConfigurationSource corsConfigurationSource,
                                            DisabledMembers disabledMembers) throws Exception {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.POST, PUBLIC_POST_APIS).permitAll()
                        .requestMatchers(ADMIN_APIS).hasRole("ADMIN")
                        .requestMatchers(AUTHENTICATED_APIS).authenticated()
                        // Default deny: a new /api endpoint stays closed until it is listed above.
                        .requestMatchers("/api/**").denyAll()
                        .anyRequest().permitAll())
                .csrf(csrf -> csrf.disable())
                .headers(headers -> headers.frameOptions(frameOptions -> frameOptions.sameOrigin()))
                .exceptionHandling(exceptions -> exceptions
                        .authenticationEntryPoint(jwtAuthenticationEntryPoint)
                        .accessDeniedHandler(jwtAccessDeniedHandler))
                .addFilterBefore(new JwtAuthenticationFilter(jwtTokenProvider, disabledMembers::isDisabled),
                        UsernamePasswordAuthenticationFilter.class)
                .build();
    }

    /** Accounts come from the database only. There is no built-in account or default password. */
    @Bean
    UserDetailsService users(LegalMemberRepository members) {
        return new MemberUserDetailsService(members);
    }

    @Bean
    org.springframework.security.crypto.password.PasswordEncoder passwordEncoder() {
        return new org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder();
    }

    @Bean
    org.springframework.security.authentication.AuthenticationManager authenticationManager(
            org.springframework.security.config.annotation.authentication.configuration.AuthenticationConfiguration configuration
    ) throws Exception {
        return configuration.getAuthenticationManager();
    }
}
