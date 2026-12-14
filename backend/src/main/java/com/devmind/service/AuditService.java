package com.devmind.service;

import com.devmind.domain.entity.AuditLogEntity;
import com.devmind.domain.entity.NotificationEntity;
import com.devmind.domain.repo.AuditLogRepository;
import com.devmind.domain.repo.NotificationRepository;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.UUID;

@Service
public class AuditService {

    private final AuditLogRepository auditLogRepo;
    private final NotificationRepository notificationRepo;
    private final SimpMessagingTemplate messagingTemplate;

    public AuditService(
            AuditLogRepository auditLogRepo,
            NotificationRepository notificationRepo,
            SimpMessagingTemplate messagingTemplate
    ) {
        this.auditLogRepo = auditLogRepo;
        this.notificationRepo = notificationRepo;
        this.messagingTemplate = messagingTemplate;
    }

    public void log(UUID userId, String action, String resourceType, String resourceId, String ip) {
        AuditLogEntity entry = new AuditLogEntity();
        entry.setUserId(userId);
        entry.setAction(action);
        entry.setResourceType(resourceType);
        entry.setResourceId(resourceId);
        entry.setIpAddress(ip);
        auditLogRepo.save(entry);
    }

    public void notify(UUID userId, String type, String title, String message, String linkPath) {
        NotificationEntity n = new NotificationEntity();
        n.setUserId(userId);
        n.setType(type);
        n.setTitle(title);
        n.setMessage(message);
        n.setLinkPath(linkPath);
        notificationRepo.save(n);
        messagingTemplate.convertAndSend("/topic/events/" + userId, Map.of(
                "event", "NOTIFICATION",
                "type", type,
                "title", title,
                "message", message,
                "linkPath", linkPath != null ? linkPath : ""
        ));
    }

    public void broadcastProgress(UUID userId, String event, Map<String, Object> payload) {
        messagingTemplate.convertAndSend("/topic/events/" + userId, Map.of(
                "event", event,
                "payload", payload
        ));
    }
}
