package com.smartirrigation.control.service;

import com.smartirrigation.allocation.WaterAllocationService;
import com.smartirrigation.allocation.WaterAllocator;
import com.smartirrigation.calculation.ZoneCalculation;
import com.smartirrigation.control.entity.ControlMode;
import com.smartirrigation.control.entity.FarmControlState;
import com.smartirrigation.control.repository.FarmControlStateRepository;
import com.smartirrigation.control.service.IrrigationControlService.StartCommand;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.history.entity.IrrigationEvent;
import com.smartirrigation.history.entity.RecommendationRecord;
import com.smartirrigation.history.repository.IrrigationEventRepository;
import com.smartirrigation.history.repository.RecommendationRecordRepository;
import com.smartirrigation.notification.entity.Notification.Severity;
import com.smartirrigation.notification.entity.Notification.Type;
import com.smartirrigation.notification.service.NotificationService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

/**
 * ASSISTED: creates PENDING recommendations + a notification. AUTONOMOUS: submits the run to the control
 * layer, which re-checks sensors, controllers, limits and duplicates. Deliberately not @Transactional so
 * one failing zone cannot roll back the others.
 */
@Service
public class ControlAutomationService {

    private static final Logger log = LoggerFactory.getLogger(ControlAutomationService.class);

    private final FarmControlStateRepository states;
    private final FarmRepository farms;
    private final WaterAllocationService allocation;
    private final IrrigationControlService control;
    private final RecommendationRecordRepository records;
    private final IrrigationEventRepository events;
    private final NotificationService notifications;

    public ControlAutomationService(FarmControlStateRepository states, FarmRepository farms,
                                    WaterAllocationService allocation, IrrigationControlService control,
                                    RecommendationRecordRepository records, IrrigationEventRepository events,
                                    NotificationService notifications) {
        this.states = states;
        this.farms = farms;
        this.allocation = allocation;
        this.control = control;
        this.records = records;
        this.events = events;
        this.notifications = notifications;
    }

    public void run() {
        for (FarmControlState st : states.findByModeInAndEmergencyStoppedFalse(
                List.of(ControlMode.ASSISTED, ControlMode.AUTONOMOUS))) {
            try {
                runFarm(st);
            } catch (Exception e) {
                log.error("Automation failed for farm {}", st.getFarmId(), e);
            }
        }
    }

    void runFarm(FarmControlState st) {
        Farm farm = farms.findById(st.getFarmId()).orElse(null);
        if (farm == null) {
            return;
        }
        WaterAllocationService.Plan plan = allocation.plan(farm.getId(), null);
        for (ZoneCalculation c : plan.zoneCalculations()) {
            if (c.status() == ZoneCalculation.Status.SENSOR_UNAVAILABLE && st.getMode() == ControlMode.AUTONOMOUS) {
                notifications.alert(farm.getId(), Type.SENSOR_UNAVAILABLE, Severity.WARNING,
                        "Autonomous irrigation skipped for " + c.zoneName(),
                        "No recent valid sensor reading for this zone, so no action was taken.");
            }
        }
        if (plan.allocation().totalUnmetLitres().signum() > 0) {
            notifications.alert(farm.getId(), Type.LOW_WATER, Severity.WARNING, "Water supply below demand",
                    "Demand exceeds available water by " + plan.allocation().totalUnmetLitres() + " L.");
        }
        for (WaterAllocator.Allocation a : plan.allocation().allocations()) {
            if (a.allocatedLitres().signum() <= 0) {
                continue;
            }
            boolean pending = records.existsByZoneIdAndStatusAndCreatedAtAfter(a.zoneId(),
                    RecommendationRecord.Status.PENDING, Instant.now().minus(Duration.ofHours(6)));
            if (pending || events.existsByZoneIdAndStatus(a.zoneId(), IrrigationEvent.Status.RUNNING)) {
                continue;
            }
            RecommendationRecord rec = records.save(new RecommendationRecord(farm.getId(), a.zoneId(), a.priority(),
                    a.demandLitres(), a.allocatedLitres(), RecommendationRecord.Origin.ENGINE,
                    "Calculated from sensors and weather (" + a.status() + ")"));
            if (st.getMode() == ControlMode.ASSISTED) {
                notifications.alert(farm.getId(), Type.RECOMMENDATION_PENDING, Severity.INFO,
                        "Irrigation recommended for " + a.zoneName(),
                        "Approve " + a.allocatedLitres() + " L (priority " + a.priority() + ") to start.");
                continue;
            }
            try {
                IrrigationEvent e = control.startIrrigation(new StartCommand(farm.getOwnerId(), farm.getId(),
                        a.zoneId(), IrrigationEvent.Source.AUTONOMOUS, a.allocatedLitres(), false));
                rec.decide(RecommendationRecord.Status.EXECUTED, "Started automatically", e.getId());
            } catch (ResponseStatusException ex) {
                rec.decide(RecommendationRecord.Status.BLOCKED, ex.getReason(), null);
                notifications.alert(farm.getId(), Type.IRRIGATION_BLOCKED, Severity.WARNING,
                        "Autonomous irrigation blocked for " + a.zoneName(), String.valueOf(ex.getReason()));
            }
            records.save(rec);
        }
    }
}
