package com.smartirrigation.calculation;

import com.smartirrigation.zone.entity.Zone;

import java.math.BigDecimal;
import java.time.Instant;

/** result is null whenever status is not IRRIGATE / NOT_NEEDED (nothing safe to compute). */
public record ZoneCalculation(
        Long zoneId, String zoneName, String crop, String soilType, Zone.GrowthStage growthStage,
        Status status, String message, BigDecimal soilMoisturePct, BigDecimal et0Mm, BigDecimal kc,
        BigDecimal rainfallMm, BigDecimal flowRateLpm, IrrigationResult result, Instant calculatedAt) {

    public enum Status { IRRIGATE, NOT_NEEDED, SENSOR_UNAVAILABLE, ZONE_INACTIVE, INVALID_CONFIGURATION }

    public BigDecimal requiredLitres() {
        return result == null ? BigDecimal.ZERO.setScale(2) : result.volumeLitres();
    }

    public Priority priority() {
        return result == null ? Priority.LOW : result.priority();
    }
}
