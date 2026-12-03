#pragma once
#include "../../Physics/CollisionWorld.h"
#include "../../Graphics/WorldGeometry.h"
#include "../../Graphics/Vegetation.h"
#include "../../Graphics/CampProps.h"
#include <memory>

// Canonical raid coordinates. Hideout scenery draws these same buffers with
// an offset; session enemies/loot and hideout geometry are owned separately.
struct RaidMapResources
{
    CollisionWorld collision;
    std::vector<WorldGeometry::Batch> batches;
    Vegetation vegetation;
    CampProps campProps;

    static std::shared_ptr<RaidMapResources> Acquire();
};
