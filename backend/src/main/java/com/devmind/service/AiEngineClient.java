package com.devmind.service;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import java.util.Map;

@Service
public class AiEngineClient {

    private final RestClient restClient;
    private final String aiEngineUrl;

    public AiEngineClient(
            @Value("${devmind.ai-engine.url:http://localhost:8000}") String aiEngineUrl,
            @Value("${devmind.ai-engine.internal-token}") String internalToken
    ) {
        this.aiEngineUrl = aiEngineUrl;
        this.restClient = RestClient.builder()
                .baseUrl(aiEngineUrl)
                .defaultHeader("X-Internal-Token", internalToken)
                .build();
    }

    public Map<String, Object> getHealth() {
        try {
            return restClient.get()
                    .uri("/health")
                    .retrieve()
                    .body(new ParameterizedTypeReference<>() {});
        } catch (Exception e) {
            return Map.of("status", "DOWN", "error", e.getMessage());
        }
    }

    public Map<String, Object> postJson(String path, Map<String, Object> body) {
        return restClient.post()
                .uri(path)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public String getAiEngineUrl() {
        return aiEngineUrl;
    }
}
