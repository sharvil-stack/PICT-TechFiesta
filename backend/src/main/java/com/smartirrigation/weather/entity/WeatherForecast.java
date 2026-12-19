package com.smartirrigation.weather.entity;

import jakarta.persistence.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

@Entity
@Table(name = "weather_forecasts")
public class WeatherForecast {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private LocalDate forecastDate;
    @Column(name = "temp_min_c")
    private BigDecimal tempMinC;
    @Column(name = "temp_max_c")
    private BigDecimal tempMaxC;
    private BigDecimal humidityPct;
    private BigDecimal rainfallMm;
    private BigDecimal rainProbabilityPct;
    private String conditions;
    private String source;
    private Instant fetchedAt;

    protected WeatherForecast() {
    }

    public WeatherForecast(Long farmId, LocalDate forecastDate, BigDecimal tempMinC, BigDecimal tempMaxC,
                           BigDecimal humidityPct, BigDecimal rainfallMm, BigDecimal rainProbabilityPct,
                           String conditions, String source, Instant fetchedAt) {
        this.farmId = farmId;
        this.forecastDate = forecastDate;
        this.tempMinC = tempMinC;
        this.tempMaxC = tempMaxC;
        this.humidityPct = humidityPct;
        this.rainfallMm = rainfallMm;
        this.rainProbabilityPct = rainProbabilityPct;
        this.conditions = conditions;
        this.source = source;
        this.fetchedAt = fetchedAt;
    }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public LocalDate getForecastDate() { return forecastDate; }
    public BigDecimal getTempMinC() { return tempMinC; }
    public BigDecimal getTempMaxC() { return tempMaxC; }
    public BigDecimal getHumidityPct() { return humidityPct; }
    public BigDecimal getRainfallMm() { return rainfallMm; }
    public BigDecimal getRainProbabilityPct() { return rainProbabilityPct; }
    public String getConditions() { return conditions; }
    public String getSource() { return source; }
    public Instant getFetchedAt() { return fetchedAt; }
}
