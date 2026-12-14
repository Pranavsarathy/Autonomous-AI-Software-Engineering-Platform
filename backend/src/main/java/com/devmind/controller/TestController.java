package com.devmind.controller;

import com.devmind.domain.entity.*;
import com.devmind.domain.repo.*;
import com.devmind.service.AiEngineClient;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.*;

@RestController
@RequestMapping("/api/v1/tests")
public class TestController {

    private final RepositoryRepository repoRepo;
    private final RepositoryFileRepository fileRepo;
    private final TestSuiteRepository suiteRepo;
    private final TestExecutionRepository execRepo;
    private final AiEngineClient aiEngineClient;

    public TestController(
            RepositoryRepository repoRepo,
            RepositoryFileRepository fileRepo,
            TestSuiteRepository suiteRepo,
            TestExecutionRepository execRepo,
            AiEngineClient aiEngineClient
    ) {
        this.repoRepo = repoRepo;
        this.fileRepo = fileRepo;
        this.suiteRepo = suiteRepo;
        this.execRepo = execRepo;
        this.aiEngineClient = aiEngineClient;
    }

    public record GenerateTestsRequest(
            @NotNull UUID repositoryId,
            @NotBlank String framework,
            @NotBlank String testType,
            @NotBlank String targetFilePath
    ) {}

    @PostMapping("/generate")
    public TestSuiteEntity generate(@Valid @RequestBody GenerateTestsRequest req, Authentication auth) {
        RepositoryEntity repo = repoRepo.findByIdAndUserId(req.repositoryId(), (UUID) auth.getPrincipal())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Repository not found"));

        RepositoryFileEntity targetFile = fileRepo.findByRepositoryIdAndFilePath(repo.getId(), req.targetFilePath())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Target file not found"));

        Map<String, Object> aiRes = aiEngineClient.postJson("/tests/generate", Map.of(
                "repository_id", repo.getId().toString(),
                "framework", req.framework(),
                "test_type", req.testType(),
                "target_file", Map.of("path", targetFile.getFilePath(), "content", targetFile.getContent() != null ? targetFile.getContent() : "")
        ));

        TestSuiteEntity suite = new TestSuiteEntity();
        suite.setRepositoryId(repo.getId());
        suite.setFramework(req.framework());
        suite.setTestType(req.testType());
        suite.setFilePath(String.valueOf(aiRes.get("test_file_path")));
        suite.setTestCode(String.valueOf(aiRes.get("test_code")));
        suite.setTargetFilePath(targetFile.getFilePath());
        return suiteRepo.save(suite);
    }

    @GetMapping("/suites")
    public List<TestSuiteEntity> listSuites(@RequestParam UUID repositoryId, Authentication auth) {
        repoRepo.findByIdAndUserId(repositoryId, (UUID) auth.getPrincipal())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Repository not found"));
        return suiteRepo.findByRepositoryIdOrderByCreatedAtDesc(repositoryId);
    }

    @PostMapping("/execute/{suiteId}")
    public TestExecutionEntity execute(@PathVariable UUID suiteId, Authentication auth) {
        TestSuiteEntity suite = suiteRepo.findById(suiteId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Test suite not found"));
        repoRepo.findByIdAndUserId(suite.getRepositoryId(), (UUID) auth.getPrincipal())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.FORBIDDEN, "Not authorized"));

        List<Map<String, String>> files = fileRepo.findByRepositoryIdOrderByFilePathAsc(suite.getRepositoryId()).stream()
                .map(f -> Map.of("path", f.getFilePath(), "content", f.getContent() != null ? f.getContent() : ""))
                .toList();

        Map<String, Object> execRes = aiEngineClient.postJson("/tests/execute", Map.of(
                "repository_id", suite.getRepositoryId().toString(),
                "framework", suite.getFramework(),
                "files", files,
                "test_file", Map.of("path", suite.getFilePath(), "content", suite.getTestCode())
        ));

        TestExecutionEntity exec = new TestExecutionEntity();
        exec.setRepositoryId(suite.getRepositoryId());
        exec.setSuiteId(suite.getId());
        exec.setStatus(String.valueOf(execRes.get("status")));
        exec.setTotalTests(((Number) execRes.getOrDefault("total_tests", 0)).intValue());
        exec.setPassedTests(((Number) execRes.getOrDefault("passed_tests", 0)).intValue());
        exec.setFailedTests(((Number) execRes.getOrDefault("failed_tests", 0)).intValue());
        exec.setSkippedTests(((Number) execRes.getOrDefault("skipped_tests", 0)).intValue());
        exec.setCoveragePct(((Number) execRes.getOrDefault("coverage_pct", 0.0)).doubleValue());
        exec.setDurationMs(((Number) execRes.getOrDefault("duration_ms", 0)).longValue());
        exec.setStdoutLog(String.valueOf(execRes.getOrDefault("stdout_log", "")));
        exec.setErrorDetails(execRes.get("error_details") != null ? String.valueOf(execRes.get("error_details")) : null);
        exec.setSandboxContainerId(execRes.get("sandbox_container_id") != null ? String.valueOf(execRes.get("sandbox_container_id")) : null);
        return execRepo.save(exec);
    }

    @GetMapping("/executions")
    public List<TestExecutionEntity> listExecutions(@RequestParam(required = false) UUID repositoryId) {
        if (repositoryId != null) {
            return execRepo.findByRepositoryIdOrderByExecutedAtDesc(repositoryId);
        }
        return execRepo.findAllByOrderByExecutedAtDesc();
    }
}
