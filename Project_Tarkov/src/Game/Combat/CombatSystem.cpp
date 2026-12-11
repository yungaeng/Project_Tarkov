#include "../../Core/Logger.h"
#include "CombatSystem.h"
#include "../World/IndustrialZone.h"
#include "../World/CoastalCity.h"
#include "../Config/RaidConfig.h"
#include "../Character/Player.h"
#include "LootSystem.h"
#include "../../Core/Input.h"
#include "../../Physics/CollisionWorld.h"
#include "../../Physics/Raycast.h"
#include "../../Graphics/Renderer.h"
#include <glm/gtc/matrix_transform.hpp>
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <random>
#include <sstream>
#include <iostream>
#include <limits>

namespace
{
    std::mt19937& CombatRandom()
    {
        static std::mt19937 engine(std::random_device{}());
        return engine;
    }
    glm::vec3 Eye(const Character& body)
    {
        if (body.IsLooting()) {
            const float yaw = glm::radians(body.rotation.y);
            return body.position + glm::vec3(std::sin(yaw)*0.7f, 1.0f, std::cos(yaw)*0.7f);
        }
        return body.position + glm::vec3(0, body.GetEyeHeight(), 0);
    }
    bool Visible(const CollisionWorld& world, glm::vec3 from, glm::vec3 to)
    {
        const auto delta = to - from;
        const float length = glm::length(delta);
        if (length < 0.001f) return true;
        float hit;
        if (world.RayGround(from, delta / length, length, hit)) return false;
        if(world.RayObstacles(from,delta/length,length,hit))return false;
        return true;
    }
    bool CoverPathClear(const CollisionWorld& world, glm::vec3 from, glm::vec3 to,
        float radius, float height)
    {
        const auto delta = to - from;
        const int steps = (std::max)(1, static_cast<int>(std::ceil(glm::length(glm::vec2(delta.x, delta.z)) / .5f)));
        float previousY = from.y;
        for (int i = 1; i <= steps; ++i) {
            auto point = from + delta * (static_cast<float>(i) / steps);
            point.y = world.GroundHeight(point.x, point.z);
            if (!std::isfinite(point.y) || std::abs(point.y - previousY) > .35f ||
                !world.CanOccupy(point, radius, height)) return false;
            previousY = point.y;
        }
        return true;
    }
    bool CoverProtected(const CollisionWorld& world, const Enemy& enemy, const glm::vec3& point)
    {
        const auto& settings = enemy.body.GetSettings();
        const auto threatEye = enemy.threatPosition + glm::vec3(0, enemy.threatEyeHeight, 0);
        auto toward = threatEye - point; toward.y = 0;
        if (glm::length(toward) < .01f) return false;
        toward = glm::normalize(toward);
        const glm::vec3 shoulder(-toward.z * settings.bodyRadius, 0, toward.x * settings.bodyRadius);
        return world.CanOccupy(point, settings.bodyRadius, settings.crouchingBodyHeight) &&
            !Visible(world, threatEye, point + glm::vec3(0, settings.crouchingEyeHeight, 0)) &&
            !Visible(world, threatEye, point + glm::vec3(0, .55f, 0)) &&
            !Visible(world, threatEye, point + shoulder + glm::vec3(0, .8f, 0)) &&
            !Visible(world, threatEye, point - shoulder + glm::vec3(0, .8f, 0));
    }
    bool FindEnemyCover(const CollisionWorld& world, const Enemy& enemy,
        const std::vector<Enemy>& enemies, glm::vec3& cover, glm::vec3& peek)
    {
        const auto& settings = enemy.body.GetSettings();
        const auto origin = enemy.body.position;
        const auto threatEye = enemy.threatPosition + glm::vec3(0, enemy.threatEyeHeight, 0);
        std::vector<std::pair<float, const StaticBox*>> nearby;
        for (const auto& box : world.GetBoxes()) {
            if (box.max.y < origin.y + .65f || box.min.y > origin.y + settings.bodyHeight) continue;
            const auto closest = glm::clamp(origin, box.min, box.max);
            const float distance = glm::length(glm::vec2(closest.x - origin.x, closest.z - origin.z));
            if (distance <= RaidConfig::EnemyCoverSearchRadius) nearby.emplace_back(distance, &box);
        }
        const auto limit = (std::min)(nearby.size(), std::size_t(8));
        std::partial_sort(nearby.begin(), nearby.begin() + limit, nearby.end(),
            [](const auto& a, const auto& b) { return a.first < b.first; });
        float best = (std::numeric_limits<float>::max)();
        for (std::size_t index = 0; index < limit; ++index) {
            const auto& box = *nearby[index].second;
            const float margin = settings.bodyRadius + .18f;
            const float x = std::clamp(origin.x, box.min.x, box.max.x);
            const float z = std::clamp(origin.z, box.min.z, box.max.z);
            const glm::vec3 candidates[] = {
                {box.min.x - margin, origin.y, z}, {box.max.x + margin, origin.y, z},
                {x, origin.y, box.min.z - margin}, {x, origin.y, box.max.z + margin},
                {box.min.x - margin, origin.y, box.min.z - margin},
                {box.min.x - margin, origin.y, box.max.z + margin},
                {box.max.x + margin, origin.y, box.min.z - margin},
                {box.max.x + margin, origin.y, box.max.z + margin}
            };
            for (auto candidate : candidates) {
                candidate.y = world.GroundHeight(candidate.x, candidate.z);
                const float distance = glm::length(candidate - origin);
                if (!std::isfinite(candidate.y) || distance > RaidConfig::EnemyCoverSearchRadius ||
                    distance >= best || !CoverProtected(world, enemy, candidate)) continue;
                const bool occupied = std::any_of(enemies.begin(), enemies.end(), [&](const Enemy& other) {
                    if (&other == &enemy || other.health <= 0) return false;
                    return glm::length(other.body.position - candidate) < 1.f ||
                        (other.hasCover && glm::length(other.coverPosition - candidate) < 1.2f);
                });
                if (occupied || !CoverPathClear(world, origin, candidate, settings.bodyRadius, settings.crouchingBodyHeight)) continue;
                auto toward = enemy.threatPosition - candidate; toward.y = 0;
                if (glm::length(toward) < .01f) continue;
                toward = glm::normalize(toward);
                const glm::vec3 side(-toward.z, 0, toward.x);
                // Low cover allows standing peeks; tall cover requires a nearby edge.
                for (float lateral : {0.f, -1.f, 1.f, -1.8f, 1.8f}) {
                    auto exposure = candidate + side * lateral;
                    exposure.y = world.GroundHeight(exposure.x, exposure.z);
                    if (!std::isfinite(exposure.y) ||
                        !world.CanOccupy(exposure, settings.bodyRadius, settings.bodyHeight) ||
                        !Visible(world, exposure + glm::vec3(0, settings.standingEyeHeight, 0), threatEye) ||
                        !CoverPathClear(world, candidate, exposure, settings.bodyRadius, settings.crouchingBodyHeight)) continue;
                    const float score = distance + std::abs(lateral) * .3f;
                    if (score < best) { best = score; cover = candidate; peek = exposure; }
                    break;
                }
            }
        }
        return best < (std::numeric_limits<float>::max)();
    }
    bool HitBody(const Character& body, glm::vec3 origin, glm::vec3 direction, float limit, float& hit,float padding=0)
    {
        if (body.IsLooting()) {
            const float yaw = glm::radians(body.rotation.y);
            const glm::vec3 forward(std::sin(yaw), 0, std::cos(yaw));
            const auto center = body.position + forward * .55f + glm::vec3(0, .6f, 0);
            const auto extent = glm::abs(forward) * .65f + glm::vec3(.35f, .6f, .35f)+glm::vec3(padding);
            return RayBox(origin, direction, center - extent, center + extent, limit, hit);
        }
        const float radius = body.GetSettings().bodyRadius+padding;
        return RayBox(origin, direction, body.position - glm::vec3(radius, padding, radius),
            body.position + glm::vec3(radius, body.GetBodyHeight()+padding, radius), limit, hit);
    }
}

