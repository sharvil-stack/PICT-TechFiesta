package com.smartirrigation.weather.service;

import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.weather.entity.WeatherForecast;
import com.smartirrigation.weather.entity.WeatherObservation;

import java.util.List;

/**
 * Seam for a real weather API (OpenWeather, IMD, ...). Implement this interface as a Spring bean and
 * set app.weather.provider to its name; nothing else in the code base needs to change.
 */
public interface WeatherProvider {

    String name();

    WeatherObservation current(Farm farm);

    List<WeatherForecast> forecast(Farm farm, int days);
}
