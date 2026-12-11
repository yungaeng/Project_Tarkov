#pragma once
#include "../Game/Character/PlayerAppearance.h"
#include "../Graphics/Mesh.h"
#include "SkeletalAnimation.h"
#include "WeaponVisual.h"
#include "FarmingContact.h"
#include <memory>
#include <array>
#include <functional>
#include <string>
#include <vector>

class Character;
class Camera;
class Shader;

struct CharacterVisualState
{
    bool dead = false, equipped = false, aiming = false, fired = false;
    float reloadRemaining = 0, aimPitch = 0;
    bool hasWeapon = true;
    bool magazineInserted = true;
    bool hit = false;
    float meleeRemaining = 0;
    bool scriptedCorpsePose = false; // Fixed farming scene; independent of combat death selection.
    bool firstPerson = false;
    bool pistol = false;
};

class CharacterVisual
{
    friend struct CoastalCityValidation;
public:
    static constexpr float WeaponHandlingSeconds = 1.2f;
    static constexpr float MeleeSeconds = .65f;
    CharacterVisual() = default;
    ~CharacterVisual();
    CharacterVisual(const CharacterVisual&) = delete;
    CharacterVisual& operator=(const CharacterVisual&) = delete;
    void Init(PlayerAppearance appearance = PlayerAppearance::Female, const std::string& modelFolder = {});
    static std::string RoomModelFolder(int room);
    void Init(CharacterId id, PlayerAppearance legacyAppearance);
    void Update(float dt, const Character& character, const CharacterVisualState& state = {}, float poseInterval = 0.0f);
    void Render(const Character& character, Shader& shader, Camera& camera, float width, float height,
        const glm::vec3& color = glm::vec3(0.3f, 0.8f, 0.4f), bool firstPerson = false);
    void Reset();
    void SetLootPreview(bool enabled);
    void SetLootCorpseFlipped(bool enabled, const Character& character);
    void SetHideoutBedPose(bool enabled, float surfaceHeight = 0.f,
        const glm::vec3& bedCenter = glm::vec3(0));
    float HideoutBedYaw() const { return hideoutBedYaw; }
    void SetHideoutKneelPose(bool enabled);
    // Bed preview: 0=off, 1/2=room 2 target/searcher, 3/4=room 3/4 searcher, 5/6=room 3/4 target.
    void SetRoomTwoLootPose(int role);
    void FitRoomTwoLootHands(const Character& character, const Character& target,
        const CharacterVisual& targetVisual);
    void SetFarmingPresentation(bool enabled);
    // Floor searches require body clearance; authored bed poses retain their fit.
    bool BeginFarmingPair(Character& character, const Character& target, CharacterVisual& targetVisual,
        const std::function<bool(const glm::vec3&)>& placementClear = {}, bool requireClearance = false);
    bool UpdateFarmingPair(const Character& character, const Character& target, CharacterVisual& targetVisual);
    std::array<glm::vec3,4> FarmingSupports(const Character& character) const;
    glm::vec3 FirstPersonCameraPosition(const Character& character) const;
    bool MeleeStrikeSegment(const Character& character,glm::vec3& torso,glm::vec3& fist,float& radius) const;
    glm::vec3 FitLootPose(const Character& character, const Character& corpse,
        const CharacterVisual& corpseVisual,
        const std::function<bool(const glm::vec3&, float, const std::array<glm::vec3, 4>&)>& placementClear,
        float approachYaw = 180.f, float supportHeight = -1.f);
    void CenterDeathPoseOnSurface(Character& character, const glm::vec3& surfaceCenter) const;
    void AlignDeathPosePelvis(Character& character, const glm::vec3& worldPosition) const;
    void AlignLootPosePelvis(Character& character, const glm::vec3& worldPosition) const;
    void AlignLootPoseHead(Character& character, const glm::vec3& worldPosition) const;
    float FittedLootYaw() const { return lootPoseYaw; }
    bool LootPoseValid() const { return lootPoseValid; }
    float LootPoseHeight() const { return lootPoseHeight; }
    const std::array<glm::vec3, 4>& LootSupports() const { return lootSupports; }

private:
    void UploadPalette();
    void AnimateLootSearch(float dt);
    void FitLootGround(const Character& character, const MotionClip& clip);
    void FitHideoutKneel(const Character& character);
    void FitGroundSearchPose();
    glm::mat4 CorpseRootMatrix() const;
    glm::mat4 ActorMatrix(const Character& character) const;
    glm::mat4 ModelMatrix(const Character& character) const;
    std::vector<FarmingContact::Capsule> FarmingCapsules(const Character& character) const;
    void ConstrainFarmingHands(const Character& character, const Character& target, const CharacterVisual& targetVisual);
    void SampleFarmingMotion(float fraction);
    struct Assets;
    std::shared_ptr<Assets> assets;
    GLuint paletteBuffer = 0, paletteTexture = 0;
    float poseElapsed = 0;
    glm::vec2 hairOffset{0}, hairVelocity{0}, hairPreviousVelocity{0};
    glm::vec3 hairPreviousPosition{0};
    float hairPreviousYaw=0;
    bool hairInitialized=false;
    float backpackClock = 0, backpackMotion = 0;
    float bedLootMotionTime = 0;
    bool bedLootPoseInitialized = false;
    int roomTwoLootRole = 0;
    glm::mat4 roomTwoLootRoot{1};
    bool farmingPresentation = false, farmingGripValid = false;
    std::array<glm::vec3,2> farmingGrips{}, farmingGripNormals{};
    std::array<FarmingContact::SkinContact,16> skinContacts{};
    bool lootPoseValid = false;
    bool lootCorpseFlipped = false;
    glm::mat4 flippedDeathRoot{1};
    bool hideoutBedPose = false, hideoutBedPoseInitialized = false;
    float hideoutBedSurfaceHeight = 0.f;
    float hideoutBedYaw = 0.f;
    glm::vec3 hideoutBedCenter{0};
    glm::mat4 hideoutBedRoot{1};
    bool hideoutKneelPose = false, hideoutKneelPoseInitialized = false;
    bool lootPreview = false, lootPreviewInitialized = false;
    float lootPoseHeight = .75f;
    float lootPoseYaw = 180.f;
    float lootClock = 0;
    float lootGroundLift = 0;
    glm::mat4 lootInverse{1};
    std::array<glm::vec3, 2> lootHandTargets{}, lootElbows{};
    glm::vec3 lootPalmDirection{0, -1, 0};
    glm::vec3 lootSweepDirection{0};
    std::array<glm::vec3, 4> lootSupports{};
    SkeletalAnimation animation;
    WeaponVisual weapon;
    glm::mat4 weaponModel{1}; // Character-local meters, shared by IK and rendering.
    MotionPose deathRoot;
    CharacterVisualState state;
    float deathTime = 0, holdWeight = 0;
    float firstPersonAimWeight = 0;
    float motionClock = 0, aimWeight = 0, recoilTime = 1;
    float jumpWeight = 0, jumpPhase = 0, landingTime = 100;
    bool wasAirborne = false;
    float proneWeight = 0, crawlClock = 0, crawlWeight = 0;
    bool dying = false;
    bool firePending = false;
    bool hitPending = false;
    bool equipmentInitialized = false, previousEquipped = false, previousProne = false;
    bool weaponAttachmentValid = false;
    glm::mat4 weaponHandAttachment{1};
    std::array<glm::mat4, 2> neutralWeaponAttachments{glm::mat4(1), glm::mat4(1)};
    float handlingTime = 100, postureTime = 100, hitTime = 100;
    std::string postureClip, deathAnimation;
};
