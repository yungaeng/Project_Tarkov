#include "../Core/AssetLifetime.h"
#include "../Core/AssetCatalog.h"
#include "WeaponVisual.h"
#include "../Graphics/ModelLoader.h"
#include "../Graphics/Renderer.h"
#include "../Graphics/Texture.h"
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <glm/gtc/matrix_transform.hpp>

struct WeaponVisual::Assets
{
    Mesh rifle, magazine, bolt, muzzle;
    Texture palette;
    Mesh pistolBody, pistolMagazine, pistolSlide, pistolMuzzle;
    Texture pistolPalette;
    MotionClip pistolFire, pistolReload;
    MotionClip idle, aim, fire, reload, equip, holster, run, crouch;
    Assets()
    {
        rifle = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_Rifle_obj).mesh);
        magazine = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_Magazine_obj).mesh);
        bolt = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_Bolt_obj).mesh);
        muzzle = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_MuzzleFlash_obj).mesh);
        if (!palette.Load(AssetCatalog::Models_Weapons_K2Palette_png))
            throw std::runtime_error("K2 material palette load failed");
        if (!rifle.IsValid() || !magazine.IsValid() || !bolt.IsValid() || !muzzle.IsValid())
            throw std::runtime_error("Rifle model asset load failed");
        idle.Load(AssetCatalog::Animations_Weapons_Idle_anim);
        run.Load(AssetCatalog::Animations_Weapons_Run_anim);
        crouch.Load(AssetCatalog::Animations_Weapons_Crouch_anim);
        aim.Load(AssetCatalog::Animations_Weapons_Aim_anim);
        fire.Load(AssetCatalog::Animations_Weapons_Fire_anim);
        reload.Load(AssetCatalog::Animations_Weapons_Reload_anim);
        equip.Load(AssetCatalog::Animations_Weapons_Equip_anim);
        holster.Load(AssetCatalog::Animations_Weapons_Holster_anim);
        pistolBody = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_Pistol_obj).mesh);
        pistolMagazine = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_PistolMagazine_obj).mesh);
        pistolSlide = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_PistolSlide_obj).mesh);
        pistolMuzzle = std::move(ModelLoader::LoadFBX(AssetCatalog::Models_Weapons_PistolMuzzleFlash_obj).mesh);
        if (!pistolPalette.Load(AssetCatalog::Models_Weapons_PistolPalette_png) ||
            !pistolBody.IsValid() || !pistolMagazine.IsValid() || !pistolSlide.IsValid() || !pistolMuzzle.IsValid())
            throw std::runtime_error("Pistol model asset load failed");
        pistolFire.Load(AssetCatalog::Animations_Weapons_PistolFire_anim);
        pistolReload.Load(AssetCatalog::Animations_Weapons_PistolReload_anim);
    }
};

void WeaponVisual::Init()
{
    Reset();
    static std::weak_ptr<Assets> cache;
    assets = cache.lock();
    if (!assets) { assets = std::make_shared<Assets>(); cache = assets; AssetLifetime::Retain(assets); }
}

void WeaponVisual::Reset()
{
    assets.reset();
    clock = equipTime = aimWeight = moveWeight = 0;
    recoilTime = 10;
    sprintWeight = crouchWeight = 0;
    reloadTime = -1;
    visible = wasEquipped = dead = false;
    equipmentInitialized=false;skeletalHandling=false;
    pistol=false;
    supportInset=0;
}

void WeaponVisual::SetPistol(bool enabled)
{
    if (pistol == enabled) return;
    pistol = enabled;
    recoilTime = 10;
    reloadTime = -1;
}

void WeaponVisual::Update(float dt, bool equipped, bool aiming, float reloadRemaining, bool fired, bool moving, bool isDead,
    bool sprinting, bool crouching, bool authoredHandling, float handlingDuration)
{
    if (!assets) return;
    dead = isDead;
    skeletalHandling = authoredHandling;
    if(!equipmentInitialized) {equipmentInitialized=true;wasEquipped=equipped;equipTime=handlingDuration;}
    const float blend = 1 - std::exp(-dt * 12);
    sprintWeight += ((sprinting && equipped && !crouching && reloadRemaining <= 0 ? 1.f : 0.f) - sprintWeight) * blend;
    crouchWeight += ((crouching && equipped ? 1.f : 0.f) - crouchWeight) * blend;
    if (equipped != wasEquipped) { equipTime = 0; wasEquipped = equipped; }
    equipTime += dt;
    visible = equipped || equipTime < (skeletalHandling ? handlingDuration : assets->holster.Duration());
    clock += dt;
    recoilTime = fired ? 0 : recoilTime + dt;
    reloadTime = reloadRemaining > 0 ? 2.0f - reloadRemaining : -1;
    aimWeight += (std::clamp(aiming && !sprinting && !dead ? 1.0f : 0.0f, 0.0f, 1.0f) - aimWeight) * (std::min)(1.0f, dt * 12);
    moveWeight += ((moving ? 1.0f : 0.0f) - moveWeight) * (std::min)(1.0f, dt * 10);
    if (dead) { recoilTime = 10; reloadTime = -1; }
}

