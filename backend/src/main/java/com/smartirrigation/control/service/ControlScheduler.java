package com.smartirrigation.control.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ControlScheduler {

    private static final Logger log = LoggerFactory.getLogger(ControlScheduler.class);

    private final IrrigationControlService control;
    private final ControlAutomationService automation;

    public ControlScheduler(IrrigationControlService control, ControlAutomationService automation) {
        this.control = control;
        this.automation = automation;
    }

    @Scheduled(fixedDelayString = "${app.control.tick-ms:5000}")
    public void tick() {
        try {
            control.tick();
        } catch (Exception e) {
            log.error("Control tick failed", e);
        }
    }

    @Scheduled(fixedDelayString = "${app.control.automation-interval-ms:300000}",
            initialDelayString = "${app.control.automation-interval-ms:300000}")
    public void automate() {
        automation.run();
    }
}
