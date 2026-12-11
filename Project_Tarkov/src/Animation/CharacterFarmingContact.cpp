#include "CharacterVisual.h"
#include "../Game/Character/Character.h"
#include <glm/gtc/matrix_transform.hpp>
#include <algorithm>
#include <limits>

using FarmingContact::Capsule;
using FarmingContact::Between;
using FarmingContact::Unit;

void CharacterVisual::SetFarmingPresentation(bool enabled)
{
    farmingPresentation = enabled;
    if (!enabled) {
        farmingGripValid = false;
        for (auto& contact : skinContacts) contact.target = 0;
    }
}

std::array<glm::vec3,4> CharacterVisual::FarmingSupports(const Character& character) const
{
    const auto model = ModelMatrix(character);
    std::array<glm::vec3,4> result{};
    const char* names[] = {"RightFoot","LeftFoot","RightLeg","LeftLeg"};
    for (size_t i = 0; i < result.size(); ++i)
        result[i] = glm::vec3(model*glm::vec4(animation.NodePosition(names[i]),1));
    return result;
}

std::vector<Capsule> CharacterVisual::FarmingCapsules(const Character& character) const
{
    const auto model = ModelMatrix(character);
    const auto scale = character.scale*character.GetSettings().modelScale;
    const float radiusScale = (std::max)(std::abs(scale.x),(std::max)(std::abs(scale.y),std::abs(scale.z)));
    auto point = [&](const std::string& name) { return glm::vec3(model*glm::vec4(animation.NodePosition(name),1)); };
    std::vector<Capsule> result;
    auto add = [&](const std::string& a, const std::string& b, float radiusCm, float gear = 0.f, float end = 1.f) {
        const auto start = point(a), finish = point(b);
        result.push_back({start,glm::mix(start,finish,end),animation.BodyRadius(a,b,radiusCm)*radiusScale+gear});
    };
    const float vest = character.clothingMask & ClothingBit(ItemType::Vest) ? .025f : 0.f;
    const float helmet = character.clothingMask & ClothingBit(ItemType::Helmet) ? .02f : 0.f;
    const float boots = character.clothingMask & ClothingBit(ItemType::Boots) ? .012f : 0.f;
    add("Hips","Spine1",12.f);
    add("Spine1","Neck",13.f,vest);
    // Human trunks are wider than they are deep. A round shoulder-width capsule
    // would falsely block the approved straddling poses well before skin contact.
    const auto torsoUp = Unit(point("Neck")-point("Hips"));
    const auto torsoRight = Unit(point("LeftArm")-point("RightArm"),{1,0,0});
    const auto torsoFront = Unit(glm::cross(torsoRight,torsoUp),{0,0,1});
    for (size_t i = 0; i < 2; ++i) { result[i].depthAxis = torsoFront; result[i].depthScale = .72f; }
    add("Neck","Head",4.5f);
    const auto head = point("Head")+Unit(point("Head")-point("Neck"))*.055f;
    result.push_back({head,head,.10f*(radiusScale/.01f)+helmet});
    for (const std::string side : {"Right","Left"}) {
        add(side+"UpLeg",side+"Leg",7.5f);
        add(side+"Leg",side+"Foot",5.f,boots);
        add(side+"Foot",side+"ToeBase",4.f,boots);
        add(side+"Arm",side+"ForeArm",4.5f);
        // The wrist/palm is an intentional gripping contact, not a rigid barrier.
        add(side+"ForeArm",side+"Hand",3.8f,0.f,.72f);
    }
    if (character.clothingMask & ClothingBit(ItemType::Backpack)) {
        const auto up = Unit(point("Neck")-point("Hips"));
        const auto right = Unit(point("LeftArm")-point("RightArm"),{1,0,0});
        const auto forward = Unit(glm::cross(right,up),{0,0,1});
        const auto chest = point("Spine2")-forward*.22f;
        result.push_back({chest-up*.19f,chest+up*.16f,.16f});
    }
    return result;
}

