package com.smartirrigation.report.service;

import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.history.entity.IrrigationEvent;
import com.smartirrigation.history.repository.IrrigationEventRepository;
import com.smartirrigation.history.repository.RecommendationRecordRepository;
import com.smartirrigation.notification.entity.Notification.Severity;
import com.smartirrigation.notification.entity.Notification.Type;
import com.smartirrigation.notification.repository.NotificationRepository;
import com.smartirrigation.notification.service.NotificationService;
import com.smartirrigation.report.dto.ReportDtos.*;
import com.smartirrigation.report.entity.WeeklyReport;
import com.smartirrigation.report.entity.WeeklyReportZone;
import com.smartirrigation.report.repository.WeeklyReportRepository;
import com.smartirrigation.report.repository.WeeklyReportZoneRepository;
import com.smartirrigation.sensor.entity.SensorReading;
import com.smartirrigation.sensor.repository.SensorReadingRepository;
import com.smartirrigation.user.entity.User;
import com.smartirrigation.user.repository.UserRepository;
import com.smartirrigation.weather.entity.WeatherObservation;
import com.smartirrigation.weather.repository.WeatherObservationRepository;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.time.temporal.TemporalAdjusters;
import java.util.*;

/**
 * Collects the numbers for a week and stores the narrative the Python AI service writes back.
 * This class never generates text itself.
 */
@Service
public class WeeklyReportService {

    private final WeeklyReportRepository reports;
    private final WeeklyReportZoneRepository reportZones;
    private final FarmRepository farms;
    private final ZoneRepository zones;
    private final IrrigationEventRepository events;
    private final SensorReadingRepository readings;
    private final WeatherObservationRepository weather;
    private final RecommendationRecordRepository recommendations;
    private final NotificationRepository notificationRepo;
    private final NotificationService notifications;
    private final UserRepository users;
    private final OwnershipGuard guard;
    private final ZoneId tz;

    public WeeklyReportService(WeeklyReportRepository reports, WeeklyReportZoneRepository reportZones,
                               FarmRepository farms, ZoneRepository zones, IrrigationEventRepository events,

                               SensorReadingRepository readings, WeatherObservationRepository weather,
                               RecommendationRecordRepository recommendations, NotificationRepository notificationRepo,
                               NotificationService notifications, UserRepository users, OwnershipGuard guard,
                               @Value("${app.timezone:Asia/Kolkata}") String timezone) {
        this.reports = reports;
        this.reportZones = reportZones;
        this.farms = farms;
        this.zones = zones;
        this.events = events;
        this.readings = readings;
        this.weather = weather;
        this.recommendations = recommendations;
        this.notificationRepo = notificationRepo;
        this.notifications = notifications;
        this.users = users;
        this.guard = guard;
        this.tz = ZoneId.of(timezone);
    }

