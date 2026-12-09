#include "RaidMapResources.h"
#include "IndustrialDetails.h"
#include "../../Core/AssetLifetime.h"
#include "../../Core/LoadingTimer.h"

std::shared_ptr<RaidMapResources> RaidMapResources::Acquire()
{
    static std::weak_ptr<RaidMapResources> cache;
    if (auto shared = cache.lock()) return shared;

    LoadingTimer loadingTimer("Shared raid map geometry and collision");
    auto shared = std::make_shared<RaidMapResources>();
    std::vector<WorldGeometry::Block> blocks;
    IndustrialZone::Build(shared->collision, blocks);
    const bool importedPlants = shared->vegetation.Init();
    IndustrialZone::AddDetails(shared->collision, blocks, importedPlants);
    shared->collision.BuildIndex();
    WorldGeometry::Bake(blocks, shared->batches);
    shared->vegetation.Build(blocks);
    if (!shared->campProps.Init(blocks))
        throw std::runtime_error("Unable to load camp prop meshes or shaders");
    cache = shared;
    AssetLifetime::Retain(shared);
    return shared;
}
