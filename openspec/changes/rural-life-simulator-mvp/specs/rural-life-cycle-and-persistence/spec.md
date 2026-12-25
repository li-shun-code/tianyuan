# Spec Delta: Rural Life Cycle and Persistence

## Purpose
Manages in-game time progression, weather changes, stamina recovery through farmhouse rest, inventory metrics, and resilient versioned save/load persistence.

## ADDED Requirements

### Requirement: Day-Night Clock, Weather, and Rest Cycle
The system SHALL advance in-game time continuously from 06:00, cycle through Sunny, Golden Dusk, and Light Rain weather states, and allow the player to sleep at the farmhouse door to advance to 06:00 the next morning with full stamina.

#### Scenario: Resting at farmhouse advances day and restores stamina
- **GIVEN** the player has depleted stamina during Day 1 and interacts with the Farmhouse Door using Empty Hand (`1`)
- **WHEN** the player confirms rest/sleep
- **THEN** the day counter increments to Day 2, time resets to 06:00, stamina restores to 100, watered soil dries for the new day, and weather rolls for the new morning

#### Scenario: Rain automatically hydrates outdoor soil plots
- **GIVEN** the weather transitions to Light Rain
- **WHEN** simulation ticks run during rain
- **THEN** all tilled vegetable soil plots transition to watered state without requiring manual bucket watering

### Requirement: Versioned Save and Load Persistence
The system MUST serialize complete simulation state (day, time, weather, player position, stamina, tool payload, inventory, animal states, pigpen manure, and soil plots) to `localStorage` with a schema version and validate payloads on load.

#### Scenario: Save and reload restores exact simulation state
- **GIVEN** the player has collected 2 duck eggs, tilled 1 soil plot, cleaned the pigpen, and saved the game
- **WHEN** the page reloads and invokes state restoration
- **THEN** all inventory counts, animal hunger/affection, pen hygiene, time-of-day, and soil states match the saved snapshot exactly

#### Scenario: Corrupted or incompatible save falls back safely
- **GIVEN** `localStorage` contains malformed JSON or an unsupported schema version
- **WHEN** the game attempts to load persisted state
- **THEN** the loader discards the invalid payload safely, initializes a clean Day 1 default world, and reports a non-fatal recovery notice
