package com.smartirrigation.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record UpdateLanguageRequest(@NotBlank @Pattern(regexp = "en|hi|mr") String language) {
}