package com.devmind.domain.repo;

import com.devmind.domain.entity.AgentTaskEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface AgentTaskRepository extends JpaRepository<AgentTaskEntity, UUID> {
    List<AgentTaskEntity> findByUserIdOrderByCreatedAtDesc(UUID userId);
    List<AgentTaskEntity> findByRepositoryIdOrderByCreatedAtDesc(UUID repositoryId);
    Optional<AgentTaskEntity> findByIdAndUserId(UUID id, UUID userId);
}
