package com.smartirrigation.farm.dto;

import jakarta.validation.constraints.*;
import java.math.BigDecimal;

public record FarmRequest(
        @NotBlank @Size(max = 100) String name,
        @NotBlank @Size(max = 200) String location,
        @NotNull @Positive @Digits(integer = 10, fraction = 2) BigDecimal totalAreaM2,
        @NotBlank @Size(max = 50) String waterSource,
        @NotNull @PositiveOrZero @Digits(integer = 12, fraction = 2) BigDecimal availableWaterLitres) {
}