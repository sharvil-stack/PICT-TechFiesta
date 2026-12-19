package com.smartirrigation.crop.dto;

import jakarta.validation.constraints.*;
import java.math.BigDecimal;

public record CropRequest(
        @NotBlank @Size(max = 50) String name,
        @NotBlank @Size(max = 30) String cropType,
        @NotNull @DecimalMin("0.01") @DecimalMax("2.00") @Digits(integer = 1, fraction = 2) BigDecimal kcInitial,
        @NotNull @DecimalMin("0.01") @DecimalMax("2.00") @Digits(integer = 1, fraction = 2) BigDecimal kcDevelopment,
        @NotNull @DecimalMin("0.01") @DecimalMax("2.00") @Digits(integer = 1, fraction = 2) BigDecimal kcMid,
        @NotNull @DecimalMin("0.01") @DecimalMax("2.00") @Digits(integer = 1, fraction = 2) BigDecimal kcLate,
        @NotNull @Positive @Digits(integer = 2, fraction = 2) BigDecimal maxRootDepthM,
        @NotNull @DecimalMin("0.01") @DecimalMax("1.00") @Digits(integer = 1, fraction = 2)
        BigDecimal allowableDepletion) {
}