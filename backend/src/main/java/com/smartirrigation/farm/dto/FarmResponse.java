package com.smartirrigation.farm.dto;

import com.smartirrigation.farm.entity.Farm;
import java.math.BigDecimal;
import java.time.Instant;

public record FarmResponse(Long id, String name, String location, BigDecimal totalAreaM2,
                           String waterSource, BigDecimal availableWaterLitres,
                           Instant createdAt, Instant updatedAt) {

    public static FarmResponse from(Farm farm) {
        return new FarmResponse(farm.getId(), farm.getName(), farm.getLocation(), farm.getTotalAreaM2(),
                farm.getWaterSource(), farm.getAvailableWaterLitres(),
                farm.getCreatedAt(), farm.getUpdatedAt());
    }
}
