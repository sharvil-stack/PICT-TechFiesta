package com.smartirrigation.notification.service;

import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.notification.dto.NotificationResponse;
import com.smartirrigation.notification.entity.Notification;
import com.smartirrigation.notification.entity.Notification.Severity;
import com.smartirrigation.notification.entity.Notification.Status;
import com.smartirrigation.notification.entity.Notification.Type;
import com.smartirrigation.notification.repository.NotificationRepository;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

@Service
public class NotificationService {

    private static final Duration DEDUPE_WINDOW = Duration.ofHours(6);

    private final NotificationRepository notifications;
    private final FarmRepository farms;

    public NotificationService(NotificationRepository notifications, FarmRepository farms) {
        this.notifications = notifications;
        this.farms = farms;
    }

    /** Creates an alert for the farm owner unless an identical one is still unread (prevents alert storms). */
    @Transactional
    public void alert(Long farmId, Type type, Severity severity, String title, String message) {
        farms.findById(farmId).ifPresent(farm -> {
            boolean duplicate = notifications.existsByFarmIdAndTypeAndTitleAndStatusAndCreatedAtAfter(
                    farmId, type, title, Status.NEW, Instant.now().minus(DEDUPE_WINDOW));
            if (!duplicate) {
                notifications.save(new Notification(farm.getOwnerId(), farmId, type, severity, title, message));
            }
        });
    }

    public List<NotificationResponse> list(Long userId, Status status, Severity severity, int limit) {
        PageRequest page = PageRequest.of(0, Math.max(1, Math.min(limit, 200)));
        List<Notification> rows = status != null
                ? notifications.findByUserIdAndStatusOrderByCreatedAtDesc(userId, status, page)
                : severity != null
                ? notifications.findByUserIdAndSeverityOrderByCreatedAtDesc(userId, severity, page)
                : notifications.findByUserIdOrderByCreatedAtDesc(userId, page);
        return rows.stream().map(NotificationResponse::from).toList();
    }

    public long unreadCount(Long userId) {
        return notifications.countByUserIdAndStatus(userId, Status.NEW);
    }

    @Transactional
    public NotificationResponse markRead(Long userId, Long id) {
        Notification n = find(userId, id);
        n.markRead();
        return NotificationResponse.from(n);
    }

    @Transactional
    public NotificationResponse acknowledge(Long userId, Long id) {
        Notification n = find(userId, id);
        n.acknowledge();
        return NotificationResponse.from(n);
    }

    @Transactional
    public int markAllRead(Long userId) {
        List<Notification> unread = notifications.findByUserIdAndStatus(userId, Status.NEW);
        unread.forEach(Notification::markRead);
        return unread.size();
    }

    private Notification find(Long userId, Long id) {
        return notifications.findByIdAndUserId(id, userId)
                .orElseThrow(() -> new ResourceNotFoundException("Notification not found"));
    }
}
