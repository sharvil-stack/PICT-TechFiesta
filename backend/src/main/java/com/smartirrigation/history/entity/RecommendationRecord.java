package com.smartirrigation.history.entity;

import com.smartirrigation.calculation.Priority;
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "recommendation_records")
public class RecommendationRecord {

    /** ENGINE = this backend's calculator; AI = a suggestion submitted by the Python AI service. */
    public enum Origin { ENGINE, AI }

    public enum Status { PENDING, APPROVED, REJECTED, EXECUTED, BLOCKED, EXPIRED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private Long zoneId;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Priority priority;
    private BigDecimal requiredLitres;
    private BigDecimal allocatedLitres;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Origin origin;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Status status;
    private String note;
    private Long eventId;
    private Instant createdAt;
    private Instant decidedAt;

    protected RecommendationRecord() {
    }

    public RecommendationRecord(Long farmId, Long zoneId, Priority priority, BigDecimal requiredLitres,
                                BigDecimal allocatedLitres, Origin origin, String note) {
        this.farmId = farmId;
        this.zoneId = zoneId;
        this.priority = priority;
        this.requiredLitres = requiredLitres;
        this.allocatedLitres = allocatedLitres;
        this.origin = origin;
        this.status = Status.PENDING;
        this.note = note;
        this.createdAt = Instant.now();
    }

    public void decide(Status newStatus, String newNote, Long executedEventId) {
        this.status = newStatus;
        if (newNote != null) {
            this.note = newNote.length() > 300 ? newNote.substring(0, 300) : newNote;
        }
        this.eventId = executedEventId;
        this.decidedAt = Instant.now();
    }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public Long getZoneId() { return zoneId; }
    public Priority getPriority() { return priority; }
    public BigDecimal getRequiredLitres() { return requiredLitres; }
    public BigDecimal getAllocatedLitres() { return allocatedLitres; }
    public Origin getOrigin() { return origin; }
    public Status getStatus() { return status; }
    public String getNote() { return note; }
    public Long getEventId() { return eventId; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getDecidedAt() { return decidedAt; }
}
