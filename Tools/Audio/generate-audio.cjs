// Original procedural sound design, no recordings or third-party samples.
// Dedicated to CC0-1.0. Run: node Tools/Audio/generate-audio.cjs
const fs = require('fs'), path = require('path'), crypto = require('crypto');
const root = path.resolve(__dirname, '../..'), out = path.join(root, 'Assets/Audio');
fs.mkdirSync(out, {recursive:true});
const rate=48000, manifest=[];
function render(name, seconds, seed, design) {
  const count=Math.round(seconds*rate), wav=Buffer.alloc(44+count*2);
  wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
  wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
  wav.writeUInt32LE(rate,24);wav.writeUInt32LE(rate*2,28);wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);
  wav.write('data',36);wav.writeUInt32LE(count*2,40);
  let low=0, peak=0, energy=0;
  for(let i=0;i<count;i++) {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    const n=seed/2147483648-1, t=i/rate;low+=.10*(n-low);
    const fade=Math.min(1,t*4000,(seconds-t)*200);
    const v=Math.tanh(design(t,n,low))*fade*.8;
    peak=Math.max(peak,Math.abs(v));energy+=v*v;wav.writeInt16LE(Math.round(v*32767),44+i*2);
  }
  fs.writeFileSync(path.join(out,name+'.wav'),wav);
  manifest.push({file:name+'.wav',seconds,rate,channels:1,bits:16,peak,rms:Math.sqrt(energy/count),sha256:crypto.createHash('sha256').update(wav).digest('hex')});
}
const burst=(t,start,decay)=>t<start?0:Math.exp(-(t-start)*decay);
const tone=(t,hz)=>Math.sin(2*Math.PI*hz*t);
for(const [name, pitch] of [['rifle',95],['pistol',155]])
  render(name,.65,721+pitch,(t,n,l)=>2.3*(n-l)*burst(t,0,180)+1.1*tone(t,pitch)*burst(t,0,35)+1.6*l*burst(t,.008,12));
for(const [surface, decay, hz] of [['hard',65,145],['gravel',30,90],['wood',45,215],['metal',40,650]])
  for(let v=0;v<3;v++)render('step_'+surface+'_'+v,.3,1000+hz+v,(t,n,l)=>
    .7*l*burst(t,0,decay)+.55*tone(t,hz+v*12)*burst(t,0,decay+10)+
    (surface==='gravel'?.4*n*burst(t,.025,27):.13*(n-l)*burst(t,.005,80))+
    (surface==='metal'?.12*tone(t,1431)*burst(t,.008,22):0));
render('jump',.22,31,(t,n,l)=>.65*l*burst(t,0,28)+.15*n*burst(t,.035,35));
render('land',.4,32,(t,n,l)=>1.2*l*burst(t,0,25)+.65*tone(t,72)*burst(t,.01,23));
render('reload_out',.35,41,(t,n,l)=>.45*n*burst(t,0,100)+.35*l*burst(t,.08,30)+.2*tone(t,720)*burst(t,.12,70));
render('reload_in',.4,42,(t,n,l)=>.45*n*burst(t,0,110)+.5*l*burst(t,.12,70)+.3*tone(t,370)*burst(t,.19,90));
render('click',.12,43,(t,n,l)=>.5*(n-l)*burst(t,0,130)+.2*tone(t,1100)*burst(t,.015,150));
render('gear',.42,44,(t,n,l)=>.35*(n-l)*(burst(t,0,25)+burst(t,.13,35))+.25*l*burst(t,.2,35));
render('hit',.26,45,(t,n,l)=>1.4*l*burst(t,0,50)+.55*tone(t,83)*burst(t,0,42));
render('pickup',.3,46,(t,n,l)=>.3*(n-l)*burst(t,0,45)+.45*l*burst(t,.07,40));
render('search',.65,47,(t,n,l)=>.22*(n-l)*(burst(t,0,15)+burst(t,.2,18)+burst(t,.42,22)));
render('bandage',.8,48,(t,n,l)=>.28*(n-l)*(burst(t,0,13)+burst(t,.27,17)+burst(t,.52,22)));
render('drink',.7,49,(t,n,l)=>.35*l*(1+tone(t,12))*burst(t,0,6)+.12*tone(t,420+100*tone(t,7))*burst(t,.1,7));
render('eat',.6,50,(t,n,l)=>.4*l*(burst(t,0,25)+burst(t,.17,28)+burst(t,.34,30))+.15*n*burst(t,.02,30));
render('breath',.85,51,(t,n,l)=>.3*l*Math.sin(Math.PI*t/.85));
fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify({license:'CC0-1.0',created:'2026-12-12',source:'Tools/Audio/generate-audio.cjs',files:manifest},null,2)+'\n');
console.log(`Generated ${manifest.length} original mono PCM WAV effects.`);
