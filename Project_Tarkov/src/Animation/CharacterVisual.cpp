#include "../Core/LoadingTimer.h"
#include "../Core/AssetLifetime.h"
#include "../Core/AssetCatalog.h"
#include "../Core/RuntimePaths.h"
#include "../Core/Logger.h"
#include "CharacterVisual.h"
#include "../Game/Character/Character.h"
#include "../Graphics/Renderer.h"
#include "../Graphics/Texture.h"
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/quaternion.hpp>
#include <stdexcept>
#include <algorithm>
#include <cmath>
#include <array>
#include <vector>
#include <unordered_map>
#include <limits>
#include <filesystem>
#include <fstream>

namespace
{
    struct CellKey
    {
        int x = 0;
        int z = 0;
        bool operator==(const CellKey& other) const noexcept { return x == other.x && z == other.z; }
    };

    struct CellKeyHash
    {
        std::size_t operator()(const CellKey& key) const noexcept
        {
            const std::size_t h1 = static_cast<std::size_t>(key.x >= 0 ? 2 * key.x : -2 * key.x - 1);
            const std::size_t h2 = static_cast<std::size_t>(key.z >= 0 ? 2 * key.z : -2 * key.z - 1);
            return h1 * 131071u + h2;
        }
    };

    void AddTriangle(std::vector<Vertex>& vertices, const glm::vec3& a,
        const glm::vec3& b, const glm::vec3& c)
    {
        const auto normal = glm::normalize(glm::cross(b - a, c - a));
        for (const auto& position : {a, b, c}) {
            Vertex vertex{};
            vertex.pos = position;
            vertex.normal = normal;
            vertices.push_back(vertex);
        }
    }

    void AddQuad(std::vector<Vertex>& vertices, const glm::vec3& a,
        const glm::vec3& b, const glm::vec3& c, const glm::vec3& d)
    {
        AddTriangle(vertices, a, b, c);
        AddTriangle(vertices, a, c, d);
    }

    void CreateBackpackShell(Mesh& mesh)
    {
        // Rounded rectangular cross sections: tapered base and padded top.
        std::vector<Vertex> vertices;
        constexpr int segments = 24;
        const float heights[] = {-.28f, -.25f, -.19f, .18f, .23f, .25f};
        const float widths[] = {.12f, .17f, .19f, .18f, .16f, .11f};
        const float depths[] = {.065f, .105f, .12f, .115f, .09f, .055f};
        auto point = [&](int ring, int step) {
            const float angle = step * 6.2831853f / segments;
            const float c = std::cos(angle), sn = std::sin(angle);
            return glm::vec3(widths[ring] * std::copysign(std::pow(std::abs(c), .5f), c),
                heights[ring], depths[ring] * std::copysign(std::pow(std::abs(sn), .5f), sn));
        };
        for (int ring = 0; ring < 5; ++ring)
            for (int i = 0; i < segments; ++i)
                AddQuad(vertices, point(ring,i), point(ring+1,i), point(ring+1,i+1), point(ring,i+1));
        for (int i = 0; i < segments; ++i) {
            AddTriangle(vertices, {0,heights[0],0}, point(0,i), point(0,i+1));
            AddTriangle(vertices, {0,heights[5],0}, point(5,i+1), point(5,i));
        }
        mesh.Create(vertices);
    }

}

struct CharacterVisual::Assets
{
    Mesh mesh, backpack, backpackDetail;
    Texture texture;
    Texture appearanceTexture;
    bool appearanceEnabled=false;
    float hairAmplitude=.8f;
    float lashStrength=1.f;
    std::array<glm::vec4,2> eyeLayout{};
    Texture equipmentTexture;
    bool equipmentTextured = false;
    bool shellWardrobe = false;
    bool shellBraCoversTorso = true;
    float shellBootTop = 25.f, shellTrouserHem = 12.f;
    int coverageHairFirstBone = 256;
    bool fittedUnderwear = false, maleUnderwear = false;
    float hotpantsHem = 84.f;
    glm::vec3 underwearFit{82.8f,108.f,13.f};
    std::array<int,4> coverageBones{{-1,-1,-1,-1}};
    glm::vec3 materialColor{1.f};
    MotionClip bedLootEnemyClip, bedLootPlayerClip, bedLootPlayerLoopClip, bedLootThirdClip, bedLootFourthClip;
    MotionClip bedLootThirdTargetClip, bedLootFourthTargetClip;
    MotionClip deathClip, lootClip, lootSearchClip, hideoutKneelClip, reloadClip, aimClip, recoilClip;
    MotionClip crawlClip, unarmedProneClip;
};

CharacterVisual::~CharacterVisual() { Reset(); }

std::string CharacterVisual::RoomModelFolder(int room)
{
    if (room == 2) return "Models/Player/FitnessTrainer/";
    if (room == 3) return "Models/Player/FacilitiesEngineer/";
    return {};
}

void CharacterVisual::Init(CharacterId id, PlayerAppearance legacyAppearance)
{
    if (!IsCharacterId(static_cast<int>(id))) throw std::runtime_error("Invalid character ID");
    // Stable save identities select the approved six-head mannequin variants.
    static const char* folders[]{AssetCatalog::Models_Player_KoreanSurvivor, AssetCatalog::Models_Player_CombatMedic,
        AssetCatalog::Models_Player_FacilitiesEngineer, AssetCatalog::Models_Player_FitnessTrainer};
    Init(legacyAppearance, folders[static_cast<int>(id)]);
}

