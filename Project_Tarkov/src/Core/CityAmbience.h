#pragma once
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <Windows.h>
#include <xaudio2.h>
#include <vector>
#include <cstdint>
#include <cmath>
#include <algorithm>
#include "GameSettings.h"
#pragma comment(lib,"xaudio2.lib")

// Original synthesized distant-city hum; a separate voice can fade at the gate.
class CityAmbience {
    IXAudio2* engine=nullptr;
    IXAudio2MasteringVoice* master=nullptr;
    IXAudio2SourceVoice* voice=nullptr;
    std::vector<std::int16_t> pcm;
    float baseVolume=.12f;
public:
    ~CityAmbience(){Reset();}
    void Reset(){if(voice)voice->DestroyVoice();if(master)master->DestroyVoice();if(engine)engine->Release();voice=nullptr;master=nullptr;engine=nullptr;pcm.clear();}
    void Init(){
        Reset();
        if(FAILED(XAudio2Create(&engine))||FAILED(engine->CreateMasteringVoice(&master)))return;
        WAVEFORMATEX f{};f.wFormatTag=WAVE_FORMAT_PCM;f.nChannels=1;f.nSamplesPerSec=22050;f.wBitsPerSample=16;f.nBlockAlign=2;f.nAvgBytesPerSec=44100;
        if(FAILED(engine->CreateSourceVoice(&voice,&f)))return;
        pcm.resize(22050*4);std::uint32_t seed=0x214cb73;float low=0;
        for(std::size_t i=0;i<pcm.size();++i){seed=seed*1664525u+1013904223u;float n=float(seed>>8)/8388607.5f-1;low+=.018f*(n-low);float t=float(i)/22050;pcm[i]=static_cast<std::int16_t>((low*.4f+.025f*std::sin(6.2831853f*27*t))*18000);}
        for(int i=0;i<1024;++i){const float t=float(i)/1024;pcm[i]=static_cast<std::int16_t>(pcm[i]*t);pcm[pcm.size()-1-i]=static_cast<std::int16_t>(pcm[pcm.size()-1-i]*t);}
        XAUDIO2_BUFFER b{};b.AudioBytes=static_cast<UINT32>(pcm.size()*2);b.pAudioData=reinterpret_cast<const BYTE*>(pcm.data());b.LoopCount=XAUDIO2_LOOP_INFINITE;
        voice->SubmitSourceBuffer(&b);SetVolume(.12f);voice->Start();
    }
    void RefreshVolume(){if(voice)voice->SetVolume(baseVolume*GameSettings::masterVolume*GameSettings::musicVolume);}
    void SetVolume(float value){baseVolume=std::clamp(value,0.f,.3f);RefreshVolume();}
};
