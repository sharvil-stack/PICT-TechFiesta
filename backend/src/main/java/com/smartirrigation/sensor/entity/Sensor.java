package com.smartirrigation.sensor.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.time.Instant;

@Entity
@Table(name = "sensors")
public class Sensor {

    public enum Status { ONLINE, OFFLINE, FAULT }

    /** Where the data comes from. ESP32 is reserved for the real device integration. */
    public enum Source { SIMULATED, ESP32 }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String sensorId;
    private Long zoneId;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Source source;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Status status;
    private Instant lastSeenAt;
    private Instant createdAt;

    protected Sensor() {
    }

    public Sensor(String sensorId, Long zoneId, Source source) {
        this.sensorId = sensorId;
        this.zoneId = zoneId;
        this.source = source;
        this.status = Status.OFFLINE;
        this.createdAt = Instant.now();
    }

    public void markSeen(Instant at, Status newStatus) {
        this.lastSeenAt = at;
        this.status = newStatus;
    }

    public void setStatus(Status status) { this.status = status; }

    public Long getId() { return id; }
    public String getSensorId() { return sensorId; }
    public Long getZoneId() { return zoneId; }
    public Source getSource() { return source; }
    public Status getStatus() { return status; }
    public Instant getLastSeenAt() { return lastSeenAt; }
    public Instant getCreatedAt() { return createdAt; }
}
