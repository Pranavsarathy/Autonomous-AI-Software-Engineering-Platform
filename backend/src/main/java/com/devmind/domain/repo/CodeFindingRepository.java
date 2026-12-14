package com.devmind.domain.repo;

import com.devmind.domain.entity.CodeFindingEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface CodeFindingRepository extends JpaRepository<CodeFindingEntity, UUID> {
    List<CodeFindingEntity> findByRepositoryIdOrderByCreatedAtDesc(UUID repositoryId);
    long countByRepositoryId(UUID repositoryId);
    void deleteByRepositoryId(UUID repositoryId);
}