void CombatSystem::Init(const CollisionWorld& world, const glm::vec3& playerSpawn)
{
    scavsFriendly = false;
    gunshotAudio.Init();
    enemies.clear();
    kills.clear();
    rescue = RescueSurvivor{};
    auto& random = CombatRandom();
    const int requested = std::uniform_int_distribution<int>(RaidConfig::EnemyMinCount, RaidConfig::EnemyMaxCount)(random);
    enemies.reserve(requested);
    const auto& anchors = IndustrialZone::Enemies();
    std::uniform_int_distribution<std::size_t> anchorIndex(0, anchors.size() - 1);
    std::uniform_real_distribution<float> offset(-RaidConfig::EnemySpawnRadius, RaidConfig::EnemySpawnRadius);
    std::uniform_real_distribution<float> reaction(.35f, .65f);
    for (int attempt = 0; attempt < requested * 128 && enemies.size() < static_cast<std::size_t>(requested); ++attempt)
    {
        Enemy enemy;
        const auto anchor=anchorIndex(random);const auto& spawn=IndustrialZone::EnemySpawnAt(anchor);
        auto position=spawn.position;
        if(attempt%16!=0)position=IndustrialZone::ToWorld(spawn,{offset(random),0,offset(random)});
        enemy.body.rotation.y=spawn.yaw;
        position.y = world.GroundHeight(position.x, position.z);
        const float radius = enemy.body.GetSettings().bodyRadius;
        if (!std::isfinite(position.y) ||
            glm::length(glm::vec2(position.x - playerSpawn.x, position.z - playerSpawn.z)) < RaidConfig::EnemySpawnPlayerSeparation ||
            !world.CanOccupy(position, radius, enemy.body.GetBodyHeight()) ||
            !world.IsSupported(position, radius, enemy.body.GetBodyHeight())) continue;
        if (std::any_of(enemies.begin(), enemies.end(), [&](const Enemy& other) {
            return glm::length(glm::vec2(position.x - other.body.position.x, position.z - other.body.position.z)) < 2.5f;
        })) continue;
        const auto* region=IndustrialZone::RegionAt(position);
        enemy.reactionDelay = reaction(random)*(region && region->kind=="military"?.75f:1.f);
        enemy.attackTimer = enemy.reactionDelay;
        enemy.inventory.ConfigureGear(enemy.body.clothingMask);
        enemy.wornEquipment.SetSlotCapacity(80);
        enemy.body.SetCollisionWorld(&world);
        enemy.body.position = enemy.home = enemy.lastSeen = position;
        enemy.inventory.TryAdd({ItemType::Ammo, region && region->kind=="military"?30:20});
        enemy.inventory.TryAdd({ItemType::Bandage, 1});
        enemy.inventory.TryAdd({ItemType::Water, 1});
        const int magazineSlot = (enemy.body.clothingMask & ClothingBit(ItemType::Vest)) ? 12 : -100;
        enemy.inventory.TryAdd({ItemType::Magazine, 1, 0, 20, false, magazineSlot});
        enemy.visual = std::make_unique<CharacterVisual>();
        enemy.visual->Init();
        enemies.push_back(std::move(enemy));
    }
    Logger::Stream() << "[Raid] Enemies spawned: " << enemies.size() << " / requested " << requested << '\n';
    fireModeDisplayTime = 0;
    magazine = 30;
    equipped = true;
    carried = nullptr;
    aiming = false;
    fired = false;
    cooldown = reload = messageTime = elapsedSeconds = 0;
    melee=handling=0;hitReceived=false;meleeStrikePending=false;
    message.clear();
}

