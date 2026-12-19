package com.smartirrigation.allocation;

import com.smartirrigation.calculation.Priority;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class WaterAllocatorTest {

    private static BigDecimal b(String s) {
        return new BigDecimal(s);
    }

    @Test
    void higherPriorityIsServedFirstAndSameTierSharesProportionally() {
        var result = WaterAllocator.allocate(b("1000"), List.of(
                new WaterAllocator.Demand(1L, "A", Priority.HIGH, b("600")),
                new WaterAllocator.Demand(2L, "B", Priority.MEDIUM, b("300")),
                new WaterAllocator.Demand(3L, "C", Priority.MEDIUM, b("300")),
                new WaterAllocator.Demand(4L, "D", Priority.LOW, b("100"))));
        assertEquals(b("600.00"), result.allocations().get(0).allocatedLitres());
        assertEquals(b("200.00"), result.allocations().get(1).allocatedLitres());
        assertEquals(b("200.00"), result.allocations().get(2).allocatedLitres());
        assertEquals(WaterAllocator.Status.NOT_ALLOCATED, result.allocations().get(3).status());
        assertEquals(b("0.00"), result.remainingLitres());
    }

    @Test
    void totalAllocatedNeverExceedsSupply() {
        var result = WaterAllocator.allocate(b("100.01"), List.of(
                new WaterAllocator.Demand(1L, "A", Priority.HIGH, b("33.333")),
                new WaterAllocator.Demand(2L, "B", Priority.HIGH, b("66.667")),
                new WaterAllocator.Demand(3L, "C", Priority.HIGH, b("100"))));
        assertTrue(result.totalAllocatedLitres().compareTo(result.totalAvailableLitres()) <= 0);
        assertTrue(result.remainingLitres().signum() >= 0);
    }

    @Test
    void surplusWaterIsReportedAsRemaining() {
        var result = WaterAllocator.allocate(b("500"),
                List.of(new WaterAllocator.Demand(1L, "A", Priority.LOW, b("120"))));
        assertEquals(WaterAllocator.Status.FULLY_ALLOCATED, result.allocations().get(0).status());
        assertEquals(b("380.00"), result.remainingLitres());
    }
}
