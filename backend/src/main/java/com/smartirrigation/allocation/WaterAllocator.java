package com.smartirrigation.allocation;

import com.smartirrigation.calculation.Priority;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

/**
 * Deterministic priority-based allocation. Higher priority tiers are served in full first;
 * if a tier cannot be fully served, the remaining water is shared proportionally to demand.
 * Amounts are rounded DOWN to 0.01 L so the total allocated can never exceed the supply.
 */
public final class WaterAllocator {

    public enum Status { FULLY_ALLOCATED, PARTIALLY_ALLOCATED, NOT_ALLOCATED, NO_DEMAND }

    public record Demand(Long zoneId, String zoneName, Priority priority, BigDecimal demandLitres) {
    }

    public record Allocation(Long zoneId, String zoneName, Priority priority, BigDecimal demandLitres,
                             BigDecimal allocatedLitres, BigDecimal unmetLitres, Status status) {
    }

    public record Result(BigDecimal totalAvailableLitres, BigDecimal totalDemandLitres,
                         BigDecimal totalAllocatedLitres, BigDecimal totalUnmetLitres,
                         BigDecimal remainingLitres, List<Allocation> allocations) {
    }

    private WaterAllocator() {
    }

    public static Result allocate(BigDecimal totalAvailable, List<Demand> demands) {
        if (totalAvailable == null || totalAvailable.signum() < 0) {
            throw new IllegalArgumentException("Available water cannot be negative");
        }
        BigDecimal supply = totalAvailable.setScale(2, RoundingMode.DOWN);
        BigDecimal remaining = supply;
        Map<Long, BigDecimal> given = new HashMap<>();

        List<Demand> clean = new ArrayList<>();
        for (Demand d : demands) {
            BigDecimal need = d.demandLitres() == null ? BigDecimal.ZERO : d.demandLitres().max(BigDecimal.ZERO);
            clean.add(new Demand(d.zoneId(), d.zoneName(), d.priority(), need.setScale(2, RoundingMode.HALF_UP)));
        }

        for (Priority tier : List.of(Priority.HIGH, Priority.MEDIUM, Priority.LOW)) {
            List<Demand> inTier = clean.stream().filter(d -> d.priority() == tier && d.demandLitres().signum() > 0).toList();
            BigDecimal tierDemand = inTier.stream().map(Demand::demandLitres).reduce(BigDecimal.ZERO, BigDecimal::add);
            if (tierDemand.signum() == 0 || remaining.signum() == 0) {
                continue;
            }
            BigDecimal spent = BigDecimal.ZERO;
            for (Demand d : inTier) {
                BigDecimal share = remaining.compareTo(tierDemand) >= 0
                        ? d.demandLitres()
                        : remaining.multiply(d.demandLitres()).divide(tierDemand, 2, RoundingMode.DOWN);
                share = share.min(d.demandLitres());
                given.put(d.zoneId(), share);
                spent = spent.add(share);
            }
            remaining = remaining.subtract(spent);
        }

        List<Allocation> out = new ArrayList<>();
        BigDecimal totalDemand = BigDecimal.ZERO;
        BigDecimal totalAllocated = BigDecimal.ZERO;
        for (Demand d : clean) {
            BigDecimal a = given.getOrDefault(d.zoneId(), BigDecimal.ZERO).setScale(2, RoundingMode.DOWN);
            BigDecimal unmet = d.demandLitres().subtract(a);
            Status s = d.demandLitres().signum() == 0 ? Status.NO_DEMAND
                    : unmet.signum() == 0 ? Status.FULLY_ALLOCATED
                    : a.signum() == 0 ? Status.NOT_ALLOCATED : Status.PARTIALLY_ALLOCATED;
            out.add(new Allocation(d.zoneId(), d.zoneName(), d.priority(), d.demandLitres(), a, unmet, s));
            totalDemand = totalDemand.add(d.demandLitres());
            totalAllocated = totalAllocated.add(a);
        }
        return new Result(supply, totalDemand, totalAllocated, totalDemand.subtract(totalAllocated),
                supply.subtract(totalAllocated), out);
    }
}
