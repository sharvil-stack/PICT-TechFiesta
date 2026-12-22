package com.smartirrigation.notification.dto;

import com.smartirrigation.notification.entity.Notification;

import java.time.Instant;

public record NotificationResponse(Long id, Long farmId, Notification.Type type, Notification.Severity severity,
                                   Notification.Status status, String title, String message, Instant createdAt) {

    public static NotificationResponse from(Notification n) {
        return new NotificationResponse(n.getId(), n.getFarmId(), n.getType(), n.getSeverity(), n.getStatus(),
                n.getTitle(), n.getMessage(), n.getCreatedAt());
    }
}
