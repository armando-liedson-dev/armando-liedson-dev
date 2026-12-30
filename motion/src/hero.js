/* NandVerse landscape hero (1680x840). draw(t) paints graphics only; render.py composites the official PNG. */
const W=1680,H=840,CX=840,CY=420,S=190;
const INK='16,20,22',PAPER='#F6F5EE',IVORY='246,245,238';
const ctx=document.getElementById('c').getContext('2d');
const clamp=v=>Math.max(0,Math.min(1,v));
function bez(x1,y1,x2,y2){const f=(a,b,s)=>3*a*s*(1-s)**2+3*b*s*s*(1-s)+s**3;
  return x=>{let l=0,h=1;for(let i=0;i<30;i++){const m=(l+h)/2;f(x1,x2,m)<x?l=m:h=m}return f(y1,y2,(l+h)/2)}}
const OUT=bez(.16,1,.3,1),INOUT=bez(.76,0,.24,1),IN=bez(.7,0,.84,0),SOFT=bez(.45,0,.25,1);
const P=(t,a,d,e=OUT)=>{const x=clamp((t-a)/d);return x<=0?0:x>=1?1:e(x)};
const L=(a,b,p)=>a+(b-a)*p;
function line(x1,y1,x2,y2,p,a,w=2){if(p<=0||a<=0)return;ctx.strokeStyle=`rgba(${INK},${a})`;ctx.lineWidth=w;
  ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(L(x1,x2,p),L(y1,y2,p));ctx.stroke()}
function rise(s,x,y,p,{size,font='SG',w=500,col=INK,align='center',a=1,ls=0}){if(p<=0||a<=0)return;ctx.save();
  ctx.beginPath();ctx.rect(0,y-size*1.05,W,size*1.4);ctx.clip();ctx.font=`${w} ${size}px ${font}`;ctx.letterSpacing=ls+'px';
  ctx.textAlign=align;ctx.fillStyle=`rgba(${col},${a})`;ctx.fillText(s,x,y+(1-p)*size*1.4);ctx.restore()}
function construction(t){
  const g=1-P(t,3.75,.55,SOFT);
  for(let i=-7;i<=7;i++)line(CX+i*120,0,CX+i*120,H,P(t,.05+Math.abs(i)*.04,.9,INOUT),.10*g,1.5);
  for(let j=-3;j<=3;j++)line(0,CY+j*120,W,CY+j*120,P(t,.2+Math.abs(j)*.05,.9,INOUT),.10*g,1.5);
  const q=P(t,1.55,.5,SOFT); // structure strengthens once the name has been read
  [-1,1].forEach((s,i)=>{line(CX-520*s,CY-520,CX+520*s,CY+520,P(t,1.6+i*.15,.9,INOUT),.30*g);
    line(CX+s*S,0,CX+s*S,H,P(t,1.75+i*.1,.8,INOUT),.30*g*q);line(0,CY+s*S,W,CY+s*S,P(t,1.95+i*.1,.8,INOUT),.30*g*q)});
  const c=P(t,2.1,1.0,INOUT);if(c>0&&g>0){ctx.strokeStyle=`rgba(${INK},${.24*g})`;ctx.lineWidth=2;ctx.beginPath();
    ctx.arc(CX,CY,S*Math.SQRT2,-Math.PI/2,-Math.PI/2+c*Math.PI*2);ctx.stroke()}
}
function name(t){ // Nand + Verse -> NandVerse (supporting type, not the wordmark)
  const join=P(t,1.0,.5,INOUT),o=P(t,1.75,.3,IN); if(o>=1)return;
  ctx.font='500 170px SG';ctx.letterSpacing='0px';const a=ctx.measureText('Nand').width,b=ctx.measureText('Verse').width;
  const gap=L(250,0,join),x0=CX-(a+b+gap)/2,out={size:170,align:'left',a:1-o};
  rise('Nand',x0,470,P(t,.05,.6),out);rise('Verse',x0+a+gap,470,P(t,.18,.6),out);
  const s={size:56,font:'DM',w:400,a:(1-P(t,.95,.25,IN))};
  rise('de Armando',x0+a/2,590,P(t,.35,.5),s);rise('de Versidade',x0+a+gap+b/2,590,P(t,.48,.5),s);
  rise('+',x0+a+gap/2,462,P(t,.3,.4),{size:100,w:400,a:1-P(t,.95,.2,IN)});
}
const MODS=[[0,-1,0,-520,1.75,'Ideia',90,150,'left'],[-1,0,-760,0,1.9,'Identidade',1590,150,'right'],
            [1,0,760,0,2.05,'Tecnologia',90,730,'left'],[0,1,0,520,2.2,'Direção',1590,730,'right']];
function tri(dx,dy,s){ctx.beginPath();ctx.moveTo(0,0);if(dy){ctx.lineTo(-s,dy*s);ctx.lineTo(s,dy*s)}else{ctx.lineTo(dx*s,-s);ctx.lineTo(dx*s,s)}ctx.closePath()}
function modules(t){
  if(t<1.7)return;
  let gap=L(90,34,P(t,2.9,.4,INOUT));gap=L(gap,46,P(t,3.3,.18,SOFT));gap=L(gap,0,P(t,3.46,.18,IN));
  const open=P(t,4.25,.55,INOUT),s=L(S*(1-.14*P(t,3.85,.45,INOUT)),900,open);
  const col=[16,20,22].map(v=>Math.round(v*(1-P(t,4.05,.55,SOFT))));
  ctx.fillStyle=`rgb(${col})`;
  if(t>=3.64){ctx.fillRect(CX-s,CY-s,2*s,2*s)}
  MODS.forEach(([dx,dy,fx,fy,at,label,lx,ly,al])=>{
    const go=P(t,at,1.15,INOUT),inn=P(t,at,.35);
    if(t<3.64&&inn>0){ctx.save();ctx.globalAlpha=inn;ctx.translate(CX+dx*gap+fx*(1-go),CY+dy*gap+fy*(1-go));
      ctx.fillStyle=`rgb(${col})`;tri(dx,dy,S);ctx.fill();ctx.restore()}
    rise(label,lx,ly,P(t,at+.3,.5),{size:58,w:400,align:al,a:1-P(t,3.75,.3,IN)});
  });
  const k=P(t,3.64,.55);if(k>0&&k<1){const e=S+k*90;ctx.strokeStyle=`rgba(${INK},${(1-k)*.6})`;ctx.lineWidth=3;ctx.strokeRect(CX-e,CY-e,2*e,2*e)}
}
let WM;
function signature(t){
  const p=P(t,6.0,.7,INOUT),x=680;
  if(p>0){ctx.save();ctx.beginPath();ctx.rect(x,255,WM.width*p,WM.height+10);ctx.clip();ctx.drawImage(WM,x-(1-p)*30,258);ctx.restore()}
  rise('Conectando ideias.',x,510,P(t,6.3,.55),{size:72,w:400,col:IVORY,align:'left'});
  rise('Criando realidades.',x,598,P(t,6.45,.55),{size:72,w:400,col:IVORY,align:'left'});
}
function draw(t){ctx.clearRect(0,0,W,H);
  if(t<4.8){ctx.fillStyle=PAPER;ctx.fillRect(0,0,W,H);construction(t);name(t);modules(t)}else signature(t)}
window.ready=async(wm,fonts)=>{for(const [n,u,w] of fonts){const f=new FontFace(n,`url(${u})`,{weight:w});await f.load();document.fonts.add(f)}
  WM=new Image();WM.src=wm;await WM.decode()};
window.frame=t=>{draw(t);return document.getElementById('c').toDataURL('image/png').split(',')[1]};
