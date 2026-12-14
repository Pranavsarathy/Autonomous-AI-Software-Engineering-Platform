package com.devmind.domain.repo;

import com.devmind.domain.entity.RepositoryFileEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface RepositoryFileRepository extends JpaRepository<RepositoryFileEntity, UUID> {
    List<RepositoryFileEntity> findByRepositoryIdOrderByFilePathAsc(UUID repositoryId);
    Optional<RepositoryFileEntity> findByRepositoryIdAndFilePath(UUID repositoryId, String filePath);
    long countByRepositoryId(UUID repositoryId);
}
