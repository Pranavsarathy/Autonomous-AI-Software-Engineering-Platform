package com.devmind.domain.repo;

import com.devmind.domain.entity.GeneratedFixEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface GeneratedFixRepository extends JpaRepository<GeneratedFixEntity, UUID> {
    List<GeneratedFixEntity> findByRepositoryIdOrderByCreatedAtDesc(UUID repositoryId);
    List<GeneratedFixEntity> findAllByOrderByCreatedAtDesc();
}
