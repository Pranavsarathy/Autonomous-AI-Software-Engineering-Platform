package com.devmind.domain.entity;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "generated_fixes")
public class GeneratedFixEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "repository_id", nullable = false)
    private UUID repositoryId;

    @Column(name = "finding_id")
    private UUID findingId;

    @Column(name = "security_finding_id")
    private UUID securityFindingId;

    @Column(name = "prompt_instruction", nullable = false, columnDefinition = "TEXT")
    private String promptInstruction;

    @Column(name = "root_cause", nullable = false, columnDefinition = "TEXT")
    private String rootCause;

    @Column(name = "file_path", nullable = false, length = 1024)
    private String filePath;

    @Column(name = "original_code", nullable = false, columnDefinition = "TEXT")
    private String originalCode;

    @Column(name = "proposed_code", nullable = false, columnDefinition = "TEXT")
    private String proposedCode;

    @Column(name = "unified_diff", nullable = false, columnDefinition = "TEXT")
    private String unifiedDiff;

    @Column(name = "target_branch")
    private String targetBranch;

    @Column(nullable = false)
    private String status = "PROPOSED";

    @Column(name = "verification_summary", columnDefinition = "TEXT")
    private String verificationSummary;

    @Column(name = "approved_by")
    private UUID approvedBy;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt = Instant.now();

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt = Instant.now();

    public UUID getId() { return id; }
    public UUID getRepositoryId() { return repositoryId; }
    public void setRepositoryId(UUID repositoryId) { this.repositoryId = repositoryId; }
    public UUID getFindingId() { return findingId; }
    public void setFindingId(UUID findingId) { this.findingId = findingId; }
    public String getPromptInstruction() { return promptInstruction; }
    public void setPromptInstruction(String promptInstruction) { this.promptInstruction = promptInstruction; }
    public String getRootCause() { return rootCause; }
    public void setRootCause(String rootCause) { this.rootCause = rootCause; }
    public String getFilePath() { return filePath; }
    public void setFilePath(String filePath) { this.filePath = filePath; }
    public String getOriginalCode() { return originalCode; }
    public void setOriginalCode(String originalCode) { this.originalCode = originalCode; }
    public String getProposedCode() { return proposedCode; }
    public void setProposedCode(String proposedCode) { this.proposedCode = proposedCode; }
    public String getUnifiedDiff() { return unifiedDiff; }
    public void setUnifiedDiff(String unifiedDiff) { this.unifiedDiff = unifiedDiff; }
    public String getTargetBranch() { return targetBranch; }
    public void setTargetBranch(String targetBranch) { this.targetBranch = targetBranch; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getVerificationSummary() { return verificationSummary; }
    public void setVerificationSummary(String verificationSummary) { this.verificationSummary = verificationSummary; }
    public UUID getApprovedBy() { return approvedBy; }
    public void setApprovedBy(UUID approvedBy) { this.approvedBy = approvedBy; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant updatedAt) { this.updatedAt = updatedAt; }
}
