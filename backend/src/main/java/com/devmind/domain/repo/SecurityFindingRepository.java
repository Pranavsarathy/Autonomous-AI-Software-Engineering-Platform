package com.devmind.domain.repo;

import com.devmind.domain.entity.SecurityFindingEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface SecurityFindingRepository extends JpaRepository<SecurityFindingEntity, UUID> {
    List<SecurityFindingEntity> findByRepositoryIdOrderByCreatedAtDesc(UUID repositoryId);
    long countByRepositoryIdAndSeverity(UUID repositoryId, String severity);
    void deleteByRepositoryId(UUID repositoryId);
}
