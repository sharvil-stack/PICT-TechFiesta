package com.smartirrigation.control.controller;

import com.smartirrigation.control.dto.ControlDtos.*;
import com.smartirrigation.control.service.IrrigationControlService;
import com.smartirrigation.control.service.IrrigationControlService.StartCommand;
import com.smartirrigation.history.dto.HistoryDtos.EventResponse;
import com.smartirrigation.history.entity.IrrigationEvent;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

/** All physical control is SIMULATED in this prototype (see ActuatorGateway). */
@RestController
@RequestMapping("/api/farms/{farmId}/control")
public class ControlController {

    private final IrrigationControlService control;

    public ControlController(IrrigationControlService control) {
        this.control = control;
    }

    @GetMapping("/state")
    public StateResponse state(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return control.getState(userId(jwt), farmId);
    }

    @PutMapping("/mode")
    public StateResponse mode(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                              @Valid @RequestBody ModeRequest request) {
        return control.setMode(userId(jwt), farmId, request.mode());
    }

    @PostMapping("/emergency-stop")
    public StateResponse emergencyStop(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return control.emergencyStop(userId(jwt), farmId);
    }

    @PostMapping("/emergency-stop/reset")
    public StateResponse reset(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return control.resetEmergencyStop(userId(jwt), farmId);
    }

    // ---- devices
    @PutMapping("/pumps")
    public PumpResponse savePump(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                 @Valid @RequestBody PumpRequest request) {
        return control.savePump(userId(jwt), farmId, request);
    }

    @GetMapping("/pumps")
    public List<PumpResponse> pumps(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return control.listPumps(userId(jwt), farmId);
    }

    @PutMapping("/pumps/{pumpId}/controller")
    public PumpResponse pumpController(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                       @PathVariable String pumpId,
                                       @Valid @RequestBody ControllerStatusRequest request) {
        return control.setPumpController(userId(jwt), farmId, pumpId, request.controllerStatus());
    }

    @PostMapping("/pumps/{pumpId}/command")
    public PumpResponse pumpCommand(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                    @PathVariable String pumpId, @Valid @RequestBody PumpCommand command) {
        return control.commandPump(userId(jwt), farmId, pumpId, command.action());
    }

    @PutMapping("/valves")
    public ValveResponse saveValve(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                   @Valid @RequestBody ValveRequest request) {
        return control.saveValve(userId(jwt), farmId, request);
    }

    @GetMapping("/valves")
    public List<ValveResponse> valves(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return control.listValves(userId(jwt), farmId);
    }

    @PutMapping("/valves/{valveId}/controller")
    public ValveResponse valveController(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                         @PathVariable String valveId,
                                         @Valid @RequestBody ControllerStatusRequest request) {
        return control.setValveController(userId(jwt), farmId, valveId, request.controllerStatus());
    }

    @PostMapping("/valves/{valveId}/command")
    public ValveResponse valveCommand(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                      @PathVariable String valveId, @Valid @RequestBody ValveCommand command) {
        return control.commandValve(userId(jwt), farmId, valveId, command.action());
    }

    // ---- irrigation runs
    @PostMapping("/zones/{zoneId}/irrigation/start")
    @ResponseStatus(HttpStatus.CREATED)
    public EventResponse start(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                               @PathVariable Long zoneId, @Valid @RequestBody StartRequest request) {
        IrrigationEvent e = control.startIrrigation(new StartCommand(userId(jwt), farmId, zoneId,
                IrrigationEvent.Source.MANUAL, request.targetVolumeLitres(), request.manualOverride()));
        return EventResponse.from(e);
    }

    @PostMapping("/zones/{zoneId}/irrigation/stop")
    public EventResponse stop(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                              @PathVariable Long zoneId, @RequestBody(required = false) StopRequest request) {
        return EventResponse.from(control.stopIrrigation(userId(jwt), farmId, zoneId,
                request == null ? null : request.reason()));
    }

    @GetMapping("/events/active")
    public List<EventResponse> active(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return control.activeEvents(userId(jwt), farmId).stream()
                .map(e -> EventResponse.from(e, control.liveDelivered(e))).toList();
    }
}
