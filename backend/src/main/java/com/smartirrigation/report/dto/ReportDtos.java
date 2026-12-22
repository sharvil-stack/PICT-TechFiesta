package com.smartirrigation.report.dto;

import com.smartirrigation.report.entity.WeeklyReport;
import com.smartirrigation.report.entity.WeeklyReportZone;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

public final class ReportDtos {
    private ReportDtos() {
    }

    public record ZoneStats(Long zoneId, String zoneName, String crop, BigDecimal waterLitres, int irrigationEvents,
                            BigDecimal avgSoilMoisturePct, BigDecimal minSoilMoisturePct,
                            BigDecimal maxSoilMoisturePct) {
        public static ZoneStats from(WeeklyReportZone z) {
            return new ZoneStats(z.getZoneId(), z.getZoneName(), z.getCrop(), z.getWaterLitres(),
                    z.getIrrigationEvents(), z.getAvgSoilMoisturePct(), z.getMinSoilMoisturePct(),
                    z.getMaxSoilMoisturePct());
        }
    }

    /**
     * This is the payload the Python AI backend reads: all statistics plus the farmer's preferred language,
     * so it can write the narrative in that language and POST it back to .../narrative.
     */
    public record WeeklyReportResponse(Long id, Long farmId, String farmName, LocalDate weekStart, LocalDate weekEnd,
                                       String preferredLanguage, WeeklyReport.Status status,
                                       BigDecimal totalWaterLitres, int irrigationEvents, int emergencyStops,
                                       int alertsRaised, int recommendationsMade, BigDecimal totalRainfallMm,
                                       BigDecimal avgTemperatureC, BigDecimal avgHumidityPct,
                                       List<ZoneStats> zones, String narrative, String narrativeLanguage,
                                       Instant createdAt, Instant narrativeAt) {
    }

    public record NarrativeRequest(@NotBlank @Size(max = 4000) String narrative, @Size(max = 10) String language) {
    }
}
