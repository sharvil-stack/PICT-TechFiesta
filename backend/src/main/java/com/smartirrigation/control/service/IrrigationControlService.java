package com.smartirrigation.control.service;

import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.control.dto.ControlDtos.*;
import com.smartirrigation.control.entity.*;
import com.smartirrigation.control.gateway.ActuatorGateway;
import com.smartirrigation.control.repository.FarmControlStateRepository;
import com.smartirrigation.control.repository.PumpRepository;
import com.smartirrigation.control.repository.ValveRepository;
import com.smartirrigation.history.entity.IrrigationEvent;
import com.smartirrigation.history.entity.IrrigationEvent.Source;
import com.smartirrigation.history.entity.IrrigationEvent.Status;
import com.smartirrigation.history.repository.IrrigationEventRepository;
import com.smartirrigation.notification.entity.Notification.Severity;
import com.smartirrigation.notification.entity.Notification.Type;
import com.smartirrigation.notification.service.NotificationService;
import com.smartirrigation.sensor.entity.SensorReading;
import com.smartirrigation.sensor.service.SensorService;
import com.smartirrigation.soil.entity.Soil;
import com.smartirrigation.soil.repository.SoilRepository;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

/**
 * THE control and safety layer. Every physical action (manual, scheduled, recommended, autonomous, AI-suggested)
 * must enter through startIrrigation / stopIrrigation / the device commands below. The actuator gateway is
 * never called from anywhere else.
 */
@Service
public class IrrigationControlService {

    private static final Logger log = LoggerFactory.getLogger(IrrigationControlService.class);

    public record StartCommand(Long actorId, Long farmId, Long zoneId, Source source,
                               BigDecimal targetLitres, boolean override) {
    }

    private final OwnershipGuard guard;
    private final ZoneRepository zones;
    private final PumpRepository pumps;
    private final ValveRepository valves;
    private final FarmControlStateRepository states;
    private final IrrigationEventRepository events;
    private final SoilRepository soils;
    private final SensorService sensors;
    private final ActuatorGateway gateway;
    private final NotificationService notifications;
    private final double simulationSpeed;

    public IrrigationControlService(OwnershipGuard guard, ZoneRepository zones, PumpRepository pumps,
                                    ValveRepository valves, FarmControlStateRepository states,
                                    IrrigationEventRepository events, SoilRepository soils, SensorService sensors,
                                    ActuatorGateway gateway, NotificationService notifications,
                                    @Value("${app.control.simulation-speed:1}") double simulationSpeed) {
        this.guard = guard;
        this.zones = zones;
        this.pumps = pumps;
        this.valves = valves;
        this.states = states;
        this.events = events;
        this.soils = soils;
        this.sensors = sensors;
        this.gateway = gateway;
        this.notifications = notifications;
        this.simulationSpeed = simulationSpeed;
    }

    // ------------------------------------------------------------------ configuration

    @Transactional
    public StateResponse getState(Long actorId, Long farmId) {
        guard.requireFarm(actorId, farmId);
        return StateResponse.from(state(farmId));
    }

    @Transactional
    public StateResponse setMode(Long actorId, Long farmId, ControlMode mode) {
        guard.requireFarm(actorId, farmId);
        FarmControlState st = state(farmId);
        if (st.isEmergencyStopped()) {
            throw conflict("Emergency stop is active; reset it before changing the mode");
        }
        st.setMode(mode);
        return StateResponse.from(states.save(st));
    }

    @Transactional
    public PumpResponse savePump(Long actorId, Long farmId, PumpRequest r) {
        guard.requireFarm(actorId, farmId);
        ControllerStatus cs = r.controllerStatus() == null ? ControllerStatus.ONLINE : r.controllerStatus();
        Pump pump = pumps.findByFarmIdAndPumpId(farmId, r.pumpId()).orElse(null);
        if (pump == null) {
            pump = new Pump(farmId, r.pumpId(), r.flowRateLpm(), r.maxVolumeLitres(), r.maxDurationMinutes(), cs);
        } else {
            if (pump.getState() == Pump.State.ON) {
                throw conflict("Pump is running; stop it before changing its configuration");
            }
            pump.configure(r.flowRateLpm(), r.maxVolumeLitres(), r.maxDurationMinutes(), cs);
        }
        return PumpResponse.from(pumps.save(pump));
    }

    public List<PumpResponse> listPumps(Long actorId, Long farmId) {
        guard.requireFarm(actorId, farmId);
        return pumps.findByFarmId(farmId).stream().map(PumpResponse::from).toList();
    }

