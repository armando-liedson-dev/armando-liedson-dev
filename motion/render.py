"""python3 render.py --stills 1,3,8 | --part FIRST END | --export
Needs Playwright + Chromium, Pillow, NumPy, FFmpeg. Full build: --part 0 130, --part 130 261, --export."""
import base64,io,sys,subprocess,numpy as np
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
R=Path(__file__).parent.resolve(); OUT=R.parent/'assets'; FPS,N,W,H=30,261,1680,840; SUB=6
LOGO=Image.open(R/'assets/monogram.png').convert('RGB'); PAD=2600   # official PNG, read only
CANVAS=Image.new('RGB',(LOGO.width+2*PAD,)*2); CANVAS.paste(LOGO,(PAD,PAD))
def bez(x1,y1,x2,y2):
    f=lambda a,b,s:3*a*s*(1-s)**2+3*b*s*s*(1-s)+s**3
    def e(x):
        l,h=0.,1.
        for _ in range(30):
            m=(l+h)/2
            if f(x1,x2,m)<x:l=m
            else:h=m
        return f(y1,y2,(l+h)/2)
    return e
OUTE,INOUT,SOFT=bez(.16,1,.3,1),bez(.76,0,.24,1),bez(.45,0,.25,1)
def P(t,a,d,e): x=min(1,max(0,(t-a)/d)); return 0 if x<=0 else 1 if x>=1 else e(x)
def logo(t):
    """uniform scale, position, linear matte, opacity only"""
    if t<4.8: return np.zeros((H,W,3),np.float32)
    s=.76+.04*P(t,4.8,1.2,OUTE)-.16*P(t,5.75,.75,INOUT); cx=840-470*P(t,5.75,.75,INOUT)
    x0=PAD+627-cx/s; y0=PAD+637.5-420/s
    a=np.asarray(CANVAS.resize((W,H),Image.LANCZOS,box=(x0,y0,x0+W/s,y0+H/s)),np.float32)
    p=P(t,4.8,.8,OUTE)
    if p<1:
        yy,xx=np.mgrid[0:H,0:W].astype(np.float32); a*=np.clip((-520+p*1150-(xx-cx+yy-420))/60,0,1)[...,None]
    return a
def main():
    u8=lambda f:np.clip(f+.5,0,255).astype(np.uint8)
    if '--export' in sys.argv: return export()
    stills=[float(v) for v in sys.argv[2].split(',')] if '--stills' in sys.argv else None
    b64=lambda p,m:f"data:{m};base64,"+base64.b64encode((R/'assets'/p).read_bytes()).decode()
    with sync_playwright() as pw:
        br=pw.chromium.launch(); pg=br.new_page(); pg.set_content(f'<canvas id="c" width="{W}" height="{H}"></canvas>')
        pg.add_script_tag(content=(R/'src/hero.js').read_text())
        f=lambda n,w,file:[n,b64(file,'font/woff2'),w]
        pg.evaluate('a=>window.ready(a[0],a[1])',[b64('wordmark_from_guide.png','image/png'),
            [f('SG','400','space-grotesk-latin-400-normal.woff2'),f('SG','500','space-grotesk-latin-500-normal.woff2'),f('DM','400','dm-mono-latin-400-normal.woff2')]])
        gfx=lambda t:np.asarray(Image.open(io.BytesIO(base64.b64decode(pg.evaluate('t=>window.frame(t)',t)))).convert('RGBA'),np.float32)
        def render(t):
            a,b=gfx(t),gfx(t+.5/FPS)
            if np.array_equal(a,b) or 4.7<t<4.85: acc,al=a[...,:3]*(a[...,3:]/255),a[...,3:]/255
            else:
                acc=0;al=0
                for k in range(SUB):
                    g=gfx(t+.5/FPS*k/SUB); m=g[...,3:]/255; acc=acc+g[...,:3]*m/SUB; al=al+m/SUB
            return u8(acc+logo(t)*(1-al))
        if stills:
            for t in stills: Image.fromarray(render(t)).save(R/f'still_{t:05.2f}.png')
        else:
            a0,a1=int(sys.argv[2]),int(sys.argv[3]); (R/'frames').mkdir(exist_ok=True)
            for i in range(a0,a1): Image.fromarray(render(i/FPS)).save(R/f'frames/{i:04d}.png',compress_level=1)
        br.close()
def export():
    run=lambda *a:subprocess.run(['ffmpeg','-y','-v','error',*map(str,a)],check=True)
    seq=R/'frames/%04d.png'
    run('-framerate',FPS,'-i',seq,'-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','slow','-crf','14',
        '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',OUT/'nandverse-hero-master.mp4')
    run('-framerate',FPS,'-i',seq,'-vf','fps=20,scale=840:420:flags=lanczos,split[a][b];[a]palettegen=max_colors=64:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle',
        '-loop','-1',OUT/'nandverse-hero.gif')
    Image.open(R/f'frames/{N-1:04d}.png').save(OUT/'nandverse-poster.png',optimize=True)
main()
