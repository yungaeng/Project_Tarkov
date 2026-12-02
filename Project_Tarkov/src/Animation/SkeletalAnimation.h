#pragma once
#include <assimp/scene.h>
#include <memory>
#include <string>
#include <vector>
#include "MotionClip.h"
#include "../Graphics/Mesh.h"

struct AnimatedVertex
{
    aiVector3D position;
    aiVector3D normal;
    aiVector3D uv;
};

// Shared assets and per-character poses; GPU skinning retains all bone influences.
class SkeletalAnimation
{
public:
    SkeletalAnimation();
    ~SkeletalAnimation();
    SkeletalAnimation(const SkeletalAnimation&) = delete;
    SkeletalAnimation& operator=(const SkeletalAnimation&) = delete;
    bool LoadModel(const std::string& path);
    bool LoadAppearance(const std::string& path);
    bool LoadClip(const std::string& name, const std::string& path, const std::string& take = {});
    void Update(float dt, const std::string& clip, bool playing, bool skin = true, float playbackSpeed = 1.f);
    float CyclePhase() const;
    float ClipDuration(const std::string& name) const;
    // Sample at an explicit time; one-shots clamp and overlays can mask the legs.
    void ApplyClip(const std::string& name, float seconds, float weight = 1.f,
        bool upperBodyOnly = false, bool loop = false, bool frozen = false);
    glm::mat4 NodeTransform(const std::string& name) const;
    // Lazily skins the current pose; cached until the next pose change.
    const std::vector<AnimatedVertex>& Vertices() const;
    const std::vector<unsigned int>& Indices() const;
    const std::string& Error() const;
    size_t BoneCount() const;
    bool HasDetachableClothing() const;
    void Reset();
    void CapturePose();
    // Authored bind-relative scenes must not inherit a locomotion take or its blend.
    void ResetToBindPose(bool skin = false);
    void ApplyMotion(const MotionClip& clip, float time, float weight, bool fromBind = false, bool frozen = false, bool skin = true);
    // Animate only Hips/Spine from the captured pose, retaining both leg branches in model space.
    void ApplyWaistMotion(const MotionClip& clip, float time);
    // Blender-exported deformation matrices in model space, independent of FBX bind axes.
    void ApplyModelSpaceMotion(const MotionClip& clip, float time);
    void RefreshVertices();
    void RefreshPose();
    const std::vector<glm::mat4>& Palette() const;
    glm::vec3 BoundsMin() const;
    glm::vec3 BoundsMax() const;
    // Conservative support height from bone envelopes, without CPU vertex skinning.
    float MinimumHeight(const glm::mat4& model) const;
    // Fit a grounded pose to the actor's support plane using bone envelopes.
    void RaiseAboveGround(const glm::vec3& modelScale);
    // Rotate the upper torso about the actor's lateral axis for pitched aiming.
    void AimTorso(float pitchDegrees);
    // Sweep FK hair behind the actor in prone/strongly pitched poses.
    void PoseHair(float weight);
    void CreateMesh(Mesh& mesh) const;
    glm::vec3 NodePosition(const std::string& name) const;
    // Static body-surface queries exclude clothing and rigid equipment.
    float BodyRadius(const std::string& joint, const std::string& child, float fallback) const;
    bool NearestBodySurface(const glm::vec3& point, glm::vec3& surface, glm::vec3& normal, bool torsoOnly = false) const;
    std::vector<aiMatrix4x4> LocalPose() const;
    void RestoreLocalPose(const std::vector<aiMatrix4x4>& pose);
    // Aim a bone toward a model-space direction, independent of its bind axes.
    void AimBoneDirection(const std::string& joint, const std::string& child, const glm::vec3& direction);
    void SolveArm(const std::string& side, const glm::vec3& target, const glm::vec3& pole,
        const glm::vec3& palmDirection, float weight);
    void CurlGrip(const std::string& side, const glm::vec3& outwardNormal);
    bool GroundLootSupports(const glm::mat4& model, float ground);
private:
    struct Data;
    std::unique_ptr<Data> data;
};