    /** Statistics for the last full Monday-Sunday week, for every farm. Safe to run twice. */
    public void generateForAllFarms() {
        LocalDate monday = LocalDate.now(tz).with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY)).minusWeeks(1);
        for (Farm farm : farms.findAll()) {
            generate(farm.getId(), monday);
        }
    }

    @Transactional
    public WeeklyReport generate(Long farmId, LocalDate weekStart) {
        Optional<WeeklyReport> existing = reports.findByFarmIdAndWeekStart(farmId, weekStart);
        if (existing.isPresent()) {
            return existing.get();
        }
        Instant from = weekStart.atStartOfDay(tz).toInstant();
        Instant to = weekStart.plusDays(7).atStartOfDay(tz).toInstant();

        List<IrrigationEvent> evs = events.findByFarmIdAndStartedAtBetween(farmId, from, to);
        BigDecimal total = evs.stream().map(IrrigationEvent::getWaterDeliveredLitres)
                .reduce(BigDecimal.ZERO, BigDecimal::add).setScale(2, RoundingMode.HALF_UP);
        int eStops = (int) evs.stream().filter(e -> e.getStatus() == IrrigationEvent.Status.EMERGENCY_STOPPED).count();
        int recos = (int) recommendations.countByFarmIdAndCreatedAtBetween(farmId, from, to);
        int alerts = (int) notificationRepo.countByFarmIdAndSeverityNotAndCreatedAtBetween(farmId,
                com.smartirrigation.notification.entity.Notification.Severity.INFO, from, to);

        List<WeatherObservation> obs = weather.findByFarmIdAndObservedAtBetween(farmId, from, to);
        Map<LocalDate, BigDecimal> rainPerDay = new HashMap<>(); // observations carry a 24 h figure: take the daily max
        for (WeatherObservation o : obs) {
            rainPerDay.merge(o.getObservedAt().atZone(tz).toLocalDate(), o.getRainfallMm(), BigDecimal::max);
        }
        BigDecimal rain = rainPerDay.values().stream().reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal avgTemp = mean(obs.stream().map(WeatherObservation::getTemperatureC).toList());
        BigDecimal avgHum = mean(obs.stream().map(WeatherObservation::getHumidityPct).toList());

        WeeklyReport report = reports.save(new WeeklyReport(farmId, weekStart, weekStart.plusDays(6), total,
                evs.size(), eStops, alerts, recos, rain.setScale(2, RoundingMode.HALF_UP), avgTemp, avgHum));

        for (Zone z : zones.findByFarmId(farmId)) {
            List<IrrigationEvent> zoneEvents = evs.stream().filter(e -> e.getZoneId().equals(z.getId())).toList();
            List<BigDecimal> moisture = readings.findByZoneIdAndRecordedAtBetween(z.getId(), from, to).stream()
                    .filter(r -> r.getStatus() == SensorReading.Status.OK && r.getSoilMoisturePct() != null)
                    .map(SensorReading::getSoilMoisturePct).toList();
            reportZones.save(new WeeklyReportZone(report.getId(), z.getId(), z.getName(), z.getCrop(),
                    zoneEvents.stream().map(IrrigationEvent::getWaterDeliveredLitres)
                            .reduce(BigDecimal.ZERO, BigDecimal::add).setScale(2, RoundingMode.HALF_UP),
                    zoneEvents.size(), mean(moisture),
                    moisture.stream().min(Comparator.naturalOrder()).orElse(null),
                    moisture.stream().max(Comparator.naturalOrder()).orElse(null)));
        }
        notifications.alert(farmId, Type.WEEKLY_REPORT_READY, Severity.INFO, "Weekly statistics ready",
                "Statistics for " + weekStart + " to " + weekStart.plusDays(6) + " are ready for the report.");
        return report;
    }

    @Transactional
    public WeeklyReportResponse generateOnDemand(Long ownerId, Long farmId, LocalDate weekStart) {
        guard.requireFarm(ownerId, farmId);
        LocalDate monday = (weekStart == null ? LocalDate.now(tz).minusWeeks(1) : weekStart)
                .with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
        return toResponse(generate(farmId, monday));
    }

    public List<WeeklyReportResponse> list(Long ownerId, Long farmId) {
        guard.requireFarm(ownerId, farmId);
        return reports.findByFarmIdOrderByWeekStartDesc(farmId).stream().map(this::toResponse).toList();
    }

    public WeeklyReportResponse latest(Long ownerId, Long farmId) {
        guard.requireFarm(ownerId, farmId);
        return reports.findFirstByFarmIdOrderByWeekStartDesc(farmId).map(this::toResponse)
                .orElseThrow(() -> new ResourceNotFoundException("No weekly report yet"));
    }

    public WeeklyReportResponse get(Long ownerId, Long farmId, Long id) {
        guard.requireFarm(ownerId, farmId);
        return toResponse(find(farmId, id));
    }

    /** Reports of the caller's farms still waiting for a narrative (what the Python service polls). */
    public List<WeeklyReportResponse> pending(Long ownerId) {
        List<Long> farmIds = farms.findByOwnerId(ownerId).stream().map(Farm::getId).toList();
        if (farmIds.isEmpty()) {
            return List.of();
        }
        return reports.findByFarmIdInAndStatusOrderByWeekStartDesc(farmIds, WeeklyReport.Status.STATS_READY)
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public WeeklyReportResponse storeNarrative(Long ownerId, Long farmId, Long id, NarrativeRequest r) {
        guard.requireFarm(ownerId, farmId);
        WeeklyReport report = find(farmId, id);
        if (report.getStatus() == WeeklyReport.Status.REPORT_GENERATED) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Narrative already stored for this report");
        }
        report.storeNarrative(r.narrative(), r.language());
        return toResponse(reports.save(report));
    }

    private WeeklyReport find(Long farmId, Long id) {
        return reports.findByIdAndFarmId(id, farmId).orElseThrow(() -> new ResourceNotFoundException("Report not found"));
    }

    private WeeklyReportResponse toResponse(WeeklyReport r) {
        Farm farm = farms.findById(r.getFarmId()).orElseThrow(() -> new ResourceNotFoundException("Farm not found"));
        String lang = users.findById(farm.getOwnerId()).map(User::getPreferredLanguage).orElse("en");
        List<ZoneStats> zs = reportZones.findByReportId(r.getId()).stream().map(ZoneStats::from).toList();
        return new WeeklyReportResponse(r.getId(), r.getFarmId(), farm.getName(), r.getWeekStart(), r.getWeekEnd(),
                lang, r.getStatus(), r.getTotalWaterLitres(), r.getIrrigationEvents(), r.getEmergencyStops(),
                r.getAlertsRaised(), r.getRecommendationsMade(), r.getTotalRainfallMm(), r.getAvgTemperatureC(),
                r.getAvgHumidityPct(), zs, r.getNarrative(), r.getNarrativeLanguage(), r.getCreatedAt(),
                r.getNarrativeAt());
    }

    private static BigDecimal mean(List<BigDecimal> values) {
        if (values.isEmpty()) {
            return null;
        }
        return values.stream().reduce(BigDecimal.ZERO, BigDecimal::add)
                .divide(BigDecimal.valueOf(values.size()), 2, RoundingMode.HALF_UP);
    }
}
