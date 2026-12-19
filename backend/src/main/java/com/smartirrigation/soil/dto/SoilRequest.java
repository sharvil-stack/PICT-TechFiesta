package com.smartirrigation.soil.dto;

import jakarta.validation.constraints.*;
import java.math.BigDecimal;

/** Moisture values are fractions: 0.25 means 25 % water by volume. */
public record SoilRequest(
        @NotBlank @Size(max = 50) String soilType,
        @NotNull @DecimalMin("0.01") @DecimalMax("0.90") @Digits(integer = 1, fraction = 3) BigDecimal fieldCapacity,
        @NotNull @DecimalMin("0.01") @DecimalMax("0.90") @Digits(integer = 1, fraction = 3)
        BigDecimal permanentWiltingPoint,
        @NotNull @DecimalMin("0.01") @DecimalMax("0.90") @Digits(integer = 1, fraction = 3) BigDecimal saturation,
        @NotNull @Positive @Digits(integer = 5, fraction = 1) BigDecimal waterHoldingCapacityMmPerM) {
}
