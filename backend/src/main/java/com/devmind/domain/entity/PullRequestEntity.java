package com.devmind.domain.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "pull_requests")
public class PullRequestEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "repository_id", nullable = false)
    private UUID repositoryId;

    @Column(name = "github_pr_number")
    private Integer githubPrNumber;

    @Column(nullable = false)
    private String title;

    @Column(columnDefinition = "TEXT")
    private String description;

    @Column(name = "head_branch", nullable = false)
    private String headBranch;

    @Column(name = "base_branch", nullable = false)
    private String baseBranch = "main";

    @Column(nullable = false)
    private String status = "DRAFT";

    @Column(name = "ai_review_summary", columnDefinition = "TEXT")
    private String aiReviewSummary;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "review_comments_json", columnDefinition = "jsonb", nullable = false)
    private String reviewCommentsJson = "[]";

    @Column(name = "github_url")
    private String githubUrl;

    @Column(name = "created_by", nullable = false)
    private UUID createdBy;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt = Instant.now();

    public UUID getId() { return id; }
    public UUID getRepositoryId() { return repositoryId; }
    public void setRepositoryId(UUID repositoryId) { this.repositoryId = repositoryId; }
    public Integer getGithubPrNumber() { return githubPrNumber; }
    public void setGithubPrNumber(Integer githubPrNumber) { this.githubPrNumber = githubPrNumber; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getDescription() { return description; }
    public void setDescription(String description) { this.description = description; }
    public String getHeadBranch() { return headBranch; }
    public void setHeadBranch(String headBranch) { this.headBranch = headBranch; }
    public String getBaseBranch() { return baseBranch; }
    public void setBaseBranch(String baseBranch) { this.baseBranch = baseBranch; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getAiReviewSummary() { return aiReviewSummary; }
    public void setAiReviewSummary(String aiReviewSummary) { this.aiReviewSummary = aiReviewSummary; }
    public String getReviewCommentsJson() { return reviewCommentsJson; }
    public void setReviewCommentsJson(String reviewCommentsJson) { this.reviewCommentsJson = reviewCommentsJson; }
    public String getGithubUrl() { return githubUrl; }
    public void setGithubUrl(String githubUrl) { this.githubUrl = githubUrl; }
    public UUID getCreatedBy() { return createdBy; }
    public void setCreatedBy(UUID createdBy) { this.createdBy = createdBy; }
    public Instant getCreatedAt() { return createdAt; }
}
