package com.devmind.domain.repo;

import com.devmind.domain.entity.GitHubAccountEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;
import java.util.UUID;

public interface GitHubAccountRepository extends JpaRepository<GitHubAccountEntity, UUID> {
    Optional<GitHubAccountEntity> findByUserId(UUID userId);
}
