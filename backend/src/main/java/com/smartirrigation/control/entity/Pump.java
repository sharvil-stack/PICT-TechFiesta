package com.smartirrigation.control.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "pumps")
public class Pump {

    public enum State { ON, OFF }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private String pumpId;
    private BigDecimal flowRateLpm;
    private BigDecimal maxVolumeLitres;
    private Integer maxDurationMinutes;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private State state;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private ControllerStatus controllerStatus;
    private Instant onSince;

    protected Pump() {
    }

    public Pump(Long farmId, String pumpId, BigDecimal flowRateLpm, BigDecimal maxVolumeLitres,
                Integer maxDurationMinutes, ControllerStatus controllerStatus) {
        this.farmId = farmId;
        this.pumpId = pumpId;
        this.state = State.OFF;
        configure(flowRateLpm, maxVolumeLitres, maxDurationMinutes, controllerStatus);
    }

    public void configure(BigDecimal flowRateLpm, BigDecimal maxVolumeLitres, Integer maxDurationMinutes,
                          ControllerStatus controllerStatus) {
        this.flowRateLpm = flowRateLpm;
        this.maxVolumeLitres = maxVolumeLitres;
        this.maxDurationMinutes = maxDurationMinutes;
        this.controllerStatus = controllerStatus;
    }

    public void switchOn(Instant at) {
        this.state = State.ON;
        this.onSince = at;
    }

    public void switchOff() {
        this.state = State.OFF;
        this.onSince = null;
    }

    public void setControllerStatus(ControllerStatus status) { this.controllerStatus = status; }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public String getPumpId() { return pumpId; }
    public BigDecimal getFlowRateLpm() { return flowRateLpm; }
    public BigDecimal getMaxVolumeLitres() { return maxVolumeLitres; }
    public Integer getMaxDurationMinutes() { return maxDurationMinutes; }
    public State getState() { return state; }
    public ControllerStatus getControllerStatus() { return controllerStatus; }
    public Instant getOnSince() { return onSince; }
}
