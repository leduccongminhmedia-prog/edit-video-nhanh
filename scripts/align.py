"""Align script sentences to a narration track using pauses (no ASR).
usage: python3 align.py voice.wav script.txt out.json [--maxwords 5]"""
import sys, json, wave, re, numpy as np
def speech_mask(path, thr_db=-35, hop_s=0.02):
    w=wave.open(path); sr=w.getframerate(); ch=w.getnchannels()
    if w.getsampwidth()!=2: raise SystemExit('align.py: can WAV 16-bit PCM (build.sh tu chuyen bang ffmpeg)')
    x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
    if ch>1: x=x.reshape(-1,ch).mean(1)
    hop=int(sr*hop_s); n=len(x)//hop
    e=np.sqrt((x[:n*hop].reshape(n,hop)**2).mean(1)); db=20*np.log10(e+1e-6)
    # fixed -35 dB fails on a mic recording with background noise (no pauses found) or a very quiet file (no speech found):
    # move the threshold to sit above the noise floor / below the speech level. Clean TTS audio keeps -35 dB.
    if n:
        noise,speech=np.percentile(db,3),np.percentile(db,90); thr=max(thr_db,noise+6)
        if thr>speech-10: thr=(noise+speech)/2
        if abs(thr-thr_db)>0.5: print(f'align.py: nguong im lang {thr:.0f} dB (nen {noise:.0f} dB, giong {speech:.0f} dB)',file=sys.stderr)
        thr_db=thr
    return db>thr_db, hop_s, len(x)/sr
def pauses(sp,hop,minp=0.18):
    out=[];i=0
    while i<len(sp):
        if not sp[i]:
            j=i
            while j<len(sp) and not sp[j]: j+=1
            if (j-i)*hop>=minp and i>0 and j<len(sp): out.append((i*hop,j*hop))
            i=j
        else: i+=1
    return out
