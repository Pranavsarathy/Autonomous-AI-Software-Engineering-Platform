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
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.*;

@RestController
@RequestMapping("/api/v1")
public class DebugFixController {

    private final RepositoryRepository repoRepo;
    private final RepositoryFileRepository fileRepo;
    private final GeneratedFixRepository fixRepo;
    private final TestSuiteRepository suiteRepo;
    private final TestExecutionRepository execRepo;
    private final AiEngineClient aiEngineClient;
    private final AuditService auditService;

    public DebugFixController(
            RepositoryRepository repoRepo,
            RepositoryFileRepository fileRepo,
            GeneratedFixRepository fixRepo,
            TestSuiteRepository suiteRepo,
            TestExecutionRepository execRepo,
            AiEngineClient aiEngineClient,
            AuditService auditService
    ) {
        this.repoRepo = repoRepo;
        this.fileRepo = fileRepo;
        this.fixRepo = fixRepo;
        this.suiteRepo = suiteRepo;
        this.execRepo = execRepo;
        this.aiEngineClient = aiEngineClient;
        this.auditService = auditService;
    }

    public record DebugRequest(
            @NotNull UUID repositoryId,
            @NotBlank String instruction,
            String targetFilePath,
            String llmProvider,
            String llmApiKey
    ) {}

