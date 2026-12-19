package com.smartirrigation.sensor.service;

import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.sensor.dto.SensorDtos.*;
import com.smartirrigation.sensor.entity.Sensor;
import com.smartirrigation.sensor.entity.SensorReading;
import com.smartirrigation.sensor.repository.SensorReadingRepository;
import com.smartirrigation.sensor.repository.SensorRepository;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

@Service
public class SensorService {

    private final SensorRepository sensors;
    private final SensorReadingRepository readings;
    private final ZoneRepository zones;
    private final OwnershipGuard guard;
    private final SensorDataSource simulated;
    private final Duration staleAfter;

    public SensorService(SensorRepository sensors, SensorReadingRepository readings, ZoneRepository zones,
                         OwnershipGuard guard, SensorDataSource simulated,
                         @Value("${app.sensor.stale-minutes:30}") long staleMinutes) {
        this.sensors = sensors;
        this.readings = readings;
        this.zones = zones;
        this.guard = guard;
        this.simulated = simulated;
        this.staleAfter = Duration.ofMinutes(staleMinutes);
    }

    @Transactional
    public SensorResponse register(Long ownerId, Long farmId, Long zoneId, SensorRequest request) {
        guard.requireZone(ownerId, farmId, zoneId);
        if (sensors.findBySensorId(request.sensorId()).isPresent()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Sensor id already registered");
        }
        Sensor.Source source = request.source() == null ? Sensor.Source.ESP32 : request.source();
        return toResponse(sensors.save(new Sensor(request.sensorId(), zoneId, source)));
    }

    public List<SensorResponse> list(Long ownerId, Long farmId, Long zoneId) {
        guard.requireZone(ownerId, farmId, zoneId);
        return sensors.findByZoneId(zoneId).stream().map(this::toResponse).toList();
    }

    @Transactional
    public ReadingResponse save(Long ownerId, Long farmId, Long zoneId, ReadingRequest request) {
        guard.requireZone(ownerId, farmId, zoneId);
        return ReadingResponse.from(ingest(zoneId, request));
    }

    /** Entry point for any data source (REST today, MQTT/ESP32 later). No ownership check: callers do that. */
    @Transactional
    public SensorReading ingest(Long zoneId, ReadingRequest request) {
        Sensor sensor = sensors.findBySensorId(request.sensorId())
                .filter(s -> s.getZoneId().equals(zoneId))
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Sensor " + request.sensorId() + " is not registered for this zone"));
        Instant at = request.recordedAt() == null ? Instant.now() : request.recordedAt();
        if (at.isAfter(Instant.now().plusSeconds(300))) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "recordedAt is in the future");
        }
        SensorReading.Status status = request.status() == null ? SensorReading.Status.OK : request.status();
        SensorReading saved = readings.save(new SensorReading(sensor.getSensorId(), zoneId,
                request.soilMoisturePct(), request.soilTemperatureC(), request.airTemperatureC(),
                request.humidityPct(), status, at));
        sensor.markSeen(at, status == SensorReading.Status.OK ? Sensor.Status.ONLINE : Sensor.Status.FAULT);
        sensors.save(sensor);
        return saved;
    }

    public Optional<ReadingResponse> latest(Long ownerId, Long farmId, Long zoneId) {
        guard.requireZone(ownerId, farmId, zoneId);
        return readings.findFirstByZoneIdOrderByRecordedAtDesc(zoneId).map(ReadingResponse::from);
    }

    public List<ReadingResponse> history(Long ownerId, Long farmId, Long zoneId, Instant from, Instant to, int limit) {
        guard.requireZone(ownerId, farmId, zoneId);
        Instant end = to == null ? Instant.now() : to;
        Instant start = from == null ? end.minus(Duration.ofDays(1)) : from;
        int size = Math.max(1, Math.min(limit, 1000));
        return readings.findByZoneIdAndRecordedAtBetweenOrderByRecordedAtDesc(zoneId, start, end,
                PageRequest.of(0, size)).stream().map(ReadingResponse::from).toList();
    }

    /** Zone-wise view of the whole farm: latest reading + connectivity per zone. */
    public List<ZoneHealth> farmOverview(Long ownerId, Long farmId) {
        guard.requireFarm(ownerId, farmId);
        List<ZoneHealth> out = new ArrayList<>();
        for (Zone z : zones.findByFarmId(farmId)) {
            List<Sensor> zoneSensors = sensors.findByZoneId(z.getId());
            int online = (int) zoneSensors.stream().filter(s -> effective(s) == Sensor.Status.ONLINE).count();
            Optional<SensorReading> latest = readings.findFirstByZoneIdOrderByRecordedAtDesc(z.getId());
            out.add(new ZoneHealth(z.getId(), z.getName(), zoneSensors.size(), online,
                    latest.map(ReadingResponse::from).orElse(null), latestFresh(z.getId()).isPresent()));
        }
        return out;
    }

    /** Demo helper: creates SIM-<zoneId> if needed and stores one simulated reading. */
    @Transactional
    public ReadingResponse simulate(Long ownerId, Long farmId, Long zoneId) {
        guard.requireZone(ownerId, farmId, zoneId);
        String id = "SIM-" + zoneId;
        if (sensors.findBySensorId(id).isEmpty()) {
            sensors.save(new Sensor(id, zoneId, Sensor.Source.SIMULATED));
        }
        BigDecimal previous = readings.findFirstByZoneIdOrderByRecordedAtDesc(zoneId)
                .map(SensorReading::getSoilMoisturePct).orElse(null);
        SensorDataSource.Sample s = simulated.sample(zoneId, previous);
        return ReadingResponse.from(ingest(zoneId, new ReadingRequest(id, s.soilMoisturePct(),
                s.soilTemperatureC(), s.airTemperatureC(), s.humidityPct(), SensorReading.Status.OK, null)));
    }

    /** The latest reading that is recent AND from a healthy sensor; empty means "treat as no data". */
    public Optional<SensorReading> latestFresh(Long zoneId) {
        return readings.findFirstByZoneIdOrderByRecordedAtDesc(zoneId)
                .filter(r -> r.getStatus() == SensorReading.Status.OK)
                .filter(r -> r.getSoilMoisturePct() != null)
                .filter(r -> r.getRecordedAt().isAfter(Instant.now().minus(staleAfter)));
    }

    /** Called by the health job: flips silent sensors to OFFLINE and returns the ones that just changed. */
    @Transactional
    public List<Sensor> markStaleSensorsOffline() {
        List<Sensor> changed = new ArrayList<>();
        for (Sensor s : sensors.findByStatus(Sensor.Status.ONLINE)) {
            if (isStale(s)) {
                s.setStatus(Sensor.Status.OFFLINE);
                changed.add(sensors.save(s));
            }
        }
        return changed;
    }

    private SensorResponse toResponse(Sensor s) {
        return new SensorResponse(s.getId(), s.getSensorId(), s.getZoneId(), s.getSource(), effective(s),
                s.getLastSeenAt(), isStale(s));
    }

    private boolean isStale(Sensor s) {
        return s.getLastSeenAt() == null || s.getLastSeenAt().isBefore(Instant.now().minus(staleAfter));
    }

    private Sensor.Status effective(Sensor s) {
        if (s.getStatus() == Sensor.Status.FAULT) {
            return Sensor.Status.FAULT;
        }
        return isStale(s) ? Sensor.Status.OFFLINE : Sensor.Status.ONLINE;
    }
}
