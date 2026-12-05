"""Mix narration + ducked music + synthesized SFX.  usage: python3 mix.py project.json"""
import sys, os, json, glob, subprocess, wave, numpy as np
P=json.load(open(sys.argv[1],encoding='utf-8')); BASE=os.path.dirname(os.path.abspath(sys.argv[1]))
path=lambda p:p if os.path.isabs(p) else os.path.join(BASE,p)
OUT=path(P.get('workdir','render')); TL=json.load(open(OUT+'/timeline.json')); SR=44100
def load(p,ch):
    r=subprocess.run(['ffmpeg','-v','error','-i',path(p),'-ac',str(ch),'-ar',str(SR),'-f','f32le','-'],capture_output=True)
    return np.frombuffer(r.stdout,np.float32).reshape(-1,ch).copy()
D=TL['DUR']; n=int(D*SR)+SR
v=load(P['voice'],1)[:,0]; V=np.zeros(n,np.float32); V[:len(v)]=v[:n]
M=np.zeros((n,2),np.float32)
if P.get('music'):
    m=load(P['music'],2)[:n]; M[:len(m)]=m
rng=np.random.RandomState(3); S=np.zeros(n,np.float32)
def add(t,y,g):
    i=int(max(t,0)*SR); y=y[:max(0,n-i)]; S[i:i+len(y)]+=y*g
def whoosh():
    L=int(0.4*SR); x=rng.randn(L).astype(np.float32); y=np.zeros(L,np.float32); s=0.0
    for i in range(L):
        a=0.02+0.45*np.sin(np.pi*i/L)**1.5; s+=a*(x[i]-s); y[i]=s
    y*=np.sin(np.pi*np.linspace(0,1,L))**2; return y/(np.abs(y).max()+1e-6)
def tone(f0,f1,dec,L):
    tt=np.arange(int(L*SR))/SR; f=f1+(f0-f1)*np.exp(-tt*dec); return (np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tt*dec*0.6)).astype(np.float32)
W1=whoosh(); POP=tone(1400,520,40,0.12); BOOM=tone(140,42,14,0.55); 
HIT=BOOM+0.4*(rng.randn(len(BOOM))*np.exp(-np.arange(len(BOOM))/SR*30)).astype(np.float32)
for b in TL['B'][1:-1]: add(b-0.14,W1,0.32); add(b,tone(90,45,16,0.3),0.35)
for t,typ in TL['events']:
    if typ=='chip': add(t,POP,0.22)
    elif typ in ('stamp','counter'): add(t,HIT,0.5)
    elif typ in ('ping','metric','timeline'): add(t,POP,0.25)
add(0.0,HIT,0.55)
# ducking envelope from voice
k=int(0.08*SR); env=np.convolve(np.abs(V),np.ones(k)/k,'same'); env=np.clip(env*8,0,1)
sm=np.zeros_like(env); a=0.0
for i in range(0,n,256):
    tgt=env[i]; a=a+(tgt-a)*(0.5 if tgt>a else 0.02); sm[i:i+256]=a
mg=P.get('music_gain',0.22)*(1-0.6*sm)
fade=np.ones(n,np.float32); fi=int(0.4*SR); fo=int(1.8*SR); end=int(D*SR)
fade[:fi]=np.linspace(0,1,fi); fade[end-fo:end]=np.linspace(1,0,fo); fade[end:]=0
mono=(V*1.0+S*0.8*(1-0.4*sm))
mix=M*(mg*fade)[:,None]+mono[:,None]
mix=np.tanh(mix*1.1)/np.tanh(1.1)
pcm=(np.clip(mix[:end],-1,1)*32767).astype(np.int16)
with wave.open(OUT+'/mix.wav','wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print('mix ok',D)
