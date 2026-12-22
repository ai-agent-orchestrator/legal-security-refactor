package ai.penguincoach.membersecurity.legal;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;

class FastApiGuidanceClientTest {

    private HttpServer server;
    private final List<String> calls = new ArrayList<>();

    @AfterEach
    void stop() {
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void sendsMaskedFactsInOneStatelessCallWithAUserBoundSession() throws IOException {
        start("{\"answer\":\"계약서를 준비하세요.\",\"model\":\"fake\"}");
        Optional<FastApiGuidanceClient.Answer> answer = client(url())
                .guide("ELECTRONIC_LITIGATION", "보증금 010-1234-****", null, "member:7", "intake-7");

        assertThat(answer).contains(new FastApiGuidanceClient.Answer("계약서를 준비하세요.", true));
        assertThat(calls).hasSize(1);
        assertThat(calls.get(0)).contains("POST /api/guidance", "\"caseType\":\"OTHER\"", "보증금 010-1234-****",
                "X-Session-ID=" + FastApiGuidanceClient.sessionId("member:7"), "Idempotency-Key=intake-7",
                "Upgrade=null");
        assertThat(calls.get(0)).doesNotContain("clientName");
    }

    @Test
    void sendsNoKeyWhenThereIsNone() throws IOException {
        start("{\"answer\":\"안내\"}");
        client(url()).guide("CIVIL", "보증금", "", "member:7", null);
        assertThat(calls.get(0)).contains("Idempotency-Key=null").doesNotContain("desiredNextStep\":\"\"");
    }

    @Test
    void keepsAPolicyBlockButNotATemporaryOne() throws IOException {
        start("{\"blocked\":true,\"reasonCode\":\"BLOCKED_UNAUTHORIZED_REFERENCE\",\"answer\":\"보안 정책상 처리할 수 없는 요청입니다.\"}");
        assertThat(client(url()).guide("CIVIL", "https://example.com", null, "user", null))
                .contains(new FastApiGuidanceClient.Answer("보안 정책상 처리할 수 없는 요청입니다.", true));
        server.stop(0);
        start("{\"blocked\":true,\"reasonCode\":\"DYNAMIC_SESSION_BLOCKED\",\"answer\":\"잠시 뒤 다시 시도해 주세요.\"}");
        assertThat(client(url()).guide("CIVIL", "보증금", null, "user", null))
                .contains(new FastApiGuidanceClient.Answer("잠시 뒤 다시 시도해 주세요.", false));
    }

    @Test
    void rate_limited_reply_shows_notice_not_fallback_and_is_not_kept() throws IOException {
        start("{}", 429);
        assertThat(client(url()).guide("CIVIL", "보증금", null, "user", null))
                .contains(new FastApiGuidanceClient.Answer("요청이 많아요. 1분 뒤에 다시 시도해 주세요.", false));
        assertThat(calls).hasSize(1);
    }

    @Test
    void fallsBackWhenTheServiceIsOffOrFails() throws IOException {
        assertThat(client("").guide("CIVIL", "보증금", null, "user", null)).isEmpty();
        assertThat(client("").enabled()).isFalse();
        start(null);
        assertThat(client(url()).guide("CIVIL", "보증금", null, "user", null)).isEmpty();
        assertThat(client(url()).enabled()).isTrue();
    }

    @Test
    void keepsFastApiLimitsAndSessionFormat() {
        String longText = "가".repeat(150);
        assertThat(FastApiGuidanceClient.limit(longText)).hasSize(FastApiGuidanceClient.MAX_STATEMENT);
        assertThat(FastApiGuidanceClient.sessionId("user")).matches("[A-Za-z0-9_.:-]+")
                .isNotEqualTo(FastApiGuidanceClient.sessionId("user2"));
    }

    private void start(String reply) throws IOException {
        start(reply, 200);
    }

    private void start(String reply, int status) throws IOException {
        server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        server.createContext("/", exchange -> {
            String body = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            calls.add(exchange.getRequestMethod() + " " + exchange.getRequestURI().getPath() + " " + body
                    + " X-Session-ID=" + exchange.getRequestHeaders().getFirst("X-Session-ID")
                    + " Idempotency-Key=" + exchange.getRequestHeaders().getFirst("Idempotency-Key")
                    + " Upgrade=" + exchange.getRequestHeaders().getFirst("Upgrade"));
            byte[] bytes = (reply == null ? "{}" : reply).getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(reply == null ? 500 : status, bytes.length);
            exchange.getResponseBody().write(bytes);
            exchange.close();
        });
        server.start();
    }

    private String url() {
        return "http://127.0.0.1:" + server.getAddress().getPort();
    }

    private FastApiGuidanceClient client(String baseUrl) {
        return new FastApiGuidanceClient(RestClient.builder(), baseUrl, 3000);
    }

    @Test
    void remoteAiBoxNeedsHttpsUnlessPlainHttpIsNamed() {
        FastApiGuidanceClient.requireSafeAddress("http://127.0.0.1:8000", false);
        FastApiGuidanceClient.requireSafeAddress("http://localhost:8000", false);
        FastApiGuidanceClient.requireSafeAddress("http://[::1]:8000", false);
        FastApiGuidanceClient.requireSafeAddress("https://ai.example.internal", false);
        FastApiGuidanceClient.requireSafeAddress("http://ai-box:8000", true);
        for (String address : java.util.List.of("http://ai-box:8000", "http://10.0.0.5:8000",
                "http://127.0.0.1.example.com", "ftp://127.0.0.1", "https://user:pw@ai.example.internal")) {
            org.assertj.core.api.Assertions.assertThatThrownBy(
                            () -> FastApiGuidanceClient.requireSafeAddress(address, false))
                    .as(address).isInstanceOf(IllegalStateException.class);
        }
    }
}
