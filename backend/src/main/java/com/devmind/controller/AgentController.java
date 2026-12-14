package com.devmind.controller;

import com.devmind.domain.entity.*;
import com.devmind.domain.repo.*;
import com.devmind.service.AiEngineClient;
import com.devmind.service.AuditService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.*;

@RestController
@RequestMapping("/api/v1/agents")
public class AgentController {

    private final AgentRepository agentRepo;
    private final AgentTaskRepository taskRepo;
    private final AgentLogRepository logRepo;
    private final RepositoryRepository repoRepo;
    private final RepositoryFileRepository fileRepo;
    private final DocumentationRepository docRepo;
    private final AiEngineClient aiEngineClient;
    private final AuditService auditService;

    public AgentController(
            AgentRepository agentRepo,
            AgentTaskRepository taskRepo,
            AgentLogRepository logRepo,
            RepositoryRepository repoRepo,
            RepositoryFileRepository fileRepo,
            DocumentationRepository docRepo,
            AiEngineClient aiEngineClient,
            AuditService auditService
    ) {
        this.agentRepo = agentRepo;
        this.taskRepo = taskRepo;
        this.logRepo = logRepo;
        this.repoRepo = repoRepo;
        this.fileRepo = fileRepo;
        this.docRepo = docRepo;
        this.aiEngineClient = aiEngineClient;
        this.auditService = auditService;
    }

    public record OrchestrateRequest(
            @NotNull UUID repositoryId,
            @NotBlank String workflowType,
            String instruction,
            List<String> agentKeys
    ) {}

    @GetMapping
    public List<AgentEntity> listAgents() {
        return agentRepo.findAll();
    }

    @GetMapping("/tasks")
    public List<AgentTaskEntity> listTasks(
            @RequestParam(required = false) UUID repositoryId,
            Authentication auth
    ) {
        UUID userId = (UUID) auth.getPrincipal();
        if (repositoryId != null) {
            return taskRepo.findByRepositoryIdOrderByCreatedAtDesc(repositoryId);
        }
        return taskRepo.findByUserIdOrderByCreatedAtDesc(userId);
    }

    @GetMapping("/tasks/{taskId}/logs")
    public List<AgentLogEntity> getTaskLogs(@PathVariable UUID taskId, Authentication auth) {
        taskRepo.findByIdAndUserId(taskId, (UUID) auth.getPrincipal())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Task not found"));
        return logRepo.findByTaskIdOrderByCreatedAtAsc(taskId);
    }

