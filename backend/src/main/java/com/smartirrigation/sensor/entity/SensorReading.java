package com.smartirrigation.sensor.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "sensor_readings")
public class SensorReading {

    public enum Status { OK, FAULT }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String sensorId;
    private Long zoneId;
    private BigDecimal soilMoisturePct;
    @Column(name = "soil_temperature_c")
    private BigDecimal soilTemperatureC;
    @Column(name = "air_temperature_c")
    private BigDecimal airTemperatureC;
    private BigDecimal humidityPct;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Status status;
    private Instant recordedAt;

    protected SensorReading() {
    }

    public SensorReading(String sensorId, Long zoneId, BigDecimal soilMoisturePct, BigDecimal soilTemperatureC,
                         BigDecimal airTemperatureC, BigDecimal humidityPct, Status status, Instant recordedAt) {
        this.sensorId = sensorId;
        this.zoneId = zoneId;
        this.soilMoisturePct = soilMoisturePct;
        this.soilTemperatureC = soilTemperatureC;
        this.airTemperatureC = airTemperatureC;
        this.humidityPct = humidityPct;
        this.status = status;
        this.recordedAt = recordedAt;
    }

    public Long getId() { return id; }
    public String getSensorId() { return sensorId; }
    public Long getZoneId() { return zoneId; }
    public BigDecimal getSoilMoisturePct() { return soilMoisturePct; }
    public BigDecimal getSoilTemperatureC() { return soilTemperatureC; }
    public BigDecimal getAirTemperatureC() { return airTemperatureC; }
    public BigDecimal getHumidityPct() { return humidityPct; }
    public Status getStatus() { return status; }
    public Instant getRecordedAt() { return recordedAt; }
}
