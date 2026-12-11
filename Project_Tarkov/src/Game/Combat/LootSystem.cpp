#include "../../Core/AssetLifetime.h"
#include "LootSystem.h"
#include "LootGeometry.h"
#include "../../Graphics/ModelLoader.h"
#include "../../Graphics/Texture.h"
#include "../../Core/AssetCatalog.h"
#include "../World/IndustrialZone.h"
#include "../World/CoastalCity.h"
#include <random>
#include "../Character/Player.h"
#include "../../Graphics/Renderer.h"
#include "../../Physics/CollisionWorld.h"
#include "../../Physics/Raycast.h"
#include "../../Core/GameAudio.h"
#include <glm/geometric.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <algorithm>
#include <utility>
#include <stdexcept>
#include <cmath>

struct LootSystem::Assets
{
    Mesh bandage, water, waterShell, ammo, rifle, rifleMagazine, rifleInserted, pistol, pistolMagazine, pistolInserted;
    Texture supplies, k2, handgun;
    Assets() {
        auto load=[](Mesh& mesh,const char* path) {
            mesh=std::move(ModelLoader::LoadFBX(path).mesh);
            if (!mesh.IsValid()) throw std::runtime_error(std::string("World item mesh missing: ")+path);
        };
        load(bandage,AssetCatalog::Models_Items_Bandage_obj);
        load(water,AssetCatalog::Models_Items_WaterBottle_obj);
        load(waterShell,AssetCatalog::Models_Items_WaterBottleShell_obj);
        load(ammo,AssetCatalog::Models_Items_AmmoTin_obj);
        load(rifle,AssetCatalog::Models_Items_WorldRifle_obj);
        load(rifleMagazine,AssetCatalog::Models_Items_WorldMagazine_obj);
        load(rifleInserted,AssetCatalog::Models_Items_WorldRifleInsertedMagazine_obj);
        load(pistol,AssetCatalog::Models_Items_WorldPistol_obj);
        load(pistolMagazine,AssetCatalog::Models_Items_WorldPistolMagazine_obj);
        load(pistolInserted,AssetCatalog::Models_Items_WorldPistolInsertedMagazine_obj);
        if (!supplies.Load(AssetCatalog::Models_Items_SupplyPalette_png) ||
            !k2.Load(AssetCatalog::Models_Weapons_K2Palette_png) ||
            !handgun.Load(AssetCatalog::Models_Weapons_PistolPalette_png))
            throw std::runtime_error("World item palette missing");
    }
};

namespace
{
    float Radius(ItemType type) {
        const auto b=LootGeometry::For(type);
        return (std::max)({std::abs(b.min.x),std::abs(b.max.x),std::abs(b.min.z),std::abs(b.max.z)});
    }
    float Height(ItemType type) {const auto b=LootGeometry::For(type);return b.max.y-b.min.y;}
    bool Blocked(const CollisionWorld& world, glm::vec3 origin, glm::vec3 direction, float limit)
    {
        float distance = 0;
        if (world.RayGround(origin, direction, limit, distance)) return true;
        return world.RayObstacles(origin,direction,limit,distance);
    }
}

