package com.devmind.domain.entity;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "test_executions")
public class TestExecutionEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "repository_id", nullable = false)
    private UUID repositoryId;

    @Column(name = "suite_id", nullable = false)
    private UUID suiteId;

    @Column(name = "fix_id")
    private UUID fixId;

    @Column(nullable = false)
    private String status;

    @Column(name = "total_tests", nullable = false)
    private int totalTests;

    @Column(name = "passed_tests", nullable = false)
    private int passedTests;

    @Column(name = "failed_tests", nullable = false)
    private int failedTests;

    @Column(name = "skipped_tests", nullable = false)
    private int skippedTests;

    @Column(name = "coverage_pct", nullable = false)
    private double coveragePct;

    @Column(name = "duration_ms", nullable = false)
    private long durationMs;

    @Column(name = "stdout_log", columnDefinition = "TEXT")
    private String stdoutLog;

    @Column(name = "error_details", columnDefinition = "TEXT")
    private String errorDetails;

    @Column(name = "sandbox_container_id")
    private String sandboxContainerId;

    @Column(name = "executed_at", nullable = false)
    private Instant executedAt = Instant.now();

    public UUID getId() { return id; }
    public UUID getRepositoryId() { return repositoryId; }
    public void setRepositoryId(UUID repositoryId) { this.repositoryId = repositoryId; }
    public UUID getSuiteId() { return suiteId; }
    public void setSuiteId(UUID suiteId) { this.suiteId = suiteId; }
    public UUID getFixId() { return fixId; }
    public void setFixId(UUID fixId) { this.fixId = fixId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public int getTotalTests() { return totalTests; }
    public void setTotalTests(int totalTests) { this.totalTests = totalTests; }
    public int getPassedTests() { return passedTests; }
    public void setPassedTests(int passedTests) { this.passedTests = passedTests; }
    public int getFailedTests() { return failedTests; }
    public void setFailedTests(int failedTests) { this.failedTests = failedTests; }
    public int getSkippedTests() { return skippedTests; }
    public void setSkippedTests(int skippedTests) { this.skippedTests = skippedTests; }
    public double getCoveragePct() { return coveragePct; }
    public void setCoveragePct(double coveragePct) { this.coveragePct = coveragePct; }
    public long getDurationMs() { return durationMs; }
    public void setDurationMs(long durationMs) { this.durationMs = durationMs; }
    public String getStdoutLog() { return stdoutLog; }
    public void setStdoutLog(String stdoutLog) { this.stdoutLog = stdoutLog; }
    public String getErrorDetails() { return errorDetails; }
    public void setErrorDetails(String errorDetails) { this.errorDetails = errorDetails; }
    public String getSandboxContainerId() { return sandboxContainerId; }
    public void setSandboxContainerId(String sandboxContainerId) { this.sandboxContainerId = sandboxContainerId; }
    public Instant getExecutedAt() { return executedAt; }
}