void CharacterVisual::ConstrainFarmingHands(const Character& character, const Character& target, const CharacterVisual& other)
{
    if (!farmingGripValid) return;
    const auto model = ModelMatrix(character), inverse = glm::inverse(model);
    const auto targetModel = other.ModelMatrix(target);
    const auto targetNormal = glm::transpose(glm::inverse(glm::mat3(targetModel)));
    auto world = [&](const std::string& node) { return glm::vec3(model*glm::vec4(animation.NodePosition(node),1)); };
    // Different bodies can put the same authored grip just beyond arm reach.
    // Bend the upper torso toward the searched surface; never stretch the arms
    // or translate planted pelvis/leg branches to hide an unreachable contact.
    for(int iteration=0;iteration<8;++iteration) {
        glm::vec3 center(0);float excess=0.f;
        for(size_t i=0;i<2;++i) {
            const std::string side=i==0?"Right":"Left";
            const auto wrist=glm::vec3(targetModel*glm::vec4(farmingGrips[i],1))+
                Unit(targetNormal*farmingGripNormals[i])*.02f;
            const auto shoulder=world(side+"Arm");
            const float reach=glm::length(world(side+"ForeArm")-shoulder)+glm::length(world(side+"Hand")-world(side+"ForeArm"));
            excess=(std::max)(excess,glm::length(wrist-shoulder)-reach+.012f);center+=wrist*.5f;
        }
        if(excess<=.001f) break;
        const auto pivot=world("Spine"),axis=world("Spine1")-pivot;
        const auto desired=Unit(glm::mix(Unit(axis),Unit(center-pivot),std::clamp(excess/.3f,.06f,.3f)));
        animation.AimBoneDirection("Spine","Spine1",Unit(glm::mat3(inverse)*desired));
    }
    const auto right = Unit(world("RightArm")-world("LeftArm"),{1,0,0});
    const auto along = Unit(glm::mat3(targetModel)*(other.animation.NodePosition("Spine2")-other.animation.NodePosition("Hips")),{0,0,1});
    for (size_t i = 0; i < farmingGrips.size(); ++i) {
        const std::string side = i == 0 ? "Right" : "Left";
        const auto normal = Unit(targetNormal*farmingGripNormals[i]);
        const auto surface = glm::vec3(targetModel*glm::vec4(farmingGrips[i],1));
        const auto wrist = surface+normal*.02f;
        const auto shoulder = world(side+"Arm");
        const auto pole = shoulder+right*(i == 0 ? .22f : -.22f)+glm::vec3(0,-.20f,0);
        animation.SolveArm(side,glm::vec3(inverse*glm::vec4(wrist,1)),
            glm::vec3(inverse*glm::vec4(pole,1)),Unit(glm::mat3(inverse)*along),1);
        if (roomTwoLootRole == 0) animation.CurlGrip(side,Unit(glm::mat3(inverse)*normal));
    }
    animation.RefreshPose();
}

