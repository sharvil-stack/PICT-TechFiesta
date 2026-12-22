package com.smartirrigation.control.service;

import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.control.service.IrrigationControlService.StartCommand;
import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.history.dto.HistoryDtos.RecommendationRecordResponse;
import com.smartirrigation.history.dto.HistoryDtos.SubmitRecommendationRequest;
import com.smartirrigation.history.entity.IrrigationEvent;
import com.smartirrigation.history.entity.RecommendationRecord;
import com.smartirrigation.history.entity.RecommendationRecord.Status;
import com.smartirrigation.history.repository.RecommendationRecordRepository;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

/**
 * Recommendations (from the engine OR the Python AI service) are only ever data. Approval hands the
 * request to IrrigationControlService, which applies every safety rule. Nothing here touches hardware.
 */
@Service
public class RecommendationService {

    private static final Duration EXPIRY = Duration.ofHours(6);

    private final RecommendationRecordRepository records;
    private final OwnershipGuard guard;
    private final IrrigationControlService control;

    public RecommendationService(RecommendationRecordRepository records, OwnershipGuard guard,
                                 IrrigationControlService control) {
        this.records = records;
        this.guard = guard;
        this.control = control;
    }

    public List<RecommendationRecordResponse> list(Long ownerId, Long farmId, int limit) {
        guard.requireFarm(ownerId, farmId);
        return records.findByFarmIdOrderByCreatedAtDesc(farmId, PageRequest.of(0, Math.max(1, Math.min(limit, 200))))
                .stream().map(RecommendationRecordResponse::from).toList();
    }

    public RecommendationRecordResponse submit(Long ownerId, Long farmId, SubmitRecommendationRequest r) {
        guard.requireZone(ownerId, farmId, r.zoneId());
        return RecommendationRecordResponse.from(records.save(new RecommendationRecord(farmId, r.zoneId(),
                r.priority(), r.requiredLitres(), r.requiredLitres(), RecommendationRecord.Origin.AI, r.note())));
    }

    /** Not @Transactional on purpose: a BLOCKED outcome must be saved even though the start call fails. */
    public RecommendationRecordResponse approve(Long ownerId, Long farmId, Long id) {
        guard.requireFarm(ownerId, farmId);
        RecommendationRecord rec = find(farmId, id);
        if (rec.getStatus() != Status.PENDING) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Recommendation is already " + rec.getStatus());
        }
        if (rec.getCreatedAt().isBefore(Instant.now().minus(EXPIRY))) {
            rec.decide(Status.EXPIRED, "Older than " + EXPIRY.toHours() + " h; request a new recommendation", null);
            records.save(rec);
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Recommendation expired");
        }
        try {
            IrrigationEvent e = control.startIrrigation(new StartCommand(ownerId, farmId, rec.getZoneId(),
                    IrrigationEvent.Source.RECOMMENDATION, rec.getAllocatedLitres(), false));
            rec.decide(Status.EXECUTED, "Approved by farmer", e.getId());
        } catch (ResponseStatusException ex) {
            rec.decide(Status.BLOCKED, ex.getReason(), null);
            records.save(rec);
            throw ex;
        }
        return RecommendationRecordResponse.from(records.save(rec));
    }

    public RecommendationRecordResponse reject(Long ownerId, Long farmId, Long id) {
        guard.requireFarm(ownerId, farmId);
        RecommendationRecord rec = find(farmId, id);
        if (rec.getStatus() != Status.PENDING) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Recommendation is already " + rec.getStatus());
        }
        rec.decide(Status.REJECTED, "Rejected by farmer", null);
        return RecommendationRecordResponse.from(records.save(rec));
    }

    private RecommendationRecord find(Long farmId, Long id) {
        return records.findByIdAndFarmId(id, farmId)
                .orElseThrow(() -> new ResourceNotFoundException("Recommendation not found"));
    }
}