void LootSystem::Init()
{
    Reset();
    std::mt19937 random(std::random_device{}());
    std::vector<ItemType> active;
    for (int i=0;i<ItemTypeCount;++i)
        if (IsActiveItemType(static_cast<ItemType>(i))) active.push_back(static_cast<ItemType>(i));
    std::uniform_int_distribution<int> kind(0,static_cast<int>(active.size())-1);
    for (const auto& walkin : CoastalCity::WalkIns()) {
        const auto building=walkin.position;
        const auto* region=IndustrialZone::RegionAt(building);
        const std::vector<ItemType> commercial{ItemType::Food,ItemType::Water,ItemType::Bandage};
        const std::vector<ItemType> residential{ItemType::Shirt,ItemType::Trousers,ItemType::Food,ItemType::Water};
        const std::vector<ItemType> military{ItemType::Ammo,ItemType::Magazine,ItemType::Bandage,ItemType::Helmet};
        const auto& pool=region && region->kind=="commercial"?commercial:
            region && region->kind=="residential"?residential:region && region->kind=="military"?military:active;
        for(int point=0;point<4;++point) {
            const auto type=pool[std::uniform_int_distribution<std::size_t>(0,pool.size()-1)(random)];
            const auto local=glm::vec3((point%2?5.f:-5.f)*walkin.scale,
                walkin.floorHeight+WorldItem::HalfSize+(walkin.type==3&&point>=2?3.4f:0.f),(point/2?3.f:-4.f)*walkin.scale);
            const auto* poi=IndustrialZone::BuildingAt(building);
            Spawn(poi?IndustrialZone::ToWorld(*poi,local):building+local,
                {type,type==ItemType::Ammo?30:1});
        }
    }
}

const WorldItem* LootSystem::Target() const
{
    return target >= 0 ? &items[static_cast<std::size_t>(target)] : nullptr;
}

void LootSystem::Update(float dt, Player& player, const Camera& camera, const CollisionWorld& world,
    bool inputEnabled, bool pickupPressed)
{
    // Hideout drops can appear after scene preparation. Resolve their shared
    // visuals during update, never from Render (including restored floor loot).
    if (!items.empty() && !assets) PrepareAssets();
    messageTime = (std::max)(0.0f, messageTime - dt);
    if (messageTime == 0) message.clear();
    target = -1;
    if (!inputEnabled) return;
    float nearest = 15.0f;
    const glm::vec3 direction = glm::normalize(camera.front);
    for (std::size_t i = 0; i < items.size(); ++i)
    {
        float hit = 0;
        const auto& item = items[i];
        const auto bounds=LootGeometry::For(item.stack.type);
        if (RayBox(camera.position, direction, item.position + bounds.min,
            item.position + bounds.max, nearest, hit))
        {
            nearest = hit;
            target = static_cast<int>(i);
        }
    }
    if (target < 0) return;
    const auto& item = items[static_cast<std::size_t>(target)];
    const glm::vec3 eye = player.position + glm::vec3(0, player.GetEyeHeight(), 0);
    const glm::vec3 toItem = item.position - eye;
    const float reach = glm::length(toItem);
    if (reach > 2.5f || Blocked(world, camera.position, direction, nearest) ||
        (reach > 0.0001f && Blocked(world, eye, toItem / reach, reach)))
    {
        target = -1;
        return;
    }
    if (!pickupPressed) return;
    const auto name = std::string(GetItemDefinition(item.stack.type).name);
    const bool equipBackpack = item.stack.type == ItemType::Backpack &&
        !(player.clothingMask & ClothingBit(ItemType::Backpack));
    if (TakeNearby(item.stack.id, player, world))
        message = std::string(equipBackpack ? "가방 착용: " : "획득: ") + name;
    else message = "인벤토리가 가득 차 아이템을 줍지 못했습니다";
    messageTime = 2.5f;
}

void LootSystem::PrepareAssets()
{
    if (!assets) {
        static std::weak_ptr<Assets> cache;
        assets=cache.lock();
        if (!assets) {assets=std::make_shared<Assets>();cache=assets;AssetLifetime::Retain(assets);}
    }
}

