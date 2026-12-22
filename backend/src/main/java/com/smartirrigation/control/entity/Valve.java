package com.smartirrigation.control.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "valves")
public class Valve {

    public enum State { OPEN, CLOSED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private String valveId;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private State state;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private ControllerStatus controllerStatus;

    protected Valve() {
    }

    public Valve(Long farmId, String valveId, ControllerStatus controllerStatus) {
        this.farmId = farmId;
        this.valveId = valveId;
        this.state = State.CLOSED;
        this.controllerStatus = controllerStatus;
    }

    public void setState(State state) { this.state = state; }
    public void setControllerStatus(ControllerStatus status) { this.controllerStatus = status; }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public String getValveId() { return valveId; }
    public State getState() { return state; }
    public ControllerStatus getControllerStatus() { return controllerStatus; }
}
