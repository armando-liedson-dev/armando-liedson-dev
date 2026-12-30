"""Typing intro, contact buttons and closing line as self-contained SVG (text converted to paths).
Run: python3 motion/svg_assets.py   (needs fonttools, brotli)"""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
M=Path(__file__).parent; A=M.parent/'assets'
FONT=TTFont(M/'assets/space-grotesk-latin-400-normal.woff2'); GS=FONT.getGlyphSet(); CMAP=FONT.getBestCmap(); UPM=FONT['head'].unitsPerEm
def path(text,size,x,y):
    k=size/UPM; out=[]; cx=0
    for ch in text:
        g=CMAP[ord(ch)]; p=SVGPathPen(GS); GS[g].draw(p); out.append(f'<path transform="translate({x+cx*k:.2f} {y}) scale({k:.5f} {-k:.5f})" d="{p.getCommands()}"/>'); cx+=GS[g].width
    return ''.join(out)
def width(text,size): return sum(GS[CMAP[ord(c)]].width for c in text)*size/UPM
INKS={'light':'#101416','dark':'#F6F5EE'}
LINES=['Software, design and innovation.','Engineering meets creative direction.','Building digital solutions for Mozambique.','Conectando ideias. Criando realidades.']
for mode,ink in INKS.items():
    W,H,S,SEG=840,72,38,3.6; T=SEG*len(LINES); css=''; body=''
    for i,s in enumerate(LINES):
        w=width(s,S); x=(W-w)/2; a=i*SEG/T*100; q=lambda sec:a+sec/T*100
        css+=(f'@keyframes t{i}{{0%,{a:.3f}%{{transform:scaleX(0)}}{q(1.3):.3f}%,{q(3.1):.3f}%{{transform:scaleX(1)}}{q(3.55):.3f}%,100%{{transform:scaleX(0)}}}}'
              f'@keyframes v{i}{{0%{{opacity:{int(i==0)}}}{a:.3f}%{{opacity:1}}{q(3.57):.3f}%,100%{{opacity:0}}}}'
              f'#c{i}{{transform:scaleX(0);transform-origin:{x:.1f}px 0;animation:t{i} {T}s steps({len(s)*2}) 2}}'
              f'#g{i}{{opacity:0;animation:v{i} {T}s step-end 2}}')
        body+=f'<clipPath id="k{i}"><rect id="c{i}" x="{x:.1f}" y="0" width="{w+4:.1f}" height="{H}"/></clipPath><g id="g{i}"><g clip-path="url(#k{i})">{path(s,S,x,48)}</g></g>'
    # after two cycles (and for reduced motion) rest on the slogan
    last=len(LINES)-1
    css+=f'#rest{{opacity:0;animation:r .01s {2*T}s forwards}}@keyframes r{{to{{opacity:1}}}}@media (prefers-reduced-motion:reduce){{g[id^=g]{{display:none}}#rest{{animation:none;opacity:1}}}}'
    body+=f'<g id="rest">{path(LINES[last],S,(W-width(LINES[last],S))/2,48)}</g>'
    (A/f'intro-{mode}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{" ".join(LINES)}" fill="{ink}"><style>{css}</style>{body}</svg>')
    for name in ['LinkedIn','Instagram','GitHub','Email']:
        w=int(width(name,18))+44
        (A/f'link-{name.lower()}-{mode}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 40" width="{w}" height="40" fill="{ink}"><rect x=".75" y=".75" width="{w-1.5}" height="38.5" fill="none" stroke="{ink}" stroke-width="1.5"/>{path(name,18,22,26)}</svg>')
    t='Conectando ideias. Criando realidades.'; w=width(t,26)
    (A/f'closing-{mode}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 110" width="840" height="110" role="img" aria-label="{t}" fill="{ink}">'
      f'<style>.l{{stroke-dasharray:400;stroke-dashoffset:400;animation:d 1.4s .3s cubic-bezier(.76,0,.24,1) forwards}}@keyframes d{{to{{stroke-dashoffset:0}}}}@media (prefers-reduced-motion:reduce){{.l{{animation:none;stroke-dashoffset:0}}}}</style>'
      f'<g stroke="{ink}" stroke-width="1.5"><path class="l" d="M420 24H40"/><path class="l" d="M420 24H800"/></g><path d="M420 16l8 8-8 8-8-8z"/>{path(t,26,(840-w)/2,82)}</svg>')
print('ok')
