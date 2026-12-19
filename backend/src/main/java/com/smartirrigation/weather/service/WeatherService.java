package com.smartirrigation.weather.service;

import com.smartirrigation.calculation.IrrigationCalculator;
import com.smartirrigation.common.OwnershipGuard;
import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.weather.dto.WeatherDtos.*;
import com.smartirrigation.weather.entity.WeatherForecast;
import com.smartirrigation.weather.entity.WeatherObservation;
import com.smartirrigation.weather.repository.WeatherForecastRepository;
import com.smartirrigation.weather.repository.WeatherObservationRepository;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

@Service
public class WeatherService {

    private static final Duration FRESH_FOR = Duration.ofHours(6);

    private final WeatherObservationRepository observations;
    private final WeatherForecastRepository forecasts;
    private final FarmRepository farms;
    private final OwnershipGuard guard;
    private final WeatherProvider provider;

    public WeatherService(WeatherObservationRepository observations, WeatherForecastRepository forecasts,
                          FarmRepository farms, OwnershipGuard guard, WeatherProvider provider) {
        this.observations = observations;
        this.forecasts = forecasts;
        this.farms = farms;
        this.guard = guard;
        this.provider = provider;
    }

    @Transactional
    public ObservationResponse record(Long ownerId, Long farmId, ObservationRequest r) {
        guard.requireFarm(ownerId, farmId);
        var et0 = r.et0Mm() != null ? r.et0Mm() : IrrigationCalculator.estimateEt0(r.temperatureC());
        Instant at = r.observedAt() == null ? Instant.now() : r.observedAt();
        if (at.isAfter(Instant.now().plusSeconds(300))) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "observedAt is in the future");
        }
        return ObservationResponse.from(observations.save(new WeatherObservation(farmId, r.temperatureC(),
                r.humidityPct(), r.rainfallMm(), et0, r.conditions(), "MANUAL", at)));
    }

    public ObservationResponse latest(Long ownerId, Long farmId) {
        guard.requireFarm(ownerId, farmId);
        return observations.findFirstByFarmIdOrderByObservedAtDesc(farmId).map(ObservationResponse::from)
                .orElseThrow(() -> new ResourceNotFoundException("No weather data yet; call POST .../weather/simulate"));
    }

    public List<ObservationResponse> history(Long ownerId, Long farmId, Instant from, Instant to, int limit) {
        guard.requireFarm(ownerId, farmId);
        Instant end = to == null ? Instant.now() : to;
        Instant start = from == null ? end.minus(Duration.ofDays(7)) : from;
        return observations.findByFarmIdAndObservedAtBetweenOrderByObservedAtDesc(farmId, start, end,
                PageRequest.of(0, Math.max(1, Math.min(limit, 1000)))).stream().map(ObservationResponse::from).toList();
    }

    @Transactional
    public List<ForecastResponse> storeForecast(Long ownerId, Long farmId, ForecastRequest request) {
        guard.requireFarm(ownerId, farmId);
        for (ForecastDayRequest d : request.days()) {
            if (d.tempMaxC().compareTo(d.tempMinC()) < 0) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "tempMaxC must be >= tempMinC");
            }
        }
        Instant now = Instant.now();
        forecasts.deleteByFarmId(farmId);
        forecasts.flush();
        return forecasts.saveAll(request.days().stream().map(d -> new WeatherForecast(farmId, d.forecastDate(),
                d.tempMinC(), d.tempMaxC(), d.humidityPct(), d.rainfallMm(), d.rainProbabilityPct(),
                d.conditions(), "MANUAL", now)).toList()).stream().map(ForecastResponse::from).toList();
    }

    public List<ForecastResponse> forecast(Long ownerId, Long farmId) {
        guard.requireFarm(ownerId, farmId);
        return forecastFor(farmId).stream().map(ForecastResponse::from).toList();
    }

    public List<WeatherForecast> forecastFor(Long farmId) {
        return forecasts.findByFarmIdAndForecastDateGreaterThanEqualOrderByForecastDateAsc(farmId, LocalDate.now());
    }

    /** Pulls current weather + 5-day forecast from the configured provider and stores both. */
    @Transactional
    public ObservationResponse simulate(Long ownerId, Long farmId) {
        Farm farm = guard.requireFarm(ownerId, farmId);
        WeatherObservation saved = observations.save(provider.current(farm));
        forecasts.deleteByFarmId(farmId);
        forecasts.flush();
        forecasts.saveAll(provider.forecast(farm, 5));
        return ObservationResponse.from(saved);
    }

    /** For the calculation engine: latest stored observation if recent, else ask the provider and store it. */
    @Transactional
    public WeatherObservation currentFor(Long farmId) {
        Optional<WeatherObservation> latest = observations.findFirstByFarmIdOrderByObservedAtDesc(farmId);
        if (latest.isPresent() && latest.get().getObservedAt().isAfter(Instant.now().minus(FRESH_FOR))) {
            return latest.get();
        }
        Farm farm = farms.findById(farmId).orElseThrow(() -> new ResourceNotFoundException("Farm not found"));
        return observations.save(provider.current(farm));
    }
}
