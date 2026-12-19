package com.smartirrigation.weather.dto;

import com.smartirrigation.weather.entity.WeatherForecast;
import com.smartirrigation.weather.entity.WeatherObservation;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

public final class WeatherDtos {
    private WeatherDtos() {
    }

    /** et0Mm optional: estimated from temperature when omitted. */
    public record ObservationRequest(
            @NotNull @DecimalMin("-30") @DecimalMax("60") BigDecimal temperatureC,
            @NotNull @DecimalMin("0") @DecimalMax("100") BigDecimal humidityPct,
            @NotNull @DecimalMin("0") @DecimalMax("500") BigDecimal rainfallMm,
            @DecimalMin("0") @DecimalMax("20") BigDecimal et0Mm,
            @NotBlank @Size(max = 50) String conditions,
            Instant observedAt) {
    }

    public record ForecastDayRequest(
            @NotNull LocalDate forecastDate,
            @NotNull @DecimalMin("-30") @DecimalMax("60") BigDecimal tempMinC,
            @NotNull @DecimalMin("-30") @DecimalMax("60") BigDecimal tempMaxC,
            @NotNull @DecimalMin("0") @DecimalMax("100") BigDecimal humidityPct,
            @NotNull @DecimalMin("0") @DecimalMax("500") BigDecimal rainfallMm,
            @NotNull @DecimalMin("0") @DecimalMax("100") BigDecimal rainProbabilityPct,
            @NotBlank @Size(max = 50) String conditions) {
    }

    public record ForecastRequest(@NotEmpty @Size(max = 16) List<@Valid ForecastDayRequest> days) {
    }

    public record ObservationResponse(Long id, Long farmId, BigDecimal temperatureC, BigDecimal humidityPct,
                                      BigDecimal rainfallMm, BigDecimal et0Mm, String conditions, String source,
                                      Instant observedAt) {
        public static ObservationResponse from(WeatherObservation w) {
            return new ObservationResponse(w.getId(), w.getFarmId(), w.getTemperatureC(), w.getHumidityPct(),
                    w.getRainfallMm(), w.getEt0Mm(), w.getConditions(), w.getSource(), w.getObservedAt());
        }
    }

    public record ForecastResponse(Long id, LocalDate forecastDate, BigDecimal tempMinC, BigDecimal tempMaxC,
                                   BigDecimal humidityPct, BigDecimal rainfallMm, BigDecimal rainProbabilityPct,
                                   String conditions, String source, Instant fetchedAt) {
        public static ForecastResponse from(WeatherForecast f) {
            return new ForecastResponse(f.getId(), f.getForecastDate(), f.getTempMinC(), f.getTempMaxC(),
                    f.getHumidityPct(), f.getRainfallMm(), f.getRainProbabilityPct(), f.getConditions(),
                    f.getSource(), f.getFetchedAt());
        }
    }
}
