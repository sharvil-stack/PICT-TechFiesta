package com.smartirrigation.schedule.dto;

import com.smartirrigation.schedule.entity.IrrigationSchedule;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

public final class ScheduleDtos {
    private ScheduleDtos() {
    }

    public record ScheduleRequest(@NotNull Long zoneId, @NotEmpty List<DayOfWeek> daysOfWeek,
                                  @NotNull LocalTime startTime,
                                  @NotNull @Positive @Digits(integer = 10, fraction = 2) BigDecimal targetVolumeLitres,
                                  Boolean enabled) {
    }

    public record ScheduleResponse(Long id, Long farmId, Long zoneId, List<DayOfWeek> daysOfWeek, LocalTime startTime,
                                   BigDecimal targetVolumeLitres, boolean enabled, LocalDate lastRunDate) {
        public static ScheduleResponse from(IrrigationSchedule s) {
            return new ScheduleResponse(s.getId(), s.getFarmId(), s.getZoneId(), s.days().stream().sorted().toList(),
                    s.getStartTime(), s.getTargetVolumeLitres(), s.isEnabled(), s.getLastRunDate());
        }
    }
}
