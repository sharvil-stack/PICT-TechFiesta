package com.smartirrigation.control.gateway;

import com.smartirrigation.control.entity.Pump;
import com.smartirrigation.control.entity.Valve;

/**
 * The ONLY place that talks to physical hardware. Replace SimulatedActuatorGateway with an
 * MQTT/ESP32 (or Modbus/OPC-UA) implementation later; the safety layer above stays unchanged.
 * Return true only when the device acknowledged the command.
 */
public interface ActuatorGateway {

    boolean setPump(Pump pump, Pump.State target);

    boolean setValve(Valve valve, Valve.State target);
}
