package com.smartirrigation.calculation;

import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

class IrrigationCalculatorTest {

    private static BigDecimal b(String s) {
        return new BigDecimal(s);
    }

    private static IrrigationInput input(String et0, String kc, String rain, String theta, String flow) {
        return new IrrigationInput(b(et0), b(kc), b(rain), b(theta), b("0.25"), b("0.12"), b("0.6"), b("0.4"),
                b("0.9"), b("500"), flow == null ? null : b(flow));
    }

    @Test
    void dryTomatoZoneNeedsWater() {
        IrrigationResult r = IrrigationCalculator.calculate(input("6", "1.15", "0", "0.17", "100"));
        assertEquals(b("6.90"), r.etcMm());                       // ETc = ET0 x Kc
        assertEquals(b("78.00"), r.totalAvailableWaterMm());       // 1000 x (0.25-0.12) x 0.6
        assertEquals(b("48.00"), r.currentDepletionMm());
        assertTrue(r.irrigationNeeded());
        assertEquals(b("61.00"), r.grossIrrigationMm());           // 54.9 / 0.9
        assertEquals(b("30.500"), r.volumeM3());                   // 61 mm x 500 m2 / 1000
        assertEquals(b("30500.00"), r.volumeLitres());
        assertEquals(b("305.0"), r.estimatedDurationMinutes());
        assertEquals(Priority.HIGH, r.priority());
    }

    @Test
    void wetSoilWithRainNeverGivesNegativeRequirement() {
        IrrigationResult r = IrrigationCalculator.calculate(input("3", "1.0", "30", "0.25", null));
        assertFalse(r.irrigationNeeded());
        assertEquals(0, r.netIrrigationMm().signum());
        assertEquals(0, r.volumeLitres().signum());
        assertNull(r.estimatedDurationMinutes());
    }

    @Test
    void effectiveRainfallRule() {
        assertEquals(0, IrrigationCalculator.effectiveRainfall(b("4")).signum());
        assertEquals(0, b("8.0").compareTo(IrrigationCalculator.effectiveRainfall(b("15"))));
    }

    @Test
    void invalidInputIsRejected() {
        IrrigationInput bad = new IrrigationInput(b("3"), b("1"), b("0"), b("0.2"), b("0.10"), b("0.12"),
                b("0.6"), b("0.4"), b("0.9"), b("500"), null);
        assertThrows(IllegalArgumentException.class, () -> IrrigationCalculator.calculate(bad));
    }
}
