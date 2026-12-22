package com.smartirrigation.schedule.service;

import com.smartirrigation.control.service.IrrigationControlService;
import com.smartirrigation.control.service.IrrigationControlService.StartCommand;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.history.entity.IrrigationEvent;
import com.smartirrigation.notification.entity.Notification.Severity;
import com.smartirrigation.notification.entity.Notification.Type;
import com.smartirrigation.notification.service.NotificationService;
import com.smartirrigation.report.service.WeeklyReportService;
import com.smartirrigation.schedule.entity.IrrigationSchedule;
import com.smartirrigation.schedule.repository.IrrigationScheduleRepository;
import com.smartirrigation.sensor.entity.Sensor;
import com.smartirrigation.sensor.service.SensorService;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;

/** Spring Scheduler jobs. Each job catches its own errors so one failure never stops the others. */
@Component
public class ScheduledJobs {

    private static final Logger log = LoggerFactory.getLogger(ScheduledJobs.class);
    private static final Duration LATE_LIMIT = Duration.ofMinutes(30);

    private final IrrigationScheduleRepository schedules;
    private final FarmRepository farms;
    private final ZoneRepository zones;
    private final IrrigationControlService control;
    private final NotificationService notifications;
    private final SensorService sensors;
    private final WeeklyReportService reports;
    private final ZoneId tz;

    public ScheduledJobs(IrrigationScheduleRepository schedules, FarmRepository farms, ZoneRepository zones,
                         IrrigationControlService control, NotificationService notifications,
                         SensorService sensors, WeeklyReportService reports,
                         @Value("${app.timezone:Asia/Kolkata}") String timezone) {
        this.schedules = schedules;
        this.farms = farms;
        this.zones = zones;
        this.control = control;
        this.notifications = notifications;
        this.sensors = sensors;
        this.reports = reports;
        this.tz = ZoneId.of(timezone);
    }

    /** Starts scheduled irrigation through the same safety layer as every other command. */
    @Scheduled(fixedDelayString = "${app.scheduler.schedule-check-ms:60000}")
    public void runDueSchedules() {
        try {
            LocalDateTime now = LocalDateTime.now(tz);
            LocalDate today = now.toLocalDate();
            for (IrrigationSchedule s : schedules.findByEnabledTrue()) {
                if (!s.days().contains(now.getDayOfWeek()) || today.equals(s.getLastRunDate())
                        || now.toLocalTime().isBefore(s.getStartTime())) {
                    continue;
                }
                s.markRan(today); // once per day, whatever the outcome
                schedules.save(s);
                if (Duration.between(today.atTime(s.getStartTime()), now).compareTo(LATE_LIMIT) > 0) {
                    fail(s, "The server was not running at the scheduled time; the run was skipped");
                    continue;
                }
                try {
                    var farm = farms.findById(s.getFarmId()).orElse(null);
                    if (farm == null) {
                        continue;
                    }
                    control.startIrrigation(new StartCommand(farm.getOwnerId(), s.getFarmId(), s.getZoneId(),
                            IrrigationEvent.Source.SCHEDULE, s.getTargetVolumeLitres(), false));
                } catch (ResponseStatusException ex) {
                    fail(s, String.valueOf(ex.getReason()));
                }
            }
        } catch (Exception e) {
            log.error("Schedule runner failed", e);
        }
    }

    @Scheduled(fixedDelayString = "${app.scheduler.sensor-health-ms:300000}")
    public void checkSensorHealth() {
        try {
            for (Sensor s : sensors.markStaleSensorsOffline()) {
                zones.findById(s.getZoneId()).ifPresent(z -> notifications.alert(z.getFarmId(), Type.SENSOR_OFFLINE,
                        Severity.WARNING, "Sensor " + s.getSensorId() + " is offline",
                        "No data from " + z.getName() + " recently. Autonomous irrigation is paused for this zone."));
            }
        } catch (Exception e) {
            log.error("Sensor health check failed", e);
        }
    }

    @Scheduled(cron = "${app.scheduler.weekly-report-cron:0 0 6 * * MON}", zone = "${app.timezone:Asia/Kolkata}")
    public void weeklyStatistics() {
        try {
            reports.generateForAllFarms();
        } catch (Exception e) {
            log.error("Weekly statistics job failed", e);
        }
    }

    private void fail(IrrigationSchedule s, String reason) {
        notifications.alert(s.getFarmId(), Type.SCHEDULE_FAILED, Severity.WARNING,
                "Scheduled irrigation did not run (zone " + s.getZoneId() + ")", reason);
    }
}
