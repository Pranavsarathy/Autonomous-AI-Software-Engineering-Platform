package com.devmind.controller;

import com.devmind.domain.entity.*;
import com.devmind.domain.repo.*;
import com.devmind.service.AiEngineClient;
import com.devmind.service.GitHubService;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;

import java.util.*;

@RestController
@RequestMapping("/api/v1")
public class SystemAnalyticsController {

    private final RepositoryRepository repoRepo;
    private final RepositoryFileRepository fileRepo;
    private final CodeFindingRepository codeFindingRepo;
    private final SecurityFindingRepository securityFindingRepo;
    private final TestSuiteRepository suiteRepo;
    private final TestExecutionRepository execRepo;
    private final AgentTaskRepository taskRepo;
    private final AgentRepository agentRepo;
    private final NotificationRepository notificationRepo;
    private final AuditLogRepository auditLogRepo;
    private final AiEngineClient aiEngineClient;
    private final GitHubService gitHubService;

    public SystemAnalyticsController(
            RepositoryRepository repoRepo,
            RepositoryFileRepository fileRepo,
            CodeFindingRepository codeFindingRepo,
            SecurityFindingRepository securityFindingRepo,
            TestSuiteRepository suiteRepo,
            TestExecutionRepository execRepo,
            AgentTaskRepository taskRepo,
            AgentRepository agentRepo,
            NotificationRepository notificationRepo,
            AuditLogRepository auditLogRepo,
            AiEngineClient aiEngineClient,
            GitHubService gitHubService
    ) {
        this.repoRepo = repoRepo;
        this.fileRepo = fileRepo;
        this.codeFindingRepo = codeFindingRepo;
        this.securityFindingRepo = securityFindingRepo;
        this.suiteRepo = suiteRepo;
        this.execRepo = execRepo;
        this.taskRepo = taskRepo;
        this.agentRepo = agentRepo;
        this.notificationRepo = notificationRepo;
        this.auditLogRepo = auditLogRepo;
        this.aiEngineClient = aiEngineClient;
        this.gitHubService = gitHubService;
    }

    @GetMapping("/analytics/overview")
    public Map<String, Object> overview(Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        List<RepositoryEntity> repos = repoRepo.findByUserIdOrderByUpdatedAtDesc(userId);

        long totalFiles = 0;
        long totalCodeFindings = 0;
        long criticalSecurity = 0;
        long highSecurity = 0;
        long totalBugs = 0;
        long testsGenerated = 0;
        Map<String, Long> languageDist = new LinkedHashMap<>();
        double avgQuality = 0.0;

        for (RepositoryEntity r : repos) {
            totalFiles += fileRepo.countByRepositoryId(r.getId());
            List<CodeFindingEntity> findings = codeFindingRepo.findByRepositoryIdOrderByCreatedAtDesc(r.getId());
            totalCodeFindings += findings.size();
            totalBugs += findings.stream().filter(f -> "BUG".equals(f.getCategory())).count();
            criticalSecurity += securityFindingRepo.countByRepositoryIdAndSeverity(r.getId(), "CRITICAL");
            highSecurity += securityFindingRepo.countByRepositoryIdAndSeverity(r.getId(), "HIGH");
            testsGenerated += suiteRepo.findByRepositoryIdOrderByCreatedAtDesc(r.getId()).size();
            String lang = r.getPrimaryLanguage() != null ? r.getPrimaryLanguage() : "Unknown";
            languageDist.merge(lang, 1L, Long::sum);
            avgQuality += r.getHealthScore();
        }
        if (!repos.isEmpty()) {
            avgQuality = Math.round((avgQuality / repos.size()) * 10.0) / 10.0;
        }

        List<TestExecutionEntity> executions = execRepo.findAllByOrderByExecutedAtDesc();
        long passed = executions.stream().filter(e -> "PASSED".equals(e.getStatus())).count();
        double testPassRate = executions.isEmpty() ? 0.0 : Math.round((passed * 100.0 / executions.size()) * 10.0) / 10.0;

        List<AgentTaskEntity> recentTasks = taskRepo.findByUserIdOrderByCreatedAtDesc(userId).stream().limit(8).toList();
        List<AgentEntity> agents = agentRepo.findAll();

        return Map.ofEntries(
                Map.entry("repositoryCount", repos.size()),
                Map.entry("filesAnalyzed", totalFiles),
                Map.entry("codeFindings", totalCodeFindings),
                Map.entry("criticalSecurityFindings", criticalSecurity),
                Map.entry("highSecurityFindings", highSecurity),
                Map.entry("bugsIdentified", totalBugs),
                Map.entry("testsGenerated", testsGenerated),
                Map.entry("testPassRate", testPassRate),
                Map.entry("codeQualityScore", avgQuality),
                Map.entry("languageDistribution", languageDist),
                Map.entry("recentTasks", recentTasks),
                Map.entry("recentRepositories", repos.stream().limit(5).toList()),
                Map.entry("agentUsage", agents.stream().map(a -> Map.of("name", a.getName(), "runs", a.getTotalRuns())).toList())
        );
    }

    @GetMapping("/notifications")
    public Map<String, Object> notifications(Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        return Map.of(
                "unreadCount", notificationRepo.countByUserIdAndIsReadFalse(userId),
                "items", notificationRepo.findByUserIdOrderByCreatedAtDesc(userId)
        );
    }

    @PostMapping("/notifications/{id}/read")
    public Map<String, Object> markRead(@PathVariable UUID id) {
        notificationRepo.findById(id).ifPresent(n -> {
            n.setRead(true);
            notificationRepo.save(n);
        });
        return Map.of("read", true);
    }

    @GetMapping("/audit-logs")
    public List<AuditLogEntity> auditLogs(Authentication auth) {
        return auditLogRepo.findByUserIdOrderByCreatedAtDesc((UUID) auth.getPrincipal());
    }

    @GetMapping("/system/status")
    public Map<String, Object> systemStatus() {
        Map<String, Object> aiHealth = aiEngineClient.getHealth();
        return Map.of(
                "backend", "UP",
                "aiEngine", aiHealth,
                "githubOAuthConfigured", gitHubService.isOAuthConfigured(),
                "vercelReady", true
        );
    }

    @PostMapping(value = "/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public String proxyChat(@RequestBody Map<String, Object> body, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        List<Map<String, String>> files = List.of();
        if (body.get("repositoryId") != null) {
            UUID repoId = UUID.fromString(String.valueOf(body.get("repositoryId")));
            if (repoRepo.findByIdAndUserId(repoId, userId).isPresent()) {
                files = fileRepo.findByRepositoryIdOrderByFilePathAsc(repoId).stream()
                        .limit(40)
                        .map(f -> Map.of("path", f.getFilePath(), "content", f.getContent() != null ? f.getContent() : ""))
                        .toList();
            }
        }
        Map<String, Object> payload = new HashMap<>();
        payload.put("repository_id", String.valueOf(body.getOrDefault("repositoryId", "none")));
        payload.put("message", String.valueOf(body.getOrDefault("message", "")));
        payload.put("files", files);
        if (body.get("llmProvider") != null) payload.put("llm_provider", body.get("llmProvider"));
        if (body.get("llmApiKey") != null) payload.put("llm_api_key", body.get("llmApiKey"));

        return RestClient.create(aiEngineClient.getAiEngineUrl())
                .post()
                .uri("/chat/stream")
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .retrieve()
                .body(String.class);
    }
}
