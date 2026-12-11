#pragma once
#include <glm/vec3.hpp>
#include <memory>

enum class GameSound { Rifle, Pistol, StepHard, StepGravel, StepWood, StepMetal,
    Jump, Land, ReloadOut, ReloadIn, Click, Gear, Hit, Pickup, Search, Bandage, Drink, Eat, Breath };

// Main-thread audio service. Gameplay/AI never depends on device availability.
class GameAudio {
public:
    static GameAudio& Get();
    ~GameAudio();
    void Init();
    void Shutdown();
    void RefreshVolume();
    void Play(GameSound sound, float volume=.5f, float pan=0, float pitch=1);
    void PlayAt(GameSound sound, const glm::vec3& source, const glm::vec3& listener,
        const glm::vec3& front, float volume=.5f, float range=18, float transmission=1);
private:
    GameAudio();
    struct Data;
    std::unique_ptr<Data> data;
};
