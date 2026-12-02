#pragma once
#include "MotionClip.h"
#include "../Graphics/Mesh.h"
#include <memory>
class Camera;
class Shader;

// Shared immutable meshes/clips; each actor owns its own animation clocks.
class WeaponVisual
{
public:
    void Init();
    void Update(float dt, bool equipped, bool aiming, float reloadRemaining, bool fired, bool moving, bool dead,
        bool sprinting = false, bool crouching = false, bool skeletalHandling = false, float handlingDuration = .3f);
    void Render(const glm::mat4& grip, Shader& shader, Camera& camera, float width, float height);
    glm::mat4 ModelMatrix(const glm::mat4& shoulder,bool skipHandling = false) const;
    glm::mat4 IronSightMatrix(const glm::vec3& eye, float pitchDegrees) const;
    // Runtime mesh coordinates: K2 aperture centre / K5 notch shoulder height,
    // and the corresponding front post tip. Shared by ADS and validation.
    static glm::vec3 RearSightPoint(bool pistol = false) {
        return pistol ? glm::vec3(0.f,.0851f,-.01376f) : glm::vec3(0.f,.22905586f,.09308453f);
    }
    static glm::vec3 FrontSightPoint(bool pistol = false) {
        return pistol ? glm::vec3(0.f,.0851f,.13828f) : glm::vec3(0.f,.23011369f,.58074642f);
    }
    static constexpr float ModelScale = .943f / 1.070f;
    float Scale() const {return pistol ? 1.f : ModelScale;}
    float EyeRelief() const { return pistol ? .22f : .20f; }
    glm::vec3 SupportGrip() const;
    void SetSupportInset(float metres);
    glm::vec3 FiringGrip() const { return pistol ? glm::vec3(-.0252f,.0154f,.0274f) : glm::vec3(-.035f,.020f,.040f); }
    void Reset();
    void SetMagazineInserted(bool inserted) { magazineInserted = inserted; }
    void SetPistol(bool enabled);
private:
    struct Assets;
    std::shared_ptr<Assets> assets;
    float clock = 0, recoilTime = 10, equipTime = 0, reloadTime = -1, aimWeight = 0, moveWeight = 0;
    float sprintWeight = 0, crouchWeight = 0;
    bool visible = false, wasEquipped = false, dead = false;
    bool magazineInserted = true;
    bool skeletalHandling = false;
    bool equipmentInitialized = false;
    bool pistol = false;
    float supportInset = 0;
};
