package com.smartirrigation.history.dto;

import com.smartirrigation.calculation.Priority;
import com.smartirrigation.control.entity.ControlMode;
import com.smartirrigation.history.entity.IrrigationEvent;
import com.smartirrigation.history.entity.RecommendationRecord;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

public final class HistoryDtos {
    private HistoryDtos() {
    }

    public record EventResponse(Long id, Long farmId, Long zoneId, String pumpId, String valveId, ControlMode mode,
                                IrrigationEvent.Source source, IrrigationEvent.Status status,
                                BigDecimal targetVolumeLitres, Integer maxDurationMinutes,
                                BigDecimal estimatedDurationMinutes, BigDecimal waterDeliveredLitres,
                                String pumpStatus, String valveStatus, boolean manualOverride, String stopReason,
                                Instant startedAt, Instant stoppedAt) {
        public static EventResponse from(IrrigationEvent e) {
            return from(e, e.getWaterDeliveredLitres());
        }

        /** For a running event, delivered is the live simulated figure rather than the stored 0. */
        public static EventResponse from(IrrigationEvent e, BigDecimal delivered) {
            return new EventResponse(e.getId(), e.getFarmId(), e.getZoneId(), e.getPumpId(), e.getValveId(),
                    e.getMode(), e.getSource(), e.getStatus(), e.getTargetVolumeLitres(), e.getMaxDurationMinutes(),
                    e.getEstimatedDurationMinutes(), delivered, e.getPumpStatus(), e.getValveStatus(),
                    e.isManualOverride(), e.getStopReason(), e.getStartedAt(), e.getStoppedAt());
        }
    }

    public record RecommendationRecordResponse(Long id, Long farmId, Long zoneId, Priority priority,
                                               BigDecimal requiredLitres, BigDecimal allocatedLitres,
                                               RecommendationRecord.Origin origin,
                                               RecommendationRecord.Status status, String note, Long eventId,
                                               Instant createdAt, Instant decidedAt) {
        public static RecommendationRecordResponse from(RecommendationRecord r) {
            return new RecommendationRecordResponse(r.getId(), r.getFarmId(), r.getZoneId(), r.getPriority(),
                    r.getRequiredLitres(), r.getAllocatedLitres(), r.getOrigin(), r.getStatus(), r.getNote(),
                    r.getEventId(), r.getCreatedAt(), r.getDecidedAt());
        }
    }

    /** Submitted by the Python AI service (or a farmer). Stored as PENDING; never executed directly. */
    public record SubmitRecommendationRequest(@NotNull Long zoneId, @NotNull Priority priority,
                                              @NotNull @Positive BigDecimal requiredLitres,
                                              @Size(max = 300) String note) {
    }

    public record PeriodUsage(String period, BigDecimal litres, int events) {
    }

    public record ZoneUsage(Long zoneId, String zoneName, BigDecimal litres, int events) {
    }

    public record UsageSummary(Long farmId, LocalDate from, LocalDate to, BigDecimal totalLitres,
                               List<PeriodUsage> periods) {
    }
}
