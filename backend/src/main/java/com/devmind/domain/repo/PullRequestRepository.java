package com.devmind.domain.repo;

import com.devmind.domain.entity.PullRequestEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface PullRequestRepository extends JpaRepository<PullRequestEntity, UUID> {
    List<PullRequestEntity> findByRepositoryIdOrderByCreatedAtDesc(UUID repositoryId);
    List<PullRequestEntity> findByCreatedByOrderByCreatedAtDesc(UUID createdBy);
}