bool CombatSystem::SpawnRescueSurvivor(const glm::vec3& playerSpawn, const CollisionWorld& world, int profileIndex)
{
    if (profileIndex<0 || profileIndex>=3) return false;
    static std::mt19937 randomEngine(std::random_device{}());
    std::uniform_real_distribution<float> coordinateX(-230.f,230.f),coordinateZ(-340.f,340.f);
    for (int attempt=0;attempt<256;++attempt) {
        glm::vec3 candidate{coordinateX(randomEngine),0,coordinateZ(randomEngine)};
        if(!CoastalCity::IsLand(candidate.x,candidate.z))continue;
        candidate.y=world.GroundHeight(candidate.x,candidate.z);
        if (!std::isfinite(candidate.y)) continue;
        if (glm::length(glm::vec2(candidate.x-playerSpawn.x,candidate.z-playerSpawn.z))<35.f ||
            !world.CanWalkTo(candidate,.35f,1.8f))
            continue;
        bool nearEnemy=false;
        for (const auto& enemy : enemies)
            if (glm::length(glm::vec2(candidate.x-enemy.body.position.x,
                candidate.z-enemy.body.position.z))<26.f) { nearEnemy=true; break; }
        if (nearEnemy) continue;
        rescue = RescueSurvivor{};
        rescue.profileIndex=profileIndex;
        rescue.available = true;
        rescue.body.SetCollisionWorld(&world);
        rescue.body.position = rescue.target = candidate;
        rescue.body.clothingMask = 0;
        // These are the survivor's actual carried items, transferred on rescue.
        rescue.inventory.TryAdd({ItemType::Bandage,1});
        rescue.visual = std::make_unique<CharacterVisual>();
        rescue.visual->Init(ScavCharacterId(profileIndex),rescue.appearance);
        rescue.visual->Update(0,rescue.body,{false,false,false,false,0,0,false});
        rescue.moveTimer = 1.f;
        return true;
    }
    return false;
}

bool CombatSystem::CanInteractWithRescue(const Player& player, const CollisionWorld& world) const
{
    if (!rescue.available || rescue.recruited || rescue.health<=0 || !player.vitals.Alive())
        return false;
    const float distance=glm::length(glm::vec2(
        player.position.x-rescue.body.position.x,player.position.z-rescue.body.position.z));
    return distance<2.8f && Visible(world,Eye(player),Eye(rescue.body));
}

int CombatSystem::FindTalkableScav(const Player& player, const CollisionWorld& world) const
{
    if (!scavsFriendly || !player.vitals.Alive()) return -1;
    int nearest = -1;
    float range = 2.8f;
    for (std::size_t i = 0; i < enemies.size(); ++i) {
        const auto& enemy = enemies[i];
        const float distance = glm::length(player.position - enemy.body.position);
        if (enemy.health > 0 && distance < range && Visible(world, Eye(player), Eye(enemy.body))) {
            nearest = static_cast<int>(i);
            range = distance;
        }
    }
    return nearest;
}

int CombatSystem::LivingEnemies() const
{
    int count = 0;
    for (const auto& enemy : enemies) if (enemy.health > 0) ++count;
    return count;
}

void CombatSystem::DamageEnemy(int index,float amount,const glm::vec3& impact,const glm::vec3& attacker)
{
    auto& enemy=enemies.at(static_cast<std::size_t>(index));
    if(enemy.health<=0) return;
    enemy.health=(std::max)(0.f,enemy.health-amount);enemy.hit=true;
    enemy.lastSeen=attacker;enemy.state=enemy.health==0?EnemyState::Dead:EnemyState::Chase;enemy.searchTimer=RaidConfig::EnemySearchSeconds;
    enemy.threatPosition=attacker;
    enemy.threatEyeHeight=enemy.body.GetSettings().standingEyeHeight;
    enemy.suppressionTimer=RaidConfig::EnemySuppressionSeconds;
    enemy.coverRecheck=0;
    if(enemy.health>0) return;
    for(int slot=0;slot<ClothingSlotCount;++slot) {
        const auto type=ClothingType(slot,false,enemy.body.clothingMask);
        if(enemy.body.clothingMask&ClothingBit(type)) enemy.wornEquipment.TryAdd({type,1});
    }
    const int seconds=static_cast<int>(elapsedSeconds);std::ostringstream timestamp,location;
    timestamp<<std::setfill('0')<<std::setw(2)<<seconds/60<<':'<<std::setw(2)<<seconds%60;
    location<<"X "<<static_cast<int>(std::round(enemy.body.position.x))<<" / Z "<<static_cast<int>(std::round(enemy.body.position.z));
    kills.push_back({"적 #"+std::to_string(index+1),timestamp.str(),location.str(),
        impact.y-enemy.body.position.y>enemy.body.GetBodyHeight()*.75f?"머리":"몸통"});
}

bool CombatSystem::TryReload(Player& player)
{
    auto& inventory = player.GetInventory();
    const auto* weapon = ActiveWeapon();
    if (!player.vitals.Alive() || player.IsLooting() || carried != &inventory ||
        !equipped || !weapon || handling > 0 || reload > 0) return false;
    reloadMagazine = inventory.BestMagazine(weapon->type, player.clothingMask);
    if (!reloadMagazine) {
        message = (player.clothingMask & ClothingBit(ItemType::Vest))
            ? "조끼에 호환되는 탄창이 없습니다" : "주머니에 호환되는 탄창이 없습니다";
        messageTime = 2;
        return false;
    }
    reloadWeapon = weapon->id;
    reload = 2;
    GameAudio::Get().Play(GameSound::ReloadOut,.42f);
    return true;
}

bool CombatSystem::TryMelee(Player& player, const Camera& camera)
{
    const auto* weapon = ActiveWeapon();
    if (!player.vitals.Alive() || (equipped && weapon && IsWeapon(weapon->type)) ||
        player.IsProne() || player.IsLooting() || handling > 0 || reload > 0 || melee > 0)
        return false;
    melee = CharacterVisual::MeleeSeconds;
    meleeStrikePending = false;
    meleeDirection = glm::vec3(camera.front.x, 0, camera.front.z);
    if (glm::length(meleeDirection) > .001f) meleeDirection = glm::normalize(meleeDirection);
    else meleeDirection = {0, 0, 1};
    player.rotation.y = glm::degrees(std::atan2(meleeDirection.x, meleeDirection.z));
    return true;
}

