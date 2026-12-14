package com.devmind.controller;

import com.devmind.domain.entity.GitHubAccountEntity;
import com.devmind.domain.repo.GitHubAccountRepository;
import com.devmind.service.AuditService;
import com.devmind.service.GitHubService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/github")
public class GitHubController {

    private final GitHubService gitHubService;
    private final GitHubAccountRepository gitHubAccountRepo;
    private final AuditService auditService;

    public GitHubController(
            GitHubService gitHubService,
            GitHubAccountRepository gitHubAccountRepo,
            AuditService auditService
    ) {
        this.gitHubService = gitHubService;
        this.gitHubAccountRepo = gitHubAccountRepo;
        this.auditService = auditService;
    }

    public record TokenConnectRequest(@NotBlank String token) {}
    public record OAuthCallbackRequest(@NotBlank String code) {}

    @GetMapping("/status")
    public Map<String, Object> status(Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        var acc = gitHubAccountRepo.findByUserId(userId);
        return Map.of(
                "oauthConfigured", gitHubService.isOAuthConfigured(),
                "connected", acc.isPresent(),
                "username", acc.map(GitHubAccountEntity::getGithubUsername).orElse("")
        );
    }

    @GetMapping("/oauth/url")
    public Map<String, Object> oauthUrl(Authentication auth) {
        return gitHubService.getOAuthUrl(auth.getPrincipal().toString());
    }

    @PostMapping("/oauth/callback")
    public Map<String, Object> oauthCallback(@Valid @RequestBody OAuthCallbackRequest req, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        GitHubAccountEntity acc = gitHubService.exchangeOAuthCode(userId, req.code());
        auditService.log(userId, "GITHUB_OAUTH_CONNECTED", "GITHUB", acc.getGithubUsername(), "");
        return Map.of("connected", true, "username", acc.getGithubUsername());
    }

    @PostMapping("/token")
    public Map<String, Object> connectToken(@Valid @RequestBody TokenConnectRequest req, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        GitHubAccountEntity acc = gitHubService.connectWithToken(userId, req.token().trim());
        auditService.log(userId, "GITHUB_TOKEN_CONNECTED", "GITHUB", acc.getGithubUsername(), "");
        return Map.of("connected", true, "username", acc.getGithubUsername());
    }

    @GetMapping("/repositories")
    public List<Map<String, Object>> listRepos(Authentication auth) {
        return gitHubService.listRepositories((UUID) auth.getPrincipal());
    }

    @GetMapping("/repositories/{owner}/{repo}/branches")
    public List<Map<String, Object>> listBranches(
            @PathVariable String owner,
            @PathVariable String repo,
            Authentication auth
    ) {
        return gitHubService.listBranches((UUID) auth.getPrincipal(), owner, repo);
    }

    @GetMapping("/repositories/{owner}/{repo}/commits")
    public List<Map<String, Object>> listCommits(
            @PathVariable String owner,
            @PathVariable String repo,
            Authentication auth
    ) {
        return gitHubService.listCommits((UUID) auth.getPrincipal(), owner, repo);
    }

    @GetMapping("/repositories/{owner}/{repo}/pulls")
    public List<Map<String, Object>> listPulls(
            @PathVariable String owner,
            @PathVariable String repo,
            Authentication auth
    ) {
        return gitHubService.listPullRequests((UUID) auth.getPrincipal(), owner, repo);
    }
}
