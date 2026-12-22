package com.smartirrigation.history.service;

import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.history.dto.HistoryDtos.*;
import com.smartirrigation.history.entity.IrrigationEvent;
import com.smartirrigation.history.repository.IrrigationEventRepository;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.time.*;
import java.time.temporal.TemporalAdjusters;
import java.util.*;

@Service
public class AnalyticsService {

    public enum Granularity { DAILY, WEEKLY, MONTHLY }

    private final IrrigationEventRepository events;
    private final ZoneRepository zones;
    private final OwnershipGuard guard;
    private final ZoneId tz;

    public AnalyticsService(IrrigationEventRepository events, ZoneRepository zones, OwnershipGuard guard,
                            @Value("${app.timezone:Asia/Kolkata}") String timezone) {
        this.events = events;
        this.zones = zones;
        this.guard = guard;
        this.tz = ZoneId.of(timezone);
    }

    public List<EventResponse> eventHistory(Long ownerId, Long farmId, Long zoneId, Instant from, Instant to, int limit) {
        guard.requireFarm(ownerId, farmId);
        Instant end = to == null ? Instant.now() : to;
        Instant start = from == null ? end.minus(Duration.ofDays(30)) : from;
        PageRequest page = PageRequest.of(0, Math.max(1, Math.min(limit, 500)));
        List<IrrigationEvent> rows = zoneId == null
                ? events.findByFarmIdAndStartedAtBetweenOrderByStartedAtDesc(farmId, start, end, page)
                : events.findByFarmIdAndZoneIdAndStartedAtBetweenOrderByStartedAtDesc(farmId, zoneId, start, end, page);
        return rows.stream().map(EventResponse::from).toList();
    }

    /** count = number of days / weeks / months to report, ending with the current one. */
    public UsageSummary usage(Long ownerId, Long farmId, Granularity g, int count) {
        guard.requireFarm(ownerId, farmId);
        int n = Math.max(1, Math.min(count, g == Granularity.DAILY ? 366 : 120));
        LocalDate today = LocalDate.now(tz);
        LocalDate first = switch (g) {
            case DAILY -> today.minusDays(n - 1L);
            case WEEKLY -> today.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY)).minusWeeks(n - 1L);
            case MONTHLY -> today.withDayOfMonth(1).minusMonths(n - 1L);
        };
        Map<LocalDate, BigDecimal> litres = new TreeMap<>();
        Map<LocalDate, Integer> counts = new HashMap<>();
        for (LocalDate p = first; !p.isAfter(today); p = next(p, g)) {
            litres.put(p, BigDecimal.ZERO.setScale(2));
            counts.put(p, 0);
        }
        for (IrrigationEvent e : events.findByFarmIdAndStartedAtBetween(farmId,
                first.atStartOfDay(tz).toInstant(), Instant.now().plusSeconds(60))) {
            LocalDate key = bucket(e.getStartedAt().atZone(tz).toLocalDate(), g);
            if (litres.containsKey(key)) {
                litres.merge(key, e.getWaterDeliveredLitres(), BigDecimal::add);
                counts.merge(key, 1, Integer::sum);
            }
        }
        List<PeriodUsage> periods = litres.entrySet().stream()
                .map(en -> new PeriodUsage(label(en.getKey(), g), en.getValue(), counts.get(en.getKey()))).toList();
        BigDecimal total = litres.values().stream().reduce(BigDecimal.ZERO, BigDecimal::add);
        return new UsageSummary(farmId, first, today, total, periods);
    }

    public List<ZoneUsage> zoneUsage(Long ownerId, Long farmId, LocalDate from, LocalDate to) {
        guard.requireFarm(ownerId, farmId);
        return zoneUsage(farmId, from, to);
    }

    public List<ZoneUsage> zoneUsage(Long farmId, LocalDate from, LocalDate to) {
        LocalDate end = to == null ? LocalDate.now(tz) : to;
        LocalDate start = from == null ? end.minusDays(30) : from;
        Map<Long, BigDecimal> litres = new HashMap<>();
        Map<Long, Integer> counts = new HashMap<>();
        for (IrrigationEvent e : events.findByFarmIdAndStartedAtBetween(farmId, start.atStartOfDay(tz).toInstant(),
                end.plusDays(1).atStartOfDay(tz).toInstant())) {
            litres.merge(e.getZoneId(), e.getWaterDeliveredLitres(), BigDecimal::add);
            counts.merge(e.getZoneId(), 1, Integer::sum);
        }
        List<ZoneUsage> out = new ArrayList<>();
        for (Zone z : zones.findByFarmId(farmId)) {
            out.add(new ZoneUsage(z.getId(), z.getName(), litres.getOrDefault(z.getId(), BigDecimal.ZERO.setScale(2)),
                    counts.getOrDefault(z.getId(), 0)));
        }
        return out;
    }

    private LocalDate bucket(LocalDate d, Granularity g) {
        return switch (g) {
            case DAILY -> d;
            case WEEKLY -> d.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
            case MONTHLY -> d.withDayOfMonth(1);
        };
    }

    private LocalDate next(LocalDate p, Granularity g) {
        return switch (g) {
            case DAILY -> p.plusDays(1);
            case WEEKLY -> p.plusWeeks(1);
            case MONTHLY -> p.plusMonths(1);
        };
    }

    private String label(LocalDate p, Granularity g) {
        return g == Granularity.MONTHLY ? YearMonth.from(p).toString()
                : g == Granularity.WEEKLY ? "week of " + p : p.toString();
    }
}