void CharacterVisual::Init(PlayerAppearance appearance, const std::string& modelFolder)
{
    LoadingTimer loadingTimer("Character visual");
    Reset();
    const std::string folder = !modelFolder.empty() ? modelFolder :
        appearance == PlayerAppearance::Male ? AssetCatalog::Models_Player_Male : AssetCatalog::Models_Player_Female;
    if (!animation.LoadModel(AssetCatalog::Models_Player_HumanoidRig) ||
        !animation.LoadAppearance(folder + "character.mesh") ||
        !animation.LoadClip("idle", AssetCatalog::Animations_Characters_Locomotion_Idle_fbx) ||
        !animation.LoadClip("walk", AssetCatalog::Animations_Characters_Locomotion_Walking_fbx) ||
        !animation.LoadClip("run", AssetCatalog::Animations_Characters_Locomotion_Fast_Run_fbx) ||
        !animation.LoadClip("crouch", AssetCatalog::Animations_Characters_Locomotion_Crouched_Walking_fbx))
        throw std::runtime_error(animation.Error());
    const auto load = [&](const std::string& id,const std::string& file) {
        if (!animation.LoadClip(id,std::string(AssetCatalog::ImportedMixamo)+file+".fbx"))
            throw std::runtime_error(animation.Error());
    };
    const char* directions[]={"forward","forward right","right","backward right","backward","backward left","left","forward left"};
    for(int i=0;i<8;++i) {
        for(const char* gait:{"walk","run","sprint"}) load(std::string(gait)+std::to_string(i),std::string(gait)+" "+directions[i]);
        load("crouch"+std::to_string(i),std::string("walk crouching ")+directions[i]);
    }
    for(const auto& entry:{std::pair<const char*,const char*>{"aim_idle","idle aiming"},
        {"crouch_idle","idle crouching"},{"crouch_aim","idle crouching aiming"},
        {"jump_start","jump up"},{"jump_loop","jump loop"},{"jump_land","jump down"},
        {"death_front","death from the front"},{"death_back","death from the back"},
        {"death_crouch","death crouching headshot front"},{"kneel","Rifle_Kneel_Idle"},
        {"kneel_aim","Rifle_Kneel_To_Aim"},{"prone","Prone_Idle"},{"prone_fire","Prone_Firing_Rifle"},
        {"prone_reload","Prone_Reloading"},{"equip","Rifle_Pull_Out"},{"holster","Rifle_Put_Away"},
        {"to_prone","Rifle_Kneel_To_Prone"},{"from_prone","Rifle_Prone_To_Kneel"}}) load(entry.first,entry.second);
    for(const auto& entry:{std::pair<const char*,const char*>{"unarmed_idle","Idle_Loop"},
        {"unarmed_walk","Walk_Loop"},{"unarmed_run","Sprint_Loop"},{"melee","Punch_Cross"},
        {"hit","Hit_Chest"},{"unarmed_crouch","Crouch_Fwd_Loop"},
        {"unarmed_crouch_idle","Crouch_Idle_Loop"},{"unarmed_jump_start","Jump_Start"},
        {"unarmed_jump_loop","Jump_Loop"},{"unarmed_jump_land","Jump_Land"},
        {"unarmed_death","Death01"}})
        if(!animation.LoadClip(entry.first,AssetCatalog::ImportedQuaternius,entry.second))
            throw std::runtime_error(animation.Error());
    static std::unordered_map<std::string, std::weak_ptr<Assets>> caches;
    auto& cache = caches[folder];
    assets = cache.lock();
    if (!assets)
    {
        auto shared = std::make_shared<Assets>();
        shared->lashStrength=(folder.find("Male")!=std::string::npos || folder.find("GoldenMerchant")!=std::string::npos)?.35f:1.f;
        std::ifstream appearance(RuntimePaths::Asset(folder + "appearance.cfg"));
        if(appearance) {
            std::ifstream mask(RuntimePaths::Asset(folder+"appearance.mask"),std::ios::binary);
            if(!mask)throw std::runtime_error("Appearance mask missing");
            std::string magic;appearance>>magic>>shared->hairAmplitude;
            if(magic!="TKCOLOR02" || !std::isfinite(shared->hairAmplitude) || shared->hairAmplitude<0 || shared->hairAmplitude>4)throw std::runtime_error("Invalid appearance configuration");
            for(auto& eye:shared->eyeLayout) {
                appearance>>eye.x>>eye.y>>eye.z>>eye.w;
                for(int k=0;k<4;++k)if(!std::isfinite(eye[k]))throw std::runtime_error("Invalid eye layout");
                if(!appearance || eye.z<=0 || eye.w<=0)throw std::runtime_error("Invalid eye bounds");
            }
            if(!shared->appearanceTexture.Load((folder+"appearance.png").c_str()))throw std::runtime_error("Appearance texture load failed");
            shared->appearanceEnabled=true;
        }
        std::ifstream material(RuntimePaths::Asset(folder + "character.material"));
        if (material) {
            std::string magic;
            glm::vec3 rgb;
            if (!(material >> magic >> rgb.r >> rgb.g >> rgb.b) || magic != "TKMAT01" ||
                !std::isfinite(rgb.r) || !std::isfinite(rgb.g) || !std::isfinite(rgb.b) ||
                rgb.r < 0.f || rgb.r > 1.f || rgb.g < 0.f || rgb.g > 1.f || rgb.b < 0.f || rgb.b > 1.f)
                throw std::runtime_error("Invalid character material");
            shared->materialColor = rgb;
        } else if (!shared->texture.Load((folder + "character.png").c_str())) {
            throw std::runtime_error("Character texture load failed");
        }
        std::ifstream equipment(RuntimePaths::Asset(folder + "equipment.png"), std::ios::binary);
        if (equipment) {
            equipment.close();
            if (!shared->equipmentTexture.Load((folder + "equipment.png").c_str()))
                throw std::runtime_error("Equipment texture load failed");
            shared->equipmentTextured = true;
        }
        CreateBackpackShell(shared->backpack);
        std::ifstream shell(RuntimePaths::Asset(folder + "surface.coverage"));
        if (shell) {
            std::string magic;int male=0;
            if (!(shell>>magic>>male>>shared->shellBootTop>>shared->shellTrouserHem>>
                shared->coverageBones[0]>>shared->coverageBones[1]>>shared->coverageBones[2]>>shared->coverageBones[3]>>shared->coverageHairFirstBone) ||
                (magic!="TKSHELL1" && magic!="TKSHELL2") || (male!=0 && male!=1) || !shared->equipmentTextured ||
                !std::isfinite(shared->shellBootTop) || !std::isfinite(shared->shellTrouserHem) ||
                shared->shellBootTop<5.f || shared->shellBootTop>30.f || shared->shellTrouserHem<5.f || shared->shellTrouserHem>30.f ||
                shared->coverageHairFirstBone<0 || shared->coverageHairFirstBone>static_cast<int>(animation.BoneCount()) ||
                std::any_of(shared->coverageBones.begin(),shared->coverageBones.end(),
                    [&](int bone){return bone<0 || bone>=static_cast<int>(animation.BoneCount());}))
                throw std::runtime_error("Invalid shell wardrobe coverage");
            if (magic=="TKSHELL2") {
                int coverBra=0;
                if (!(shell>>coverBra) || (coverBra!=0 && coverBra!=1))
                    throw std::runtime_error("Invalid bra skin coverage");
                shared->shellBraCoversTorso=coverBra!=0;
            }
            shared->shellWardrobe=true;shared->maleUnderwear=male!=0;
        }
        std::ifstream wardrobe(RuntimePaths::Asset(folder + "wardrobe.material"));
        if (wardrobe) {
            std::string magic;
            int male = 0;
            if (!(wardrobe >> magic >> shared->hotpantsHem >> shared->underwearFit.x >>
                shared->underwearFit.y >> male >> shared->underwearFit.z >> shared->coverageBones[0] >>
                shared->coverageBones[1] >> shared->coverageBones[2] >> shared->coverageBones[3]) || magic != "TKWARD02" ||
                !std::isfinite(shared->hotpantsHem) || !std::isfinite(shared->underwearFit.x) ||
                !std::isfinite(shared->underwearFit.y) || !std::isfinite(shared->underwearFit.z) ||
                shared->hotpantsHem < 60.f || shared->hotpantsHem > 115.f ||
                shared->underwearFit.x < 60.f || shared->underwearFit.y <= shared->underwearFit.x ||
                shared->underwearFit.y > 140.f || shared->underwearFit.z < 5.f || shared->underwearFit.z > 30.f ||
                (male != 0 && male != 1) || std::any_of(shared->coverageBones.begin(),shared->coverageBones.end(),
                    [](int bone) { return bone < 0 || bone >= 256; })) throw std::runtime_error("Invalid wardrobe fitting material");
            shared->fittedUnderwear = true;
            shared->maleUnderwear = male != 0;
        }
        shared->backpackDetail.CreateCube();
        shared->deathClip.Load(AssetCatalog::Animations_Characters_Death_anim);
        shared->crawlClip.Load(AssetCatalog::Animations_Characters_ProneCrawl_anim);
        shared->unarmedProneClip.Load(AssetCatalog::Animations_Characters_UnarmedProne_anim);
        shared->lootClip.Load(AssetCatalog::Animations_Characters_CorpseLoot_anim);
        shared->lootSearchClip.Load(AssetCatalog::Animations_Characters_CorpseSearch_anim);
        shared->bedLootEnemyClip.Load(AssetCatalog::Animations_Characters_BedLootEnemy_anim);
        shared->bedLootPlayerClip.Load(AssetCatalog::Animations_Characters_BedLootPlayer_anim);
        shared->bedLootPlayerLoopClip.Load(AssetCatalog::Animations_Characters_BedLootPlayerLoop_anim);
        shared->bedLootThirdClip.Load(AssetCatalog::Animations_Characters_BedLootThird_anim);
        shared->bedLootFourthClip.Load(AssetCatalog::Animations_Characters_BedLootFourth_anim);
        shared->bedLootThirdTargetClip.Load(AssetCatalog::Animations_Characters_BedLootThirdTarget_anim);
        shared->bedLootFourthTargetClip.Load(AssetCatalog::Animations_Characters_BedLootFourthTarget_anim);
        shared->hideoutKneelClip.Load(AssetCatalog::Animations_Characters_HideoutKneel_anim);
        shared->reloadClip.Load(AssetCatalog::Animations_Characters_RifleReload_anim);
        shared->aimClip.Load(AssetCatalog::Animations_Characters_RifleAim_anim);
        shared->recoilClip.Load(AssetCatalog::Animations_Characters_RifleRecoil_anim);
        animation.CreateMesh(shared->mesh);
        assets = shared;
        cache = shared;
        AssetLifetime::Retain(shared);
    }
    weapon.Init();
    animation.Update(0.15f, "idle", true, false);
    animation.RefreshPose();
    // Calibrate both weapon sockets against the same neutral body pose.
    // A weapon switch may begin inside a draw/holster clip; never derive its
    // attachment from that frame or reuse a rifle socket for the pistol.
    const glm::vec3 referenceScale(CharacterSettings{}.modelScale);
    const auto neutralPose=animation.LocalPose();
    for (int type=0;type<2;++type) {
        animation.RestoreLocalPose(neutralPose);
        weapon.SetPistol(type==1);
        const auto shoulder=animation.NodePosition("RightArm")*referenceScale+glm::vec3(.035f,-.035f,.08f);
        weaponModel=weapon.ModelMatrix(glm::translate(glm::mat4(1),shoulder),true);
        const auto rightGrip=glm::vec3(weaponModel*glm::vec4(weapon.FiringGrip(),1))/referenceScale;
        const auto leftGrip=glm::vec3(weaponModel*glm::vec4(weapon.SupportGrip(),1))/referenceScale;
        animation.SolveArm("Right",rightGrip,(shoulder+glm::vec3(-.18f,-.36f,.08f))/referenceScale,
            glm::vec3(weaponModel*glm::vec4(1,0,.4f,0))/referenceScale,1);
        animation.SolveArm("Left",leftGrip,(shoulder+glm::vec3(.30f,-.34f,.16f))/referenceScale,
            glm::vec3(weaponModel*glm::vec4(-.3f,0,1,0))/referenceScale,1);
        animation.RefreshPose();
        neutralWeaponAttachments[type]=glm::inverse(glm::scale(glm::mat4(1),referenceScale)*animation.NodeTransform("RightHand"))*weaponModel;
    }
    weapon.SetPistol(false);
    weaponHandAttachment=neutralWeaponAttachments[0];
    weaponAttachmentValid=true;
    animation.ResetToBindPose();
    animation.Update(.15f,"unarmed_idle",true,false);
    animation.RefreshPose();
    GLint limit = 0;
    glGetIntegerv(GL_MAX_TEXTURE_BUFFER_SIZE, &limit);
    if (animation.Palette().size() * 4 > static_cast<size_t>(limit))
        throw std::runtime_error("Bone palette exceeds GPU capacity");
    glGenBuffers(1, &paletteBuffer);
    glGenTextures(1, &paletteTexture);
    UploadPalette();
    glActiveTexture(GL_TEXTURE7);
    glBindTexture(GL_TEXTURE_BUFFER, paletteTexture);
    glTexBuffer(GL_TEXTURE_BUFFER, GL_RGBA32F, paletteBuffer);
    glActiveTexture(GL_TEXTURE0);
}

void CharacterVisual::UploadPalette()
{
    const auto& palette = animation.Palette();
    glBindBuffer(GL_TEXTURE_BUFFER, paletteBuffer);
    // Orphan the small palette buffer to avoid waiting on the preceding draw.
    glBufferData(GL_TEXTURE_BUFFER, palette.size() * sizeof(glm::mat4), nullptr, GL_STREAM_DRAW);
    glBufferSubData(GL_TEXTURE_BUFFER, 0, palette.size() * sizeof(glm::mat4), palette.data());
}

void CharacterVisual::SampleFarmingMotion(float fraction)
{
    const MotionClip& loop = roomTwoLootRole == 3 ? assets->bedLootThirdClip :
        roomTwoLootRole == 4 ? assets->bedLootFourthClip :
        roomTwoLootRole == 2 ? assets->bedLootPlayerLoopClip : assets->lootSearchClip;
    if (roomTwoLootRole == 3 || roomTwoLootRole == 4)
        animation.ApplyModelSpaceMotion(loop,loop.Duration()*fraction);
    else animation.ApplyWaistMotion(loop,loop.Duration()*fraction);
}