void CombatSystem::Update(float dt, Player& player, Camera& camera, const CollisionWorld& world, LootSystem& loot, bool enabled)
{
    for(auto& enemy:enemies)enemy.body.SetCollisionWorld(&world);
    if(rescue.available)rescue.body.SetCollisionWorld(&world);
    elapsedSeconds += dt;
    fireModeDisplayTime = (std::max)(0.f,fireModeDisplayTime-dt);
    fired = false;
    hitReceived=false;rescue.hit=false;
    handling=(std::max)(0.f,handling-dt);
    cooldown = (std::max)(0.0f, cooldown - dt);
    messageTime = (std::max)(0.0f, messageTime - dt);
    if (messageTime == 0) message.clear();
    enabled = enabled && player.vitals.Alive();
    if (!enabled) {reload = melee = handling = 0;meleeStrikePending=false;}
    auto& inventory = player.GetInventory();
    carried = &inventory;
    for (int key = 0; key < 3; ++key) {
        if (enabled && Input::GetKeyDown(GLFW_KEY_1 + key)) {
            const int slot = -1 - key;
            if (activeSlot == slot && equipped) equipped = false;
            else { activeSlot = slot; equipped = inventory.At(slot) != nullptr; }
            reload = 0;
            melee=0;handling=CharacterVisual::WeaponHandlingSeconds;
            GameAudio::Get().Play(GameSound::Gear,.32f);
        }
    }
    auto* weapon = inventory.At(activeSlot) ? inventory.Edit(inventory.At(activeSlot)->id) : nullptr;
    if (!weapon) { equipped = false; reload = 0; }
    magazine = weapon ? weapon->rounds : 0;
    const float previousMelee=melee;
    melee=(std::max)(0.f,melee-dt);
    if(enabled&&previousMelee>.35f&&melee<=.35f) meleeStrikePending=true;
    if (enabled && Input::MouseDown(GLFW_MOUSE_BUTTON_LEFT)) TryMelee(player, camera);
    if (enabled && Equipped() && weapon && Input::GetKeyDown(GLFW_KEY_B)) {
        weapon->fireMode = static_cast<FireMode>((static_cast<int>(weapon->fireMode) + 1) % 3);
        fireModeDisplayTime=2.f;
        GameAudio::Get().Play(GameSound::Click,.25f);
    }
    if (reload > 0) {
        reload = (std::max)(0.0f, reload - dt);
        if (reload == 0) {
            if (weapon && weapon->id == reloadWeapon &&
                inventory.IsReloadSource(reloadMagazine, weapon->type, player.clothingMask))
            {
                if(inventory.InsertMagazine(reloadMagazine, reloadWeapon))
                    GameAudio::Get().Play(GameSound::ReloadIn,.45f);
            }
            weapon = inventory.At(activeSlot) ? inventory.Edit(inventory.At(activeSlot)->id) : nullptr;
            magazine = weapon ? weapon->rounds : 0;
        }
    }
    if (enabled && Equipped() && weapon && handling==0 && Input::GetKeyDown(GLFW_KEY_R) && reload == 0) {
        TryReload(player);
    }
    aiming = enabled && Equipped() && handling==0 && melee==0 && reload == 0 && Input::Mouse(GLFW_MOUSE_BUTTON_RIGHT);
    camera.fieldOfView = aiming ? 50.0f : 75.0f;
    if (enabled && Equipped() && handling==0 && melee==0 && reload == 0 && cooldown == 0 && weapon && weapon->fireMode != FireMode::Safe &&
        (weapon->fireMode == FireMode::Auto ? Input::Mouse(GLFW_MOUSE_BUTTON_LEFT) : Input::MouseDown(GLFW_MOUSE_BUTTON_LEFT)))
    {
        if (!weapon->magazineInserted || magazine == 0) { message = "탄약 소진 - R키로 재장전하세요"; messageTime = 2; cooldown=.25f; GameAudio::Get().Play(GameSound::Click,.35f); }
        else
        {
            --magazine;
            weapon->rounds = magazine;
            fired = true;
            GameAudio::Get().Play(weapon->type==ItemType::Pistol?GameSound::Pistol:GameSound::Rifle,.65f);
            cooldown = 0.15f;
            // Camera selects an aim point; the second ray starts at the player's eye,
            // so the third-person camera cannot shoot around intervening cover.
            float nearest = 100, hit = 0;
            if (world.RayGround(camera.position, camera.front, nearest, hit)) nearest = hit;
            if(world.RayObstacles(camera.position,camera.front,nearest,hit))nearest=hit;
            for (const auto& enemy : enemies)
                if (enemy.health > 0 && HitBody(enemy.body, camera.position, camera.front, nearest, hit)) nearest = hit;
            if (rescue.available && rescue.health>0 &&
                HitBody(rescue.body,camera.position,camera.front,nearest,hit)) nearest=hit;
            const auto origin = Eye(player);
            const auto delta = camera.position + camera.front * nearest - origin;
            const float length = glm::length(delta);
            int victim = -1;
            glm::vec3 impactPosition(0.0f);
            if (length > 0.001f && glm::dot(delta, camera.front) > 0)
            {
                const auto direction = delta / length;
                nearest = length + 0.01f;
                if (world.RayGround(origin, direction, nearest, hit)) nearest = hit;
                if(world.RayObstacles(origin,direction,nearest,hit))nearest=hit;
                if (rescue.available && rescue.health>0 &&
                    HitBody(rescue.body,origin,direction,nearest,hit) && hit<nearest)
                    nearest=hit;
                for (std::size_t i = 0; i < enemies.size(); ++i)
                    if (enemies[i].health > 0 && HitBody(enemies[i].body, origin, direction, nearest, hit) && hit < nearest)
                    { nearest = hit; victim = static_cast<int>(i); impactPosition = origin + direction * hit; }
                message.clear();
            }
            else message = "엄폐물이 사격을 가로막고 있습니다";
            if (victim >= 0)
            {
                DamageEnemy(victim,34.f,impactPosition,player.position);
            }
            messageTime = 1;
            camera.pitch = std::clamp(camera.pitch + (aiming ? 0.7f : 1.6f), -89.0f, 89.0f);
            camera.UpdateDirection();
        }
    }

    if (rescue.available && rescue.health>0) {
        const bool wasRunning=rescue.body.IsSprinting();
        rescue.body.StopMovement();
        rescue.body.SetSprinting(false);
        bool rescueRunning=false;
        if (rescue.recruited) {
            const float yaw=glm::radians(player.rotation.y);
            rescue.target=player.position-glm::vec3(std::sin(yaw),0,std::cos(yaw))*1.8f;
            const float distance=glm::length(glm::vec2(
                player.position.x-rescue.body.position.x,
                player.position.z-rescue.body.position.z));
            rescueRunning=distance>(wasRunning?3.f:4.f);
        } else {
            rescue.moveTimer-=dt;
            if (rescue.moveTimer<=0 ||
                glm::length(glm::vec2(rescue.target.x-rescue.body.position.x,
                    rescue.target.z-rescue.body.position.z))<.8f) {
                static std::mt19937 randomEngine(std::random_device{}());
                std::uniform_real_distribution<float> angle(0.f,6.2831853f);
                std::uniform_real_distribution<float> radius(3.f,10.f);
                rescue.moveTimer=5.f;
                for (int attempt=0;attempt<12;++attempt) {
                    const float heading=angle(randomEngine),distance=radius(randomEngine);
                    glm::vec3 candidate=rescue.body.position+
                        glm::vec3(std::sin(heading)*distance,0,std::cos(heading)*distance);
                    candidate.y=world.GroundHeight(candidate.x,candidate.z);
        if (!std::isfinite(candidate.y)) continue;
                    if (world.CanOccupy(candidate,.35f,rescue.body.GetBodyHeight())) {
                        rescue.target=candidate;
                        break;
                    }
                }
            }
        }
        glm::vec3 direction=rescue.target-rescue.body.position;
        direction.y=0;
        if (glm::length(direction)>.65f) {
            direction=glm::normalize(direction);
            rescue.body.rotation.y=glm::degrees(std::atan2(direction.x,direction.z));
            const float step=.8f;
            if (!world.CanWalkTo(rescue.body.position+direction*step,.35f,rescue.body.GetBodyHeight())) {
                const glm::vec3 side(-direction.z,0,direction.x);
                if (world.CanWalkTo(rescue.body.position+side*step,.35f,rescue.body.GetBodyHeight())) direction=side;
                else if (world.CanWalkTo(rescue.body.position-side*step,.35f,rescue.body.GetBodyHeight())) direction=-side;
                else direction=glm::vec3(0);
            }
            rescue.body.SetMovement(direction,rescue.recruited?2.8f:1.35f);
            if (rescue.recruited) {
                rescue.body.SetSprinting(rescueRunning);
                if (rescueRunning) rescue.body.SetMovement(direction,rescue.body.GetSettings().runSpeed);
            }
        }
        rescue.body.Update(dt);
    }

    for (std::size_t enemyIndex = 0; enemyIndex < enemies.size(); ++enemyIndex)
    {
        auto& enemy = enemies[enemyIndex];
        enemy.fired = false;
        enemy.body.StopMovement();
        enemy.body.SetSprinting(false);
        if (enemy.health <= 0)
        {
            enemy.state = EnemyState::Dead;
            enemy.body.Update(dt);
            enemy.rifleDropRetry = (std::max)(0.f, enemy.rifleDropRetry - dt);
            if (enemy.rifle && enemy.rifleDropRetry <= 0.f) {
                if (loot.DropNear(enemy.body.position, {ItemType::Rifle,1,0,30,true},world))
                    enemy.rifle = false;
                else
                    enemy.rifleDropRetry = .25f;
            }
            enemy.deadTime += dt;
            continue;
        }
        if (scavsFriendly) {
            enemy.state = EnemyState::Patrol;
            enemy.suppressionTimer = enemy.searchTimer = 0;
            enemy.aimPitch = 0;
        }
        const bool wasCover = enemy.state == EnemyState::Cover;
        enemy.suppressionTimer = (std::max)(0.f, enemy.suppressionTimer - dt);
        enemy.coverRecheck = (std::max)(0.f, enemy.coverRecheck - dt);
        if (!scavsFriendly && fired && glm::length(player.position - enemy.body.position) < RaidConfig::EnemyGunshotHearingRange) {
            enemy.threatPosition = player.position;
            enemy.threatEyeHeight = player.GetEyeHeight();
            enemy.suppressionTimer = RaidConfig::EnemySuppressionSeconds;
        }
        if (!player.vitals.Alive()) enemy.suppressionTimer = 0;
        if (enemy.suppressionTimer <= 0) {
            enemy.hasCover = enemy.coverSettled = false;
            enemy.coverRecheck = 0;
            enemy.body.SetCrouching(false);
        }
        const Character* targetBody=&player;
        bool targetingRescue=false;
        float distance=glm::length(player.position-enemy.body.position);
        bool seesTarget=!scavsFriendly && player.vitals.Alive() && distance<RaidConfig::EnemyDetectionRange &&
            Visible(world,Eye(enemy.body),Eye(player));
        if (seesTarget && enemy.suppressionTimer > 0) {
            enemy.threatPosition = player.position;
            enemy.threatEyeHeight = player.GetEyeHeight();
        }
        if (!scavsFriendly && rescue.recruited && rescue.health>0) {
            const float rescueDistance=glm::length(rescue.body.position-enemy.body.position);
            if (rescueDistance<RaidConfig::EnemyDetectionRange && (!seesTarget || rescueDistance<distance) &&
                Visible(world,Eye(enemy.body),Eye(rescue.body))) {
                targetBody=&rescue.body;
                targetingRescue=true;
                distance=rescueDistance;
                seesTarget=true;
            }
        }
        enemy.attackTimer = (std::max)(0.0f, enemy.attackTimer - dt);
        if (seesTarget)
        {
            enemy.lastSeen = targetBody->position;
            enemy.searchTimer = RaidConfig::EnemySearchSeconds;
            const auto nextState = distance < RaidConfig::EnemyAttackRange ? EnemyState::Approach : EnemyState::Chase;
            if (nextState == EnemyState::Approach && enemy.state != EnemyState::Approach && !wasCover)
                enemy.attackTimer = (std::max)(enemy.attackTimer, enemy.reactionDelay);
            enemy.state = nextState;
        }
        else if (!scavsFriendly && fired && distance < RaidConfig::EnemyGunshotHearingRange)
        {
            // A shot reveals its source position, not visibility through cover.
            enemy.lastSeen = player.position;
            enemy.searchTimer = RaidConfig::EnemySearchSeconds;
            enemy.state = EnemyState::Search;
        }
        else if (enemy.state == EnemyState::Approach || enemy.state == EnemyState::Chase || wasCover) enemy.state = EnemyState::Search;
        if (enemy.state == EnemyState::Search)
        {
            enemy.searchTimer -= dt;
            if (enemy.searchTimer <= 0) enemy.state = EnemyState::Patrol;
        }
        bool coverPeeking = false;
        glm::vec3 coverMoveTarget = enemy.body.position;
        if (enemy.suppressionTimer > 0) {
            enemy.state = EnemyState::Cover;
            if (!wasCover) enemy.attackTimer = (std::max)(enemy.attackTimer, enemy.reactionDelay);
            if (enemy.coverRecheck <= 0) {
                const auto& settings = enemy.body.GetSettings();
                const auto threatEye = enemy.threatPosition + glm::vec3(0, enemy.threatEyeHeight, 0);
                const bool valid = enemy.hasCover && CoverProtected(world, enemy, enemy.coverPosition) &&
                    Visible(world, enemy.peekPosition + glm::vec3(0, settings.standingEyeHeight, 0), threatEye) &&
                    CoverPathClear(world, enemy.body.position, enemy.coverPosition, settings.bodyRadius, settings.crouchingBodyHeight);
                if (!valid) {
                    enemy.hasCover = FindEnemyCover(world, enemy, enemies, enemy.coverPosition, enemy.peekPosition);
                    enemy.coverSettled = false;
                    enemy.coverCycle = 0;
                }
                enemy.coverRecheck = RaidConfig::EnemyCoverRecheckSeconds + enemy.reactionDelay;
            }
            if (enemy.hasCover) {
                if (!enemy.coverSettled && glm::length(enemy.body.position - enemy.coverPosition) < .45f) {
                    enemy.coverSettled = true;
                    enemy.coverCycle = 0;
                }
                if (enemy.coverSettled) enemy.coverCycle = std::fmod(enemy.coverCycle + dt,
                    RaidConfig::EnemyCoverHideSeconds + RaidConfig::EnemyCoverPeekSeconds);
                const bool expose = enemy.coverSettled && enemy.coverCycle >= RaidConfig::EnemyCoverHideSeconds;
                coverPeeking = !enemy.coverSettled || expose;
                enemy.body.SetCrouching(!expose);
                coverMoveTarget = expose ? enemy.peekPosition : enemy.coverPosition;
            } else {
                // No reachable cover/peek pair: crouch and evade sideways while returning fire.
                auto toward = enemy.threatPosition - enemy.body.position; toward.y = 0;
                if (glm::length(toward) > .01f) toward = glm::normalize(toward);
                const float side = (static_cast<int>(enemyIndex) + static_cast<int>(elapsedSeconds / 1.2f)) % 2 ? 1.f : -1.f;
                coverMoveTarget += glm::vec3(-toward.z, 0, toward.x) * (2.f * side);
                enemy.body.SetCrouching(true);
                coverPeeking = true;
            }
        }
        if (enemy.state != EnemyState::Approach || distance > RaidConfig::EnemyPressureRange)
        {
            glm::vec3 target = enemy.state == EnemyState::Cover ? coverMoveTarget : enemy.lastSeen;
            if (enemy.state == EnemyState::Patrol)
            {
                target = enemy.home + (enemy.returning ? glm::vec3(0) : glm::vec3(4, 0, 0));
                if (glm::length(target - enemy.body.position) < 0.5f) enemy.returning = !enemy.returning;
            }
            glm::vec3 direction = target - enemy.body.position;
            direction.y = 0;
            const float remaining = glm::length(direction);
            if (remaining > (enemy.state == EnemyState::Cover ? .15f : .5f))
            {
                direction = glm::normalize(direction);
                const float step = (std::min)(.8f, remaining);
                const auto& settings = enemy.body.GetSettings();
                if (!world.CanWalkTo(enemy.body.position + direction * step, settings.bodyRadius, enemy.body.GetBodyHeight()))
                {
                    const glm::vec3 side(-direction.z, 0, direction.x);
                    if (world.CanWalkTo(enemy.body.position + side * step, settings.bodyRadius, enemy.body.GetBodyHeight())) direction = side;
                    else if (world.CanWalkTo(enemy.body.position - side * step, settings.bodyRadius, enemy.body.GetBodyHeight())) direction = -side;
                    else direction = glm::vec3(0);
                }
                const float speed = enemy.state == EnemyState::Patrol ? RaidConfig::EnemyPatrolSpeed :
                    enemy.state == EnemyState::Cover ? RaidConfig::EnemyCoverMoveSpeed :
                    enemy.state == EnemyState::Approach ? RaidConfig::EnemyApproachSpeed :
                    enemy.state == EnemyState::Chase ? RaidConfig::EnemyChaseSpeed : RaidConfig::EnemySearchSpeed;
                enemy.body.SetSprinting(enemy.state == EnemyState::Chase && glm::length(direction) > .001f);
                enemy.body.SetMovement(direction, (std::min)(speed, remaining / (std::max)(dt, .001f)));
            }
        }
        enemy.body.Update(dt);
        if(Input::IsFocused()&&enemy.health>0){
            const float transmission=Visible(world,Eye(enemy.body),camera.position)?1.f:.22f;
            enemy.movementAudio.Update(enemy.body,camera.position,camera.front,GameSound::StepHard,false,transmission);
        }else enemy.movementAudio.Reset();
        if (enemy.state == EnemyState::Cover && coverPeeking)
        {
            // Recheck the actual eye position after crouching, peeking and movement.
            targetBody = &player;
            targetingRescue = false;
            distance = glm::length(player.position - enemy.body.position);
            seesTarget = player.vitals.Alive() && distance < RaidConfig::EnemyAttackRange && Visible(world, Eye(enemy.body), Eye(player));
            if (rescue.recruited && rescue.health > 0) {
                const float rescueDistance = glm::length(rescue.body.position - enemy.body.position);
                if (rescueDistance < RaidConfig::EnemyAttackRange && (!seesTarget || rescueDistance < distance) &&
                    Visible(world, Eye(enemy.body), Eye(rescue.body))) {
                    targetBody = &rescue.body; targetingRescue = true;
                    distance = rescueDistance; seesTarget = true;
                }
            }
            if (!scavsFriendly && enemy.attackTimer == 0 && seesTarget)
            {
                const int hitPart = (static_cast<int>(enemyIndex) + static_cast<int>(elapsedSeconds)) % BodyPartCount;
                if (targetingRescue) {
                    rescue.health=(std::max)(0.f,rescue.health-40.f);rescue.hit=true;
                } else {
                    player.vitals.Damage(static_cast<BodyPart>(hitPart), 40);
                    hitReceived=true;
                    GameAudio::Get().Play(GameSound::Hit,.55f);
                }
                enemy.fired = true;
                if (Input::IsFocused()) {
                    const auto offset = Eye(enemy.body) - camera.position;
                    const float soundDistance = glm::length(offset);
                    const auto right = glm::cross(camera.front, glm::vec3(0, 1, 0));
                    const float rightLength = glm::length(right);
                    const float pan = soundDistance > .001f && rightLength > .001f ?
                        glm::dot(offset / soundDistance, right / rightLength) : 0.f;
                    const float transmission=Visible(world,Eye(enemy.body),camera.position)?1.f:.3f;
                    gunshotAudio.Play(transmission*.55f / (1.f + soundDistance * soundDistance / 100.f), pan);
                }
                enemy.attackTimer = RaidConfig::EnemyFireInterval;
            }
        }
        if (seesTarget || enemy.state == EnemyState::Cover)
        {
            const auto aimPoint = seesTarget ? Eye(*targetBody) : enemy.threatPosition + glm::vec3(0, enemy.threatEyeHeight, 0);
            const auto direction = aimPoint - Eye(enemy.body);
            enemy.body.rotation.y = glm::degrees(std::atan2(direction.x, direction.z));
            enemy.aimPitch = glm::degrees(std::atan2(direction.y, glm::length(glm::vec2(direction.x, direction.z))));
        }
    }
    // Conservative horizontal body volumes prevent living actors from walking
    // through one another or through settled corpses. Static geometry still wins.
    auto centerOf = [](const Character& body, bool dead) {
        const float yaw = glm::radians(body.rotation.y);
        return body.position + glm::vec3(std::sin(yaw), 0, std::cos(yaw)) *
            (dead ? -1.1f : body.IsLooting() ? .9f : 0.f);
    };
    auto separate = [&](Character& moving, const Character& obstacle, bool corpse) {
        if (std::abs(moving.position.y - obstacle.position.y) > 1.f) return;
        const auto delta = centerOf(moving, false) - centerOf(obstacle, corpse);
        const glm::vec2 horizontal(delta.x, delta.z);
        const float distance = glm::length(horizontal);
        const float gap = .36f + (corpse ? 1.12f : obstacle.IsLooting() ? 1.05f : .36f);
        if (distance >= gap) return;
        const glm::vec2 normal = distance > .001f ? horizontal / distance : glm::vec2(1, 0);
        auto next = moving.position + glm::vec3(normal.x, 0, normal.y) * (gap - distance + .01f);
        if(std::abs(moving.position.y-world.GroundHeight(moving.position.x,moving.position.z))<.01f) {
            const float support=world.GroundHeight(next.x,next.z);
            if(!std::isfinite(support))return;
            next.y=support;
        }
        if (world.CanOccupy(next, moving.GetSettings().bodyRadius, moving.GetBodyHeight())) {
            moving.position = next;
            moving.StopMovement();
        }
    };
    for (int pass = 0; pass < 3; ++pass) {
        for (std::size_t i = 0; i < enemies.size(); ++i) {
            auto& enemy = enemies[i];
            if (enemy.health > 0) {
                separate(enemy.body, player, false);
                if (rescue.available && rescue.health>0)
                    separate(enemy.body,rescue.body,false);
                for (std::size_t j = 0; j < enemies.size(); ++j)
                    if (i != j) separate(enemy.body, enemies[j].body, enemies[j].health <= 0);
            }
            if (!player.IsLooting() && player.vitals.Alive())
                separate(player, enemy.body, enemy.health <= 0);
        }
    }
    if (rescue.available && rescue.health>0) {
        if (player.vitals.Alive()) separate(rescue.body,player,false);
        for (const auto& enemy : enemies)
            separate(rescue.body,enemy.body,enemy.health<=0);
        CharacterVisualState visualState{rescue.health<=0,false,false,false,0,0,false};
        visualState.hit=rescue.hit;
        rescue.visual->Update(dt,rescue.body,visualState);
    }
    for (auto& enemy : enemies)
    {
        const auto delta = enemy.body.position - camera.position;
        const float distanceSquared = glm::dot(delta, delta);
        // Only visual poses are throttled. AI, physics and weapon events stay per-frame.
        const float interval = distanceSquared > 60 * 60 ? 1.0f / 15.0f :
            distanceSquared > 25 * 25 ? 1.0f / 30.0f : 0.0f;
        CharacterVisualState visualState{enemy.health<=0,true,enemy.state==EnemyState::Approach||enemy.state==EnemyState::Cover,
            enemy.fired,0,enemy.aimPitch,enemy.rifle};
        visualState.hit=enemy.hit;
        enemy.visual->Update(dt,enemy.body,visualState,interval);
        enemy.hit=false;
    }
    if (!player.vitals.Alive()) { reload = 0; aiming = false; camera.fieldOfView = 75; }
}

