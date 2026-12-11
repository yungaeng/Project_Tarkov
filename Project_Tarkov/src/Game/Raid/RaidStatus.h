#pragma once
#include "../Config/RaidConfig.h"
#include "../Inventory/Inventory.h"
#include <string>

enum class RaidPhase { Hideout, Active, Extracted, Dead, Missing };
enum class ExtractionState { Outside, Closed, WaitingForRescue, Searching, CountingDown };
struct RaidStatus
{
    RaidPhase phase = RaidPhase::Hideout;
    float remaining = RaidConfig::RaidDuration;
    float extraction = 0;
    ExtractionState extractionState = ExtractionState::Outside;
    int assignedExit = 0;
    float exitDistance = 0;
    Inventory recovered;
    std::uint32_t recoveredClothing = 0;
    std::string saveMessage;
    bool returnToHideout = false;
    bool Finished() const { return phase == RaidPhase::Extracted || phase == RaidPhase::Dead || phase == RaidPhase::Missing; }
};
