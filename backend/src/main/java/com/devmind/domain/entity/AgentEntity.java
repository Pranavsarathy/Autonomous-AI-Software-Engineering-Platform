package com.devmind.domain.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "agents")
public class AgentEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "agent_key", nullable = false, unique = true)
    private String agentKey;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, columnDefinition = "TEXT")
    private String description;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "capabilities_json", columnDefinition = "jsonb", nullable = false)
    private String capabilitiesJson = "[]";

    @Column(nullable = false)
    private String status = "IDLE";

    @Column(name = "total_runs", nullable = false)
    private long totalRuns = 0;

    @Column(name = "successful_runs", nullable = false)
    private long successfulRuns = 0;

    @Column(name = "avg_duration_ms", nullable = false)
    private long avgDurationMs = 0;

    @Column(name = "last_run_at")
    private Instant lastRunAt;

    public UUID getId() { return id; }
    public String getAgentKey() { return agentKey; }
    public String getName() { return name; }
    public String getDescription() { return description; }
    public String getCapabilitiesJson() { return capabilitiesJson; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public long getTotalRuns() { return totalRuns; }
    public void setTotalRuns(long totalRuns) { this.totalRuns = totalRuns; }
    public long getSuccessfulRuns() { return successfulRuns; }
    public void setSuccessfulRuns(long successfulRuns) { this.successfulRuns = successfulRuns; }
    public long getAvgDurationMs() { return avgDurationMs; }
    public void setAvgDurationMs(long avgDurationMs) { this.avgDurationMs = avgDurationMs; }
    public Instant getLastRunAt() { return lastRunAt; }
    public void setLastRunAt(Instant lastRunAt) { this.lastRunAt = lastRunAt; }
}