bool CharacterVisual::BeginFarmingPair(Character& character, const Character& target, CharacterVisual& other,
    const std::function<bool(const glm::vec3&)>& placementClear, bool requireClearance)
{
    if (!assets || !other.assets) return false;
    SetFarmingPresentation(true);
    other.SetFarmingPresentation(true);
    const auto origin = character.position;
    const auto base = animation.LocalPose();
    const auto model = ModelMatrix(character), targetModel = other.ModelMatrix(target);
    const auto targetInverse = glm::inverse(targetModel);
    const auto targetNormal = glm::transpose(glm::inverse(glm::mat3(targetModel)));
    auto world = [&](const std::string& node) { return glm::vec3(model*glm::vec4(animation.NodePosition(node),1)); };
    auto targetWorld = [&](const std::string& node) { return glm::vec3(targetModel*glm::vec4(other.animation.NodePosition(node),1)); };
    const bool waistGrip = roomTwoLootRole == 0;
    const auto waist = glm::mix(targetWorld("Hips"),targetWorld("Spine"),.45f);
    const auto across = Unit(targetWorld("LeftUpLeg")-targetWorld("RightUpLeg"),{1,0,0});
    const auto shoulders = .5f*(world("RightArm")+world("LeftArm"));
    std::array<glm::vec3,2> wristTargets{}, shoulderPoints{};
    std::array<float,2> reach{};
    for (size_t i = 0; i < farmingGrips.size(); ++i) {
        const std::string side = i == 0 ? "Right" : "Left";
        auto hint = world(side+"Hand");
        if (waistGrip) hint = waist+across*(glm::dot(world(side+"Arm")-shoulders,across)>0 ? .17f : -.17f);
        const auto local = glm::vec3(targetInverse*glm::vec4(hint,1));
        if (!other.animation.NearestBodySurface(local,farmingGrips[i],farmingGripNormals[i],waistGrip)) {
            // A rig without a separately weighted torso can still display its authored pose.
            farmingGrips[i] = local;
            farmingGripNormals[i] = Unit(glm::transpose(glm::mat3(targetModel))*Unit(hint-waist));
        }
        wristTargets[i] = glm::vec3(targetModel*glm::vec4(farmingGrips[i],1))+Unit(targetNormal*farmingGripNormals[i])*.02f;
        shoulderPoints[i] = world(side+"Arm");
        reach[i] = glm::length(world(side+"ForeArm")-shoulderPoints[i])+glm::length(world(side+"Hand")-world(side+"ForeArm"));
    }
    farmingGripValid = true;
    ConstrainFarmingHands(character,target,other);
    for(size_t i=0;i<2;++i) {
        const std::string side=i==0?"Right":"Left";
        shoulderPoints[i]=world(side+"Arm");
    }
    const auto targetCapsules = other.FarmingCapsules(target);
    auto sample = [&](float fraction) {
        SampleFarmingMotion(fraction);
        ConstrainFarmingHands(character,target,other);
    };
    auto overlapCost = [&](const std::vector<Capsule>& capsules, const glm::vec3& shift) {
        float cost = 0.f;
        for (size_t i = 0; i < capsules.size(); ++i) {
            auto capsule = capsules[i];
            capsule.a += shift; capsule.b += shift;
            // Forearms intentionally approach the held waist/leg. Coarse proxy
            // intersections are a fitting cost, never a reason to hide the pose.
            const bool forearm = i == 8 || i == 13;
            const bool upperArm = i == 7 || i == 12;
            const float tolerance = forearm ? .035f : upperArm ? .020f : .012f;
            const float weight = forearm ? .15f : upperArm ? .35f : 1.f;
            for (const auto& opposing : targetCapsules) {
                const float penetration = (std::max)(0.f,-Between(capsule,opposing).gap-tolerance);
                cost += penetration*penetration*weight;
            }
        }
        return cost;
    };
    const std::vector<float> phases=requireClearance?std::vector<float>{0.f,.125f,.25f,.375f,.5f,.625f,.75f,.875f}:std::vector<float>{0.f,.25f,.75f};
    std::vector<std::vector<Capsule>> swept(phases.size());
    for (size_t i = 0; i < swept.size(); ++i) { sample(phases[i]); swept[i] = FarmingCapsules(character); }
    animation.RestoreLocalPose(base);
    auto placementCost = [&](const glm::vec3& candidateShift) {
        float cost = .12f*glm::dot(candidateShift,candidateShift);
        for (size_t i = 0; i < reach.size(); ++i) {
            const float excess = (std::max)(0.f,glm::length(wristTargets[i]-shoulderPoints[i]-candidateShift)-reach[i]);
            cost += 4.f*excess*excess;
        }
        return cost;
    };
    auto bodiesClear = [&](const std::vector<Capsule>& capsules,const glm::vec3& shift) {
        for(size_t i=0;i<capsules.size();++i) {
            // Hands may touch the searched pockets. Head, torso, knees and
            // shins must remain outside the corpse throughout the loop.
            if(i==7 || i==8 || i==12 || i==13) continue;
            auto capsule=capsules[i];capsule.a+=shift;capsule.b+=shift;
            for(const auto& opposing:targetCapsules)
                if(Between(capsule,opposing).gap<0.f)return false;
        }
        return true;
    };
    auto reachable=[&](const glm::vec3& shift) {
        for(size_t i=0;i<reach.size();++i)
            if(glm::length(wristTargets[i]-shoulderPoints[i]-shift)>reach[i]+.02f) return false;
        return true;
    };
    bool fitted=(!placementClear || placementClear(origin)) && (!requireClearance || reachable({0,0,0}));
    if(requireClearance)for(const auto& capsules:swept)fitted=fitted&&bodiesClear(capsules,{0,0,0});
    // The authored placement is always a usable baseline. A conservative capsule
    // or mattress support estimate must not veto all four preview animations.
    float best = placementCost({0,0,0});
    for (const auto& capsules : swept) best += overlapCost(capsules,{0,0,0})/float(swept.size());
    if(requireClearance && !fitted) best=std::numeric_limits<float>::infinity();
    glm::vec3 shift(0);
    // Only fit on entry: the selected anchor never slides the planted knees during playback.
    const int range=requireClearance?40:20;
    for (int x = -range; x <= range; ++x) for (int z = -range; z <= range; ++z) {
        const int distance = x*x+z*z;
        if (distance == 0 || distance > range*range) continue;
        const glm::vec3 candidateShift(x*.03f,0,z*.03f), candidate = origin+candidateShift;
        if (placementClear && !placementClear(candidate)) continue;
        if (requireClearance && !reachable(candidateShift)) continue;
        const float travel = placementCost(candidateShift);
        if (travel >= best) continue;
        if(requireClearance) {
            bool clear=true;for(const auto& capsules:swept)if(!bodiesClear(capsules,candidateShift)){clear=false;break;}
            if(!clear)continue;
        }
        float estimate = travel;
        for (const auto& capsules : swept) estimate += overlapCost(capsules,candidateShift)/float(swept.size());
        if (estimate >= best) continue;
        // Recheck the constrained arms at the candidate, rather than translating their grip targets.
        character.position = candidate;
        float cost = travel;
        bool clear=true;
        for (float phase : phases) { sample(phase);const auto capsules=FarmingCapsules(character);cost += overlapCost(capsules,{0,0,0})/float(swept.size());if(requireClearance&&!bodiesClear(capsules,{0,0,0}))clear=false; }
        character.position = origin;
        animation.RestoreLocalPose(base);
        if (clear && cost < best) { best = cost; shift = candidateShift; fitted=true; }
    }
    character.position = origin;
    animation.RestoreLocalPose(base);
    if(requireClearance && !fitted) {SetFarmingPresentation(false);other.SetFarmingPresentation(false);return false;}
    character.position += shift;
    ConstrainFarmingHands(character,target,other);
    // Waist-only clips restore this fitted pose before each loop sample.
    if (roomTwoLootRole < 3) animation.CapturePose();
    UploadPalette();
    return UpdateFarmingPair(character,target,other);
}

