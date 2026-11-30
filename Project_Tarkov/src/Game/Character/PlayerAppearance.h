#pragma once

enum class PlayerAppearance { Female = 0, Male = 2 };

// Stable save IDs; appearance is a body/wardrobe compatibility rule, not identity.
enum class CharacterId { KoreanSurvivor = 0, CombatMedic, FacilitiesEngineer, FitnessTrainer };
inline constexpr bool IsCharacterId(int value) { return value >= 0 && value <= 3; }
inline constexpr CharacterId ScavCharacterId(int index) { return static_cast<CharacterId>(index + 1); }
inline constexpr int ScavIndex(CharacterId id) { return static_cast<int>(id) - 1; }
inline constexpr PlayerAppearance AppearanceFor(CharacterId id) {
    return id == CharacterId::KoreanSurvivor ? PlayerAppearance::Male : PlayerAppearance::Female;
}
