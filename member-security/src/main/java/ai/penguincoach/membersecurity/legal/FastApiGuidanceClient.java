package ai.penguincoach.membersecurity.legal;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

/**
 * Asks the FastAPI guidance service that runs in the same sandbox on loopback.
 * Spring keeps authentication; FastAPI keeps the AI guards. Empty means "use the rule-based text".
 */
@Component
public class FastApiGuidanceClient {

    static final int MAX_STATEMENT = 100;
    /** Shown above the rule-based text when the AI guidance was asked for and did not come back. */
    static final String FALLBACK_NOTICE = "AI 안내를 불러오지 못해 기본 안내를 보여 드려요.";
    static final String RATE_LIMIT_NOTICE = "요청이 많아요. 1분 뒤에 다시 시도해 주세요.";
    static final Set<String> TEMPORARY_BLOCKS = Set.of("DYNAMIC_SESSION_BLOCKED", "COST_LIMIT_BLOCKED");

    private final RestClient restClient;

    FastApiGuidanceClient(RestClient.Builder builder, String baseUrl, long timeoutMs) {
        this(builder, baseUrl, timeoutMs, "", false);
    }

    @Autowired
    public FastApiGuidanceClient(
            RestClient.Builder builder,
            @Value("${legal.guidance.base-url:}") String baseUrl,
            @Value("${legal.guidance.timeout-ms:35000}") long timeoutMs,
            @Value("${LEGAL_SPLIT_BRIDGE_TOKEN:}") String bridgeToken,
            @Value("${legal.guidance.allow-plain-http:false}") boolean allowPlainHttp
    ) {
        if (baseUrl == null || baseUrl.isBlank()) {
            this.restClient = null;
            return;
        }
        requireSafeAddress(baseUrl, allowPlainHttp);
        // HTTP/1.1 only: the JDK client's default h2c upgrade is rejected by uvicorn.
        // FastAPI waits up to 30 seconds for the model, so Spring waits 35: otherwise Spring gives up first,
        // the user sees the fallback, and FastAPI keeps generating and spending. Loopback connects fast.
        var factory = new JdkClientHttpRequestFactory(HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofMillis(Math.min(timeoutMs, 2000))).build());
        factory.setReadTimeout(Duration.ofMillis(timeoutMs));
        var configured = builder.clone().baseUrl(baseUrl).requestFactory(factory);
        if (!bridgeToken.isBlank()) {
            configured.defaultHeader("X-Legal-Bridge-Token", bridgeToken);
        }
        this.restClient = configured.build();
    }

    /**
     * The masked statement and the bridge token travel on this link, so a remote AI box must be
     * reached over https. Plain http is for loopback, or for a private container network that the
     * operator names on purpose (legal.guidance.allow-plain-http=true).
     */
    static void requireSafeAddress(String baseUrl, boolean allowPlainHttp) {
        URI uri;
        try {
            uri = URI.create(baseUrl.trim());
        } catch (IllegalArgumentException exception) {
            throw new IllegalStateException("legal.guidance.base-url is not a valid address");
        }
        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase(java.util.Locale.ROOT);
        String host = uri.getHost();
        if (host == null || !(scheme.equals("https") || scheme.equals("http"))) {
            throw new IllegalStateException("legal.guidance.base-url must be an http or https address");
        }
        if (uri.getUserInfo() != null) {
            throw new IllegalStateException("legal.guidance.base-url must not carry a user name or password");
        }
        if (scheme.equals("https") || allowPlainHttp || isLoopback(host)) {
            return;
        }
        throw new IllegalStateException("A remote AI box needs an https legal.guidance.base-url");
    }

    private static boolean isLoopback(String host) {
        String bare = host.startsWith("[") && host.endsWith("]") ? host.substring(1, host.length() - 1) : host;
        if (bare.equalsIgnoreCase("localhost")) {
            return true;
        }
        // Only literal addresses are judged here, so no name lookup leaves the box.
        if (!bare.matches("[0-9.]+|[0-9a-fA-F:]+")) {
            return false;
        }
        try {
            return InetAddress.getByName(bare).isLoopbackAddress();
        } catch (UnknownHostException exception) {
            return false;
        }
    }

    /** True when a FastAPI address is set, so an empty answer means the AI guidance failed. */
    public boolean enabled() {
        return restClient != null;
    }

    /**
     * One stateless call: FastAPI answers and keeps nothing. The same Idempotency-Key from the same
     * session returns the first answer without a second model call.
     */
    public Optional<Answer> guide(String caseType, String maskedStatement, String desiredNextStep,
                                  String owner, String idempotencyKey) {
        if (restClient == null || maskedStatement == null || maskedStatement.isBlank()) {
            return Optional.empty();
        }
        try {
            var call = restClient.post()
                    .uri("/api/guidance")
                    .header("X-Session-ID", sessionId(owner))
                    .contentType(MediaType.APPLICATION_JSON);
            if (idempotencyKey != null && !idempotencyKey.isBlank()) {
                call.header("Idempotency-Key", idempotencyKey);
            }
            FastApiReply reply = call
                    .body(new GuideRequest(fastApiCaseType(caseType), limit(maskedStatement),
                            desiredNextStep == null || desiredNextStep.isBlank() ? null : limit(desiredNextStep)))
                    .retrieve()
                    .body(FastApiReply.class);
            if (reply == null || reply.answer() == null || reply.answer().isBlank()) {
                return Optional.empty();
            }
            // A session lock or a used-up budget ends later, so that answer is shown but not kept.
            boolean keep = !Boolean.TRUE.equals(reply.blocked()) || !TEMPORARY_BLOCKS.contains(reply.reasonCode());
            return Optional.of(new Answer(reply.answer(), keep));
        } catch (HttpClientErrorException.TooManyRequests exception) {
            return Optional.of(new Answer(RATE_LIMIT_NOTICE, false));
        } catch (RuntimeException exception) {
            return Optional.empty();
        }
    }

    /**
     * The session comes from the signed-in member's id, so a client cannot reset its risk count and a
     * later account that reuses a deleted username does not inherit it.
     */
    static String sessionId(String owner) {
        String key = owner == null ? "anonymous" : owner;
        return "spring-" + UUID.nameUUIDFromBytes(key.getBytes(StandardCharsets.UTF_8));
    }

    static String fastApiCaseType(String caseType) {
        return switch (caseType == null ? "" : caseType) {
            case "CIVIL", "CRIMINAL", "FAMILY" -> caseType;
            default -> "OTHER";
        };
    }

    static String limit(String value) {
        return value.codePointCount(0, value.length()) <= MAX_STATEMENT
                ? value
                : value.substring(0, value.offsetByCodePoints(0, MAX_STATEMENT));
    }

    /** The text to show, and whether it may be kept on the intake record. */
    public record Answer(String text, boolean keep) {
    }

    record GuideRequest(String caseType, String coreStatement, String desiredNextStep) {
    }

    record FastApiReply(Boolean blocked, String reasonCode, String answer) {
    }
}