glm::mat4 WeaponVisual::ModelMatrix(const glm::mat4& shoulder,bool skipHandling) const
{
    if (!assets) return shoulder;
    glm::mat4 model = shoulder;
    if (!dead)
    {
        auto idle = assets->idle.Sample("Weapon", std::fmod(clock, assets->idle.Duration()));
        idle.position *= (1 + moveWeight * .35f) * (1 - aimWeight * .8f);
        idle.rotation *= (1 - moveWeight * .25f) * (1 - aimWeight * .8f);
        auto running = assets->run.Sample("Weapon", std::fmod(clock, assets->run.Duration()));
        running.position *= sprintWeight; running.rotation *= sprintWeight;
        model *= running.Matrix();
        auto crouched = assets->crouch.Sample("Weapon", std::fmod(clock, assets->crouch.Duration()));
        crouched.position *= crouchWeight; crouched.rotation *= crouchWeight;
        model *= crouched.Matrix();
        model *= idle.Matrix();
        auto aim = assets->aim.Sample("Weapon", aimWeight * assets->aim.Duration());
        model *= aim.Matrix();
        if (!skeletalHandling && !skipHandling)
            model *= (wasEquipped ? assets->equip : assets->holster).Sample("Weapon", equipTime).Matrix();
        model *= (pistol ? assets->pistolFire : assets->fire).Sample("Weapon", recoilTime).Matrix();
        if (reloadTime >= 0) model *= (pistol ? assets->pistolReload : assets->reload).Sample("Weapon", reloadTime).Matrix();
    }
    // Pistol has no shoulder stock: place its own grip in the two-hand envelope.
    if (pistol) return glm::translate(model, glm::vec3(0,-.045f,.36f));
    // K2 exports share a 1.070 m assembly and the existing 0.943 m shoulder contract.
    constexpr float scale = 0.943f / 1.070f;
    // Rotate around the butt pad, keeping it in front of the shoulder at any aim pitch.
    model = glm::translate(model, -glm::vec3(0, 0.073f, -0.32f) * scale);
    return glm::scale(model, glm::vec3(scale));
}

glm::mat4 WeaponVisual::IronSightMatrix(const glm::vec3& eye, float pitchDegrees) const
{
    const float pitch=glm::radians(std::clamp(pitchDegrees,-89.f,89.f));
    const auto rear=RearSightPoint(pistol);
    const auto front=FrontSightPoint(pistol);
    const auto sightLine=front-rear;
    // The two authored sights have different heights. Rotate the rifle so their
    // actual line, rather than the receiver's +Z axis, matches the camera ray.
    const float correction=std::atan2(sightLine.y,sightLine.z);
    const glm::vec3 forward(0.f,std::sin(pitch),std::cos(pitch));
    const float eyeRelief=EyeRelief(); // Clear near clipping and avoid an oversized first-person receiver.
    auto model=glm::translate(glm::mat4(1),eye+forward*eyeRelief);
    model=glm::rotate(model,-pitch+correction,glm::vec3(1,0,0));
    if (assets && !dead) model*=(pistol?assets->pistolFire:assets->fire).Sample("Weapon",recoilTime).Matrix();
    model=glm::scale(model,glm::vec3(Scale()));
    return glm::translate(model,-rear);
}

glm::vec3 WeaponVisual::SupportGrip() const
{
    // Wrist socket: the palm/fingers extend forward underneath the rear handguard.
    const glm::vec3 foregrip = pistol ? glm::vec3(.0225f,.00966f,.03748f) : glm::vec3(.035f,.115f,.31f-supportInset);
    if (!assets || reloadTime < 0) return foregrip;
    // The support hand follows the detachable magazine, then returns to the handguard.
    const float blend = (std::min)(std::clamp(reloadTime / 0.25f, 0.f, 1.f),
        std::clamp((1.8f - reloadTime) / 0.35f, 0.f, 1.f));
    const auto magazine = (pistol ? assets->pistolReload : assets->reload).Sample("Magazine", reloadTime).Matrix();
    const auto magGrip = pistol ? glm::vec4(.0225f,-.04692f,.01648f,1) : glm::vec4(.04f,-.03f,.20f,1);
    return glm::mix(foregrip, glm::vec3(magazine * magGrip), blend);
}

void WeaponVisual::SetSupportInset(float metres)
{
    supportInset=std::clamp(metres,0.f,.10f);
}

void WeaponVisual::Render(const glm::mat4& model, Shader& shader, Camera& camera, float width, float height)
{
    if (!assets || !visible) return;
    if (pistol) {
        Renderer::Draw(shader, assets->pistolBody, camera, model, width, height, glm::vec3(1), false, assets->pistolPalette.id);
        if (magazineInserted || reloadTime >= 0)
            Renderer::Draw(shader, assets->pistolMagazine, camera,
                model * assets->pistolReload.Sample("Magazine", reloadTime >= 0 ? reloadTime : 0).Matrix(),
                width, height, glm::vec3(1), false, assets->pistolPalette.id);
        Renderer::Draw(shader, assets->pistolSlide, camera,
            model * assets->pistolFire.Sample("Bolt", recoilTime).Matrix(),
            width, height, glm::vec3(1), false, assets->pistolPalette.id);
        if (!dead && recoilTime < .055f)
            Renderer::Draw(shader, assets->pistolMuzzle, camera, model, width, height, glm::vec3(1,.75f,.15f));
        return;
    }
    Renderer::Draw(shader, assets->rifle, camera, model, width, height, glm::vec3(1), false, assets->palette.id);
    const auto magazine = model * assets->reload.Sample("Magazine", reloadTime >= 0 ? reloadTime : 0).Matrix();
    if (magazineInserted || reloadTime >= 0)
        Renderer::Draw(shader, assets->magazine, camera, magazine, width, height, glm::vec3(1), false, assets->palette.id);
    Renderer::Draw(shader, assets->bolt, camera, model * assets->fire.Sample("Bolt", recoilTime).Matrix(), width, height, glm::vec3(1), false, assets->palette.id);
    if (!dead && recoilTime < 0.055f)
        Renderer::Draw(shader, assets->muzzle, camera, model, width, height, glm::vec3(1, 0.75f, 0.15f));
}
