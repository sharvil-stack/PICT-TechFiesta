package com.smartirrigation.weather.entity;

import jakarta.persistence.*;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "weather_observations")
public class WeatherObservation {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    @Column(name = "temperature_c")
    private BigDecimal temperatureC;
    private BigDecimal humidityPct;
    private BigDecimal rainfallMm;
    @Column(name = "et0_mm")
    private BigDecimal et0Mm;
    private String conditions;
    private String source;
    private Instant observedAt;

    protected WeatherObservation() {
    }

    public WeatherObservation(Long farmId, BigDecimal temperatureC, BigDecimal humidityPct, BigDecimal rainfallMm,
                              BigDecimal et0Mm, String conditions, String source, Instant observedAt) {
        this.farmId = farmId;
        this.temperatureC = temperatureC;
        this.humidityPct = humidityPct;
        this.rainfallMm = rainfallMm;
        this.et0Mm = et0Mm;
        this.conditions = conditions;
        this.source = source;
        this.observedAt = observedAt;
    }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public BigDecimal getTemperatureC() { return temperatureC; }
    public BigDecimal getHumidityPct() { return humidityPct; }
    public BigDecimal getRainfallMm() { return rainfallMm; }
    public BigDecimal getEt0Mm() { return et0Mm; }
    public String getConditions() { return conditions; }
    public String getSource() { return source; }
    public Instant getObservedAt() { return observedAt; }
}
