package com.devmind.service;

import com.devmind.domain.entity.GitHubAccountEntity;
import com.devmind.domain.repo.GitHubAccountRepository;
import com.devmind.security.EncryptionService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class GitHubService {

    private final GitHubAccountRepository gitHubAccountRepo;
    private final EncryptionService encryptionService;
    private final RestClient githubClient;

    @Value("${devmind.github.client-id:}")
    private String clientId;

    @Value("${devmind.github.client-secret:}")
    private String clientSecret;

    @Value("${devmind.github.redirect-uri:http://localhost:5173/integrations/github/callback}")
    private String redirectUri;

    public GitHubService(GitHubAccountRepository gitHubAccountRepo, EncryptionService encryptionService) {
        this.gitHubAccountRepo = gitHubAccountRepo;
        this.encryptionService = encryptionService;
        this.githubClient = RestClient.builder()
                .baseUrl("https://api.github.com")
                .defaultHeader("Accept", "application/vnd.github+json")
                .defaultHeader("X-GitHub-Api-Version", "2022-11-28")
                .build();
    }

    public boolean isOAuthConfigured() {
        return clientId != null && !clientId.isBlank() && clientSecret != null && !clientSecret.isBlank();
    }

    public Map<String, Object> getOAuthUrl(String state) {
        if (!isOAuthConfigured()) {
            return Map.of(
                    "configured", false,
                    "message", "GitHub OAuth App is not configured (GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET). You can connect a Personal Access Token directly in Integrations."
            );
        }
        String url = "https://github.com/login/oauth/authorize?client_id="
                + URLEncoder.encode(clientId, StandardCharsets.UTF_8)
                + "&redirect_uri=" + URLEncoder.encode(redirectUri, StandardCharsets.UTF_8)
                + "&scope=repo,read:user"
                + "&state=" + URLEncoder.encode(state, StandardCharsets.UTF_8);
        return Map.of("configured", true, "url", url);
    }

    public GitHubAccountEntity connectWithToken(UUID userId, String rawToken) {
        Map<String, Object> ghUser = githubClient.get()
                .uri("/user")
                .header("Authorization", "Bearer " + rawToken)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});

        if (ghUser == null || !ghUser.containsKey("login")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid GitHub token");
        }

        GitHubAccountEntity account = gitHubAccountRepo.findByUserId(userId).orElseGet(GitHubAccountEntity::new);
        account.setUserId(userId);
        account.setGithubUsername(String.valueOf(ghUser.get("login")));
        Object idObj = ghUser.get("id");
        if (idObj instanceof Number num) {
            account.setGithubUserId(num.longValue());
        }
        account.setAccessTokenEncrypted(encryptionService.encrypt(rawToken));
        account.setScopes("repo,read:user");
        return gitHubAccountRepo.save(account);
    }

    public GitHubAccountEntity exchangeOAuthCode(UUID userId, String code) {
        if (!isOAuthConfigured()) {
            throw new ResponseStatusException(HttpStatus.PRECONDITION_FAILED, "GitHub OAuth is not configured on backend");
        }
        RestClient oauthClient = RestClient.create("https://github.com");
        Map<String, Object> tokenResp = oauthClient.post()
                .uri("/login/oauth/access_token")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Accept", "application/json")
                .body(Map.of(
                        "client_id", clientId,
                        "client_secret", clientSecret,
                        "code", code,
                        "redirect_uri", redirectUri
                ))
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});

        if (tokenResp == null || !tokenResp.containsKey("access_token")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "GitHub OAuth token exchange failed");
        }
        return connectWithToken(userId, String.valueOf(tokenResp.get("access_token")));
    }

    public String getDecryptedToken(UUID userId) {
        GitHubAccountEntity acc = gitHubAccountRepo.findByUserId(userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.PRECONDITION_REQUIRED, "GitHub account not connected"));
        return encryptionService.decrypt(acc.getAccessTokenEncrypted());
    }

    public List<Map<String, Object>> listRepositories(UUID userId) {
        String token = getDecryptedToken(userId);
        return githubClient.get()
                .uri("/user/repos?sort=updated&per_page=50&affiliation=owner,collaborator")
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public List<Map<String, Object>> listBranches(UUID userId, String owner, String repo) {
        String token = getDecryptedToken(userId);
        return githubClient.get()
                .uri("/repos/{owner}/{repo}/branches?per_page=50", owner, repo)
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public List<Map<String, Object>> listCommits(UUID userId, String owner, String repo) {
        String token = getDecryptedToken(userId);
        return githubClient.get()
                .uri("/repos/{owner}/{repo}/commits?per_page=30", owner, repo)
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public List<Map<String, Object>> listPullRequests(UUID userId, String owner, String repo) {
        String token = getDecryptedToken(userId);
        return githubClient.get()
                .uri("/repos/{owner}/{repo}/pulls?state=all&per_page=30", owner, repo)
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    @SuppressWarnings("unchecked")
    public List<Map<String, Object>> fetchRepoTree(String tokenOrNull, String fullName, String branch) {
        var req = githubClient.get().uri("/repos/{fullName}/git/trees/{branch}?recursive=1", fullName, branch);
        if (tokenOrNull != null && !tokenOrNull.isBlank()) {
            req = req.header("Authorization", "Bearer " + tokenOrNull);
        }
        Map<String, Object> body = req.retrieve().body(new ParameterizedTypeReference<>() {});
        if (body == null || !(body.get("tree") instanceof List<?> list)) {
            return List.of();
        }
        return (List<Map<String, Object>>) list;
    }

    public String fetchFileContent(String tokenOrNull, String fullName, String path, String branch) {
        var req = githubClient.get().uri("/repos/{fullName}/contents/{path}?ref={branch}", fullName, path, branch);
        if (tokenOrNull != null && !tokenOrNull.isBlank()) {
            req = req.header("Authorization", "Bearer " + tokenOrNull);
        }
        Map<String, Object> body = req.retrieve().body(new ParameterizedTypeReference<>() {});
        if (body == null || body.get("content") == null) {
            return "";
        }
        String b64 = String.valueOf(body.get("content")).replaceAll("\\s+", "");
        return new String(Base64.getDecoder().decode(b64), StandardCharsets.UTF_8);
    }

    public Map<String, Object> createDraftPullRequest(
            UUID userId,
            String fullName,
            String title,
            String bodyText,
            String headBranch,
            String baseBranch
    ) {
        String token = getDecryptedToken(userId);
        return githubClient.post()
                .uri("/repos/{fullName}/pulls", fullName)
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of(
                        "title", title,
                        "body", bodyText,
                        "head", headBranch,
                        "base", baseBranch,
                        "draft", true
                ))
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }
}