void LootSystem::Render(Shader& shader, Mesh& mesh, Camera& camera, float width, float height)
{
    if (!assets) return;
    for (std::size_t i = 0; i < items.size(); ++i)
    {
        glm::mat4 model = glm::translate(glm::mat4(1), items[i].position);
        const auto& item=items[i].stack;
        Mesh* body=nullptr;Mesh* magazine=nullptr;GLuint texture=0;
        switch(item.type) {
        case ItemType::Bandage: body=&assets->bandage;texture=assets->supplies.id;break;
        case ItemType::Water: body=&assets->water;texture=assets->supplies.id;break;
        case ItemType::Ammo: body=&assets->ammo;texture=assets->supplies.id;break;
        case ItemType::Rifle: body=&assets->rifle;magazine=&assets->rifleInserted;texture=assets->k2.id;break;
        case ItemType::Magazine: body=&assets->rifleMagazine;texture=assets->k2.id;break;
        case ItemType::Pistol: body=&assets->pistol;magazine=&assets->pistolInserted;texture=assets->handgun.id;break;
        case ItemType::PistolMagazine: body=&assets->pistolMagazine;texture=assets->handgun.id;break;
        default: break; // Clothing/equipment keeps the existing box representation.
        }
        if (body) {
            const auto tint=static_cast<int>(i)==target?glm::vec3(1.18f,1.12f,.8f):glm::vec3(1);
            Renderer::Draw(shader,*body,camera,model,width,height,tint,false,texture);
            if (magazine && item.magazineInserted)
                Renderer::Draw(shader,*magazine,camera,model,width,height,tint,false,texture);
            continue;
        }
        model = glm::scale(model, glm::vec3(WorldItem::HalfSize * 2));
        const glm::vec3 color = static_cast<int>(i) == target ? glm::vec3(1, 0.85f, 0.2f) :
            items[i].stack.type == ItemType::Bandage ? glm::vec3(0.9f, 0.35f, 0.35f) :
            items[i].stack.type == ItemType::Water ? glm::vec3(0.25f, 0.6f, 1) :
            IsClothing(items[i].stack.type) ? glm::vec3(0.65f, 0.4f, 0.85f) : glm::vec3(0.7f, 0.6f, 0.35f);
        Renderer::Draw(shader, mesh, camera, model, width, height, color);
    }
    // Draw clear PET after opaque items, far to near; caps and labels remain opaque.
    std::vector<std::size_t> transparent;
    for (std::size_t i=0;i<items.size();++i)
        if (items[i].stack.type==ItemType::Water) transparent.push_back(i);
    std::sort(transparent.begin(),transparent.end(),[&](std::size_t a,std::size_t b) {
        return glm::length(items[a].position-camera.position)>glm::length(items[b].position-camera.position);
    });
    for (auto i:transparent) {
        const auto model=glm::translate(glm::mat4(1),items[i].position);
        const auto tint=static_cast<int>(i)==target?glm::vec3(1.18f,1.12f,.8f):glm::vec3(1);
        Renderer::Draw(shader,assets->waterShell,camera,model,width,height,tint,false,assets->supplies.id,63,.3f);
    }
}

void LootSystem::Reset()
{
    assets.reset();
    items.clear();
    target = -1;
    message.clear();
    messageTime = 0;
}

void LootSystem::Spawn(glm::vec3 center, ItemStack stack)
{
    if (stack.quantity <= 0 || !IsActiveItemType(stack.type)) return;
    stack.slot = -100; stack.id = nextWorldId++;
    items.emplace_back(center, stack);
    target = -1;
}

