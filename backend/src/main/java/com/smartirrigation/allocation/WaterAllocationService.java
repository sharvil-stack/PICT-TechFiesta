package com.smartirrigation.allocation;

import com.smartirrigation.calculation.IrrigationCalculationService;
import com.smartirrigation.calculation.ZoneCalculation;
import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.exception.ResourceNotFoundException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.util.List;

@Service
public class WaterAllocationService {

    public record Plan(Long farmId, WaterAllocator.Result allocation, List<ZoneCalculation> zoneCalculations) {
    }

    private final OwnershipGuard guard;
    private final FarmRepository farms;
    private final IrrigationCalculationService calculations;

    public WaterAllocationService(OwnershipGuard guard, FarmRepository farms, IrrigationCalculationService calculations) {
        this.guard = guard;
        this.farms = farms;
        this.calculations = calculations;
    }

    @Transactional
    public Plan plan(Long ownerId, Long farmId, BigDecimal availableOverride) {
        guard.requireFarm(ownerId, farmId);
        return plan(farmId, availableOverride);
    }

    /** Internal entry: the supply defaults to the farm's available water capacity. */
    @Transactional
    public Plan plan(Long farmId, BigDecimal availableOverride) {
        Farm farm = farms.findById(farmId).orElseThrow(() -> new ResourceNotFoundException("Farm not found"));
        BigDecimal supply = availableOverride != null ? availableOverride : farm.getAvailableWaterLitres();
        if (supply == null || supply.signum() < 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "availableLitres must be zero or positive");
        }
        List<ZoneCalculation> calcs = calculations.calculateFarm(farmId);
        List<WaterAllocator.Demand> demands = calcs.stream()
                .filter(c -> c.status() == ZoneCalculation.Status.IRRIGATE)
                .map(c -> new WaterAllocator.Demand(c.zoneId(), c.zoneName(), c.priority(), c.requiredLitres()))
                .toList();
        return new Plan(farmId, WaterAllocator.allocate(supply, demands), calcs);
    }
}
