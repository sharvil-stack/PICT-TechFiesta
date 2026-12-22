package com.smartirrigation.report.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

@Entity
@Table(name = "weekly_reports")
public class WeeklyReport {

    /** STATS_READY: waiting for the Python AI service to write the narrative. */
    public enum Status { STATS_READY, REPORT_GENERATED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private LocalDate weekStart;
    private LocalDate weekEnd;
    private BigDecimal totalWaterLitres;
    private Integer irrigationEvents;
    private Integer emergencyStops;
    private Integer alertsRaised;
    private Integer recommendationsMade;
    private BigDecimal totalRainfallMm;
    @Column(name = "avg_temperature_c")
    private BigDecimal avgTemperatureC;
    private BigDecimal avgHumidityPct;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Status status;
    @Column(length = 4000)
    private String narrative;
    private String narrativeLanguage;
    private Instant createdAt;
    private Instant narrativeAt;

    protected WeeklyReport() {
    }

    public WeeklyReport(Long farmId, LocalDate weekStart, LocalDate weekEnd, BigDecimal totalWaterLitres,
                        int irrigationEvents, int emergencyStops, int alertsRaised, int recommendationsMade,
                        BigDecimal totalRainfallMm, BigDecimal avgTemperatureC, BigDecimal avgHumidityPct) {
        this.farmId = farmId;
        this.weekStart = weekStart;
        this.weekEnd = weekEnd;
        this.totalWaterLitres = totalWaterLitres;
        this.irrigationEvents = irrigationEvents;
        this.emergencyStops = emergencyStops;
        this.alertsRaised = alertsRaised;
        this.recommendationsMade = recommendationsMade;
        this.totalRainfallMm = totalRainfallMm;
        this.avgTemperatureC = avgTemperatureC;
        this.avgHumidityPct = avgHumidityPct;
        this.status = Status.STATS_READY;
        this.createdAt = Instant.now();
    }

    public void storeNarrative(String text, String language) {
        this.narrative = text;
        this.narrativeLanguage = language;
        this.status = Status.REPORT_GENERATED;
        this.narrativeAt = Instant.now();
    }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public LocalDate getWeekStart() { return weekStart; }
    public LocalDate getWeekEnd() { return weekEnd; }
    public BigDecimal getTotalWaterLitres() { return totalWaterLitres; }
    public Integer getIrrigationEvents() { return irrigationEvents; }
    public Integer getEmergencyStops() { return emergencyStops; }
    public Integer getAlertsRaised() { return alertsRaised; }
    public Integer getRecommendationsMade() { return recommendationsMade; }
    public BigDecimal getTotalRainfallMm() { return totalRainfallMm; }
    public BigDecimal getAvgTemperatureC() { return avgTemperatureC; }
    public BigDecimal getAvgHumidityPct() { return avgHumidityPct; }
    public Status getStatus() { return status; }
    public String getNarrative() { return narrative; }
    public String getNarrativeLanguage() { return narrativeLanguage; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getNarrativeAt() { return narrativeAt; }
}
