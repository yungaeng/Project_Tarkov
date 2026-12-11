#pragma once
#include "../Character/Character.h"
#include "../Character/MovementAudio.h"
#include "../../Core/GunshotAudio.h"
#include "../../Animation/CharacterVisual.h"
#include "../Raid/RaidSummary.h"
#include <memory>
#include <vector>
#include <string>
class Player;
class Camera;
class LootSystem;
class Shader;
enum class EnemyState { Patrol, Chase, Approach, Search, Cover, Dead };
struct Enemy
{
    MovementAudio movementAudio;
    Character body;
    glm::vec3 home{0}, lastSeen{0};
    float health = 100, attackTimer = 1, searchTimer = 0;
    float reactionDelay = 0.4f;
    glm::vec3 threatPosition{0}, coverPosition{0}, peekPosition{0};
    float suppressionTimer = 0, coverRecheck = 0, coverCycle = 0;
    float threatEyeHeight = 1.7f;
    bool hasCover = false, coverSettled = false;
    bool returning = false;
    Inventory inventory;
    Inventory wornEquipment;
    bool rifle = true;
    float deadTime = 0;
    float rifleDropRetry = 0;
    EnemyState state = EnemyState::Patrol;
    std::unique_ptr<CharacterVisual> visual;
    bool fired = false;
    bool hit = false;
    float aimPitch = 0;
};
struct RescueSurvivor
{
    int profileIndex = -1;
    Inventory inventory;
    Character body;
    PlayerAppearance appearance = PlayerAppearance::Female;
    std::unique_ptr<CharacterVisual> visual;
    glm::vec3 target{0};
    float health = 100;
    float moveTimer = 0;
    bool available = false;
    bool recruited = false;
    bool hit = false;
};
class CombatSystem
{
public:
    void Init(const CollisionWorld& world, const glm::vec3& playerSpawn);
    bool SpawnRescueSurvivor(const glm::vec3& playerSpawn, const CollisionWorld& world, int profileIndex = 0);
    void Update(float dt, Player& player, Camera& camera, const CollisionWorld& world, LootSystem& loot, bool enabled);
    void Render(Shader& shader, Camera& camera, float width, float height);
    // Called after the current frame's skeletal pose has been evaluated.
    void ResolveMelee(Player& player,const CharacterVisual& visual,const CollisionWorld& world);
    bool CanInteractWithRescue(const Player& player, const CollisionWorld& world) const;
    bool RecruitRescue() { if (!rescue.available || rescue.recruited || rescue.health <= 0) return false; rescue.recruited = true; rescue.target = rescue.body.position; return true; }
    bool HasRecruitedRescue() const { return rescue.recruited && rescue.health > 0; }
    const Character* RescueBody() const { return rescue.available && rescue.health > 0 ? &rescue.body : nullptr; }
    PlayerAppearance RescueAppearance() const { return rescue.appearance; }
    int RescueProfile() const { return rescue.profileIndex; }
    const Inventory* RescueInventory() const { return HasRecruitedRescue() ? &rescue.inventory : nullptr; }
    const Inventory* SpawnedRescueInventory() const { return rescue.available ? &rescue.inventory : nullptr; }
    int Magazine() const { const auto* w = ActiveWeapon(); return w ? w->rounds : 0; }
    bool TryReload(Player& player);
    bool TryMelee(Player& player, const Camera& camera);
    bool Equipped() const { const auto* weapon = ActiveWeapon(); return equipped && weapon && IsWeapon(weapon->type); }
    bool HasWeapon() const { return carried && (carried->At(-1) || carried->At(-2) || carried->At(-3)); }
    bool HasRifle() const { return carried && (carried->At(-1) || carried->At(-2)); }
    void SetLoadout(Inventory& inventory) { carried = &inventory; activeSlot = inventory.At(-1) ? -1 : inventory.At(-2) ? -2 : -3; equipped = ActiveWeapon() != nullptr; }
    const ItemStack* ActiveWeapon() const { return carried ? carried->At(activeSlot) : nullptr; }
    bool ShowFireMode() const { return fireModeDisplayTime>0; }
    const char* FireModeName() const { const auto* w = ActiveWeapon(); return !w ? "비무장" : w->fireMode == FireMode::Safe ? "안전" : w->fireMode == FireMode::Auto ? "연발" : "단발"; }
    bool Aiming() const { return aiming; }
    bool Fired() const { return fired; }
    float ReloadTime() const { return reload; }
    bool HitReceived() const { return hitReceived; }
    float MeleeTime() const { return melee; }
    const std::string& Message() const { return message; }
    void SetScavsFriendly(bool friendly) { scavsFriendly = friendly; }
    bool ScavsFriendly() const { return scavsFriendly; }
    int FindTalkableScav(const Player& player, const CollisionWorld& world) const;
    int LivingEnemies() const;
    const std::vector<Enemy>& Enemies() const {return enemies;}
    const std::vector<KillRecord>& KillRecords() const { return kills; }
    int FindCorpse(const Player& player, const CollisionWorld& world) const;
    const Enemy* Corpse(int index) const;
    Enemy* EditableCorpse(int index) { return Corpse(index) ? &enemies[static_cast<std::size_t>(index)] : nullptr; }
    bool TakeCorpseItem(int index, StackId id, Player& player);
    bool TakeCorpseRifle(int index, Player& player);
    bool LootSpaceClear(const glm::vec3& center, int ignoredCorpse) const;
    void CancelInput() { reload = melee = handling = 0; aiming = false; meleeStrikePending=false; }
    void Reset() { carried = nullptr; gunshotAudio.Reset(); enemies.clear(); kills.clear(); rescue = RescueSurvivor{}; elapsedSeconds = 0; CancelInput(); }
private:
    bool scavsFriendly = false;
    GunshotAudio gunshotAudio;
    std::vector<Enemy> enemies;
    std::vector<KillRecord> kills;
    RescueSurvivor rescue;
    Inventory* carried = nullptr;
    int activeSlot = -1;
    StackId reloadWeapon = 0, reloadMagazine = 0;
    int magazine = 30;
    bool equipped = true, aiming = false;
    bool fired = false;
    bool hitReceived = false;
    float melee = 0, handling = 0;
    glm::vec3 meleeDirection{0,0,1};
    bool meleeStrikePending = false;
    void DamageEnemy(int index,float amount,const glm::vec3& impact,const glm::vec3& attacker);
    float fireModeDisplayTime = 0;
    float cooldown = 0, reload = 0, messageTime = 0, elapsedSeconds = 0;
    std::string message;
};
