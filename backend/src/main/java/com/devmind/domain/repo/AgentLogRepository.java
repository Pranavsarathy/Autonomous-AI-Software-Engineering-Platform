package com.devmind.domain.repo;

import com.devmind.domain.entity.AgentLogEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface AgentLogRepository extends JpaRepository<AgentLogEntity, UUID> {
    List<AgentLogEntity> findByTaskIdOrderByCreatedAtAsc(UUID taskId);
}
