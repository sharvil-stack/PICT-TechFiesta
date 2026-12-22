package com.smartirrigation.notification.controller;

import com.smartirrigation.notification.dto.NotificationResponse;
import com.smartirrigation.notification.entity.Notification;
import com.smartirrigation.notification.service.NotificationService;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/notifications")
public class NotificationController {

    private final NotificationService service;

    public NotificationController(NotificationService service) {
        this.service = service;
    }

    @GetMapping
    public List<NotificationResponse> list(@AuthenticationPrincipal Jwt jwt,
                                           @RequestParam(required = false) Notification.Status status,
                                           @RequestParam(required = false) Notification.Severity severity,
                                           @RequestParam(defaultValue = "50") int limit) {
        return service.list(userId(jwt), status, severity, limit);
    }

    @GetMapping("/unread-count")
    public Map<String, Long> unread(@AuthenticationPrincipal Jwt jwt) {
        return Map.of("unread", service.unreadCount(userId(jwt)));
    }

    @PostMapping("/{id}/read")
    public NotificationResponse read(@AuthenticationPrincipal Jwt jwt, @PathVariable Long id) {
        return service.markRead(userId(jwt), id);
    }

    @PostMapping("/{id}/acknowledge")
    public NotificationResponse acknowledge(@AuthenticationPrincipal Jwt jwt, @PathVariable Long id) {
        return service.acknowledge(userId(jwt), id);
    }

    @PostMapping("/read-all")
    public Map<String, Integer> readAll(@AuthenticationPrincipal Jwt jwt) {
        return Map.of("marked", service.markAllRead(userId(jwt)));
    }
}