bool LootSystem::DropNear(glm::vec3 position, ItemStack stack, const CollisionWorld& world)
{
    if (stack.quantity <= 0 || !IsActiveItemType(stack.type)) return false;
    const float half = Radius(stack.type);
    const auto bounds=LootGeometry::For(stack.type);
    // Prefer beside the body, then its support point if nearby space is obstructed.
    const glm::vec3 offsets[] = {{.7f,0,0},{-.7f,0,0},{0,0,.7f},{0,0,-.7f},
        {.7f,0,.7f},{-.7f,0,.7f},{.7f,0,-.7f},{-.7f,0,-.7f},{0,0,0}};
    for (const auto& offset : offsets) {
        auto center = position + offset;
        float top = -1.0e30f;
        const float terrain = world.GroundHeight(center.x, center.z);
        if (terrain <= position.y+.5f && terrain >= position.y-1.5f) top = terrain;
        for (const auto& box : world.GetBoxes())
            if (center.x-half >= box.min.x && center.x+half <= box.max.x &&
                center.z-half >= box.min.z && center.z+half <= box.max.z &&
                box.max.y <= position.y+.5f && box.max.y >= position.y-1.5f)
                top = (std::max)(top,box.max.y);
        if (top < -1.0e20f) continue;
        center.y = top-bounds.min.y+.001f;
        if (!world.CanOccupy(center+glm::vec3(0,bounds.min.y,0),half,Height(stack.type))) continue;
        bool occupied=false;
        for (const auto& item:items) {
            const auto b=LootGeometry::For(item.stack.type);
            const auto low=center+bounds.min,high=center+bounds.max;
            const auto otherLow=item.position+b.min,otherHigh=item.position+b.max;
            occupied|=glm::all(glm::greaterThan(high,otherLow)) && glm::all(glm::lessThan(low,otherHigh));
        }
        if (occupied) continue;
        const auto origin = position+glm::vec3(0,half+.02f,0);
        const auto delta = center-origin;
        const float distance = glm::length(delta);
        if (distance > .001f && Blocked(world,origin,delta/distance,distance)) continue;
        Spawn(center,stack);
        return true;
    }
    return false; // The owner retains the weapon and retries after settling.
}

bool LootSystem::Drop(Player& player, StackId id, bool all, const Camera& camera, const CollisionWorld& world)
{
    const auto* entry = player.GetInventory().Find(id);
    if (!entry || !player.IsGrounded()) { Notify("공중에 있거나 선택한 아이템이 없어 버릴 수 없습니다"); return false; }
    ItemStack dropped = *entry;
    dropped.quantity = all ? entry->quantity : 1;
    dropped.slot = -100; dropped.id = 0;
    glm::vec3 forward(camera.front.x, 0, camera.front.z);
    if (glm::length(forward) < 0.001f) forward = {0, 0, -1};
    forward = glm::normalize(forward);
    const glm::vec3 right(-forward.z, 0, forward.x);
    const glm::vec3 directions[] = {forward, (forward + right) * 0.70710678f, (forward - right) * 0.70710678f};
    const float half = Radius(dropped.type);
    const auto bounds=LootGeometry::For(dropped.type);
    for (const auto& direction : directions)
    {
        glm::vec3 center = player.position + direction;
        float top = -1.0e30f;
        const float terrain = world.GroundHeight(center.x, center.z);
        if (terrain <= player.position.y+.5f && terrain >= player.position.y-1.5f) top = terrain;
        for (const auto& box : world.GetBoxes())
            if (BoxCollision::ContainsFootprint(box,center,half) &&
                box.max.y <= player.position.y + 0.5f && box.max.y >= player.position.y - 1.5f)
                top = (std::max)(top, box.max.y);
        if (top < -1.0e20f) continue;
        center.y = top - bounds.min.y + 0.001f;
        if (!world.CanOccupy(center + glm::vec3(0,bounds.min.y,0),half,Height(dropped.type))) continue;
        const auto overlaps = [&](glm::vec3 low, glm::vec3 high) {
            return center.x + bounds.max.x > low.x && center.x + bounds.min.x < high.x &&
                center.y + bounds.max.y > low.y && center.y + bounds.min.y < high.y &&
                center.z + bounds.max.z > low.z && center.z + bounds.min.z < high.z;
        };
        const float radius = player.GetSettings().bodyRadius;
        bool blocked = overlaps(player.position - glm::vec3(radius, 0, radius),
            player.position + glm::vec3(radius, player.GetBodyHeight(), radius));
        for (const auto& item : items) {
            const auto other=LootGeometry::For(item.stack.type);
            blocked |= overlaps(item.position + other.min, item.position + other.max);
        }
        const auto offset=glm::vec3(0,(bounds.min.y+bounds.max.y)*.5f,0);
        const glm::vec3 origin = player.position + glm::vec3(0, Height(dropped.type)*.5f+.01f,0);
        const glm::vec3 delta = center + offset - origin;
        const float distance = glm::length(delta);
        float hit = 0;
        if(distance>.001f)blocked|=world.RayGround(origin,delta/distance,distance,hit);
        if(distance>.001f)blocked|=world.RayObstacles(origin,delta/distance,distance,hit,glm::vec3(half,Height(dropped.type)*.5f,half));
        if (blocked) continue;
        // Allocation precedes removal; after reserve both changes are non-allocating.
        items.reserve(items.size() + 1);
        if (!player.GetInventory().Remove(id, dropped.quantity)) return false;
        Spawn(center, dropped);
        Notify("아이템을 버렸습니다");
        return true;
    }
    Notify("아이템을 내려놓을 안전한 공간이 없습니다");
    return false;
}

