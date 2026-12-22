package com.smartirrigation.calculation;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

/**
 * Deterministic FAO-56 style daily soil-water balance. No Spring, no I/O, no ML.
 *
 * ETc            = ET0 x Kc
 * Pe             = 0 if P <= 5 mm, else 0.8 x (P - 5)   (daily rule, never above P)
 * TAW (mm)       = 1000 x (FC - PWP) x rootDepth
 * RAW (mm)       = p x TAW
 * Dr (mm)        = 1000 x (FC - theta) x rootDepth, clamped to [0, TAW]
 * projected Dr   = clamp(Dr + ETc - Pe, 0, TAW)
 * net            = projected Dr if projected Dr >= RAW, else 0
 * gross          = net / efficiency
 * volume (m3)    = gross (mm) x area (m2) / 1000        litres = m3 x 1000
 */
public final class IrrigationCalculator {

    private static final MathContext MC = new MathContext(12, RoundingMode.HALF_UP);
    private static final BigDecimal THOUSAND = BigDecimal.valueOf(1000);
    private static final BigDecimal RAIN_THRESHOLD_MM = BigDecimal.valueOf(5);
    private static final BigDecimal RAIN_FACTOR = new BigDecimal("0.8");

    private IrrigationCalculator() {
    }

    public static IrrigationResult calculate(IrrigationInput in) {
        validate(in);

        BigDecimal etc = in.et0Mm().multiply(in.kc(), MC);
        BigDecimal pe = effectiveRainfall(in.rainfallMm());

        BigDecimal taw = THOUSAND.multiply(in.fieldCapacity().subtract(in.wiltingPoint()), MC)
                .multiply(in.rootDepthM(), MC);
        BigDecimal raw = in.allowableDepletion().multiply(taw, MC);
        BigDecimal dr = clamp(THOUSAND.multiply(in.fieldCapacity().subtract(in.soilMoisture()), MC)
                .multiply(in.rootDepthM(), MC), BigDecimal.ZERO, taw);
        BigDecimal projected = clamp(dr.add(etc).subtract(pe), BigDecimal.ZERO, taw);

        boolean needed = projected.compareTo(raw) >= 0 && projected.signum() > 0;
        BigDecimal net = needed ? projected : BigDecimal.ZERO;
        BigDecimal gross = net.divide(in.irrigationEfficiency(), MC);
        BigDecimal volumeM3 = gross.multiply(in.areaM2(), MC).divide(THOUSAND, MC);
        BigDecimal litres = volumeM3.multiply(THOUSAND, MC);

        BigDecimal duration = null;
        if (in.flowRateLpm() != null && in.flowRateLpm().signum() > 0) {
            duration = litres.divide(in.flowRateLpm(), MC);
        }

        return new IrrigationResult(r2(etc), r2(pe), r2(taw), r2(raw), r2(dr), r2(projected), needed,
                r2(net), r2(gross), r3(volumeM3), r2(litres), duration == null ? null : r1(duration),
                priority(needed, projected, taw, in.allowableDepletion()));
    }

    public static BigDecimal effectiveRainfall(BigDecimal rainfallMm) {
        if (rainfallMm == null || rainfallMm.compareTo(RAIN_THRESHOLD_MM) <= 0) {
            return BigDecimal.ZERO;
        }
        BigDecimal pe = rainfallMm.subtract(RAIN_THRESHOLD_MM).multiply(RAIN_FACTOR, MC);
        return pe.min(rainfallMm);
    }

    /** Blaney-Criddle style fallback when a weather record has no ET0: p x (0.46 T + 8), p = 0.27. */
    public static BigDecimal estimateEt0(BigDecimal meanTempC) {
        BigDecimal et0 = new BigDecimal("0.27").multiply(
                new BigDecimal("0.46").multiply(meanTempC, MC).add(BigDecimal.valueOf(8)), MC);
        return r2(et0.max(BigDecimal.ZERO));
    }

    private static Priority priority(boolean needed, BigDecimal projected, BigDecimal taw, BigDecimal p) {
        if (!needed || taw.signum() == 0) {
            return Priority.LOW;
        }
        BigDecimal ratio = projected.divide(taw, MC);
        BigDecimal highAt = p.add(new BigDecimal("0.2")).max(new BigDecimal("0.6"));
        return ratio.compareTo(highAt) >= 0 ? Priority.HIGH : Priority.MEDIUM;
    }

    private static void validate(IrrigationInput in) {
        require(in.et0Mm() != null && in.et0Mm().signum() >= 0, "ET0 must be zero or positive");
        require(in.kc() != null && in.kc().signum() > 0, "Kc must be positive");
        require(in.rainfallMm() != null && in.rainfallMm().signum() >= 0, "Rainfall cannot be negative");
        require(in.fieldCapacity() != null && in.wiltingPoint() != null
                && in.fieldCapacity().compareTo(in.wiltingPoint()) > 0,
                "Field capacity must be greater than wilting point");
        require(in.soilMoisture() != null && in.soilMoisture().signum() >= 0
                && in.soilMoisture().compareTo(BigDecimal.ONE) <= 0, "Soil moisture must be between 0 and 1");
        require(in.rootDepthM() != null && in.rootDepthM().signum() > 0, "Root depth must be positive");
        require(in.allowableDepletion() != null && in.allowableDepletion().signum() > 0
                && in.allowableDepletion().compareTo(BigDecimal.ONE) <= 0,
                "Allowable depletion must be in (0, 1]");
        require(in.irrigationEfficiency() != null && in.irrigationEfficiency().signum() > 0
                && in.irrigationEfficiency().compareTo(BigDecimal.ONE) <= 0,
                "Irrigation efficiency must be in (0, 1]");
        require(in.areaM2() != null && in.areaM2().signum() > 0, "Area must be positive");
    }

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new IllegalArgumentException(message);
        }
    }

    private static BigDecimal clamp(BigDecimal v, BigDecimal lo, BigDecimal hi) {
        return v.max(lo).min(hi);
    }

    private static BigDecimal r1(BigDecimal v) { return v.setScale(1, RoundingMode.HALF_UP); }
    private static BigDecimal r2(BigDecimal v) { return v.setScale(2, RoundingMode.HALF_UP); }
    private static BigDecimal r3(BigDecimal v) { return v.setScale(3, RoundingMode.HALF_UP); }
}