def _vi_int(n):
    # so am tiet khi doc so nguyen tieng Viet (vd 2017 -> "hai nghin khong tram muoi bay" = 6)
    if n==0: return 1
    out=0
    for val in (10**9,10**6,1000):
        if n>=val: out+=_vi_int(n//val)+1; n%=val
    if n:
        h,r=divmod(n,100)
        if h or out: out+=2          # "x tram" / "khong tram"
        if r>=20: out+=2 if r%10==0 else 3   # "hai muoi", "hai muoi ba"
        elif r>=10: out+=1 if r==10 else 2   # "muoi", "muoi bay"
        elif r>0: out+=2 if (h or out) else 1  # "le bay"
    return max(out,1)
def _tok_syl(t):
    pct=t.endswith('%'); t=t.rstrip('%'); extra=2 if pct else 0   # "phan tram"
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+",t):   # 12.600 / 2.000.000: dau cham ngan nghin (kieu Viet), khong phai so thap phan
        return _vi_int(int(t.replace('.','')))+extra
    m=re.fullmatch(r"(\d+)(?:[.,](\d+))?([A-Za-z]*)",t)
    if m:
        a,b,u=m.groups(); n=_vi_int(int(a)) if len(a)<=12 else len(a)
        if b: n+=1+len(b)             # "phay" + tung chu so
        if u: n+=len(u) if u.isupper() else 1
        return n+extra
    if t.isupper() and len(t)<=5:
        if t.isalpha(): return len(t)   # VNG, CFL, GB...
        if any(c.isdigit() for c in t) and any(c.isalpha() for c in t):
            return sum(len(g) if g.isalpha() else _vi_int(int(g)) for g in re.findall(r'[A-Z]+|\d+', t))
    return 1
def nsyl(s): return sum(_tok_syl(t) for t in re.findall(r"\d{1,3}(?:\.\d{3})+%?|\d+[.,]\d+[A-Za-z%]*|\d+[A-Za-z]*%|[\wÀ-ỹ]+",s))
def _dp_bounds(P, pos, w, rate, speech, t1, N):
    """Choose N-1 pause positions so each sentence's speech time ~ syllables*rate. None if impossible."""
    M=len(P); INF=1e18
    cands=[(b-a) for a,b in P]
    best=np.full((N+1,M+1),INF); arg=np.zeros((N+1,M+1),int); best[0][0]=0
    S=np.array([speech(pos[0],p) for p in pos])   # speech(pos[i],pos[j]) == S[j]-S[i]
    for k in range(1,N):
        prev=best[k-1]; tgt=w[k-1]*rate
        for j in range(1,M+1):              # inner loop over i is vectorised (was O(N*M^2) pure Python)
            d=(S[j]-S[:j])-tgt
            c=np.where(prev[:j]<INF, prev[:j]+d*d-0.6*cands[j-1], INF)
            i=int(np.argmin(c))
            if c[i]<INF: best[k][j]=c[i]; arg[k][j]=i
    fb=INF; fj=0
    for j in range(1,M+1):
        if best[N-1][j]<INF:
            d=speech(pos[j],t1)-w[N-1]*rate; c=best[N-1][j]+d*d
            if c<fb: fb=c; fj=j
    if fb>=INF: return None
    bounds=[fj]; k=N-1; j=fj
    while k>1: j=arg[k][j]; bounds.append(j); k-=1
    return [pos[b] for b in bounds[::-1]]
def _proportional_bounds(cs, hop, w, t0, P, N):
    """Fallback when there are fewer pauses than sentences: split by cumulative speech time
    in proportion to syllables, snapping to a nearby pause when there is one."""
    tot=cs[-1]; cum=np.cumsum(w)/w.sum(); out=[]; last=t0
    centers=np.array([(a+b)/2 for a,b in P])
    for k in range(N-1):
        t=np.searchsorted(cs,cum[k]*tot)*hop
        if len(centers):
            j=np.argmin(abs(centers-t))
            if abs(centers[j]-t)<0.6: t=centers[j]
        t=max(t,last+hop); out.append(t); last=t
    return out
def align(voice, sentences, maxwords=5):
    sp,hop,dur=speech_mask(voice); P=pauses(sp,hop); N=len(sentences)
    idx=np.where(sp)[0]
    if not len(idx): raise SystemExit('align.py: khong thay tieng noi trong voice (am luong qua nho hoac file rong?)')
    if N==0: raise SystemExit('align.py: script.txt khong co cau nao')
    t0=idx[0]*hop; t1=(idx[-1]+1)*hop
    w=np.array([nsyl(s) for s in sentences],float)
    cs=np.concatenate([[0],np.cumsum(sp)])*hop          # cumulative speech seconds -> O(1) speech(a,b)
    speech=lambda a,b: cs[min(int(b/hop),len(sp))]-cs[min(int(a/hop),len(sp))]
    rate=speech(t0,t1)/w.sum()
    inner=[]
    if N>1:
        if len(P)>=N-1:
            pos=[t0]+[(a+b)/2 for a,b in P]
            inner=_dp_bounds(P,pos,w,rate,speech,t1,N)
        if not inner:
            print(f'WARN align.py: chi co {len(P)} khoang lang cho {N} cau -> chia theo so am tiet (giong doc can ngat ro giua cac cau)',file=sys.stderr)
            inner=_proportional_bounds(cs,hop,w,t0,P,N)
    B=[t0]+list(inner)+[t1]
    res=[]
    for k,s in enumerate(sentences):
        a,b=B[k],B[k+1]
        # trim to speech
        ia=int(a/hop); ib=int(b/hop)
        si=np.where(sp[ia:ib])[0]
        sa=(ia+si[0])*hop if len(si) else a; sb=(ia+si[-1]+1)*hop if len(si) else b
        # word times proportional to speech time inside sentence
        words=s.split(); L=np.array([max(nsyl(x),1)+0.15*min(len(x),7) for x in words]); cum=np.concatenate([[0],np.cumsum(L)/L.sum()])
        seg=sp[int(sa/hop):int(sb/hop)].astype(float); sc=np.concatenate([[0],np.cumsum(seg)]); sc/=sc[-1] if sc[-1] else 1
        def at(f, sc=sc, seg=seg, sa=sa): i=np.searchsorted(sc,f); return sa+min(i,len(seg))*hop
        wt=[(at(cum[i]),at(cum[i+1])) for i in range(len(words))]
        # groups <= maxwords, prefer breaking at punctuation
        groups=[];cur=[]
        for i,wd in enumerate(words):
            cur.append(i)
            if len(cur)>=maxwords or re.search(r"[,.?!:]$",wd) and len(cur)>=2 or i==len(words)-1:
                groups.append(cur);cur=[]
        # merge 1-word tail into previous if possible
        if len(groups)>1 and len(groups[-1])==1 and len(groups[-2])<maxwords:
            last=groups.pop(); groups[-1]+=last
        res.append({'text':s,'start':round(sa,3),'end':round(sb,3),'slot_start':round(a,3),'slot_end':round(b,3),
            'words':[{'w':words[i],'s':round(wt[i][0],3),'e':round(wt[i][1],3)} for i in range(len(words))],
            'groups':[[g[0],g[-1]] for g in groups]})
    for k,x in enumerate(res):
        if x['end']-x['start']<0.25: print(f'WARN align.py: cau {k} qua ngan ({x["end"]-x["start"]:.2f}s) - kiem tra giong doc co khop script.txt khong',file=sys.stderr)
    return {'duration':dur,'sentences':res}
if __name__=='__main__':
    v,s,o=sys.argv[1:4]; mw=int(sys.argv[sys.argv.index('--maxwords')+1]) if '--maxwords' in sys.argv else 5
    sents=[l.strip() for l in open(s,encoding='utf-8-sig') if l.strip()]
    r=align(v,sents,mw); json.dump(r,open(o,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    for k,x in enumerate(r['sentences']): print(k,x['start'],x['end'],x['text'][:50])
