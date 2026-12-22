package com.smartirrigation.control.dto;

import com.smartirrigation.control.entity.*;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;
import java.time.Instant;

public final class ControlDtos {
    private ControlDtos() {
    }

    public record PumpRequest(
            @NotBlank @Size(max = 50) @Pattern(regexp = "[A-Za-z0-9_.-]+") String pumpId,
            @NotNull @Positive @Digits(integer = 6, fraction = 2) BigDecimal flowRateLpm,
            @NotNull @Positive @Digits(integer = 10, fraction = 2) BigDecimal maxVolumeLitres,
            @NotNull @Min(1) @Max(1440) Integer maxDurationMinutes,
            ControllerStatus controllerStatus) {
    }

    public record PumpResponse(Long id, String pumpId, BigDecimal flowRateLpm, BigDecimal maxVolumeLitres,
                               Integer maxDurationMinutes, Pump.State state, ControllerStatus controllerStatus,
                               Instant onSince) {
        public static PumpResponse from(Pump p) {
            return new PumpResponse(p.getId(), p.getPumpId(), p.getFlowRateLpm(), p.getMaxVolumeLitres(),
                    p.getMaxDurationMinutes(), p.getState(), p.getControllerStatus(), p.getOnSince());
        }
    }

    public record ValveRequest(@NotBlank @Size(max = 50) @Pattern(regexp = "[A-Za-z0-9_.-]+") String valveId,
                               ControllerStatus controllerStatus) {
    }

    public record ValveResponse(Long id, String valveId, Valve.State state, ControllerStatus controllerStatus) {
        public static ValveResponse from(Valve v) {
            return new ValveResponse(v.getId(), v.getValveId(), v.getState(), v.getControllerStatus());
        }
    }

    public record ControllerStatusRequest(@NotNull ControllerStatus controllerStatus) {
    }

    public record ModeRequest(@NotNull ControlMode mode) {
    }

    public record StateResponse(Long farmId, ControlMode mode, boolean emergencyStopped, Instant updatedAt) {
        public static StateResponse from(FarmControlState s) {
            return new StateResponse(s.getFarmId(), s.getMode(), s.isEmergencyStopped(), s.getUpdatedAt());
        }
    }

    public record PumpCommand(@NotNull Pump.State action) {
    }

    public record ValveCommand(@NotNull Valve.State action) {
    }

    /** manualOverride skips only the soil/sensor checks. Volume, duration, duplicate and e-stop limits always apply. */
    public record StartRequest(@NotNull @Positive @Digits(integer = 10, fraction = 2) BigDecimal targetVolumeLitres,
                               boolean manualOverride) {
    }

    public record StopRequest(@Size(max = 200) String reason) {
    }
}
