"""Project covers from real local screenshots. Run: python3 motion/covers.py <dir with nb.png mova.png ss.png>"""
import base64,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
M=Path(__file__).parent; shots=Path(sys.argv[1])
u=lambda p,m:f"data:{m};base64,"+base64.b64encode(p.read_bytes()).decode()
font=u(M/'assets/space-grotesk-latin-400-normal.woff2','font/woff2'); mono=u(M/'assets/dm-mono-latin-400-normal.woff2','font/woff2')
with sync_playwright() as p:
    b=p.chromium.launch(); g=b.new_page(viewport={'width':1680,'height':720})
    for n,(f,title,tag,note) in enumerate([('nb','NandBank','Distributed banking','Static demo · local capture'),('mova','Mova','Urban mobility','Front-end prototype · local capture'),('ss','SecureShare','Controlled document sharing','Sign-in screen · local capture')],1):
        g.set_content(f'''<style>@font-face{{font-family:S;src:url({font})}}@font-face{{font-family:D;src:url({mono})}}
        body{{margin:0;width:1680px;height:720px;background:#101416;color:#F6F5EE;font-family:S;overflow:hidden;position:relative}}
        div{{position:absolute}} .m{{font:26px D;letter-spacing:2px;color:#a5a69f}}</style>
        <div class=m style="left:64px;top:64px">{n:02d} / 03</div>
        <div style="left:60px;top:250px;font-size:88px;width:560px">{title}</div>
        <div style="left:64px;top:376px;font-size:36px;width:520px">{tag}</div>
        <div class=m style="left:64px;bottom:60px;font-size:21px">{note.upper()}</div>
        <div style="left:640px;top:72px;width:976px;height:610px;outline:1px solid #555"><img src="{u(shots/(f+'.png'),'image/png')}" style="width:976px;height:610px"></div>''')
        g.wait_for_timeout(300); g.screenshot(path=str(M.parent/f'assets/covers/{ {"nb":"nandbank","mova":"mova","ss":"secureshare"}[f]}.png'))
    b.close()