    @PostMapping("/orchestrate")
    @SuppressWarnings("unchecked")
    public Map<String, Object> orchestrate(@Valid @RequestBody OrchestrateRequest req, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        RepositoryEntity repo = repoRepo.findByIdAndUserId(req.repositoryId(), userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Repository not found"));

        List<Map<String, String>> files = fileRepo.findByRepositoryIdOrderByFilePathAsc(repo.getId()).stream()
                .map(f -> Map.of("path", f.getFilePath(), "content", f.getContent() != null ? f.getContent() : ""))
                .toList();

        AgentEntity leadAgent = agentRepo.findByAgentKey("repo-intelligence")
                .orElseGet(() -> agentRepo.findAll().getFirst());

        AgentTaskEntity parentTask = new AgentTaskEntity();
        parentTask.setRepositoryId(repo.getId());
        parentTask.setUserId(userId);
        parentTask.setAgentId(leadAgent.getId());
        parentTask.setTaskType(req.workflowType());
        parentTask.setStatus("RUNNING");
        parentTask.setStartedAt(Instant.now());
        parentTask = taskRepo.save(parentTask);

        auditService.broadcastProgress(userId, "ORCHESTRATION_STARTED", Map.of(
                "taskId", parentTask.getId().toString(),
                "workflowType", req.workflowType()
        ));

        try {
            Map<String, Object> payload = new HashMap<>();
            payload.put("repository_id", repo.getId().toString());
            payload.put("workflow_type", req.workflowType());
            payload.put("files", files);
            payload.put("instruction", req.instruction() != null ? req.instruction() : "");
            if (req.agentKeys() != null && !req.agentKeys().isEmpty()) {
                payload.put("agent_keys", req.agentKeys());
            }

            Map<String, Object> res = aiEngineClient.postJson("/orchestrate", payload);

            if (res.get("agent_results") instanceof List<?> results) {
                for (Object item : results) {
                    Map<String, Object> r = (Map<String, Object>) item;
                    String key = String.valueOf(r.get("agent_key"));
                    String summary = String.valueOf(r.get("summary"));
                    long dur = ((Number) r.getOrDefault("duration_ms", 10)).longValue();

                    agentRepo.findByAgentKey(key).ifPresent(ag -> {
                        ag.setTotalRuns(ag.getTotalRuns() + 1);
                        ag.setSuccessfulRuns(ag.getSuccessfulRuns() + 1);
                        ag.setAvgDurationMs((ag.getAvgDurationMs() + dur) / 2);
                        ag.setLastRunAt(Instant.now());
                        agentRepo.save(ag);

                        AgentLogEntity log = new AgentLogEntity();
                        log.setTaskId(parentTask.getId());
                        log.setAgentId(ag.getId());
                        log.setLevel("INFO");
                        log.setMessage("[" + ag.getName() + "] " + summary);
                        logRepo.save(log);
                    });
                }
            }

            if (res.get("documentation_markdown") instanceof String md && !md.isBlank()) {
                DocumentationEntity doc = new DocumentationEntity();
                doc.setRepositoryId(repo.getId());
                doc.setDocType("ARCHITECTURE");
                doc.setTitle(repo.getName() + " — AI Architecture & Analysis Report");
                doc.setContentMarkdown(md);
                docRepo.save(doc);
            }

            parentTask.setStatus("COMPLETED");
            parentTask.setProgressPct(100);
            parentTask.setCompletedAt(Instant.now());
            taskRepo.save(parentTask);

            auditService.notify(userId, "SUCCESS", "Orchestration Complete",
                    req.workflowType() + " completed for " + repo.getName(), "/agents");

            return Map.of("taskId", parentTask.getId(), "result", res);
        } catch (Exception e) {
            parentTask.setStatus("FAILED");
            parentTask.setErrorMessage(e.getMessage());
            parentTask.setCompletedAt(Instant.now());
            taskRepo.save(parentTask);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Orchestration failed: " + e.getMessage());
        }
    }

    @PostMapping("/tasks/{taskId}/pause")
    public AgentTaskEntity pauseTask(@PathVariable UUID taskId, Authentication auth) {
        AgentTaskEntity t = getOwnedTask(taskId, (UUID) auth.getPrincipal());
        t.setStatus("PAUSED");
        return taskRepo.save(t);
    }

    @PostMapping("/tasks/{taskId}/cancel")
    public AgentTaskEntity cancelTask(@PathVariable UUID taskId, Authentication auth) {
        AgentTaskEntity t = getOwnedTask(taskId, (UUID) auth.getPrincipal());
        t.setStatus("CANCELLED");
        t.setCompletedAt(Instant.now());
        return taskRepo.save(t);
    }

    @PostMapping("/tasks/{taskId}/retry")
    public AgentTaskEntity retryTask(@PathVariable UUID taskId, Authentication auth) {
        AgentTaskEntity t = getOwnedTask(taskId, (UUID) auth.getPrincipal());
        t.setRetryCount(t.getRetryCount() + 1);
        t.setStatus("QUEUED");
        t.setErrorMessage(null);
        return taskRepo.save(t);
    }

    private AgentTaskEntity getOwnedTask(UUID taskId, UUID userId) {
        return taskRepo.findByIdAndUserId(taskId, userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Task not found"));
    }
}