void CombatSystem::ResolveMelee(Player& player,const CharacterVisual& visual,const CollisionWorld& world)
{
    if(!meleeStrikePending) return;
    meleeStrikePending=false;
    const auto* weapon = ActiveWeapon();
    if(!player.vitals.Alive()||(equipped && weapon && IsWeapon(weapon->type))||melee<=0||player.IsLooting()||player.IsProne()) return;
    glm::vec3 torso,fist;float radius=0;
    if(!visual.MeleeStrikeSegment(player,torso,fist,radius)) return;
    const float reach=glm::length(fist-torso);
    const auto direction=(fist-torso)/reach;
    float nearest=reach,hit=0;
    if(world.RayGround(torso,direction,nearest,hit))nearest=hit;
    if(world.RayObstacles(torso,direction,nearest,hit,glm::vec3(radius)))nearest=hit;
    int victim=-1;
    for(std::size_t i=0;i<enemies.size();++i)
        if(enemies[i].health>0&&HitBody(enemies[i].body,torso,direction,nearest,hit,radius)&&hit<nearest) {
            nearest=hit;victim=static_cast<int>(i);
        }
    if(victim>=0) DamageEnemy(victim,25.f,torso+direction*nearest,player.position);
}

void CombatSystem::Render(Shader& shader, Camera& camera, float width, float height)
{
    if (rescue.available && rescue.health>0)
        rescue.visual->Render(rescue.body,shader,camera,width,height,glm::vec3(.78f,.72f,.55f));
    for (auto& enemy : enemies)
    {
        enemy.visual->Render(enemy.body, shader, camera, width, height, glm::vec3(0.72f, 0.43f, 0.28f));
    }
}

