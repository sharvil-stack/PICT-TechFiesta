package com.smartirrigation.sensor.dto;

import com.smartirrigation.sensor.entity.Sensor;
import com.smartirrigation.sensor.entity.SensorReading;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;
import java.time.Instant;

public final class SensorDtos {
    private SensorDtos() {
    }

    public record SensorRequest(@NotBlank @Size(max = 50) @Pattern(regexp = "[A-Za-z0-9_.-]+") String sensorId,
                                Sensor.Source source) {
    }

    /** recordedAt is optional: devices without a clock simply omit it. */
    public record ReadingRequest(
            @NotBlank @Size(max = 50) String sensorId,
            @NotNull @DecimalMin("0") @DecimalMax("100") BigDecimal soilMoisturePct,
            @DecimalMin("-20") @DecimalMax("80") BigDecimal soilTemperatureC,
            @DecimalMin("-30") @DecimalMax("70") BigDecimal airTemperatureC,
            @DecimalMin("0") @DecimalMax("100") BigDecimal humidityPct,
            SensorReading.Status status,
            Instant recordedAt) {
    }

    /** healthStatus is the effective state: a sensor that has gone quiet is reported OFFLINE. */
    public record SensorResponse(Long id, String sensorId, Long zoneId, Sensor.Source source,
                                 Sensor.Status healthStatus, Instant lastSeenAt, boolean stale) {
    }

    public record ReadingResponse(Long id, String sensorId, Long zoneId, BigDecimal soilMoisturePct,
                                  BigDecimal soilTemperatureC, BigDecimal airTemperatureC, BigDecimal humidityPct,
                                  SensorReading.Status status, Instant recordedAt) {
        public static ReadingResponse from(SensorReading r) {
            return new ReadingResponse(r.getId(), r.getSensorId(), r.getZoneId(), r.getSoilMoisturePct(),
                    r.getSoilTemperatureC(), r.getAirTemperatureC(), r.getHumidityPct(), r.getStatus(),
                    r.getRecordedAt());
        }
    }

    public record ZoneHealth(Long zoneId, String zoneName, int sensorCount, int onlineSensors,
                             ReadingResponse latestReading, boolean dataAvailable) {
    }
}
