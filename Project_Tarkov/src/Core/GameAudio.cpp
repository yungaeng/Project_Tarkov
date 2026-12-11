#include "GameAudio.h"
#include "RuntimePaths.h"
#include "Input.h"
#include "Logger.h"
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <xaudio2.h>
#include <glm/geometric.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <vector>
#pragma comment(lib,"xaudio2.lib")
#pragma comment(lib,"ole32.lib")

namespace {
constexpr std::size_t ClipCount=27;
const std::array<const char*,ClipCount> names{{"rifle","pistol",
    "step_hard_0","step_hard_1","step_hard_2","step_gravel_0","step_gravel_1","step_gravel_2",
    "step_wood_0","step_wood_1","step_wood_2","step_metal_0","step_metal_1","step_metal_2",
    "jump","land","reload_out","reload_in","click","gear","hit","pickup","search","bandage","drink","eat","breath"}};
// Accept only our canonical mono 48kHz PCM16 header; reject truncated/oversized files.
std::vector<std::uint8_t> Load(const char* name) {
    std::ifstream in(RuntimePaths::Asset(std::string("Audio/")+name+".wav"),std::ios::binary|std::ios::ate);
    if(!in)return {};
    const auto size=in.tellg();if(size<44||size>48000*2*4+44)return {};
    std::vector<std::uint8_t> bytes(static_cast<std::size_t>(size));in.seekg(0);
    if(!in.read(reinterpret_cast<char*>(bytes.data()),static_cast<std::streamsize>(bytes.size())))return {};
    auto u16=[&](int p){return unsigned(bytes[p])|(unsigned(bytes[p+1])<<8);};
    auto u32=[&](int p){return std::uint32_t(u16(p))|(std::uint32_t(u16(p+2))<<16);};
    if(std::string(reinterpret_cast<char*>(bytes.data()),4)!="RIFF" ||
       std::string(reinterpret_cast<char*>(bytes.data()+8),8)!="WAVEfmt " ||
       std::string(reinterpret_cast<char*>(bytes.data()+36),4)!="data" ||
       u32(4)!=bytes.size()-8||u32(16)!=16||u16(20)!=1||u16(22)!=1||
       u32(24)!=48000||u32(28)!=96000||u16(32)!=2||u16(34)!=16||
       u32(40)!=bytes.size()-44||u32(40)==0||u32(40)%2)return {};
    return {bytes.begin()+44,bytes.end()};
}
}
struct GameAudio::Data {
    IXAudio2* engine=nullptr;IXAudio2MasteringVoice* master=nullptr;
    std::array<IXAudio2SourceVoice*,32> voices{};
    std::array<std::vector<std::uint8_t>,ClipCount> clips;
    unsigned variant=0;bool com=false;
    ~Data(){for(auto* v:voices)if(v)v->DestroyVoice();if(master)master->DestroyVoice();if(engine)engine->Release();if(com)CoUninitialize();}
};
GameAudio::GameAudio()=default;
GameAudio::~GameAudio()=default;
GameAudio& GameAudio::Get(){static GameAudio audio;return audio;}
void GameAudio::Shutdown(){data.reset();}
void GameAudio::Init(){
    Shutdown();auto next=std::make_unique<Data>();
    const auto hr=CoInitializeEx(nullptr,COINIT_MULTITHREADED);next->com=SUCCEEDED(hr);
    if((FAILED(hr)&&hr!=RPC_E_CHANGED_MODE)||FAILED(XAudio2Create(&next->engine))||
       FAILED(next->engine->CreateMasteringVoice(&next->master,2,48000))){Logger::Info("Audio unavailable; continuing silently");return;}
    WAVEFORMATEX f{};f.wFormatTag=WAVE_FORMAT_PCM;f.nChannels=1;f.nSamplesPerSec=48000;f.wBitsPerSample=16;f.nBlockAlign=2;f.nAvgBytesPerSec=96000;
    for(auto& voice:next->voices)if(FAILED(next->engine->CreateSourceVoice(&voice,&f)))return;
    for(std::size_t i=0;i<names.size();++i)if(names[i]){
        next->clips[i]=Load(names[i]);
        if(next->clips[i].empty())Logger::Error(std::string("Audio clip missing/invalid: ")+names[i]);
    }
    data=std::move(next);RefreshVolume();
}
void GameAudio::RefreshVolume(){if(data)data->master->SetVolume(.65f*GameSettings::masterVolume*GameSettings::effectsVolume);}
void GameAudio::Play(GameSound sound,float volume,float pan,float pitch){
    if(!data||!Input::IsFocused()||!std::isfinite(volume)||!std::isfinite(pan)||!std::isfinite(pitch))return;
    std::size_t index=0;
    switch(sound){
    case GameSound::Rifle:index=0;break;case GameSound::Pistol:index=1;break;
    case GameSound::StepHard:index=2+(data->variant++%3);break;
    case GameSound::StepGravel:index=5+(data->variant++%3);break;
    case GameSound::StepWood:index=8+(data->variant++%3);break;
    case GameSound::StepMetal:index=11+(data->variant++%3);break;
    default:index=14+static_cast<std::size_t>(sound)-static_cast<std::size_t>(GameSound::Jump);break;
    }
    if(index>=data->clips.size()||data->clips[index].empty()||volume<=.002f)return;
    for(auto* voice:data->voices){
        XAUDIO2_VOICE_STATE state{};voice->GetState(&state,XAUDIO2_VOICE_NOSAMPLESPLAYED);if(state.BuffersQueued)continue;
        pan=std::clamp(pan,-1.f,1.f);const float matrix[]={std::sqrt((1-pan)*.5f),std::sqrt((1+pan)*.5f)};
        voice->SetOutputMatrix(data->master,1,2,matrix);voice->SetVolume(std::clamp(volume,0.f,1.f));voice->SetFrequencyRatio(std::clamp(pitch,.8f,1.2f));
        XAUDIO2_BUFFER b{};b.Flags=XAUDIO2_END_OF_STREAM;b.AudioBytes=static_cast<UINT32>(data->clips[index].size());b.pAudioData=data->clips[index].data();
        if(SUCCEEDED(voice->SubmitSourceBuffer(&b)))voice->Start();return;
    }
}
void GameAudio::PlayAt(GameSound sound,const glm::vec3& source,const glm::vec3& listener,const glm::vec3& front,float volume,float range,float transmission){
    const auto offset=source-listener;const float distance=glm::length(offset);
    if(!std::isfinite(distance)||!std::isfinite(range)||range<=0||distance>=range)return;
    const auto right=glm::cross(front,glm::vec3(0,1,0));const float r=glm::length(right);
    const float pan=distance>.001f&&r>.001f?glm::dot(offset/distance,right/r):0;
    const float fade=1-distance/range;
    Play(sound,volume*fade*fade*std::clamp(transmission,0.f,1.f),pan);
}
