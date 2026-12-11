#include "GunshotAudio.h"
#include "GameAudio.h"
// Compatibility facade; Application owns the shared device and voice pool.
struct GunshotAudio::Data {};
GunshotAudio::GunshotAudio()=default;
GunshotAudio::~GunshotAudio()=default;
void GunshotAudio::Reset(){data.reset();}
void GunshotAudio::Init(){}
void GunshotAudio::Play(float volume,float pan){GameAudio::Get().Play(GameSound::Rifle,volume,pan);}
