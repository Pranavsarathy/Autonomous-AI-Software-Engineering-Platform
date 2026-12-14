package com.devmind.domain.repo;

import com.devmind.domain.entity.TestExecutionEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface TestExecutionRepository extends JpaRepository<TestExecutionEntity, UUID> {
    List<TestExecutionEntity> findByRepositoryIdOrderByExecutedAtDesc(UUID repositoryId);
    List<TestExecutionEntity> findAllByOrderByExecutedAtDesc();
}
