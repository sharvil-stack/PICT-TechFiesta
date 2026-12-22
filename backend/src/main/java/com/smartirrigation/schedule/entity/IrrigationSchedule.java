package com.smartirrigation.schedule.entity;

import jakarta.persistence.*;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Arrays;
import java.util.Collection;
import java.util.Set;
import java.util.stream.Collectors;

@Entity
@Table(name = "irrigation_schedules")
public class IrrigationSchedule {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private Long zoneId;
    private String daysOfWeek; // "MONDAY,THURSDAY"
    private LocalTime startTime;
    private BigDecimal targetVolumeLitres;
    private boolean enabled;
    private LocalDate lastRunDate;
    private Instant createdAt;

    protected IrrigationSchedule() {
    }

    public IrrigationSchedule(Long farmId, Long zoneId, Collection<DayOfWeek> days, LocalTime startTime,
                              BigDecimal targetVolumeLitres, boolean enabled) {
        this.farmId = farmId;
        this.createdAt = Instant.now();
        update(zoneId, days, startTime, targetVolumeLitres, enabled);
    }

    public void update(Long zoneId, Collection<DayOfWeek> days, LocalTime startTime, BigDecimal targetVolumeLitres,
                       boolean enabled) {
        this.zoneId = zoneId;
        this.daysOfWeek = days.stream().distinct().sorted().map(Enum::name).collect(Collectors.joining(","));
        this.startTime = startTime;
        this.targetVolumeLitres = targetVolumeLitres;
        this.enabled = enabled;
    }

    public Set<DayOfWeek> days() {
        return Arrays.stream(daysOfWeek.split(",")).filter(s -> !s.isBlank()).map(DayOfWeek::valueOf)
                .collect(Collectors.toSet());
    }

    public void markRan(LocalDate date) { this.lastRunDate = date; }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public Long getZoneId() { return zoneId; }
    public LocalTime getStartTime() { return startTime; }
    public BigDecimal getTargetVolumeLitres() { return targetVolumeLitres; }
    public boolean isEnabled() { return enabled; }
    public LocalDate getLastRunDate() { return lastRunDate; }
    public Instant getCreatedAt() { return createdAt; }
}
