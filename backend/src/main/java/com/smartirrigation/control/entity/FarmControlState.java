package com.smartirrigation.control.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.time.Instant;

@Entity
@Table(name = "farm_control_state")
public class FarmControlState {

    @Id
    private Long farmId;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private ControlMode mode;
    private boolean emergencyStopped;
    private Instant updatedAt;

    protected FarmControlState() {
    }

    public FarmControlState(Long farmId) {
        this.farmId = farmId;
        this.mode = ControlMode.MANUAL; // safest default
        this.updatedAt = Instant.now();
    }

    public void setMode(ControlMode mode) {
        this.mode = mode;
        this.updatedAt = Instant.now();
    }

    public void setEmergencyStopped(boolean stopped) {
        this.emergencyStopped = stopped;
        this.updatedAt = Instant.now();
    }

    public Long getFarmId() { return farmId; }
    public ControlMode getMode() { return mode; }
    public boolean isEmergencyStopped() { return emergencyStopped; }
    public Instant getUpdatedAt() { return updatedAt; }
}