void CharacterVisual::Update(float dt, const Character& character, const CharacterVisualState& next, float poseInterval)
{
    if (!assets) return;
    // Run secondary motion every frame, including throttled pose/early-return paths.
    if(std::isfinite(dt) && dt>0) {
        const float yaw=character.rotation.y;
        float turn=std::remainder(yaw-hairPreviousYaw,360.f);
        const auto delta=character.position-hairPreviousPosition;
        if(!hairInitialized || dt>.25f || glm::length(delta)>2.5f || std::abs(turn)>120.f) {
            hairOffset=hairVelocity=hairPreviousVelocity=glm::vec2(0);hairInitialized=true;
        } else {
            const float angle=glm::radians(yaw),c=std::cos(angle),s=std::sin(angle);
            const auto v=delta/dt;
            const glm::vec2 local(c*v.x-s*v.z,s*v.x+c*v.z);
            glm::vec2 target=-local*.22f-(local-hairPreviousVelocity)*.04f;
            target.x-=turn/dt*.003f;
            if(next.dead || character.IsLooting() || roomTwoLootRole!=0 || hideoutBedPose)target=glm::vec2(0);
            const float max=assets->hairAmplitude;
            if(glm::length(target)>max && max>0)target*=max/glm::length(target);
            const float elapsed=(std::min)(dt,.1f);
            const int steps=(std::max)(1,static_cast<int>(std::ceil(elapsed*120.f)));
            const float step=elapsed/steps;
            for(int i=0;i<steps;++i) {
                hairVelocity+=((target-hairOffset)*70.f-hairVelocity*16.f)*step;
                hairOffset+=hairVelocity*step;
                const float length=glm::length(hairOffset);
                if(length>max && length>0){hairOffset*=max/length;hairVelocity*=.5f;}
            }
            hairPreviousVelocity=local;
        }
        hairPreviousPosition=character.position;hairPreviousYaw=yaw;
    }
    for (auto& contact : skinContacts) contact.Advance(std::isfinite(dt) ? dt : 0.f);
    if (state.pistol != next.pistol) {
        weaponHandAttachment = neutralWeaponAttachments[next.pistol ? 1 : 0];
        weaponAttachmentValid = true;
        handlingTime = 0;
    }
    state = next;
    weapon.SetPistol(state.pistol);
    weapon.SetSupportInset(0);
    // Smooth, bounded secondary motion; stop oscillation on death.
    const float packMoving = character.IsMoving() && !state.dead && !character.IsLooting() ? 1.f : 0.f;
    backpackMotion += (packMoving - backpackMotion) * (1.f - std::exp(-dt * 7.f));
    if (!state.dead) backpackClock = std::fmod(backpackClock + dt * (character.IsSprinting() ? 11.f : 7.f), 6.2831853f);

    state.equipped = state.equipped && state.hasWeapon;
    if (!state.equipped) {
        state.aiming = state.fired = false;
        state.reloadRemaining = 0;
        firePending = false;
    } else state.meleeRemaining = 0;
    weapon.SetMagazineInserted(state.magazineInserted);
    recoilTime = state.fired ? 0 : recoilTime + dt;
    firePending |= state.fired;
    hitPending |= state.hit;
    if (roomTwoLootRole != 0) {
        state.hasWeapon = state.equipped = false;
        weapon.Update(dt,false,false,0,false,false,true);
        if (roomTwoLootRole >= 3) {
            const MotionClip& clip = roomTwoLootRole == 3 ? assets->bedLootThirdClip :
                roomTwoLootRole == 4 ? assets->bedLootFourthClip :
                roomTwoLootRole == 5 ? assets->bedLootThirdTargetClip : assets->bedLootFourthTargetClip;
            if (clip.Duration() > 0)
                bedLootMotionTime = std::fmod(bedLootMotionTime + dt, clip.Duration());
            animation.ApplyModelSpaceMotion(clip, bedLootMotionTime);
            if (!bedLootPoseInitialized) {
                const auto root = clip.Sample("Root", 0);
                roomTwoLootRoot = glm::translate(glm::mat4(1), root.position *
                    character.scale * (character.GetSettings().modelScale / .01f));
                const auto model=glm::scale(roomTwoLootRoot,character.scale*character.GetSettings().modelScale);
                float bottom=std::numeric_limits<float>::max();
                for(const auto& vertex:animation.Vertices())
                    bottom=(std::min)(bottom,glm::vec3(model*glm::vec4(vertex.position.x,vertex.position.y,vertex.position.z,1)).y);
                if(std::isfinite(bottom)) roomTwoLootRoot[3].y-=bottom;
                // Fit once. Re-fitting each frame would slide the planted knees.
                bedLootPoseInitialized=true;
            }
            UploadPalette();
            return;
        }
        if (!bedLootPoseInitialized) {
            animation.ResetToBindPose();
            const MotionClip& bedLootClip = roomTwoLootRole == 1 ? assets->bedLootEnemyClip : assets->bedLootPlayerClip;
            animation.ApplyMotion(bedLootClip,
                0,1,true,false);
            // Imported rigs do not share the Euler axes assumed by the original preview.
            // Establish the torso and leg directions in model space, parent before child.
            const bool enemy = roomTwoLootRole == 1;
            if (roomTwoLootRole != 3 && roomTwoLootRole != 4) {
                animation.AimBoneDirection("Hips","Spine",enemy ? glm::vec3(0,.12f,1) : glm::vec3(0,1,.08f));
                animation.AimBoneDirection("Spine","Spine1",enemy ? glm::vec3(0,0,1) : glm::vec3(0,1,.15f));
                animation.AimBoneDirection("Spine1","Spine2",enemy ? glm::vec3(0,0,1) : glm::vec3(0,1,.15f));
                animation.AimBoneDirection("Spine2","Neck",enemy ? glm::vec3(0,.08f,1) : glm::vec3(0,1,.1f));
                animation.AimBoneDirection("Neck","Head",enemy ? glm::vec3(0,.4f,1) : glm::vec3(0,1,.1f));
                for (const std::string side : {"Left", "Right"}) {
                    const float kneeSpread = enemy ? (side == "Left" ? .20f : -.20f) : 0.f;
                    animation.AimBoneDirection(side + "UpLeg",side + "Leg",
                        glm::normalize(glm::vec3(kneeSpread,-.98f,.08f)));
                    animation.AimBoneDirection(side + "Leg",side + "Foot",glm::vec3(0,.12f,-1));
                    animation.AimBoneDirection(side + "Foot",side + "ToeBase",glm::vec3(0,-.15f,-1));
                }
            }
            if (enemy) {
                const float kneeY = .5f * (animation.NodePosition("LeftLeg").y + animation.NodePosition("RightLeg").y);
                for (const std::string side : {"Left", "Right"}) {
                    const auto shoulder = animation.NodePosition(side + "Arm");
                    const auto elbow = animation.NodePosition(side + "ForeArm");
                    const float armLength = glm::length(elbow - shoulder) +
                        glm::length(animation.NodePosition(side + "Hand") - elbow);
                    // Hands forward of the shoulders; elbows bend outward, fingers forward.
                    const auto hand = glm::vec3(shoulder.x,kneeY,shoulder.z + armLength * .22f);
                    const auto pole = shoulder + glm::vec3(side == "Left" ? armLength * .3f : -armLength * .3f,
                        -armLength * .5f,-armLength * .2f);
                    animation.SolveArm(side,hand,pole,glm::vec3(0,0,1),1);
                }
            }
            animation.RefreshVertices();
            const auto scale = character.scale * character.GetSettings().modelScale;
            const auto hips = animation.NodePosition("Hips") * scale;
            float bottom = (std::numeric_limits<float>::max)();
            for (const auto& vertex : animation.Vertices())
                bottom = (std::min)(bottom,vertex.position.y * scale.y);
            if (!std::isfinite(bottom) || animation.Vertices().empty()) bottom = 0;
            roomTwoLootRoot = glm::translate(glm::mat4(1),glm::vec3(-hips.x,-bottom,-hips.z));
            animation.CapturePose();
            bedLootPoseInitialized = true;
        }
        if (roomTwoLootRole >= 2) {
            const auto& loop = roomTwoLootRole == 2 ? assets->bedLootPlayerLoopClip : assets->lootSearchClip;
            if (loop.Duration() > 0) {
                bedLootMotionTime = std::fmod(bedLootMotionTime + dt, loop.Duration());
                animation.ApplyWaistMotion(loop, bedLootMotionTime);
            }
        }
        UploadPalette();
        return;
    }
    if (hideoutBedPose) {
        weapon.Update(dt,false,false,0,false,false,true);
        if (!hideoutBedPoseInitialized) {
            animation.ResetToBindPose();
            animation.ApplyMotion(assets->deathClip,assets->deathClip.Duration(),1,true,false);
            hideoutBedRoot=assets->deathClip.Sample("Root",assets->deathClip.Duration()).Matrix();
            hideoutBedRoot[3].x=0.f;
            hideoutBedRoot[3].y=0.f;
            hideoutBedRoot[3].z=0.f;
            const auto head=animation.NodePosition("Head");
            const auto feet=(animation.NodePosition("RightFoot")+animation.NodePosition("LeftFoot"))*.5f;
            auto pointsHeadToPillow=[&](float yaw) {
                const auto candidate=glm::rotate(hideoutBedRoot,glm::radians(yaw),glm::vec3(0,1,0));
                const auto candidateHead=glm::vec3(candidate*glm::vec4(head,1));
                const auto candidateFeet=glm::vec3(candidate*glm::vec4(feet,1));
                return candidateHead.z<candidateFeet.z;
            };
            const float bedYaw=pointsHeadToPillow(0.f)?0.f:180.f;
            hideoutBedYaw=bedYaw;
            hideoutBedRoot=glm::rotate(hideoutBedRoot,glm::radians(bedYaw),glm::vec3(0,1,0));
            const glm::vec3 modelScale=character.scale*character.GetSettings().modelScale;
            const auto localHead=glm::vec3(hideoutBedRoot*glm::vec4(head*modelScale,1));
            // ActorMatrix applies this root in world metres, before mesh scale.
            hideoutBedRoot[3].x=hideoutBedCenter.x-character.position.x-localHead.x;
            hideoutBedRoot[3].z=hideoutBedCenter.z-character.position.z-.78f-localHead.z;
            float minimum=(std::numeric_limits<float>::max)();
            for (const auto& vertex : animation.Vertices()) {
                const glm::vec3 position(vertex.position.x,vertex.position.y,vertex.position.z);
                minimum=(std::min)(minimum,
                    (hideoutBedRoot*glm::vec4(position*modelScale,1)).y);
            }
            hideoutBedRoot[3].y=hideoutBedSurfaceHeight-character.position.y-minimum;
            hideoutBedPoseInitialized=true;
        }
        UploadPalette();
        return;
    }
    if (state.dead)
    {
        weapon.Update(dt, state.equipped, false, 0, false, false, true);
        if (!dying) {
            if(state.scriptedCorpsePose) animation.ResetToBindPose();
            animation.CapturePose(); dying=true; deathTime=0;lootCorpseFlipped=false;
            deathAnimation=(state.scriptedCorpsePose||character.IsProne())?"":!state.equipped?"unarmed_death":character.IsCrouching()?"death_crouch":
                (static_cast<int>(std::abs(character.position.x+character.position.z))%2?"death_front":"death_back");
        }
        const float duration=deathAnimation.empty()?assets->deathClip.Duration():animation.ClipDuration(deathAnimation);
        if(deathTime>=duration) return;
        deathTime=(std::min)(duration,deathTime+dt);
        const auto previousHand = animation.NodePosition("RightHand");
        const float blend = std::clamp(deathTime / .65f, 0.f, 1.f);
        if(deathAnimation.empty())
            animation.ApplyMotion(assets->deathClip, deathTime, blend * blend * (3.f - 2.f * blend), true, true, false);
        else animation.ApplyClip(deathAnimation,deathTime,blend*blend*(3.f-2.f*blend),false,false,true);
        animation.RefreshPose();
        weaponModel[3] += glm::vec4((animation.NodePosition("RightHand") - previousHand) *
            character.scale * character.GetSettings().modelScale, 0);
        deathRoot = deathAnimation.empty()?assets->deathClip.Sample("Root",deathTime,true):MotionPose{};
        // Keep the rotated mesh above the feet/support plane, including crouched deaths.
        const auto rotation = MotionPose{glm::vec3(0), deathRoot.rotation}.Matrix();
        const float minimum = animation.MinimumHeight(glm::scale(rotation,
            character.scale * character.GetSettings().modelScale));
        deathRoot.position.y = (std::max)(deathRoot.position.y, -minimum + 0.01f);
        UploadPalette();
        return;
    }
    if (character.IsLooting()) {
        // Keep the knees planted while searching the waist pockets.
        if (hideoutKneelPose) {
            if (!hideoutKneelPoseInitialized) {
                animation.ResetToBindPose();
                animation.ApplyMotion(assets->hideoutKneelClip,0,1,true,false);
                FitHideoutKneel(character);
                FitLootGround(character,assets->hideoutKneelClip);
                animation.CapturePose();
                hideoutKneelPoseInitialized=true;
            }
            animation.RefreshPose();
        } else if (lootPreview) {
            // UI previews use the authored kneel/search clips without a world corpse or collision fit.
            if (!lootPreviewInitialized) {
                animation.ResetToBindPose();
                animation.ApplyMotion(assets->lootClip,0,1,true,false,true);
                FitGroundSearchPose();
                FitLootGround(character,assets->lootClip);
                animation.CapturePose();
                lootClock=0;
                lootPreviewInitialized=true;
            }
            lootClock=std::fmod(lootClock+dt,2.4f);
            animation.ApplyWaistMotion(assets->lootSearchClip,lootClock);
            animation.RefreshPose();
        } else AnimateLootSearch(dt);
        UploadPalette();
        return;
    }
    // Velocity drives the pose so a ceiling hit or a long fall cannot loop the jump.
    // Stationary preview characters have no vertical velocity and stay in idle.
    const bool airborne = !character.IsGrounded() &&
        (wasAirborne || std::abs(character.GetVerticalVelocity()) > .001f);
    const std::string jumpPrefix=state.equipped?"":"unarmed_";
    const std::string landingClip=jumpPrefix+"jump_land";
    if (wasAirborne && character.IsGrounded()) landingTime = 0;
    else landingTime += dt;
    wasAirborne = airborne;
    if (airborne) {
        jumpPhase = std::clamp(.5f - character.GetVerticalVelocity() /
            (2.f * character.GetSettings().jumpSpeed), 0.f, 1.f);
        landingTime = animation.ClipDuration(landingClip);
    }
    jumpWeight += ((airborne ? 1.f : 0.f) - jumpWeight) * (1.f - std::exp(-dt * 18.f));
    poseElapsed += dt;
    if (poseElapsed < poseInterval) return;
    dt = poseElapsed;
    poseElapsed = 0;
    const bool moving = character.IsMoving();
    const bool crouching = character.IsCrouching();
    const bool prone = character.IsProne();
    if(!equipmentInitialized) {equipmentInitialized=true;previousEquipped=state.equipped;previousProne=prone;}
    if(previousEquipped!=state.equipped) {handlingTime=0;previousEquipped=state.equipped;}
    else handlingTime+=dt;
    if(previousProne!=prone) {postureTime=0;postureClip=prone?"to_prone":"from_prone";previousProne=prone;}
    else postureTime+=dt;
    hitTime=hitPending?0:hitTime+dt;hitPending=false;
    const float postureDuration=animation.ClipDuration(postureClip);
    const bool postureActive=postureTime<postureDuration && !moving && !airborne;
    // Defer incompatible draw/holster overlays until the stance clip finishes.
    if(postureActive && handlingTime<WeaponHandlingSeconds) handlingTime=0;
    const bool handling=handlingTime<WeaponHandlingSeconds && state.hasWeapon && !postureActive;
    const bool unarmed=!state.equipped&&!handling;
    if(unarmed) holdWeight=aimWeight=0;
    weapon.Update(dt,state.equipped,state.aiming,state.reloadRemaining,firePending,moving,false,
        character.IsSprinting()&&moving&&!state.aiming,crouching,true,WeaponHandlingSeconds);
    firePending=false;
    const auto& movement = character.GetSettings();
    const float referenceSpeed = prone ? movement.proneSpeed : crouching ? movement.crouchSpeed :
        character.IsSprinting() ? movement.runSpeed : movement.walkSpeed;
    const float pace = moving ? std::clamp(character.GetMoveSpeed() / referenceSpeed, 0.f, 1.5f) : 1.f;
    const auto direction=glm::vec3(glm::rotate(glm::mat4(1),glm::radians(-character.rotation.y),glm::vec3(0,1,0))*
        glm::vec4(character.GetMoveDirection(),0));
    const int sector=(static_cast<int>(std::floor(std::atan2(direction.x,direction.z)/.785398163f+.5f))+8)%8;
    const bool sprint=moving&&character.IsSprinting()&&!crouching&&!prone&&!state.aiming;
    std::string clip;
    if(unarmed&&prone) clip="unarmed_idle";
    else if(unarmed&&crouching) clip=moving?"unarmed_crouch":"unarmed_crouch_idle";
    else if(unarmed) clip=moving?(character.IsSprinting()?"unarmed_run":"unarmed_walk"):"unarmed_idle";
    else if(prone) clip="prone";
    else if(crouching) clip=moving?"crouch"+std::to_string(sector):(state.equipped?"kneel":"crouch_idle");
    else if(moving) clip=std::string(sprint?"sprint":character.GetMoveSpeed()>movement.walkSpeed*1.1f?"run":"walk")+std::to_string(sector);
    else clip=state.aiming?"aim_idle":"idle";
    // Rifle aiming idles twist the right shoulder behind the chest. Pistols use
    // a squared neutral torso; weapon-specific hand IK supplies the grip.
    if (state.pistol && !prone && !crouching && !moving) clip="unarmed_idle";
    animation.Update(dt,clip,true,false,moving?pace:1.f);
    const float blend = 1 - std::exp(-dt * 12);
    proneWeight += ((prone ? 1.f : 0.f) - proneWeight) * (1.f - std::exp(-dt * 7.f));
    crawlWeight += ((prone && moving ? 1.f : 0.f) - crawlWeight) * blend;
    if (prone && moving) crawlClock = std::fmod(crawlClock + dt * pace, assets->crawlClip.Duration());
    holdWeight += (((state.equipped||handling) ? 1.0f : 0.0f) - holdWeight) * blend;
    motionClock = std::fmod(motionClock + dt, 924.0f);
    aimWeight += ((state.aiming && !sprint && state.reloadRemaining <= 0 ? 1.f : 0.f) - aimWeight) * blend;
    if(!unarmed && postureActive) {
        const float weight=std::clamp((std::min)(postureTime,postureDuration-postureTime)/.12f,0.f,1.f);
        animation.ApplyClip(postureClip,postureTime,weight);
    }
    if(crouching&&!moving&&state.aiming)
        animation.ApplyClip("kneel_aim",animation.ClipDuration("kneel_aim"),aimWeight,true);
    if(crouching&&moving&&state.aiming)
        animation.ApplyClip("crouch_aim",motionClock,aimWeight,true,true);
    if(unarmed&&proneWeight>.001f)
        animation.ApplyMotion(assets->unarmedProneClip,0,proneWeight,true,false,false);
    animation.ApplyMotion(assets->crawlClip, crawlClock, crawlWeight * proneWeight, false, false, false);
    animation.ApplyMotion(assets->aimClip, 0, aimWeight * holdWeight, false, false, false);
    const bool proneShot=state.equipped&&prone&&recoilTime<animation.ClipDuration("prone_fire");
    if(proneShot) animation.ApplyClip("prone_fire",recoilTime,holdWeight,true);
    else animation.ApplyMotion(assets->recoilClip,recoilTime,holdWeight,false,false,false);
    if(state.reloadRemaining>0) {
        if(prone) animation.ApplyClip("prone_reload",(1.f-state.reloadRemaining/2.f)*animation.ClipDuration("prone_reload"),holdWeight,true);
        else animation.ApplyMotion(assets->reloadClip,2-state.reloadRemaining,holdWeight,false,false,false);
    }
    if(airborne) {
        const std::string jump=jumpPrefix+(jumpPhase<.5f?"jump_start":"jump_loop");
        const float phase=jumpPhase<.5f?jumpPhase*2.f:(jumpPhase-.5f)*2.f;
        animation.ApplyClip(jump,phase*animation.ClipDuration(jump),jumpWeight*(1.f-proneWeight));
    }
    if(!airborne&&!prone&&!crouching&&landingTime<animation.ClipDuration(landingClip))
        animation.ApplyClip(landingClip,landingTime,1.f);
    if(handling) {
        const std::string action=state.equipped?"equip":"holster";
        const float phase=handlingTime/WeaponHandlingSeconds;
        const float weight=std::clamp((state.equipped?(std::min)(phase,1.f-phase):phase)*10.f,0.f,1.f);
        animation.ApplyClip(action,phase*animation.ClipDuration(action),weight,true);
    }
    if(unarmed&&!prone&&state.meleeRemaining>0)
        animation.ApplyClip("melee",(1.f-state.meleeRemaining/MeleeSeconds)*animation.ClipDuration("melee"),1.f,true);
    const float hitDuration=animation.ClipDuration("hit");
    if(state.firstPerson && state.aiming && state.equipped && !prone && !handling &&
        state.reloadRemaining<=0 && state.meleeRemaining<=0 && hitTime>=hitDuration) {
        // The imported moving/kneeling rifle takes aim at a different prop.
        // Keep their lower-body motion, and fit a neutral upper body to our ADS.
        animation.ApplyClip("unarmed_idle",motionClock,firstPersonAimWeight,true,true);
    }
    if(hitTime<hitDuration) animation.ApplyClip("hit",hitTime,.65f*(1.f-hitTime/hitDuration),true);
    animation.RefreshPose();
    // Align both clavicles with the animated torso's lateral axis before hand IK.
    if (state.equipped && !handling && state.reloadRemaining<=0 && !prone && state.meleeRemaining<=0)
        animation.AimTorso(state.aimPitch * firstPersonAimWeight);
    // Imported idle takes can retract the shoulders behind the chest on all rigs.
    if (!prone && state.meleeRemaining <= 0 && hitTime >= hitDuration) {
        const auto torso = animation.NodeTransform("Spine2");
        auto across = glm::vec3(torso[0]);
        const auto left = animation.NodePosition("LeftArm") - animation.NodePosition("RightArm");
        if (glm::dot(across, left) < 0.f) across = -across;
        if (glm::length(across) > .00001f) {
            across = glm::normalize(across);
            animation.AimBoneDirection("LeftShoulder", "LeftArm", across);
            animation.AimBoneDirection("RightShoulder", "RightArm", -across);
            animation.RefreshPose();
        }
    }
    // New body proportions can put a reference prone/transition take below
    // the physics support plane. Lift the fitted skeleton before camera/grip IK.
    if (character.IsGrounded())
        animation.RaiseAboveGround(character.scale * character.GetSettings().modelScale);
    // Both empty hands support the body; no rifle socket or grip IK is used.
    if(unarmed&&proneWeight>.001f) {
        const auto scale=character.scale*character.GetSettings().modelScale;
        const float phase=crawlClock/assets->crawlClip.Duration()*6.2831853f;
        for(const std::string side:{"Left","Right"}) {
            const float sign=side=="Left"?1.f:-1.f;
            const auto shoulder=animation.NodePosition(side+"Arm")*scale;
            const float reach=std::cos(phase+(sign>0?0.f:3.14159265f))*crawlWeight;
            const auto hand=glm::vec3(shoulder.x+sign*.08f,.08f,shoulder.z+.26f+reach*.12f);
            const auto elbow=glm::vec3(shoulder.x+sign*.22f,.10f,shoulder.z+.05f);
            animation.SolveArm(side,hand/scale,elbow/scale,glm::vec3(0,-.08f,1)/scale,proneWeight);
        }
        animation.RefreshPose();
    }
    // Keep the prone reload torso motion, but fit the hands to the current prop.
    const bool authoredArms=handling||proneShot||state.meleeRemaining>0;
    const float adsTarget=state.firstPerson && state.aiming && !authoredArms && !state.dead ? 1.f : 0.f;
    firstPersonAimWeight+=std::clamp(adsTarget-firstPersonAimWeight,-dt/.18f,dt/.18f);
    const float armIK=authoredArms?0.f:hitTime<hitDuration?.4f:holdWeight;
    if (state.hasWeapon && holdWeight > 0.001f) {
        const glm::vec3 scale = character.scale * character.GetSettings().modelScale;
        // RightArm is the shoulder joint. Anchor the butt pad ahead of the torso,
        // not behind a freely animated right hand.
        const glm::vec3 shoulder = animation.NodePosition("RightArm") * scale + glm::vec3(0.035f, -0.035f, 0.08f);
        auto grip = glm::translate(glm::mat4(1), shoulder);
        grip = glm::rotate(grip, glm::radians(-std::clamp(state.aimPitch, -89.f, 89.f)), glm::vec3(1, 0, 0));
        weaponModel = weapon.ModelMatrix(grip);
        if (firstPersonAimWeight>0.f && !authoredArms) {
            const auto actor=glm::translate(glm::mat4(1),character.position)*
                glm::rotate(glm::mat4(1),glm::radians(character.rotation.y),glm::vec3(0,1,0));
            const auto eye=glm::vec3(glm::inverse(actor)*glm::vec4(FirstPersonCameraPosition(character),1));
            auto aligned=weapon.IronSightMatrix(eye,state.aimPitch);
            // Slide only along the sight ray to fit short arms without moving
            // the sights off centre. Keep the rear sight beyond the near plane.
            const float pitch=glm::radians(std::clamp(state.aimPitch,-89.f,89.f));
            const glm::vec3 forward(0,std::sin(pitch),std::cos(pitch));
            for(int gripStep=0;gripStep<=(state.pistol?0:10);++gripStep) {
             weapon.SetSupportInset(gripStep*.01f);
             // Preserve the same closest eye distance when the comfortable
             // default eye relief differs between the rifle and pistol.
             float minimumSlide=.11f-weapon.EyeRelief(),maximumSlide=.10f;
             bool reachable=true;
             for (const std::string side : {"Right","Left"}) {
                // SolveArm operates before nonuniform body scaling. Its reach
                // is a sphere in model space, an ellipsoid in world space.
                // Intersect the sight-ray translation with that same sphere.
                const auto shoulderPoint=animation.NodePosition(side+"Arm");
                const auto elbowPoint=animation.NodePosition(side+"ForeArm");
                const auto handPoint=animation.NodePosition(side+"Hand");
                const float reach=glm::length(elbowPoint-shoulderPoint)+glm::length(handPoint-elbowPoint)-
                    .002f/(std::min)({scale.x,scale.y,scale.z});
                const auto gripPoint=side=="Right"?weapon.FiringGrip():weapon.SupportGrip();
                const auto delta=glm::vec3(aligned*glm::vec4(gripPoint,1))/scale-shoulderPoint;
                const auto ray=forward/scale;
                const float rayLength2=glm::dot(ray,ray);
                const float along=glm::dot(delta,ray);
                const float discriminant=along*along-rayLength2*(glm::dot(delta,delta)-reach*reach);
                if (reach<=0.f || discriminant<0.f) { reachable=false;break; }
                const float span=std::sqrt(discriminant);
                minimumSlide=(std::max)(minimumSlide,(-along-span)/rayLength2);
                maximumSlide=(std::min)(maximumSlide,(-along+span)/rayLength2);
             }
             if (reachable && minimumSlide<=maximumSlide) {
                aligned[3]+=glm::vec4(forward*std::clamp(0.f,minimumSlide,maximumSlide),0);
                break;
             }
             if(gripStep==10)weapon.SetSupportInset(0);
            }
            const float blend=firstPersonAimWeight*firstPersonAimWeight*(3.f-2.f*firstPersonAimWeight);
            const auto from=glm::normalize(glm::quat_cast(glm::mat3(weaponModel)/weapon.Scale()));
            const auto to=glm::normalize(glm::quat_cast(glm::mat3(aligned)/weapon.Scale()));
            weaponModel=glm::translate(glm::mat4(1),glm::mix(glm::vec3(weaponModel[3]),glm::vec3(aligned[3]),blend))*
                glm::mat4_cast(glm::slerp(from,to,blend))*glm::scale(glm::mat4(1),glm::vec3(weapon.Scale()));
        }
        if (!authoredArms && firstPersonAimWeight < .001f) {
            // Keep both authored grips reachable on shorter fitted arms. Moving
            // the weapon during a reload is preferable to leaving the wrist
            // behind a magazine it cannot reach. ADS retains its sight alignment.
            const float support = crawlWeight * proneWeight * (1.f - aimWeight);
            for (int iteration=0;iteration<8;++iteration) {
                for (const std::string side : {"Right","Left"}) {
                    if (side=="Left" && support>.001f && state.reloadRemaining<=0 && recoilTime>=.15f) continue;
                    const auto shoulderPoint=animation.NodePosition(side+"Arm")*scale;
                    const auto elbowPoint=animation.NodePosition(side+"ForeArm")*scale;
                    const auto handPoint=animation.NodePosition(side+"Hand")*scale;
                    const float reach=glm::length(elbowPoint-shoulderPoint)+glm::length(handPoint-elbowPoint)-.002f;
                    const auto gripPoint=side=="Right"?weapon.FiringGrip():weapon.SupportGrip();
                    const auto delta=glm::vec3(weaponModel*glm::vec4(gripPoint,1))-shoulderPoint;
                    const float distance=glm::length(delta);
                    if (reach>0.f && distance>reach)
                        weaponModel[3]+=glm::vec4(delta*(reach/distance-1.f),0);
                }
            }
        }
        const auto right = glm::vec3(weaponModel * glm::vec4(weapon.FiringGrip(), 1)) / scale;
        auto left = glm::vec3(weaponModel * glm::vec4(weapon.SupportGrip(), 1)) / scale;
        const glm::vec3 rightPalm = glm::vec3(weaponModel * glm::vec4(1, 0, 0.4f, 0)) / scale;
        glm::vec3 leftPalm = glm::vec3(weaponModel * glm::vec4(-0.3f, 0, 1, 0)) / scale;
        // Release the support hand during crawling; otherwise rifle IK erases the crawl.
        const float support = crawlWeight * proneWeight * (1.f - aimWeight) *
            (state.reloadRemaining > 0 || recoilTime < .15f ? 0.f : 1.f);
        const float phase = crawlClock / assets->crawlClip.Duration();
        const float reach = std::cos(phase * 6.2831853f);
        const float lift = (std::max)(0.f, std::sin(phase * 6.2831853f));
        left = glm::mix(left, glm::vec3(.25f, .16f + .07f * lift, .48f + .15f * reach) / scale, support);
        leftPalm = glm::mix(leftPalm, glm::vec3(0, -1, .15f) / scale, support);
        // Tuck the elbows during standing locomotion without changing the grip targets.
        const float compact = (1.f - proneWeight) * (state.reloadRemaining > 0 ? 0.f : 1.f);
        auto rightElbow = glm::mix(glm::vec3(-.3f, -.4f, .1f), glm::vec3(-.18f, -.36f, .08f), compact);
        auto leftElbow = glm::mix(glm::vec3(.5f, -.4f, .1f), glm::vec3(.30f, -.34f, .16f), compact);
        rightElbow = glm::mix(shoulder + rightElbow, glm::vec3(-.24f, .12f, .32f), proneWeight);
        leftElbow = glm::mix(shoulder + leftElbow, glm::vec3(.30f, .12f, .32f), proneWeight);
        animation.SolveArm("Right",right,rightElbow/scale,rightPalm,armIK);
        animation.SolveArm("Left",left,leftElbow/scale,leftPalm,armIK);
        animation.RefreshPose();
        const auto hand=glm::scale(glm::mat4(1),scale)*animation.NodeTransform("RightHand");
        if(authoredArms && weaponAttachmentValid) weaponModel=hand*weaponHandAttachment;
        else {weaponHandAttachment=glm::inverse(hand)*weaponModel;weaponAttachmentValid=true;}
    }
    animation.PoseHair((std::max)(proneWeight,std::abs(state.aimPitch)*firstPersonAimWeight/65.f));
    UploadPalette();
}

