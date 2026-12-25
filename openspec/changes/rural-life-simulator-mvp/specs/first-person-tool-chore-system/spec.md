# Spec Delta: First-Person Tool and Chore System

## Purpose
Provides immersive first-person movement, reticle-targeted world interaction, animated handheld 3D tools, and authentic multi-step rural chore workflows driven by physical tool states and stamina.

## ADDED Requirements

### Requirement: First-Person Movement and Pointer Lock Control
The system SHALL provide first-person walking (`WASD`), collision clamping within the courtyard bounds and around solid structures, and mouse-look via Pointer Lock with a click-drag fallback when Pointer Lock is unavailable.

#### Scenario: Player moves within courtyard boundaries
- **GIVEN** the player is standing in the courtyard in active play mode
- **WHEN** the player holds movement keys (`WASD`) and looks around with the mouse
- **THEN** the camera translates smoothly along the look-relative ground plane while clamping against courtyard fences, farmhouse walls, and pond depth limits

#### Scenario: Pointer Lock denied or exited via Escape
- **GIVEN** the player presses `Escape` or the browser declines Pointer Lock
- **WHEN** the lock state becomes inactive
- **THEN** the system preserves simulation state, offers a resume/click-drag look mode, and unlocks the cursor for HUD controls

### Requirement: Five Handheld Tools with Physical Multi-Step Chores
The system MUST equip 5 selectable tools (`1` Empty Hand, `2` Feed Scoop, `3` Shovel, `4` Water Bucket, `5` Hoe) that enforce physical multi-step rural chores with tool payload states, viewmodel swing animations, and stamina costs.

#### Scenario: Multi-step pig feeding and duck scattering workflow
- **GIVEN** the player selects the Feed Scoop (`2`) while empty and faces the Feed Bin
- **WHEN** the player interacts to scoop feed, walks to the Pig Trough (or Duck Pond bank), and interacts again
- **THEN** the scoop first transitions from empty to loaded, then pours feed into the trough (or scatters grain for ducks), decrements scoop charges, deducts stamina, and triggers a pouring animation and grain particles

#### Scenario: Using wrong or empty tool on a chore target
- **GIVEN** the player holds an empty Water Bucket (`4`) and interacts with a dry vegetable soil plot or dry trough
- **WHEN** the chore action is attempted
- **THEN** the system rejects the pour action, keeps stamina unchanged, and displays an actionable prompt instructing the player to fill the bucket at the well or pond first

### Requirement: Pigpen Shoveling, Watering, and Soil Tilling Chores
The system SHALL allow shoveling manure from the pigpen to the compost pit (`3`), drawing and pouring water with the bucket (`4`), and tilling soil plots with the hoe (`5`), each updating persistent world state.

#### Scenario: Shovel manure into compost pit improves pen hygiene
- **GIVEN** the pigpen contains at least one manure pile and the player holds an empty Shovel (`3`)
- **WHEN** the player scoops the manure pile and dumps it at the Compost Pit
- **THEN** the manure pile is removed, shovel returns to empty, compost count increments, and pigpen hygiene increases

#### Scenario: Insufficient stamina blocks heavy tool chores
- **GIVEN** player stamina is below the required cost of hoeing or shoveling
- **WHEN** the player attempts to till a soil plot or shovel manure
- **THEN** the action is blocked and the HUD prompts the player to rest at the farmhouse door to recover stamina
