package com.devmind.domain.repo;

import com.devmind.domain.entity.AgentEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;
import java.util.UUID;

public interface AgentRepository extends JpaRepository<AgentEntity, UUID> {
    Optional<AgentEntity> findByAgentKey(String agentKey);
}
