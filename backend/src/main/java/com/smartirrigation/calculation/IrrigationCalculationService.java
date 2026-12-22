package com.smartirrigation.calculation;

import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.control.entity.Pump;
import com.smartirrigation.control.repository.PumpRepository;
import com.smartirrigation.crop.entity.Crop;
import com.smartirrigation.crop.repository.CropRepository;
import com.smartirrigation.sensor.entity.SensorReading;
import com.smartirrigation.sensor.service.SensorService;
import com.smartirrigation.soil.entity.Soil;
import com.smartirrigation.soil.repository.SoilRepository;
import com.smartirrigation.weather.entity.WeatherObservation;
import com.smartirrigation.weather.service.WeatherService;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

import static com.smartirrigation.calculation.ZoneCalculation.Status;

/** Gathers zone + crop + soil + sensor + weather data and feeds the pure IrrigationCalculator. */
@Service
public class IrrigationCalculationService {

    private final OwnershipGuard guard;
    private final ZoneRepository zones;
    private final CropRepository crops;
    private final SoilRepository soils;
    private final PumpRepository pumps;
    private final SensorService sensors;
    private final WeatherService weather;

    public IrrigationCalculationService(OwnershipGuard guard, ZoneRepository zones, CropRepository crops,
                                        SoilRepository soils, PumpRepository pumps, SensorService sensors,
                                        WeatherService weather) {
        this.guard = guard;
        this.zones = zones;
        this.crops = crops;
        this.soils = soils;
        this.pumps = pumps;
        this.sensors = sensors;
        this.weather = weather;
    }

    @Transactional
    public List<ZoneCalculation> calculateFarm(Long ownerId, Long farmId) {
        guard.requireFarm(ownerId, farmId);
        return calculateFarm(farmId);
    }

    @Transactional
    public ZoneCalculation calculateZone(Long ownerId, Long farmId, Long zoneId) {
        Zone zone = guard.requireZone(ownerId, farmId, zoneId);
        return compute(zone, weather.currentFor(farmId));
    }

    /** Internal entry (automation, reports): the caller has already established access. */
    @Transactional
    public List<ZoneCalculation> calculateFarm(Long farmId) {
        WeatherObservation w = weather.currentFor(farmId);
        return zones.findByFarmId(farmId).stream().map(z -> compute(z, w)).toList();
    }

    ZoneCalculation compute(Zone zone, WeatherObservation w) {
        Optional<Crop> crop = crops.findByNameIgnoreCase(zone.getCrop());
        Optional<Soil> soil = soils.findBySoilTypeIgnoreCase(zone.getSoilType());
        if (zone.getStatus() != Zone.Status.ACTIVE) {
            return empty(zone, Status.ZONE_INACTIVE, "Zone is inactive");
        }
        if (crop.isEmpty() || soil.isEmpty()) {
            return empty(zone, Status.INVALID_CONFIGURATION, "Crop or soil type is not in the catalogue");
        }
        Optional<SensorReading> reading = sensors.latestFresh(zone.getId());
        if (reading.isEmpty()) {
            // Safe response: no number is invented, nothing is recommended.
            return empty(zone, Status.SENSOR_UNAVAILABLE,
                    "No recent valid soil-moisture reading; no irrigation recommended until sensors report");
        }

        BigDecimal kc = kc(crop.get(), zone.getGrowthStage());
        BigDecimal rootDepth = zone.getRootDepthM().min(crop.get().getMaxRootDepthM());
        BigDecimal moisturePct = reading.get().getSoilMoisturePct();
        BigDecimal flow = zone.getPumpId() == null ? null
                : pumps.findByFarmIdAndPumpId(zone.getFarmId(), zone.getPumpId())
                        .map(Pump::getFlowRateLpm).orElse(null);
        try {
            IrrigationResult r = IrrigationCalculator.calculate(new IrrigationInput(w.getEt0Mm(), kc,
                    w.getRainfallMm(), moisturePct.movePointLeft(2), soil.get().getFieldCapacity(),
                    soil.get().getPermanentWiltingPoint(), rootDepth, crop.get().getAllowableDepletion(),
                    zone.getIrrigationEfficiency(), zone.getAreaM2(), flow));
            return new ZoneCalculation(zone.getId(), zone.getName(), zone.getCrop(), zone.getSoilType(),
                    zone.getGrowthStage(), r.irrigationNeeded() ? Status.IRRIGATE : Status.NOT_NEEDED,
                    r.irrigationNeeded() ? "Irrigation required" : "Soil water is above the allowable depletion limit",
                    moisturePct, w.getEt0Mm(), kc, w.getRainfallMm(), flow, r, Instant.now());
        } catch (IllegalArgumentException e) {
            return empty(zone, Status.INVALID_CONFIGURATION, e.getMessage());
        }
    }

    static BigDecimal kc(Crop crop, Zone.GrowthStage stage) {
        return switch (stage) {
            case INITIAL -> crop.getKcInitial();
            case DEVELOPMENT -> crop.getKcDevelopment();
            case MID_SEASON -> crop.getKcMid();
            case LATE_SEASON -> crop.getKcLate();
        };
    }

    private ZoneCalculation empty(Zone zone, Status status, String message) {
        return new ZoneCalculation(zone.getId(), zone.getName(), zone.getCrop(), zone.getSoilType(),
                zone.getGrowthStage(), status, message, null, null, null, null, null, null, Instant.now());
    }
}
