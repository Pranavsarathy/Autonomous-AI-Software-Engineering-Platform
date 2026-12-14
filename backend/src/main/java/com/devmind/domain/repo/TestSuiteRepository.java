package com.devmind.domain.repo;

import com.devmind.domain.entity.TestSuiteEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface TestSuiteRepository extends JpaRepository<TestSuiteEntity, UUID> {
    List<TestSuiteEntity> findByRepositoryIdOrderByCreatedAtDesc(UUID repositoryId);
}
