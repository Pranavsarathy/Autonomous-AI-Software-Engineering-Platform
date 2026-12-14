package com.devmind.domain.repo;

import com.devmind.domain.entity.AuditLogEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.UUID;

public interface AuditLogRepository extends JpaRepository<AuditLogEntity, UUID> {
    List<AuditLogEntity> findByUserIdOrderByCreatedAtDesc(UUID userId);
}
