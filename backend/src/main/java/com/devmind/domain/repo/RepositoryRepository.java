package com.devmind.domain.repo;

import com.devmind.domain.entity.RepositoryEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface RepositoryRepository extends JpaRepository<RepositoryEntity, UUID> {
    List<RepositoryEntity> findByUserIdOrderByUpdatedAtDesc(UUID userId);
    Optional<RepositoryEntity> findByIdAndUserId(UUID id, UUID userId);
    long countByUserId(UUID userId);
}
