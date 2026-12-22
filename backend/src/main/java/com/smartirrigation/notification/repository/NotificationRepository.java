package com.smartirrigation.notification.repository;

import com.smartirrigation.notification.entity.Notification;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface NotificationRepository extends JpaRepository<Notification, Long> {
    List<Notification> findByUserIdOrderByCreatedAtDesc(Long userId, Pageable page);
    List<Notification> findByUserIdAndStatusOrderByCreatedAtDesc(Long userId, Notification.Status status, Pageable page);
    List<Notification> findByUserIdAndSeverityOrderByCreatedAtDesc(Long userId, Notification.Severity severity, Pageable page);
    List<Notification> findByUserIdAndStatus(Long userId, Notification.Status status);
    Optional<Notification> findByIdAndUserId(Long id, Long userId);
    long countByUserIdAndStatus(Long userId, Notification.Status status);
    boolean existsByFarmIdAndTypeAndTitleAndStatusAndCreatedAtAfter(Long farmId, Notification.Type type, String title,
                                                                    Notification.Status status, Instant after);
    long countByFarmIdAndSeverityNotAndCreatedAtBetween(Long farmId, Notification.Severity severity, Instant from, Instant to);
}