    /** Simulates a controller dropping off / recovering (and is where a real heartbeat would land). */
    @Transactional
    public PumpResponse setPumpController(Long actorId, Long farmId, String pumpId, ControllerStatus status) {
        guard.requireFarm(actorId, farmId);
        Pump pump = pump(farmId, pumpId);
        pump.setControllerStatus(status);
        return PumpResponse.from(pumps.save(pump));
    }

    @Transactional
    public ValveResponse saveValve(Long actorId, Long farmId, ValveRequest r) {
        guard.requireFarm(actorId, farmId);
        ControllerStatus cs = r.controllerStatus() == null ? ControllerStatus.ONLINE : r.controllerStatus();
        Valve valve = valves.findByFarmIdAndValveId(farmId, r.valveId()).orElse(null);
        if (valve == null) {
            valve = new Valve(farmId, r.valveId(), cs);
        } else {
            valve.setControllerStatus(cs);
        }
        return ValveResponse.from(valves.save(valve));
    }

    public List<ValveResponse> listValves(Long actorId, Long farmId) {
        guard.requireFarm(actorId, farmId);
        return valves.findByFarmId(farmId).stream().map(ValveResponse::from).toList();
    }

    @Transactional
    public ValveResponse setValveController(Long actorId, Long farmId, String valveId, ControllerStatus status) {
        guard.requireFarm(actorId, farmId);
        Valve valve = valve(farmId, valveId);
        valve.setControllerStatus(status);
        return ValveResponse.from(valves.save(valve));
    }

    // ------------------------------------------------------------------ irrigation start / stop

    @Transactional
    public IrrigationEvent startIrrigation(StartCommand cmd) {
        Zone zone = guard.requireZone(cmd.actorId(), cmd.farmId(), cmd.zoneId()); // permission check
        Long farmId = cmd.farmId();
        FarmControlState st = state(farmId);

        if (st.isEmergencyStopped()) {
            throw conflict("Emergency stop is active; reset it before irrigating");
        }
        if (cmd.source() == Source.AUTONOMOUS && st.getMode() != ControlMode.AUTONOMOUS) {
            throw conflict("Farm is not in AUTONOMOUS mode");
        }
        if (cmd.override() && cmd.source() != Source.MANUAL) {
            throw badRequest("Only a farmer's manual command may use manualOverride");
        }
        if (zone.getStatus() != Zone.Status.ACTIVE) {
            throw conflict("Zone is inactive");
        }
        if (zone.getPumpId() == null || zone.getValveId() == null) {
            throw badRequest("Zone has no pump/valve assigned");
        }
        Pump pump = pumps.lockByFarmIdAndPumpId(farmId, zone.getPumpId())
                .orElseThrow(() -> badRequest("Pump " + zone.getPumpId() + " is not registered for this farm"));
        Valve valve = valves.findByFarmIdAndValveId(farmId, zone.getValveId())
                .orElseThrow(() -> badRequest("Valve " + zone.getValveId() + " is not registered for this farm"));
        if (pump.getControllerStatus() != ControllerStatus.ONLINE
                || valve.getControllerStatus() != ControllerStatus.ONLINE) {
            throw conflict("Pump or valve controller is not ONLINE; irrigation refused");
        }

        // volume / duration limits: never exceeded
        BigDecimal target = cmd.targetLitres();
        if (target == null || target.signum() <= 0) {
            throw badRequest("Target volume must be positive");
        }
        BigDecimal byDuration = pump.getFlowRateLpm().multiply(BigDecimal.valueOf(pump.getMaxDurationMinutes()))
                .setScale(2, RoundingMode.DOWN);
        BigDecimal cap = pump.getMaxVolumeLitres().min(byDuration);
        if (target.compareTo(cap) > 0) {
            if (cmd.source() == Source.MANUAL) {
                throw badRequest("Target " + target + " L exceeds the configured limit of " + cap + " L for pump "
                        + pump.getPumpId() + " (max volume / max duration)");
            }
            target = cap; // system-initiated runs are clamped, never allowed to exceed
        }

        // sensor / soil gate
        if (!cmd.override()) {
            Optional<SensorReading> fresh = sensors.latestFresh(zone.getId());
            if (fresh.isEmpty()) {
                throw conflict("Sensor data unavailable; irrigation refused. A farmer may re-send with "
                        + "manualOverride=true to irrigate without sensor confirmation");
            }
            Soil soil = soils.findBySoilTypeIgnoreCase(zone.getSoilType())
                    .orElseThrow(() -> badRequest("Unknown soil type on zone"));
            BigDecimal fcPct = soil.getFieldCapacity().movePointRight(2);
            if (fresh.get().getSoilMoisturePct().compareTo(fcPct) >= 0) {
                throw conflict("Soil moisture " + fresh.get().getSoilMoisturePct() + "% is already at or above field "
                        + "capacity (" + fcPct.stripTrailingZeros().toPlainString() + "%); irrigation refused");
            }
        }

        // duplicate / conflicting commands
        if (events.existsByZoneIdAndStatus(zone.getId(), Status.RUNNING)) {
            throw conflict("Irrigation is already running in this zone");
        }
        if (events.existsByFarmIdAndPumpIdAndStatus(farmId, pump.getPumpId(), Status.RUNNING)
                || pump.getState() == Pump.State.ON) {
            throw conflict("Pump " + pump.getPumpId() + " is already in use");
        }

        // actuate: valve first, then pump; roll back if the pump does not acknowledge
        if (!gateway.setValve(valve, Valve.State.OPEN)) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Valve controller did not acknowledge");
        }
        valve.setState(Valve.State.OPEN);
        if (!gateway.setPump(pump, Pump.State.ON)) {
            gateway.setValve(valve, Valve.State.CLOSED);
            valve.setState(Valve.State.CLOSED);
            valves.save(valve);
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Pump controller did not acknowledge");
        }
        Instant now = Instant.now();
        pump.switchOn(now);
        pumps.save(pump);
        valves.save(valve);

