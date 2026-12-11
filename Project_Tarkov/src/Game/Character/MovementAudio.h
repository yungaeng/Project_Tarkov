#pragma once
#include "Character.h"
#include "../../Core/GameAudio.h"
#include <glm/geometric.hpp>
#include <cmath>

// Per-actor state, sampled after collision movement. No footsteps while blocked/airborne.
class MovementAudio {
    glm::vec3 previous{0};
    float distance=0;
    bool ready=false, grounded=false, looting=false;
public:
    void Reset(){ready=false;distance=0;}
    void Update(const Character& actor,const glm::vec3& listener,const glm::vec3& front,
        GameSound surface=GameSound::StepHard,bool local=true,float transmission=1){
        if(!ready){previous=actor.position;grounded=actor.IsGrounded();looting=actor.IsLooting();ready=true;return;}
        const auto delta=actor.position-previous;previous=actor.position;
        const float moved=glm::length(glm::vec3(delta.x,0,delta.z));
        auto play=[&](GameSound s,float volume){
            if(local)GameAudio::Get().Play(s,volume);
            else GameAudio::Get().PlayAt(s,actor.position,listener,front,volume,22,transmission);
        };
        if(moved>3){distance=0;grounded=actor.IsGrounded();looting=actor.IsLooting();return;}
        if(grounded&&!actor.IsGrounded()&&actor.GetVerticalVelocity()>0)play(GameSound::Jump,.28f);
        if(!grounded&&actor.IsGrounded()){play(GameSound::Land,.48f);distance=0;}
        grounded=actor.IsGrounded();
        if(actor.IsLooting()&&!looting)play(GameSound::Search,.30f);
        looting=actor.IsLooting();
        if(!actor.IsMoving()||!grounded||looting){distance=0;return;}
        distance+=moved;
        const float stride=actor.IsProne()?.8f:actor.IsCrouching()?1.05f:actor.IsSprinting()?2.1f:1.5f;
        if(distance>=stride){distance=std::fmod(distance,stride);play(surface,actor.IsProne()?.10f:actor.IsCrouching()?.18f:actor.IsSprinting()?.58f:.35f);}
    }
};
