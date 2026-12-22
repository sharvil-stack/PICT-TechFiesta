package com.smartirrigation.irrigation.dto;

import java.math.BigDecimal;
import java.util.List;

public record RecommendationResponse(Long farmId, List<Zone> zones) {

    public enum Priority { HIGH, MEDIUM, LOW }

    public record Zone(Long zoneId, String crop, BigDecimal soilMoisture,
                       Priority priority, BigDecimal requiredWaterLitres) {
    }
}