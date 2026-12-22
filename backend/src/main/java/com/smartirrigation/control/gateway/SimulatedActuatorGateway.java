package com.smartirrigation.control.gateway;

import com.smartirrigation.control.entity.ControllerStatus;
import com.smartirrigation.control.entity.Pump;
import com.smartirrigation.control.entity.Valve;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/** Prototype gateway: no hardware, acknowledges whenever the controller is registered as ONLINE. */
@Component
public class SimulatedActuatorGateway implements ActuatorGateway {

    private static final Logger log = LoggerFactory.getLogger(SimulatedActuatorGateway.class);

    @Override
    public boolean setPump(Pump pump, Pump.State target) {
        boolean ack = pump.getControllerStatus() == ControllerStatus.ONLINE || target == Pump.State.OFF;
        log.info("[SIM] pump {} -> {} (ack={})", pump.getPumpId(), target, ack);
        return ack;
    }

    @Override
    public boolean setValve(Valve valve, Valve.State target) {
        boolean ack = valve.getControllerStatus() == ControllerStatus.ONLINE || target == Valve.State.CLOSED;
        log.info("[SIM] valve {} -> {} (ack={})", valve.getValveId(), target, ack);
        return ack;
    }
}