std::vector<ItemStack> LootSystem::Nearby(const Player& player, const CollisionWorld& world) const
{
    std::vector<ItemStack> result;
    const auto eye = player.position + glm::vec3(0, player.GetEyeHeight(), 0);
    for (const auto& item : items) {
        const auto delta = item.position - eye;
        const float distance = glm::length(delta);
        if (distance <= 2.5f && (distance < .001f || !Blocked(world, eye, delta / distance, distance))) result.push_back(item.stack);
    }
    return result;
}
bool LootSystem::TakeNearby(StackId id, Player& player, const CollisionWorld& world, int slot)
{
    if (!player.vitals.Alive()) return false;
    const auto nearby = Nearby(player, world);
    if (std::none_of(nearby.begin(), nearby.end(), [&](const ItemStack& s) { return s.id == id; })) return false;
    for (auto it = items.begin(); it != items.end(); ++it) {
        if (it->stack.id != id) continue;
        // A 3x3 backpack cannot fit in pockets. Equip into an empty backpack slot
        // before asking the carried inventory to allocate storage cells.
        if (slot == -100 && it->stack.type == ItemType::Backpack &&
            !(player.clothingMask & ClothingBit(ItemType::Backpack)))
            return EquipNearby(id, player, world);
        auto copy = it->stack; copy.slot = slot;
        const bool taken = slot == -100 ? player.GetInventory().Pickup(copy) : player.GetInventory().TryAdd(copy);
        if (!taken) return false;
        items.erase(it); target = -1; GameAudio::Get().Play(GameSound::Pickup,.3f); return true;
    }
    return false;
}

bool LootSystem::EquipNearby(StackId id, Player& player, const CollisionWorld& world, int clothingSlot)
{
    if (!player.vitals.Alive() || clothingSlot < -1) return false;
    const auto nearby = Nearby(player, world);
    if (std::none_of(nearby.begin(), nearby.end(), [&](const ItemStack& s) { return s.id == id; })) return false;
    for (auto it = items.begin(); it != items.end(); ++it) {
        if (it->stack.id != id) continue;
        const auto type = it->stack.type;
        if (!IsClothing(type) || !CanWear(type, player.appearance == PlayerAppearance::Male) ||
            it->stack.quantity <= 0 || (clothingSlot >= 0 && ClothingSlot(type) != clothingSlot)) return false;
        const auto bit = ClothingBit(type);
        // Preserve existing equipment; replacements require removing it first.
        if (player.clothingMask & bit) return false;
        auto next = player.GetInventory();
        auto equipped = player.clothingMask;
        if (!next.Wear(it->stack, equipped)) return false;
        player.GetInventory() = std::move(next);
        player.clothingMask = equipped;
        GameAudio::Get().Play(GameSound::Gear,.3f);
        if (--it->stack.quantity == 0) items.erase(it);
        target = -1;
        return true;
    }
    return false;
}