    @PostMapping("/debug/analyze")
    public GeneratedFixEntity analyzeAndProposeFix(@Valid @RequestBody DebugRequest req, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        RepositoryEntity repo = repoRepo.findByIdAndUserId(req.repositoryId(), userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Repository not found"));

        List<Map<String, String>> files = fileRepo.findByRepositoryIdOrderByFilePathAsc(repo.getId()).stream()
                .map(f -> Map.of("path", f.getFilePath(), "content", f.getContent() != null ? f.getContent() : ""))
                .toList();

        if (files.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Repository has no indexed files");
        }

        Map<String, Object> body = new HashMap<>();
        body.put("repository_id", repo.getId().toString());
        body.put("instruction", req.instruction());
        body.put("files", files);
        if (req.targetFilePath() != null) body.put("target_file_path", req.targetFilePath());
        if (req.llmProvider() != null) body.put("llm_provider", req.llmProvider());
        if (req.llmApiKey() != null) body.put("llm_api_key", req.llmApiKey());

        Map<String, Object> aiRes = aiEngineClient.postJson("/debug/propose-fix", body);

        GeneratedFixEntity fix = new GeneratedFixEntity();
        fix.setRepositoryId(repo.getId());
        fix.setPromptInstruction(req.instruction());
        fix.setRootCause(String.valueOf(aiRes.get("root_cause")));
        fix.setFilePath(String.valueOf(aiRes.get("file_path")));
        fix.setOriginalCode(String.valueOf(aiRes.get("original_code")));
        fix.setProposedCode(String.valueOf(aiRes.get("proposed_code")));
        fix.setUnifiedDiff(String.valueOf(aiRes.get("unified_diff")));
        fix.setTargetBranch("devmind/fix-" + UUID.randomUUID().toString().substring(0, 8));
        fix.setStatus("PROPOSED");
        fix = fixRepo.save(fix);

        auditService.notify(userId, "APPROVAL_REQUIRED", "Fix Proposed",
                "Review proposed diff for " + fix.getFilePath(), "/fixes");
        return fix;
    }

    @GetMapping("/fixes")
    public List<GeneratedFixEntity> listFixes(@RequestParam(required = false) UUID repositoryId) {
        if (repositoryId != null) {
            return fixRepo.findByRepositoryIdOrderByCreatedAtDesc(repositoryId);
        }
        return fixRepo.findAllByOrderByCreatedAtDesc();
    }

    @PostMapping("/fixes/{fixId}/approve")
    @Transactional
    public Map<String, Object> approveFix(@PathVariable UUID fixId, Authentication auth) {
        UUID userId = (UUID) auth.getPrincipal();
        GeneratedFixEntity fix = fixRepo.findById(fixId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Fix not found"));
        RepositoryEntity repo = repoRepo.findByIdAndUserId(fix.getRepositoryId(), userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.FORBIDDEN, "Not authorized"));

        fix.setApprovedBy(userId);
        fix.setStatus("APPROVED");
        fix.setUpdatedAt(Instant.now());

        // Generate regression test & execute in isolated sandbox
        String framework = "Python".equalsIgnoreCase(repo.getPrimaryLanguage()) ? "PYTEST"
                : "Java".equalsIgnoreCase(repo.getPrimaryLanguage()) ? "JUNIT5" : "VITEST";

        Map<String, Object> genRes = aiEngineClient.postJson("/tests/generate", Map.of(
                "repository_id", repo.getId().toString(),
                "framework", framework,
                "test_type", "REGRESSION",
                "target_file", Map.of("path", fix.getFilePath(), "content", fix.getProposedCode())
        ));

        TestSuiteEntity suite = new TestSuiteEntity();
        suite.setRepositoryId(repo.getId());
        suite.setFixId(fix.getId());
        suite.setFramework(framework);
        suite.setTestType("REGRESSION");
        suite.setFilePath(String.valueOf(genRes.get("test_file_path")));
        suite.setTestCode(String.valueOf(genRes.get("test_code")));
        suite.setTargetFilePath(fix.getFilePath());
        suite = suiteRepo.save(suite);

        List<Map<String, String>> repoFiles = fileRepo.findByRepositoryIdOrderByFilePathAsc(repo.getId()).stream()
                .map(f -> Map.of(
                        "path", f.getFilePath(),
                        "content", f.getFilePath().equals(fix.getFilePath()) ? fix.getProposedCode() : (f.getContent() != null ? f.getContent() : "")
                ))
                .toList();

        Map<String, Object> execRes = aiEngineClient.postJson("/tests/execute", Map.of(
                "repository_id", repo.getId().toString(),
                "framework", framework,
                "files", repoFiles,
                "test_file", Map.of("path", suite.getFilePath(), "content", suite.getTestCode())
        ));

        String execStatus = String.valueOf(execRes.get("status"));
        TestExecutionEntity exec = new TestExecutionEntity();
        exec.setRepositoryId(repo.getId());
        exec.setSuiteId(suite.getId());
        exec.setFixId(fix.getId());
        exec.setStatus(execStatus);
        exec.setTotalTests(((Number) execRes.getOrDefault("total_tests", 0)).intValue());
        exec.setPassedTests(((Number) execRes.getOrDefault("passed_tests", 0)).intValue());
        exec.setFailedTests(((Number) execRes.getOrDefault("failed_tests", 0)).intValue());
        exec.setSkippedTests(((Number) execRes.getOrDefault("skipped_tests", 0)).intValue());
        exec.setCoveragePct(((Number) execRes.getOrDefault("coverage_pct", 0.0)).doubleValue());
        exec.setDurationMs(((Number) execRes.getOrDefault("duration_ms", 0)).longValue());
        exec.setStdoutLog(String.valueOf(execRes.getOrDefault("stdout_log", "")));
        exec.setErrorDetails(execRes.get("error_details") != null ? String.valueOf(execRes.get("error_details")) : null);
        exec = execRepo.save(exec);

        if ("PASSED".equals(execStatus)) {
            fix.setStatus("VERIFIED");
            fix.setVerificationSummary("Isolated branch " + fix.getTargetBranch() + " verified: sandbox regression tests passed.");
        } else {
            fix.setStatus("APPLIED");
            fix.setVerificationSummary("Applied to isolated branch " + fix.getTargetBranch() + ". Sandbox status: " + execStatus);
        }
        fixRepo.save(fix);
        auditService.log(userId, "FIX_APPROVED", "GENERATED_FIX", fix.getId().toString(), "");

        return Map.of("fix", fix, "suite", suite, "execution", exec);
    }

    @PostMapping("/fixes/{fixId}/reject")
    public GeneratedFixEntity rejectFix(@PathVariable UUID fixId) {
        GeneratedFixEntity fix = fixRepo.findById(fixId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Fix not found"));
        fix.setStatus("REJECTED");
        fix.setUpdatedAt(Instant.now());
        return fixRepo.save(fix);
    }

    @PostMapping("/fixes/{fixId}/rollback")
    public GeneratedFixEntity rollbackFix(@PathVariable UUID fixId) {
        GeneratedFixEntity fix = fixRepo.findById(fixId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Fix not found"));
        fix.setStatus("ROLLED_BACK");
        fix.setVerificationSummary("Approved fix rolled back; original code preserved.");
        fix.setUpdatedAt(Instant.now());
        return fixRepo.save(fix);
    }
}
