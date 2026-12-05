# ruff: noqa
# Musique de fond de la vidéo de présentation, synthétisée (aucun droit d'auteur) :
# python docs/videos/musique_fond.py [durée en s] [fichier] (par défaut 102.2 s, musique/fond.wav), puis ffmpeg
# pour la mêler à la vidéo. Guide de l'Atelier (04/12) : python musique_fond.py 103 musique/guide.wav
import numpy as np, wave, sys
SR=44100; D=float(sys.argv[1]) if len(sys.argv)>1 else 102.2; N=int(SR*D)
SORTIE=sys.argv[2] if len(sys.argv)>2 else 'musique/fond.wav'
def note(f): return 440*2**((f-69)/12)
prog=[[57,60,64],[53,57,60],[48,55,60],[55,59,62]]
bar=4*60/90*2
out=np.zeros(N)
def env(n, a, r):
    e=np.ones(n); A=min(int(a*SR),n//2); R=min(int(r*SR),n//2)
    if A: e[:A]=np.linspace(0,1,A)
    if R: e[-R:]=np.linspace(1,0,R)
    return e
k=0; start=0.0
while start<D:
    ch=prog[k%4]; n=int(min(bar+1.5,D-start)*SR); i0=int(start*SR)
    if n<=0: break
    tt=np.arange(n)/SR
    pad=sum(np.sin(2*np.pi*note(m)*tt)+0.3*np.sin(2*np.pi*note(m)*2.003*tt) for m in ch)/len(ch)
    pad*=env(n,1.2,1.5)*0.35
    bass=np.sin(2*np.pi*note(ch[0]-12)*tt)*env(n,0.3,1.0)*0.25
    seg=pad+bass
    if start>=8:
        step=60/90/2
        for j,m in enumerate((ch+[ch[0]+12])*12):
            s0=int(j*step*SR)
            if s0>=n or j*step>bar: break
            ln=min(int(0.6*SR),n-s0); u=np.arange(ln)/SR
            seg[s0:s0+ln]+=np.sin(2*np.pi*note(m+12)*u)*np.exp(-u*5)*0.12
    m=min(n,N-i0); out[i0:i0+m]+=seg[:m]
    start+=bar; k+=1
f=np.ones(N); F=int(3*SR); f[:F]=np.linspace(0,1,F); f[-F:]=np.linspace(1,0,F); out*=f
d=int(0.33*SR); ec=out.copy(); ec[d:]+=0.3*out[:-d]; out=ec
out=out/np.max(np.abs(out))*0.8
st=np.stack([out,np.roll(out,int(0.012*SR))],1)
w=wave.open(SORTIE,'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((st*32767).astype(np.int16).tobytes()); w.close(); print('ok')