const Enemy* CombatSystem::Corpse(int index) const
{
    if (index < 0 || index >= static_cast<int>(enemies.size())) return nullptr;
    const auto& enemy = enemies[static_cast<std::size_t>(index)];
    return enemy.health <= 0 && enemy.deadTime >= 1.25f && enemy.body.IsGrounded() ? &enemy : nullptr;
}

int CombatSystem::FindCorpse(const Player& player, const CollisionWorld& world) const
{
    // Searching uses a taller kneeling pose; stand up before entering it.
    if (player.IsProne()) return -1;
    float nearest = 2.5f;
    int selected = -1;
    for (int i = 0; i < static_cast<int>(enemies.size()); ++i) {
        const auto* corpse = Corpse(i);
        if (!corpse) continue;
        const float yaw = glm::radians(corpse->body.rotation.y);
        const auto center = corpse->body.position - glm::vec3(std::sin(yaw), 0, std::cos(yaw)) * 1.1f;
        const float distance = glm::length(center - player.position);
        if (distance < nearest && Visible(world, Eye(player), center + glm::vec3(0, .3f, 0))) {
            nearest = distance;
            selected = i;
        }
    }
    return selected;
}

bool CombatSystem::TakeCorpseItem(int index, StackId id, Player& player)
{
    if (!Corpse(index) || !player.IsLooting() || !player.vitals.Alive()) return false;
    auto& enemy = enemies[static_cast<std::size_t>(index)];
    const auto* entry = enemy.inventory.Find(id);
    if (!entry) return false;
    const ItemStack stack = *entry;
    auto pickup = stack; pickup.slot = -100;
    if (!player.GetInventory().Pickup(pickup)) return false;
    enemy.inventory.Remove(id, stack.quantity);
    GameAudio::Get().Play(GameSound::Pickup,.3f);
    return true;
}

bool CombatSystem::TakeCorpseRifle(int index, Player& player)
{
    if (!Corpse(index) || !player.IsLooting() || !player.vitals.Alive()) return false;
    auto& enemy = enemies[static_cast<std::size_t>(index)];
    if (!enemy.rifle || !player.GetInventory().Pickup({ItemType::Rifle, 1, 0, 30, true})) return false;
    enemy.rifle = false;
    GameAudio::Get().Play(GameSound::Pickup,.35f);
    return true;
}

bool CombatSystem::LootSpaceClear(const glm::vec3& center, int ignoredCorpse) const
{
    for (int i = 0; i < static_cast<int>(enemies.size()); ++i) {
        if (i == ignoredCorpse) continue;
        const auto& enemy = enemies[static_cast<std::size_t>(i)];
        const float yaw = glm::radians(enemy.body.rotation.y);
        const auto other = enemy.body.position - (enemy.health <= 0 ? 1.1f : 0.f) *
            glm::vec3(std::sin(yaw), 0, std::cos(yaw));
        if (std::abs(center.y - other.y) < 1.f &&
            glm::length(glm::vec2(center.x-other.x, center.z-other.z)) < (enemy.health <= 0 ? 2.2f : 1.4f)) return false;
    }
    return true;
}
