package com.devmind.controller;

import com.devmind.domain.entity.PullRequestEntity;
import com.devmind.domain.entity.RepositoryEntity;
import com.devmind.domain.repo.PullRequestRepository;
import com.devmind.domain.repo.RepositoryRepository;
import com.devmind.service.AuditService;
import com.devmind.service.GitHubService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/pull-requests")
public class PullRequestController {

    private final PullRequestRepository prRepo;
    private final RepositoryRepository repoRepo;
    private final GitHubService gitHubService;
    private final AuditService auditService;

    public PullRequestController(
            PullRequestRepository prRepo,
            RepositoryRepository repoRepo,
            GitHubService gitHubService,
            AuditService auditService
    ) {
        this.prRepo = prRepo;
        this.repoRepo = repoRepo;
        this.gitHubService = gitHubService;
        this.auditService = auditService;
    }

    public record PreparePrRequest(
            @NotNull UUID repositoryId,
            @NotBlank String title,
            String description,
            @NotBlank String headBranch,
            String baseBranch
    ) {}

    @GetMapping
    public List<PullRequestEntity> list(@RequestParam(required = false) UUID repositoryId, Authentication auth) {
        if (repositoryId != null) {
            return prRepo.findByRepositoryIdOrderByCreatedAtDesc(repositoryId);
        }
        return prRepo.findByCreatedByOrderByCreatedAtDesc((UUID) auth.getPrincipal());
    }

    @PostMapping("/prepare")
    public PullRequestEntity prepare(@Valid @RequestBody PreparePrRequest req, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        RepositoryEntity repo = repoRepo.findByIdAndUserId(req.repositoryId(), userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Repository not found"));

        PullRequestEntity pr = new PullRequestEntity();
        pr.setRepositoryId(repo.getId());
        pr.setTitle(req.title());
        pr.setDescription(req.description() != null ? req.description() : "Prepared by DevMind AI Pull Request Agent.");
        pr.setHeadBranch(req.headBranch());
        pr.setBaseBranch(req.baseBranch() != null ? req.baseBranch() : repo.getDefaultBranch());
        pr.setStatus("DRAFT");
        pr.setAiReviewSummary("Draft PR prepared locally. Explicit user confirmation required before publishing to GitHub. Auto-merge is disabled.");
        pr.setCreatedBy(userId);
        return prRepo.save(pr);
    }

    @PostMapping("/{id}/publish")
    public PullRequestEntity publish(@PathVariable UUID id, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        PullRequestEntity pr = prRepo.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "PR not found"));
        RepositoryEntity repo = repoRepo.findByIdAndUserId(pr.getRepositoryId(), userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.FORBIDDEN, "Not authorized"));

        if (!"GITHUB".equals(repo.getSourceType())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Only GitHub-backed repositories can be published to GitHub");
        }

        Map<String, Object> ghRes = gitHubService.createDraftPullRequest(
                userId,
                repo.getFullName(),
                pr.getTitle(),
                pr.getDescription() != null ? pr.getDescription() : "",
                pr.getHeadBranch(),
                pr.getBaseBranch()
        );
        if (ghRes.get("number") instanceof Number n) {
            pr.setGithubPrNumber(n.intValue());
        }
        if (ghRes.get("html_url") != null) {
            pr.setGithubUrl(String.valueOf(ghRes.get("html_url")));
        }
        pr.setStatus("OPEN");
        pr = prRepo.save(pr);
        auditService.log(userId, "PR_PUBLISHED_DRAFT", "PULL_REQUEST", pr.getId().toString(), "");
        return pr;
    }
}
