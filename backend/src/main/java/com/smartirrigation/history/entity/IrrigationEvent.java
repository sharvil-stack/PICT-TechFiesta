package com.smartirrigation.history.entity;

import com.smartirrigation.control.entity.ControlMode;
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "irrigation_events")
public class IrrigationEvent {

    public enum Source { MANUAL, RECOMMENDATION, AUTONOMOUS, SCHEDULE }

    public enum Status { RUNNING, COMPLETED, STOPPED, EMERGENCY_STOPPED, TIMED_OUT, FAULT_ABORTED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private Long zoneId;
    private String pumpId;
    private String valveId;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private ControlMode mode;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Source source;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Status status;
    private BigDecimal targetVolumeLitres;
    private Integer maxDurationMinutes;
    private BigDecimal estimatedDurationMinutes;
    private BigDecimal flowRateLpm;
    private BigDecimal waterDeliveredLitres;
    private Long startedBy;
    private boolean manualOverride;
    private String pumpStatus;
    private String valveStatus;
    private String stopReason;
    private Instant startedAt;
    private Instant stoppedAt;

    protected IrrigationEvent() {
    }

    public IrrigationEvent(Long farmId, Long zoneId, String pumpId, String valveId, ControlMode mode, Source source,
                           BigDecimal targetVolumeLitres, Integer maxDurationMinutes,
                           BigDecimal estimatedDurationMinutes, BigDecimal flowRateLpm, Long startedBy,
                           boolean manualOverride, Instant startedAt) {
        this.farmId = farmId;
        this.zoneId = zoneId;
        this.pumpId = pumpId;
        this.valveId = valveId;
        this.mode = mode;
        this.source = source;
        this.status = Status.RUNNING;
        this.targetVolumeLitres = targetVolumeLitres;
        this.maxDurationMinutes = maxDurationMinutes;
        this.estimatedDurationMinutes = estimatedDurationMinutes;
        this.flowRateLpm = flowRateLpm;
        this.waterDeliveredLitres = BigDecimal.ZERO.setScale(2);
        this.startedBy = startedBy;
        this.manualOverride = manualOverride;
        this.pumpStatus = "ON";
        this.valveStatus = "OPEN";
        this.startedAt = startedAt;
    }

    public void finish(Status finalStatus, BigDecimal delivered, Instant at, String reason) {
        this.status = finalStatus;
        this.waterDeliveredLitres = delivered;
        this.stoppedAt = at;
        this.stopReason = reason == null ? null : (reason.length() > 200 ? reason.substring(0, 200) : reason);
        this.pumpStatus = "OFF";
        this.valveStatus = "CLOSED";
    }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public Long getZoneId() { return zoneId; }
    public String getPumpId() { return pumpId; }
    public String getValveId() { return valveId; }
    public ControlMode getMode() { return mode; }
    public Source getSource() { return source; }
    public Status getStatus() { return status; }
    public BigDecimal getTargetVolumeLitres() { return targetVolumeLitres; }
    public Integer getMaxDurationMinutes() { return maxDurationMinutes; }
    public BigDecimal getEstimatedDurationMinutes() { return estimatedDurationMinutes; }
    public BigDecimal getFlowRateLpm() { return flowRateLpm; }
    public BigDecimal getWaterDeliveredLitres() { return waterDeliveredLitres; }
    public Long getStartedBy() { return startedBy; }
    public boolean isManualOverride() { return manualOverride; }
    public String getPumpStatus() { return pumpStatus; }
    public String getValveStatus() { return valveStatus; }
    public String getStopReason() { return stopReason; }
    public Instant getStartedAt() { return startedAt; }
    public Instant getStoppedAt() { return stoppedAt; }
}
