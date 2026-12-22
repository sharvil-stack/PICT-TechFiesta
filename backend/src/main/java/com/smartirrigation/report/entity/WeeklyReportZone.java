package com.smartirrigation.report.entity;

import jakarta.persistence.*;

import java.math.BigDecimal;

@Entity
@Table(name = "weekly_report_zones")
public class WeeklyReportZone {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long reportId;
    private Long zoneId;
    private String zoneName;
    private String crop;
    private BigDecimal waterLitres;
    private Integer irrigationEvents;
    private BigDecimal avgSoilMoisturePct;
    private BigDecimal minSoilMoisturePct;
    private BigDecimal maxSoilMoisturePct;

    protected WeeklyReportZone() {
    }

    public WeeklyReportZone(Long reportId, Long zoneId, String zoneName, String crop, BigDecimal waterLitres,
                            int irrigationEvents, BigDecimal avg, BigDecimal min, BigDecimal max) {
        this.reportId = reportId;
        this.zoneId = zoneId;
        this.zoneName = zoneName;
        this.crop = crop;
        this.waterLitres = waterLitres;
        this.irrigationEvents = irrigationEvents;
        this.avgSoilMoisturePct = avg;
        this.minSoilMoisturePct = min;
        this.maxSoilMoisturePct = max;
    }

    public Long getId() { return id; }
    public Long getReportId() { return reportId; }
    public Long getZoneId() { return zoneId; }
    public String getZoneName() { return zoneName; }
    public String getCrop() { return crop; }
    public BigDecimal getWaterLitres() { return waterLitres; }
    public Integer getIrrigationEvents() { return irrigationEvents; }
    public BigDecimal getAvgSoilMoisturePct() { return avgSoilMoisturePct; }
    public BigDecimal getMinSoilMoisturePct() { return minSoilMoisturePct; }
    public BigDecimal getMaxSoilMoisturePct() { return maxSoilMoisturePct; }
}
