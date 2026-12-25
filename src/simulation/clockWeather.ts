import type { AtmospherePalette, WeatherType, WorldState } from './types';
import { advanceGrowingDay, weatherForDay } from './farmCycle';

// 1 real second = 2 in-game minutes (1 full day ~12 real minutes)
const GAME_MINUTES_PER_SECOND = 2.0;

export function formatClock(timeMinutes: number): string {
  const total = Math.floor(((timeMinutes % 1440) + 1440) % 1440);
  const h = Math.floor(total / 60);
  const m = total % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}

export function tickClockAndWeather(state: WorldState, dtSeconds: number): WorldState {
  const dt = Math.max(0, Math.min(dtSeconds, 60));
  let timeMinutes = state.timeMinutes + dt * GAME_MINUTES_PER_SECOND;
  let day = state.day;
  let weather: WeatherType = state.weather;
  let plots = state.soilPlots;

  if (timeMinutes >= 1440) {
    timeMinutes -= 1440;
    day += 1;
    plots = advanceGrowingDay(plots);
    weather = weatherForDay(day);
  }

  // Transition sunny -> dusk_clear naturally in late afternoon
  if (weather === 'sunny' && timeMinutes >= 1020 && timeMinutes < 1170) {
    weather = 'dusk_clear';
  } else if (weather === 'dusk_clear' && timeMinutes >= 360 && timeMinutes < 960) {
    weather = 'sunny';
  }

  // Light rain hydrates all tilled plots automatically
  const soilPlots =
    weather === 'light_rain'
      ? plots.map((p) => (p.state === 'tilled' ? { ...p, state: 'watered' as const } : p))
      : plots;

  return {
    ...state,
    day,
    timeMinutes,
    weather,
    soilPlots,
  };
}

export function computeAtmospherePalette(timeMinutes: number, weather: WeatherType): AtmospherePalette {
  const hour = (((timeMinutes % 1440) + 1440) % 1440) / 60;
  const sunProgress = Math.max(0, Math.min(1, (hour - 6) / 13));
  const sunElevationRad = Math.sin(sunProgress * Math.PI) * 1.05 + 0.16;

  if (weather === 'light_rain') {
    return {
      skyZenith: '#647788',
      skyHorizon: '#A9B6BF',
      fogColor: '#9FB0BA',
      fogDensity: 0.02,
      sunColor: '#D6E0E8',
      sunIntensity: 0.9,
      ambientColor: '#9CB0BE',
      ambientIntensity: 0.95,
      sunElevationRad,
    };
  }

  // Night (19:30 - 05:30)
  if (hour >= 19.5 || hour < 5.5) {
    return {
      skyZenith: '#162238',
      skyHorizon: '#2E4361',
      fogColor: '#23344D',
      fogDensity: 0.015,
      sunColor: '#A8C2E6',
      sunIntensity: 0.48,
      ambientColor: '#566C8E',
      ambientIntensity: 0.65,
      sunElevationRad: 0.35,
    };
  }

  // Natural Golden Hour Dusk (16:30 - 19:30) or dusk_clear
  if (weather === 'dusk_clear' || hour >= 16.5) {
    return {
      skyZenith: '#466791',
      skyHorizon: '#E4A874',
      fogColor: '#D9B18A',
      fogDensity: 0.013,
      sunColor: '#FFB876',
      sunIntensity: 1.85,
      ambientColor: '#E8C5A2',
      ambientIntensity: 0.85,
      sunElevationRad: Math.max(0.22, sunElevationRad),
    };
  }

  // Realistic Clear Countryside Daylight
  return {
    skyZenith: '#418bbb',
    skyHorizon: '#c1dfe7',
    fogColor: '#c9ddd8',
    fogDensity: 0.0075,
    sunColor: '#ffedcd',
    sunIntensity: 2.8,
    ambientColor: '#dcece9',
    ambientIntensity: 0.67,
    sunElevationRad,
  };
}
