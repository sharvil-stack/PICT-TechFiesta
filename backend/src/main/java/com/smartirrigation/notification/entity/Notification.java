package com.smartirrigation.notification.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.time.Instant;

@Entity
@Table(name = "notifications")
public class Notification {

    public enum Type {
        SENSOR_OFFLINE, SENSOR_UNAVAILABLE, EMERGENCY_STOP, IRRIGATION_FAULT, IRRIGATION_TIMEOUT,
        IRRIGATION_BLOCKED, RECOMMENDATION_PENDING, SCHEDULE_FAILED, PUMP_WATCHDOG, LOW_WATER, WEEKLY_REPORT_READY
    }

    public enum Severity { INFO, WARNING, CRITICAL }

    public enum Status { NEW, READ, ACKNOWLEDGED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long userId;
    private Long farmId;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Type type;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Severity severity;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Status status;
    private String title;
    private String message;
    private Instant createdAt;

    protected Notification() {
    }

    public Notification(Long userId, Long farmId, Type type, Severity severity, String title, String message) {
        this.userId = userId;
        this.farmId = farmId;
        this.type = type;
        this.severity = severity;
        this.status = Status.NEW;
        this.title = title.length() > 120 ? title.substring(0, 120) : title;
        this.message = message.length() > 500 ? message.substring(0, 500) : message;
        this.createdAt = Instant.now();
    }

    public void markRead() {
        if (status == Status.NEW) {
            status = Status.READ;
        }
    }

    public void acknowledge() {
        status = Status.ACKNOWLEDGED;
    }

    public Long getId() { return id; }
    public Long getUserId() { return userId; }
    public Long getFarmId() { return farmId; }
    public Type getType() { return type; }
    public Severity getSeverity() { return severity; }
    public Status getStatus() { return status; }
    public String getTitle() { return title; }
    public String getMessage() { return message; }
    public Instant getCreatedAt() { return createdAt; }
}
