# Spec Delta: Animal AI and Husbandry

## Purpose
Simulates autonomous, species-authentic rural behaviors and interactive husbandry mechanics for pigs, chickens, ducks, geese, cows, cats, and dogs living in the player's courtyard.

## ADDED Requirements

### Requirement: Pig Husbandry and Hygiene-Driven Routine
The system SHALL simulate pigs that roam the pigpen, rush to root and eat when feed is poured into the trough, nap when full, periodically generate manure piles, and lose mood if pen hygiene drops below threshold.

#### Scenario: Hungry pig eats poured trough feed and naps
- **GIVEN** a pig has hunger above 50 and the player pours feed into the pig trough
- **WHEN** simulation ticks advance
- **THEN** the pig transitions to `moving_to_trough` then `eating`, consumes trough feed, lowers hunger, raises mood, and transitions to `sleeping` once satiated

#### Scenario: Dirty pigpen degrades pig mood
- **GIVEN** three or more uncleaned manure piles accumulate in the pigpen
- **WHEN** the periodic hygiene evaluation runs
- **THEN** pigpen hygiene drops below 40 and pig mood steadily decreases until the player shovels the pen clean

### Requirement: Poultry (Chicken, Duck, Goose) Flocking and Egg Laying
The system SHALL simulate chickens (pecking yard grain and laying chicken eggs), ducks (waddling, swimming in the pond, laying duck eggs), and geese (patrolling the pond bank, swimming, laying goose eggs).

#### Scenario: Fed poultry lays collectible eggs
- **GIVEN** chickens, ducks, or geese have eaten scattered grain and their egg timer expires
- **WHEN** simulation ticks advance
- **THEN** a species-tagged egg spawns that the player can collect using Empty Hand (`1`) to increment the corresponding egg inventory count

#### Scenario: Poultry stays within safe courtyard and pond zones
- **GIVEN** a chicken, duck, or goose picks a new wander waypoint
- **WHEN** the waypoint is evaluated by the movement controller
- **THEN** the target is clamped to valid walkable yard or pond water bounds and never clips into the farmhouse or pigpen walls

### Requirement: Cow Husbandry and First-Person Milking
The system SHALL simulate a pasture cow that grazes near the cow trough, eats poured feed, and produces collectible fresh milk when the player uses an empty Water Bucket (`4`) on a satiated cow.

#### Scenario: Milking a satiated cow with an empty bucket yields fresh milk
- **GIVEN** the cow has low hunger and milk cooldown is ready, and the player holds an empty Water Bucket (`4`)
- **WHEN** the player interacts with the cow
- **THEN** fresh milk inventory increments, sparkle particles emit, and milk cooldown resets

#### Scenario: Milking with a water-filled bucket is rejected safely
- **GIVEN** the player holds a Water Bucket (`4`) containing pond/well water
- **WHEN** the player attempts to milk the cow
- **THEN** the action is rejected with a clear prompt advising to empty the bucket before milking

### Requirement: Cat and Dog Companion Behaviors
The system SHALL simulate cats (sunbathing on sunlit spots/porch, pouncing on yard mice, responding to petting with hearts) and dogs (patrolling the courtyard gate, following the player on call/proximity, barking playfully, and gaining affection from feeding and petting).

#### Scenario: Petting cat or dog with Empty Hand increases affection
- **GIVEN** the player selects Empty Hand (`1`) and interacts with the cat or dog within reach
- **WHEN** the petting interaction triggers
- **THEN** the animal enters an affectionate reaction state, emits heart particles, and increments its affection score (capped at 100) with a cooldown preventing instant spam

#### Scenario: Feeding dog or cat with wrong tool is rejected safely
- **GIVEN** the player approaches the cat or dog holding a Shovel (`3`) or Hoe (`5`)
- **WHEN** the player presses interact
- **THEN** no harm or affection gain occurs and the HUD suggests switching to Empty Hand (`1`) to pet or Feed Scoop (`2`) for the pet bowl