bool CharacterVisual::MeleeStrikeSegment(const Character& character,glm::vec3& torso,glm::vec3& fist,float& radius) const
{
    if(!assets||state.dead||state.meleeRemaining<=0) return false;
    const auto actor=glm::translate(glm::mat4(1),character.position)*
        glm::rotate(glm::mat4(1),glm::radians(character.rotation.y),glm::vec3(0,1,0))*
        glm::scale(glm::mat4(1),character.scale*character.GetSettings().modelScale);
    auto world=[&](const char* node){return glm::vec3(actor*glm::vec4(animation.NodePosition(node),1));};
    torso=world("Spine2");
    const auto wrist=world("RightHand"),knuckle=world("RightHandMiddle1");
    fist=knuckle;
    radius=std::clamp(glm::length(knuckle-wrist)*.65f,.025f,.085f);
    const float reach=glm::length(fist-torso);
    return std::isfinite(reach)&&reach>.01f&&std::isfinite(radius);
}

glm::vec3 CharacterVisual::FirstPersonCameraPosition(const Character& character) const
{
    const auto actor = glm::translate(glm::mat4(1), character.position) *
        glm::rotate(glm::mat4(1), glm::radians(character.rotation.y), glm::vec3(0, 1, 0));
    if (!assets) return glm::vec3(actor * glm::vec4(0, character.GetEyeHeight(), .4f, 1));
    const auto scale = character.scale * character.GetSettings().modelScale;
    const auto head = animation.NodePosition("Head") * scale;
    glm::vec3 camera = head + glm::vec3(0, .14f, .12f);
    // Conservative animated body spheres, expanded by the camera near-plane radius.
    // Solve toward the actor's front, independent of look pitch: looking down cannot
    // pull the camera backward into the chest. Helmet and carrier padding are included.
    const char* joints[] = {"Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "LeftArm", "RightArm"};
    const float radii[] = {.24f, .25f, .26f, .27f, .15f, .23f, .16f, .16f};
    constexpr float cameraRadius = .22f;
    for (int i = 0; i < 8; ++i) {
        const auto center = animation.NodePosition(joints[i]) * scale;
        const float radius = radii[i] + cameraRadius;
        const auto xy = glm::vec2(camera.x - center.x, camera.y - center.y);
        const float remaining = radius * radius - glm::dot(xy, xy);
        if (remaining > 0)
            camera.z = (std::max)(camera.z, center.z + std::sqrt(remaining) + .005f);
    }
    // During ADS use the head's eye position, not the conservative third-person
    // body envelope. The first-person shader already hides nearby head/torso.
    // This lets the rifle stay within arm reach while the sights meet the eye.
    const float ads=firstPersonAimWeight*firstPersonAimWeight*(3.f-2.f*firstPersonAimWeight);
    camera=glm::mix(camera,head+glm::vec3(0,.14f,.12f),ads);
    return glm::vec3(actor * glm::vec4(camera, 1));
}

glm::mat4 CharacterVisual::ActorMatrix(const Character& character) const
{
    glm::mat4 model = glm::translate(glm::mat4(1), character.position);
    model = glm::rotate(model, glm::radians(character.rotation.y), glm::vec3(0, 1, 0));
    if (roomTwoLootRole != 0) model *= roomTwoLootRoot;
    else if (dying) model *= CorpseRootMatrix();
    else if (hideoutBedPose) model *= hideoutBedRoot;
    else if (character.IsLooting()) {
        auto root = hideoutKneelPose
            ? assets->hideoutKneelClip.Sample("Root",0)
            : assets->lootClip.Sample("Root", 0);
        model *= glm::translate(glm::mat4(1),glm::vec3(0,lootGroundLift,0))*root.Matrix();
    }
    return model;
}

glm::mat4 CharacterVisual::ModelMatrix(const Character& character) const
{
    return glm::scale(ActorMatrix(character),character.scale*character.GetSettings().modelScale);
}

void CharacterVisual::Render(const Character& character, Shader& shader, Camera& camera, float width, float height,
    const glm::vec3& color, bool firstPerson)
{
    if (!assets) return;
    const auto actor = ActorMatrix(character);
    const auto model = ModelMatrix(character);
    // Bone envelopes conservatively enclose the current skinned pose.
    // Padding also covers the attached rifle, magazine and muzzle flash.
    const float weaponPadding = 2.0f;
    if (!hideoutBedPose && !character.IsLooting() &&
        !Renderer::IsVisible(animation.BoundsMin(), animation.BoundsMax(), model, weaponPadding)) return;
    glActiveTexture(GL_TEXTURE7);
    glBindTexture(GL_TEXTURE_BUFFER, paletteTexture);
    glActiveTexture(GL_TEXTURE0);
    // This flag enables skinning, independently of image texture use.
    shader.SetInt("fittedOutfit", animation.HasDetachableClothing() ? 1 : 0);
    shader.SetInt("shellWardrobe",assets->shellWardrobe ? 1 : 0);
    shader.SetInt("shellBraCoversTorso",assets->shellBraCoversTorso ? 1 : 0);
    shader.SetFloat("shellBootTop",assets->shellBootTop);
    shader.SetFloat("shellTrouserHem",assets->shellTrouserHem);
    shader.SetInt("coverageHairFirstBone",assets->coverageHairFirstBone);
    shader.SetInt("equipmentTextured", assets->equipmentTextured ? 1 : 0);
    shader.SetInt("fittedUnderwear", assets->fittedUnderwear ? 1 : 0);
    shader.SetInt("maleUnderwear", assets->maleUnderwear ? 1 : 0);
    shader.SetFloat("hotpantsHem", assets->hotpantsHem);
    shader.SetVec3("underwearFit", assets->underwearFit);
    shader.SetInt("coverageHeadBone",assets->coverageBones[0]);
    shader.SetInt("coverageNeckBone",assets->coverageBones[1]);
    shader.SetInt("coverageLeftUpLeg",assets->coverageBones[2]);
    shader.SetInt("coverageRightUpLeg",assets->coverageBones[3]);
    shader.SetInt("equipmentTexture", 1);
    shader.SetInt("appearanceEnabled",assets->appearanceEnabled?1:0);
    shader.SetInt("appearanceTexture",2);
    shader.SetFloat("appearanceShade",dying?.65f:1.f);
    shader.SetFloat("lashStrength",assets->lashStrength);
    shader.SetVec4Array("eyeLayout",assets->eyeLayout.data(),2);
    const float helmet=(character.clothingMask & (1u<<5)) ? .15f : 1.f;
    shader.SetVec3("hairSway",glm::vec3(hairOffset.x,0,hairOffset.y)*helmet);
    glActiveTexture(GL_TEXTURE2);glBindTexture(GL_TEXTURE_2D,assets->appearanceTexture.id);
    glActiveTexture(GL_TEXTURE1);
    glBindTexture(GL_TEXTURE_2D, assets->equipmentTexture.id);
    glActiveTexture(GL_TEXTURE0);
    // Both participants hide garments only; rigid gear and the saved loadout remain equipped.
    const bool hideClothes = farmingPresentation || character.IsLooting() || roomTwoLootRole != 0;
    const auto garments = ClothingBit(ItemType::Shirt) | ClothingBit(ItemType::Trousers) |
        ClothingBit(ItemType::UnderShirt) | ClothingBit(ItemType::Underpants) | (1u << 8);
    const auto visibleClothingMask = hideClothes ? character.clothingMask & ~garments : character.clothingMask;
    shader.SetInt("hideFarmingClothes",hideClothes ? 1 : 0);
    std::array<glm::vec4,8> contactPoints{}, contactPressures{};
    int contactCount = 0;
    // Grips have priority over broad body contacts. Only active patches reach the GPU.
    for (int entry = 0; entry < 16 && contactCount < 8; ++entry) {
        const auto& contact = skinContacts[(entry+14)%16];
        if (contact.depth < .00005f) continue;
        contactPoints[contactCount] = glm::vec4(contact.center,contact.radius);
        contactPressures[contactCount] = glm::vec4(contact.normal,contact.depth);
        ++contactCount;
    }
    shader.SetInt("skinContactCount",contactCount);
    shader.SetVec4Array("skinContactPoints",contactPoints.data(),contactCount);
    shader.SetVec4Array("skinContactPressures",contactPressures.data(),contactCount);
    Renderer::Draw(shader, assets->mesh, camera, model, width, height,
        assets->materialColor * (dying ? 0.65f : 1.f), true, assets->texture.id,
        static_cast<int>(visibleClothingMask), 1.f, firstPerson);
    shader.SetInt("skinContactCount",0);
    shader.SetInt("appearanceEnabled",0);
    shader.SetVec3("hairSway",glm::vec3(0));
    // The installed body models do not contain backpack geometry.
    if (visibleClothingMask & ClothingBit(ItemType::Backpack)) {
        // Build a torso frame from the posed skeleton, including crouch, search and death.
        const auto scale = character.scale * character.GetSettings().modelScale;
        const auto chest = animation.NodePosition("Spine2") * scale;
        auto up = glm::normalize(chest - animation.NodePosition("Hips") * scale);
        auto right = glm::normalize((animation.NodePosition("LeftArm") - animation.NodePosition("RightArm")) * scale);
        auto forward = glm::normalize(glm::cross(right, up));
        right = glm::normalize(glm::cross(up, forward));
        glm::mat4 frame(1);
        frame[0] = glm::vec4(right,0); frame[1] = glm::vec4(up,0); frame[2] = glm::vec4(forward,0);
        frame[3] = glm::vec4(chest,1);
        const auto harness = actor * frame;
        auto pack = glm::translate(harness, glm::vec3(0,-.08f,-.25f));
        const float amplitude = state.dead ? 0.f : backpackMotion * (character.IsSprinting() ? 1.f : .55f);
        pack = glm::translate(pack, glm::vec3(0, .008f * amplitude * std::sin(backpackClock*2), 0));
        pack = glm::rotate(pack, glm::radians(2.5f * amplitude * std::sin(backpackClock)), glm::vec3(0,0,1));
        pack = glm::rotate(pack, glm::radians(1.5f * amplitude * std::cos(backpackClock*2)), glm::vec3(1,0,0));
        Renderer::Draw(shader, assets->backpack, camera, pack, width, height, {.22f,.25f,.17f});
        auto part = [&](const glm::mat4& parent, glm::vec3 center, glm::vec3 size, glm::vec3 color) {
            Renderer::Draw(shader, assets->backpackDetail, camera,
                glm::scale(glm::translate(parent,center),size), width,height,color);
        };
        // Front admin pouch, lower utility pocket, side pockets, compression straps.
        part(pack,{0,.105f,-.13f},{.27f,.13f,.055f},{.26f,.29f,.20f});
        part(pack,{0,-.12f,-.145f},{.29f,.22f,.08f},{.20f,.23f,.15f});
        for (float side : {-1.f,1.f}) {
            part(pack,{side*.20f,-.10f,0},{.075f,.23f,.16f},{.22f,.25f,.17f});
            for (float y : {-.16f,.10f}) {
                part(pack,{side*.20f,y,-.015f},{.084f,.023f,.19f},{.13f,.16f,.10f});
                part(pack,{side*.20f,y,-.117f},{.04f,.032f,.018f},{.09f,.10f,.08f});
            }
            // Shoulder harness follows the torso, separately from the swaying bag.
            part(harness,{side*.105f,.015f,-.095f},{.045f,.25f,.035f},{.15f,.18f,.12f});
            part(harness,{side*.105f,.15f,-.025f},{.045f,.035f,.18f},{.15f,.18f,.12f});
        }
        for (float y : {-.19f,-.13f,-.07f})
            part(pack,{0,y,-.19f},{.27f,.018f,.012f},{.31f,.32f,.23f});
        part(pack,{0,.265f,0},{.12f,.025f,.035f},{.12f,.14f,.09f});
        for (float x : {-.065f,.065f})
            part(pack,{x,.245f,0},{.02f,.045f,.035f},{.12f,.14f,.09f});
        part(pack,{0,.18f,-.134f},{.26f,.008f,.012f},{.08f,.09f,.07f});
        part(pack,{.10f,.165f,-.15f},{.012f,.035f,.015f},{.40f,.41f,.34f});

    }
    if (state.hasWeapon && !character.IsLooting()) weapon.Render(actor * weaponModel, shader, camera, width, height);
}

void CharacterVisual::FitGroundSearchPose()
{
    animation.AimBoneDirection("Hips","Spine",{0,.8f,.6f});
    animation.AimBoneDirection("Spine","Spine1",{0,.15f,.99f});
    animation.AimBoneDirection("Spine1","Spine2",{0,.15f,.99f});
    animation.AimBoneDirection("Spine2","Neck",{0,.15f,.99f});
    animation.AimBoneDirection("Neck","Head",{0,.8f,.2f});
    for(const std::string side:{"Left","Right"}) {
        animation.AimBoneDirection(side+"UpLeg",side+"Leg",{0,-1,0});
        animation.AimBoneDirection(side+"Leg",side+"Foot",{0,.10f,-1});
        animation.AimBoneDirection(side+"Foot",side+"ToeBase",{0,0,-1});
    }
    animation.RefreshPose();
}

void CharacterVisual::FitHideoutKneel(const Character& character)
{
    // Bind-relative Euler angles folded the supporting foot upward. Fit leg
    // directions in model space and the actual boot sole to the left knee.
    animation.AimBoneDirection("LeftUpLeg","LeftLeg",{0,-1,0});
    animation.AimBoneDirection("LeftLeg","LeftFoot",{0,.10f,-1});
    animation.AimBoneDirection("LeftFoot","LeftToeBase",{0,0,-1});
    const auto scale=character.scale*character.GetSettings().modelScale;
    auto supportBottom=[&](const char* name) {
        const auto joint=animation.NodePosition(name)*scale;
        float bottom=std::numeric_limits<float>::max();
        for(const auto& vertex:animation.Vertices()) {
            const auto point=glm::vec3(vertex.position.x,vertex.position.y,vertex.position.z)*scale;
            if(std::abs(point.x-joint.x)<.14f && std::abs(point.z-joint.z)<.16f &&
                std::abs(point.y-joint.y)<.18f) bottom=(std::min)(bottom,point.y);
        }
        return std::isfinite(bottom)&&bottom<std::numeric_limits<float>::max()?bottom:joint.y-.05f;
    };
    float low=-.6f,high=.8f;
    for(int step=0;step<18;++step) {
        const float angle=(low+high)*.5f;
        animation.AimBoneDirection("RightUpLeg","RightLeg",{0,std::sin(angle),std::cos(angle)});
        animation.AimBoneDirection("RightLeg","RightFoot",{0,-1,0});
        animation.AimBoneDirection("RightFoot","RightToeBase",{0,0,1});
        if(supportBottom("RightFoot")>supportBottom("LeftLeg")) high=angle;
        else low=angle;
    }
    animation.RefreshPose();
}

void CharacterVisual::FitLootGround(const Character& character,const MotionClip& clip)
{
    const auto model=glm::scale(clip.Sample("Root",0).Matrix(),character.scale*character.GetSettings().modelScale);
    float minimum=(std::numeric_limits<float>::max)();
    for(const auto& v:animation.Vertices())
        minimum=(std::min)(minimum,glm::vec3(model*glm::vec4(v.position.x,v.position.y,v.position.z,1)).y);
    lootGroundLift=std::isfinite(minimum)?(std::max)(0.f,.005f-minimum):0.f;
}

glm::vec3 CharacterVisual::FitLootPose(const Character& character, const Character& corpse,
    const CharacterVisual& corpseVisual,
    const std::function<bool(const glm::vec3&, float, const std::array<glm::vec3, 4>&)>& placementClear,
    float approachYaw,float supportHeight)
{
    animation.ResetToBindPose();
    animation.ApplyMotion(assets->lootClip, 0, 1, true, false, true);
    FitGroundSearchPose();
    FitLootGround(character,assets->lootClip);
    lootPoseValid = false;
    lootPoseYaw = corpse.rotation.y +
        (corpseVisual.hideoutBedPose ? corpseVisual.hideoutBedYaw : 0.f) + approachYaw;
    auto corpseModel = glm::translate(glm::mat4(1), corpse.position);
    corpseModel = glm::rotate(corpseModel, glm::radians(corpse.rotation.y), glm::vec3(0, 1, 0));
    corpseModel *= corpseVisual.CorpseRootMatrix();
    corpseModel = glm::scale(corpseModel, corpse.scale * corpse.GetSettings().modelScale);
    const float corpseYaw=corpse.rotation.y+
        (corpseVisual.hideoutBedPose?corpseVisual.hideoutBedYaw:0.f);
    const float groundHeight=supportHeight>=0.f?supportHeight:corpse.position.y;
    auto lootModel = glm::rotate(glm::mat4(1), glm::radians(lootPoseYaw), glm::vec3(0, 1, 0));
    lootModel=glm::translate(lootModel,glm::vec3(0,lootGroundLift,0));
    lootModel *= assets->lootClip.Sample("Root", 0).Matrix();
    lootModel = glm::scale(lootModel, character.scale * character.GetSettings().modelScale);
    const auto pelvis = glm::vec3(corpseModel * glm::vec4(corpseVisual.animation.NodePosition("Hips"), 1));
    // The living player kneels toward the supine enemy head.
    // Align the reach of the authored kneel, not the two pelvis joints.
    // Pelvis alignment put the looter directly on top of the corpse.
    const auto handCenter = (animation.NodePosition("RightHand") + animation.NodePosition("LeftHand")) * .5f;
    const auto localHands = glm::vec3(lootModel * glm::vec4(handCenter, 1));
    const glm::vec3 anchor(pelvis.x - localHands.x, groundHeight, pelvis.z - localHands.z);
    lootModel = glm::translate(glm::mat4(1), anchor) * lootModel;
    // Preserve the authored folded shins instead of rotating each thigh alone.

    // Build a padded surface envelope once on entry. Include clothing so that
    // fitting the pelvis also preserves room for the torso and raised thighs.
    constexpr float cell = .04f;
    constexpr float clearance = .02f;
    using Interval = std::pair<float, float>;
    std::unordered_map<CellKey, Interval, CellKeyHash> surface;
    // Cover triangle interiors as well as vertices, including large clothing
    // triangles. Each cell stores a conservative vertical surface bound.
    auto visitSurface = [&](const SkeletalAnimation& mesh, const glm::mat4& model, auto visit) {
        const auto& vertices = mesh.Vertices();
        const auto& indices = mesh.Indices();
        for (size_t i = 0; i + 2 < indices.size(); i += 3) {
            const auto point = [&](unsigned int index) {
                const auto& v = vertices[index].position;
                return glm::vec3(model * glm::vec4(v.x, v.y, v.z, 1));
            };
            const auto a = point(indices[i]);
            const auto b = point(indices[i + 1]);
            const auto c = point(indices[i + 2]);
            const auto low = (glm::min)(a, (glm::min)(b, c));
            const auto high = (glm::max)(a, (glm::max)(b, c));
            for (int x = static_cast<int>(std::floor(low.x / cell));
                x <= static_cast<int>(std::floor(high.x / cell)); ++x)
                for (int z = static_cast<int>(std::floor(low.z / cell));
                    z <= static_cast<int>(std::floor(high.z / cell)); ++z)
                    visit(CellKey{x, z}, low.y, high.y);
        }
    };
    visitSurface(corpseVisual.animation, corpseModel, [&](const auto& key, float bottom, float top) {
        auto inserted = surface.emplace(key, Interval{bottom, top});
        inserted.first->second.first = (std::min)(inserted.first->second.first, bottom);
        inserted.first->second.second = (std::max)(inserted.first->second.second, top);
    });
    std::unordered_map<CellKey, Interval, CellKeyHash> underside;
    lootPoseHeight = .75f;
    visitSurface(animation, lootModel, [&](const auto& key, float bottom, float top) {
        lootPoseHeight = (std::max)(lootPoseHeight, top - groundHeight + clearance);
        auto inserted = underside.emplace(key, Interval{bottom, top});
        inserted.first->second.first = (std::min)(inserted.first->second.first, bottom);
        inserted.first->second.second = (std::max)(inserted.first->second.second, top);
    });
    const char* supports[] = {"RightFoot", "LeftFoot", "RightLeg", "LeftLeg"};
    std::array<glm::vec3, 4> baseSupports{};
    for (size_t i = 0; i < baseSupports.size(); ++i) {
        baseSupports[i] = glm::vec3(lootModel * glm::vec4(animation.NodePosition(supports[i]), 1));
        baseSupports[i].y = groundHeight;
    }
    const float yaw = glm::radians(corpseYaw);
    const glm::vec3 across(std::cos(yaw), 0, -std::sin(yaw));
    std::array<glm::vec3, 2> waistTargets{};
    for (size_t i = 0; i < waistTargets.size(); ++i) {
        // The player faces the enemy head from the hip/thigh side.
        // Each hand grips its corresponding side of the enemy waist.
        auto target = pelvis + across * (i == 0 ? .16f : -.16f);
        target.y = pelvis.y + .10f;
        const auto found = surface.find(CellKey{
            static_cast<int>(std::floor(target.x / cell)),
            static_cast<int>(std::floor(target.z / cell))});
        if (found != surface.end()) target.y = found->second.second + .025f;
        waistTargets[i] = target;
    }
    // Search in the ground plane: moving upward would unplant the knees.
    // Integer cell offsets keep the conservative triangle coverage exact.
    int bestDistance = 1000000;
    glm::vec3 offset(0);
    for (int x = -50; x <= 50; ++x)
        for (int z = -50; z <= 50; ++z) {
            const int distance = x * x + z * z;
            if (distance >= bestDistance || distance > 100) continue;
            const glm::vec3 shift(x * cell, 0, z * cell);
            bool reachable = true;
            for (size_t i = 0; i < waistTargets.size(); ++i) {
                const std::string side = i == 0 ? "Right" : "Left";
                const auto joint = [&](const char* suffix) {
                    return glm::vec3(lootModel * glm::vec4(animation.NodePosition(side + suffix), 1)) + shift;
                };
                const float reach = glm::length(joint("ForeArm") - joint("Arm")) +
                    glm::length(joint("Hand") - joint("ForeArm"));
                if (glm::length(waistTargets[i] - joint("Arm")) > reach - .035f) reachable = false;
            }
            if (!reachable) continue;
            bool clear = true;
            for (const auto& entry : underside) {
                const auto found = surface.find(CellKey{entry.first.x + x, entry.first.z + z});
                // Raised enemy limbs do not occupy the empty space below them.
                if (found != surface.end() &&
                    entry.second.first < found->second.second + clearance &&
                    entry.second.second > found->second.first - clearance) {
                    clear = false;
                    break;
                }
            }
            if (clear) {
                const glm::vec3 candidateOffset(x * cell, 0, z * cell);
                auto candidateSupports = baseSupports;
                for (auto& support : candidateSupports) support += candidateOffset;
                if (!placementClear(anchor + candidateOffset, lootPoseHeight, candidateSupports)) continue;
                bestDistance = distance;
                offset = candidateOffset;
                lootSupports = candidateSupports;
                lootPoseValid = true;
            }
        }
    if (!lootPoseValid) {
        // Prefer a checked placement, but always provide the waist-side pose
        // in cramped spaces rather than refusing the player's interaction.
        offset = glm::vec3(0);
        lootSupports = baseSupports;
        for (auto& support : lootSupports) support += offset;
        lootPoseValid = true;
    }
    {
        lootInverse = glm::inverse(glm::translate(glm::mat4(1), offset) * lootModel);
        lootClock = 0;
        for (size_t i = 0; i < waistTargets.size(); ++i) {
            lootHandTargets[i] = glm::vec3(lootInverse * glm::vec4(waistTargets[i], 1));
            lootElbows[i] = animation.NodePosition(i == 0 ? "RightForeArm" : "LeftForeArm");
        }
        lootPalmDirection = glm::vec3(lootInverse * glm::vec4(0, -1, 0, 0));
        lootSweepDirection = glm::vec3(lootInverse * glm::vec4(across, 0));
        for (size_t i = 0; i < lootHandTargets.size(); ++i)
            animation.SolveArm(i == 0 ? "Right" : "Left", lootHandTargets[i],
                lootElbows[i], lootPalmDirection, 1);
        animation.RefreshPose();
        // Always animate from the fitted pose so the sway cannot accumulate.
        animation.CapturePose();
        AnimateLootSearch(0);
    }
    return anchor + offset;
}

void CharacterVisual::CenterDeathPoseOnSurface(Character& character,const glm::vec3& surfaceCenter) const
{
    if (!assets || animation.Vertices().empty()) return;
    auto model=glm::rotate(glm::mat4(1),glm::radians(character.rotation.y),glm::vec3(0,1,0));
    model*=CorpseRootMatrix();
    model=glm::scale(model,character.scale*character.GetSettings().modelScale);
    glm::vec3 low((std::numeric_limits<float>::max)());
    glm::vec3 high((std::numeric_limits<float>::lowest)());
    for (const auto& vertex:animation.Vertices()) {
        const auto point=glm::vec3(model*glm::vec4(vertex.position.x,vertex.position.y,vertex.position.z,1));
        low=(glm::min)(low,point);
        high=(glm::max)(high,point);
    }
    // Center the visible body, rather than its standing animation origin.
    character.position=surfaceCenter-glm::vec3((low.x+high.x)*.5f,low.y,(low.z+high.z)*.5f);
}

void CharacterVisual::AlignDeathPosePelvis(Character& character,const glm::vec3& worldPosition) const
{
    const auto modelScale=character.scale*character.GetSettings().modelScale;
    const auto local=glm::vec3(CorpseRootMatrix()*
        glm::vec4(animation.NodePosition("Hips")*modelScale,1));
    const auto rotation=glm::rotate(glm::mat4(1),glm::radians(character.rotation.y),
        glm::vec3(0,1,0));
    character.position=worldPosition-glm::vec3(rotation*glm::vec4(local,0));
}

void CharacterVisual::AlignLootPosePelvis(Character& character,const glm::vec3& worldPosition) const
{
    const auto modelScale=character.scale*character.GetSettings().modelScale;
    const auto root=assets->lootClip.Sample("Root",0).Matrix();
    const auto local=glm::vec3(root*
        glm::vec4(animation.NodePosition("Hips")*modelScale,1));
    const auto rotation=glm::rotate(glm::mat4(1),glm::radians(character.rotation.y),
        glm::vec3(0,1,0));
    character.position=worldPosition-glm::vec3(rotation*glm::vec4(local,0));
}

void CharacterVisual::AlignLootPoseHead(Character& character,const glm::vec3& worldPosition) const
{
    const auto modelScale=character.scale*character.GetSettings().modelScale;
    const auto root=assets->lootClip.Sample("Root",0).Matrix();
    const auto local=glm::vec3(root*
        glm::vec4(animation.NodePosition("Head")*modelScale,1));
    const auto rotation=glm::rotate(glm::mat4(1),glm::radians(character.rotation.y),
        glm::vec3(0,1,0));
    character.position=worldPosition-glm::vec3(rotation*glm::vec4(local,0));
}

void CharacterVisual::AnimateLootSearch(float dt)
{
    if (!lootPoseValid) return;
    lootClock = std::fmod(lootClock + dt, 2.4f);
    // Hands keep their fitted local pose; only the pelvis/lower-back loop is animated.
    animation.ApplyWaistMotion(assets->lootSearchClip, lootClock);
}

void CharacterVisual::SetLootPreview(bool enabled)
{
    if (lootPreview==enabled) return;
    lootPreview=enabled;
    lootPreviewInitialized=false;
}

void CharacterVisual::SetHideoutBedPose(bool enabled,float surfaceHeight,const glm::vec3& bedCenter)
{
    if (hideoutBedPose==enabled && hideoutBedSurfaceHeight==surfaceHeight &&
        hideoutBedCenter==bedCenter) return;
    hideoutBedPose=enabled;
    hideoutBedSurfaceHeight=surfaceHeight;
    hideoutBedCenter=bedCenter;
    if (enabled) {
        dying=false;
        deathTime=0.f;
        lootCorpseFlipped=false;
    } else hideoutBedYaw=0.f;
    hideoutBedPoseInitialized=false;
}

void CharacterVisual::SetRoomTwoLootPose(int role)
{
    const int nextRole = std::clamp(role,0,6);
    if (nextRole == roomTwoLootRole) return;
    bedLootMotionTime = 0.f;
    bedLootPoseInitialized = false;
    roomTwoLootRole = nextRole;
    roomTwoLootRoot = glm::mat4(1);
}

void CharacterVisual::FitRoomTwoLootHands(const Character& character, const Character& target,
    const CharacterVisual& targetVisual)
{
    if (!assets || !targetVisual.assets || roomTwoLootRole != 2 || targetVisual.roomTwoLootRole != 1) return;
    const auto actor = glm::translate(glm::mat4(1),character.position) *
        glm::rotate(glm::mat4(1),glm::radians(character.rotation.y),glm::vec3(0,1,0)) * roomTwoLootRoot *
        glm::scale(glm::mat4(1),character.scale * character.GetSettings().modelScale);
    const auto other = glm::translate(glm::mat4(1),target.position) *
        glm::rotate(glm::mat4(1),glm::radians(target.rotation.y),glm::vec3(0,1,0)) * targetVisual.roomTwoLootRoot *
        glm::scale(glm::mat4(1),target.scale * target.GetSettings().modelScale);
    const auto hips = glm::vec3(other * glm::vec4(targetVisual.animation.NodePosition("Hips"),1));
    for (const std::string side : {"Left", "Right"}) {
        // Search the equipment at either side of the waist; keep the pelvis still.
        const auto hand = glm::vec3(glm::inverse(actor) * glm::vec4(hips + glm::vec3(side == "Left" ? .16f : -.16f,.12f,0),1));
        const auto pole = animation.NodePosition(side + "ForeArm");
        animation.SolveArm(side,hand,pole,glm::vec3(0,-1,0),1);
    }
    animation.RefreshVertices();
    animation.CapturePose();
    UploadPalette();
}

void CharacterVisual::SetHideoutKneelPose(bool enabled)
{
    if (hideoutKneelPose==enabled) return;
    hideoutKneelPose=enabled;
    hideoutKneelPoseInitialized=false;
    lootPoseValid=false;
}

void CharacterVisual::SetLootCorpseFlipped(bool enabled,const Character& character)
{
    lootCorpseFlipped=enabled;
    if (!enabled || !assets) return;
    flippedDeathRoot=deathRoot.Matrix();
    flippedDeathRoot[3].y=0.f;
    // Death.anim already lays the body on its back. Roll around the body's
    // longitudinal axis so the corpse turns over instead of spinning end-for-end.
    flippedDeathRoot=glm::rotate(flippedDeathRoot,glm::radians(180.f),glm::vec3(0,1,0));
    float minimum=0.f;
    for (const auto& vertex : animation.Vertices()) {
        const glm::vec3 position(vertex.position.x,vertex.position.y,vertex.position.z);
        minimum=(std::min)(minimum,
            (flippedDeathRoot*glm::vec4(position*character.scale*character.GetSettings().modelScale,1)).y);
    }
    flippedDeathRoot[3].y=-minimum+.01f;
}

glm::mat4 CharacterVisual::CorpseRootMatrix() const
{
    if (hideoutBedPose) return hideoutBedRoot;
    return lootCorpseFlipped ? flippedDeathRoot : deathRoot.Matrix();
}

void CharacterVisual::Reset()
{
    hairInitialized=false;hairOffset=hairVelocity=hairPreviousVelocity=glm::vec2(0);
    hairPreviousPosition=glm::vec3(0);hairPreviousYaw=0;
    farmingPresentation = farmingGripValid = false;
    farmingGrips = farmingGripNormals = {};
    skinContacts = {};
    lootPreview=lootPreviewInitialized=false;
    if (paletteTexture) glDeleteTextures(1, &paletteTexture);
    if (paletteBuffer) glDeleteBuffers(1, &paletteBuffer);
    paletteTexture = paletteBuffer = 0;
    assets.reset();
    lootCorpseFlipped=false;
    flippedDeathRoot=glm::mat4(1);
    roomTwoLootRole=0;
    bedLootMotionTime=0.f;
    bedLootPoseInitialized=false;
    roomTwoLootRoot=glm::mat4(1);
    hideoutBedPose=hideoutBedPoseInitialized=false;
    hideoutBedSurfaceHeight=0.f;
    hideoutBedYaw=0.f;
    hideoutBedCenter=glm::vec3(0);
    hideoutBedRoot=glm::mat4(1);
    hideoutKneelPose=hideoutKneelPoseInitialized=false;
    poseElapsed = 0;
    backpackClock = backpackMotion = 0;
    lootPoseValid = false;
    lootPoseHeight = .75f;
    lootPoseYaw = 180.f;
    lootClock = 0;
    lootGroundLift = 0;
    lootInverse = glm::mat4(1);
    lootHandTargets = lootElbows = {};
    lootPalmDirection = {0, -1, 0};
    lootSweepDirection = {};
    lootSupports = {};
    animation.Reset();
    weapon.Reset();
    weaponModel = glm::mat4(1);
    dying = false;
    firePending = false;
    hitPending=false;
    equipmentInitialized=previousEquipped=previousProne=weaponAttachmentValid=false;
    weaponHandAttachment=glm::mat4(1);
    neutralWeaponAttachments={glm::mat4(1),glm::mat4(1)};
    handlingTime=postureTime=hitTime=100;
    postureClip.clear();deathAnimation.clear();
    deathTime = holdWeight = motionClock = aimWeight = 0;
    firstPersonAimWeight=0;
    jumpWeight = jumpPhase = 0;
    landingTime = 100;
    wasAirborne = false;
    proneWeight = crawlClock = crawlWeight = 0;
    recoilTime = 1;
    deathRoot = {};
    state = {};
}
