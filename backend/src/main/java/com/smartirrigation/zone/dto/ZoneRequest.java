package com.smartirrigation.zone.dto;

import com.smartirrigation.zone.entity.Zone;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

public record ZoneRequest(
        @NotBlank @Size(max = 100) String name,
        @NotNull @Positive @Digits(integer = 10, fraction = 2) BigDecimal areaM2,
        @NotBlank @Size(max = 50) String crop,
        @NotBlank @Size(max = 50) String soilType,
        @NotNull Zone.GrowthStage growthStage,
        @NotNull @Positive @Digits(integer = 2, fraction = 2) BigDecimal rootDepthM,
        @NotNull @DecimalMin("0.1") @DecimalMax("1.0") @Digits(integer = 1, fraction = 2)
        BigDecimal irrigationEfficiency,
        @Size(max = 50) String pumpId,
        @Size(max = 50) String valveId,
        @NotNull Zone.Status status) {
}