        BigDecimal estMinutes = target.divide(pump.getFlowRateLpm(), 1, RoundingMode.UP);
        return events.save(new IrrigationEvent(farmId, zone.getId(), pump.getPumpId(), valve.getValveId(),
                st.getMode(), cmd.source(), target, pump.getMaxDurationMinutes(), estMinutes, pump.getFlowRateLpm(),
                cmd.actorId(), cmd.override(), now));
    }

    @Transactional
    public IrrigationEvent stopIrrigation(Long actorId, Long farmId, Long zoneId, String reason) {
        guard.requireZone(actorId, farmId, zoneId);
        IrrigationEvent e = events.findFirstByZoneIdAndStatus(zoneId, Status.RUNNING)
                .orElseThrow(() -> conflict("No irrigation is running in this zone"));
        finish(e, Status.STOPPED, reason == null || reason.isBlank() ? "Stopped by farmer" : reason);
        return e;
    }

    public List<IrrigationEvent> activeEvents(Long actorId, Long farmId) {
        guard.requireFarm(actorId, farmId);
        return events.findByFarmIdAndStatus(farmId, Status.RUNNING);
    }

    public BigDecimal liveDelivered(IrrigationEvent e) {
        return e.getStatus() == Status.RUNNING ? delivered(e, Instant.now()) : e.getWaterDeliveredLitres();
    }

    // ------------------------------------------------------------------ emergency stop

    @Transactional
    public StateResponse emergencyStop(Long actorId, Long farmId) {
        guard.requireFarm(actorId, farmId);
        FarmControlState st = state(farmId);
        st.setEmergencyStopped(true);
        st.setMode(ControlMode.MANUAL); // autonomy must be re-enabled deliberately after a reset
        states.save(st);
        for (IrrigationEvent e : events.findByFarmIdAndStatus(farmId, Status.RUNNING)) {
            finish(e, Status.EMERGENCY_STOPPED, "Emergency stop");
        }
        for (Pump p : pumps.findByFarmId(farmId)) {
            if (p.getState() == Pump.State.ON) {
                gateway.setPump(p, Pump.State.OFF);
                p.switchOff();
                pumps.save(p);
            }
        }
        for (Valve v : valves.findByFarmId(farmId)) {
            if (v.getState() == Valve.State.OPEN) {
                gateway.setValve(v, Valve.State.CLOSED);
                v.setState(Valve.State.CLOSED);
                valves.save(v);
            }
        }
        notifications.alert(farmId, Type.EMERGENCY_STOP, Severity.CRITICAL, "Emergency stop activated",
                "All pumps were switched off and all valves closed. Reset the emergency stop to resume.");
        return StateResponse.from(st);
    }

    @Transactional
    public StateResponse resetEmergencyStop(Long actorId, Long farmId) {
        guard.requireFarm(actorId, farmId);
        FarmControlState st = state(farmId);
        if (!st.isEmergencyStopped()) {
            throw conflict("Emergency stop is not active");
        }
        st.setEmergencyStopped(false);
        return StateResponse.from(states.save(st));
    }

    // ------------------------------------------------------------------ direct device commands (MANUAL mode)

    @Transactional
    public PumpResponse commandPump(Long actorId, Long farmId, String pumpId, Pump.State action) {
        guard.requireFarm(actorId, farmId);
        FarmControlState st = state(farmId);
        Pump pump = pumps.lockByFarmIdAndPumpId(farmId, pumpId)
                .orElseThrow(() -> badRequest("Pump " + pumpId + " is not registered for this farm"));

        if (action == Pump.State.OFF) {
            if (pump.getState() == Pump.State.OFF) {
                throw conflict("Pump is already OFF");
            }
            for (IrrigationEvent e : events.findByFarmIdAndPumpIdAndStatus(farmId, pumpId, Status.RUNNING)) {
                finish(e, Status.STOPPED, "Pump switched off manually");
            }
            if (pump.getState() == Pump.State.ON) { // no event was running (manual pump run)
                gateway.setPump(pump, Pump.State.OFF);
                pump.switchOff();
            }
            return PumpResponse.from(pumps.save(pump));
        }

        requireDirectControl(st);
        if (pump.getControllerStatus() != ControllerStatus.ONLINE) {
            throw conflict("Pump controller is not ONLINE");
        }
        if (pump.getState() == Pump.State.ON) {
            throw conflict("Pump is already ON");
        }
        boolean valveOpen = connectedValves(farmId, pumpId).stream().anyMatch(v -> v.getState() == Valve.State.OPEN);
        if (!valveOpen) {
            throw conflict("Open a valve connected to this pump first (dry-run / dead-head protection)");
        }
        if (!gateway.setPump(pump, Pump.State.ON)) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Pump controller did not acknowledge");
        }
        pump.switchOn(Instant.now()); // the watchdog in tick() switches it off after maxDurationMinutes
        return PumpResponse.from(pumps.save(pump));
    }

    @Transactional
    public ValveResponse commandValve(Long actorId, Long farmId, String valveId, Valve.State action) {
        guard.requireFarm(actorId, farmId);
        FarmControlState st = state(farmId);
        Valve valve = valve(farmId, valveId);
        if (valve.getState() == action) {
            throw conflict("Valve is already " + action);
        }
        if (action == Valve.State.CLOSED) {
            if (events.existsByFarmIdAndValveIdAndStatus(farmId, valveId, Status.RUNNING)) {
                throw conflict("Valve is in use by a running irrigation; stop the irrigation first");
            }
            for (Zone z : zones.findByFarmId(farmId)) {
                if (valveId.equals(z.getValveId()) && z.getPumpId() != null) {
                    Pump p = pumps.findByFarmIdAndPumpId(farmId, z.getPumpId()).orElse(null);
                    boolean othersOpen = connectedValves(farmId, z.getPumpId()).stream()
                            .anyMatch(v -> !v.getValveId().equals(valveId) && v.getState() == Valve.State.OPEN);
                    if (p != null && p.getState() == Pump.State.ON && !othersOpen) {
                        throw conflict("Switch the pump off before closing its last open valve");
                    }
                }
            }
            gateway.setValve(valve, Valve.State.CLOSED);
            valve.setState(Valve.State.CLOSED);
            return ValveResponse.from(valves.save(valve));
        }
        requireDirectControl(st);
        if (valve.getControllerStatus() != ControllerStatus.ONLINE) {
            throw conflict("Valve controller is not ONLINE");
        }
        if (!gateway.setValve(valve, Valve.State.OPEN)) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Valve controller did not acknowledge");
        }
        valve.setState(Valve.State.OPEN);
        return ValveResponse.from(valves.save(valve));
    }

    // ------------------------------------------------------------------ watchdog / simulation tick

    /** Completes finished runs and enforces limits. Runs even if the API is idle. */
    @Transactional
    public void tick() {
        Instant now = Instant.now();
        for (IrrigationEvent e : events.findByStatus(Status.RUNNING)) {
            Pump pump = pumps.findByFarmIdAndPumpId(e.getFarmId(), e.getPumpId()).orElse(null);
            Valve valve = valves.findByFarmIdAndValveId(e.getFarmId(), e.getValveId()).orElse(null);
            if (state(e.getFarmId()).isEmergencyStopped()) {
                finish(e, Status.EMERGENCY_STOPPED, "Emergency stop");
            } else if (pump == null || valve == null || pump.getControllerStatus() != ControllerStatus.ONLINE
                    || valve.getControllerStatus() != ControllerStatus.ONLINE) {
                finish(e, Status.FAULT_ABORTED, "Pump or valve controller went offline");
            } else if (delivered(e, now).compareTo(e.getTargetVolumeLitres()) >= 0) {
                finish(e, Status.COMPLETED, "Target volume reached");
            } else if (elapsedMinutes(e, now) >= e.getMaxDurationMinutes()) {
                finish(e, Status.TIMED_OUT, "Maximum duration reached");
            }
        }
        for (Pump p : pumps.findByState(Pump.State.ON)) { // manual pump runs with no event
            boolean hasEvent = events.existsByFarmIdAndPumpIdAndStatus(p.getFarmId(), p.getPumpId(), Status.RUNNING);
            if (!hasEvent && p.getOnSince() != null
                    && Duration.between(p.getOnSince(), now).toMinutes() >= p.getMaxDurationMinutes()) {
                gateway.setPump(p, Pump.State.OFF);
                p.switchOff();
                pumps.save(p);
                notifications.alert(p.getFarmId(), Type.PUMP_WATCHDOG, Severity.WARNING,
                        "Pump " + p.getPumpId() + " switched off by safety timer",
                        "The pump reached its maximum run time of " + p.getMaxDurationMinutes() + " minutes.");
            }
        }
    }

    // ------------------------------------------------------------------ helpers

    private void finish(IrrigationEvent e, Status status, String reason) {
        Instant now = Instant.now();
        BigDecimal delivered = delivered(e, now);
        pumps.findByFarmIdAndPumpId(e.getFarmId(), e.getPumpId()).ifPresent(p -> {
            if (!gateway.setPump(p, Pump.State.OFF)) {
                p.setControllerStatus(ControllerStatus.FAULT);
                notifications.alert(e.getFarmId(), Type.IRRIGATION_FAULT, Severity.CRITICAL,
                        "Pump " + p.getPumpId() + " did not confirm OFF",
                        "Check the pump manually. The controller was marked FAULT.");
            }
            p.switchOff();
            pumps.save(p);
        });
        valves.findByFarmIdAndValveId(e.getFarmId(), e.getValveId()).ifPresent(v -> {
            gateway.setValve(v, Valve.State.CLOSED);
            v.setState(Valve.State.CLOSED);
            valves.save(v);
        });
        e.finish(status, delivered, now, reason);
        events.save(e);
        String where = "zone " + e.getZoneId();
        switch (status) {
            case TIMED_OUT -> notifications.alert(e.getFarmId(), Type.IRRIGATION_TIMEOUT, Severity.WARNING,
                    "Irrigation stopped at the time limit (" + where + ")", reason + ". Delivered " + delivered + " L.");
            case FAULT_ABORTED -> notifications.alert(e.getFarmId(), Type.IRRIGATION_FAULT, Severity.CRITICAL,
                    "Irrigation aborted (" + where + ")", reason + ". Delivered " + delivered + " L.");
            default -> log.info("Irrigation event {} finished as {} ({} L)", e.getId(), status, delivered);
        }
    }

    private BigDecimal delivered(IrrigationEvent e, Instant now) {
        BigDecimal v = e.getFlowRateLpm().multiply(BigDecimal.valueOf(elapsedMinutes(e, now)))
                .setScale(2, RoundingMode.DOWN);
        return v.min(e.getTargetVolumeLitres()).max(BigDecimal.ZERO);
    }

    private double elapsedMinutes(IrrigationEvent e, Instant now) {
        return Duration.between(e.getStartedAt(), now).toMillis() / 60000.0 * simulationSpeed;
    }

    private void requireDirectControl(FarmControlState st) {
        if (st.isEmergencyStopped()) {
            throw conflict("Emergency stop is active");
        }
        if (st.getMode() != ControlMode.MANUAL) {
            throw conflict("Direct pump/valve commands are only available in MANUAL mode");
        }
    }

    private List<Valve> connectedValves(Long farmId, String pumpId) {
        return zones.findByFarmId(farmId).stream()
                .filter(z -> pumpId.equals(z.getPumpId()) && z.getValveId() != null)
                .map(z -> valves.findByFarmIdAndValveId(farmId, z.getValveId()).orElse(null))
                .filter(v -> v != null).toList();
    }

    private Pump pump(Long farmId, String pumpId) {
        return pumps.findByFarmIdAndPumpId(farmId, pumpId)
                .orElseThrow(() -> badRequest("Pump " + pumpId + " is not registered for this farm"));
    }

    private Valve valve(Long farmId, String valveId) {
        return valves.findByFarmIdAndValveId(farmId, valveId)
                .orElseThrow(() -> badRequest("Valve " + valveId + " is not registered for this farm"));
    }

    public FarmControlState state(Long farmId) {
        return states.findById(farmId).orElseGet(() -> states.save(new FarmControlState(farmId)));
    }

    private static ResponseStatusException conflict(String m) {
        return new ResponseStatusException(HttpStatus.CONFLICT, m);
    }

    private static ResponseStatusException badRequest(String m) {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, m);
    }
}