bool CharacterVisual::UpdateFarmingPair(const Character& character, const Character& target, CharacterVisual& other)
{
    if (!farmingGripValid || !assets || !other.assets) return false;
    ConstrainFarmingHands(character,target,other);
    for (auto& contact : skinContacts) contact.target = 0;
    for (auto& contact : other.skinContacts) contact.target = 0;
    const auto ours = FarmingCapsules(character), theirs = other.FarmingCapsules(target);
    auto pressure = [](auto& contacts, size_t index, const glm::vec3& center, const glm::vec3& normal, float gap, float radius) {
        if (index >= 14 || gap >= .014f) return;
        auto& patch = contacts[index];
        const float depth = std::clamp((.014f-gap)*.4f,0.f,.008f);
        if (depth < patch.target) return;
        patch.center = center; patch.normal = normal; patch.radius = radius; patch.target = depth;
    };
    for (size_t i = 0; i < ours.size(); ++i) for (size_t j = 0; j < theirs.size(); ++j) {
        const auto contact = Between(ours[i],theirs[j]);
        const auto away = Unit(contact.a-contact.b,{1,0,0});
        pressure(skinContacts,i,contact.a-away*ours[i].RadiusAlong(away),-away,contact.gap,.075f);
        pressure(other.skinContacts,j,contact.b+away*theirs[j].RadiusAlong(away),away,contact.gap,.075f);
    }
    const auto targetModel = other.ModelMatrix(target), model = ModelMatrix(character);
    const auto normals = glm::transpose(glm::inverse(glm::mat3(targetModel)));
    for (size_t i = 0; i < 2; ++i) {
        const auto center = glm::vec3(targetModel*glm::vec4(farmingGrips[i],1));
        const auto normal = Unit(normals*farmingGripNormals[i]);
        auto& patch = other.skinContacts[14+i];
        patch.center = center; patch.normal = normal; patch.radius = .065f;
        const auto wrist = glm::vec3(model*glm::vec4(animation.NodePosition(i == 0 ? "RightHand" : "LeftHand"),1));
        // No pressure at an unreachable grip. The ordinary motion has no independent hand gestures.
        patch.target = glm::length(wrist-center)<.045f ? .0045f : 0.f;
        auto& palm = skinContacts[14+i];
        palm.center = wrist; palm.normal = -normal; palm.radius = .045f; palm.target = patch.target*.5f;
    }
    UploadPalette();
    // Contact drives skin compression; it does not cancel an active animation.
    return true;
}
