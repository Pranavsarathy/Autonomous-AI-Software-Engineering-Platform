package com.devmind.domain.repo;

import com.devmind.domain.entity.DocumentationEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface DocumentationRepository extends JpaRepository<DocumentationEntity, UUID> {
    List<DocumentationEntity> findByRepositoryIdOrderByUpdatedAtDesc(UUID repositoryId);
}
