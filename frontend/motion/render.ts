import {fraction} from './karaoke'
import {indexAt,type Film} from './story'
type Paint=string|CanvasPattern|null
export function renderer(canvas:HTMLCanvasElement,film:Film){
const c=canvas.getContext('2d',{alpha:false})!
const W=720,H=1280
c.lineJoin='round';c.lineCap='round'
const ink='#211825',cream='#fff2cc',red=film.color,gold='#ffbc20',light='#ffdc55',green='#027560',mint='#76e0b2',tan='#de7021',brown='#562024'
const {cos,sin,PI,abs,min,max}=Math,T=2*PI
let t=0,beat=0,pulse=0,rock=0
const clamp=(x:number)=>min(1,max(0,x)),ease=(x:number)=>1-(1-clamp(x))**3,pop=(u:number)=>{let x=clamp(u)-1;return 1+3*x*x*x+2*x*x}
function at(x:number,y:number,r:number,s:number,f:()=>void,h=s){if(!s||!h)return;c.save();c.translate(x,y);c.rotate(r);c.scale(s,h);f();c.restore()}
function rect(x:number,y:number,w:number,h:number,col:Paint){if(!col)return;c.fillStyle=col;c.fillRect(x,y,w,h)}
function draw(p:Path2D,col:Paint,stroke:Paint,w:number){if(col){c.fillStyle=col;c.fill(p)}if(stroke){c.lineWidth=w;c.strokeStyle=stroke;c.stroke(p)}}
function path(d:string,col:Paint=null,stroke:Paint=ink,w=7){draw(new Path2D(d),col,stroke,w)}
function el(x:number,y:number,rx:number,ry:number,col:Paint,stroke:Paint=null,w=5){let p=new Path2D;p.ellipse(x,y,rx,ry,0,0,T);draw(p,col,stroke,w)}
function line(x:number,y:number,X:number,Y:number,col:Paint=ink,w=6){path('M'+x+' '+y+'L'+X+' '+Y,null,col,w)}
function rand(i:number){let v=sin(77.09*i+3.14)*45321;return v-Math.floor(v)}
function star(x:number,y:number,size:number,col:Paint=cream,n=4,r=.4,a=0,sw=4){let p=new Path2D;for(let j=0;j<2*n;j++){let l=j%2?r*size:size,u=PI*j/n+a;p.lineTo(x+l*sin(u),y-l*cos(u))}p.closePath();draw(p,col,sw?ink:null,sw)}
function bolt(x:number,y:number,r:number,s:number,col:Paint=gold){at(x,y,r,s,()=>path('M-5 -56L-35 6L-8 2L-21 63L37 -16L8 -10L34 -56Z',col,ink,6))}
function text(str:string,x:number,y:number,width:number,height:number,color:Paint=cream,stroke:Paint=ink,w=9,font='Bangers',r=0,depth=9){
 c.save();if(!str.trim()){c.restore();return};c.font='120px '+font;c.textAlign='center';c.textBaseline='alphabetic'
 const m=c.measureText(str),a=m.actualBoundingBoxAscent,b=m.actualBoundingBoxDescent
 const sx=Math.min(width/Math.max(1,m.width),1.3*height/Math.max(1,a+b)),sy=Math.min(height/Math.max(1,a+b),sx*1.65)
 at(x,y,r,sx,()=>{let y0=(a-b)/2
 c.lineWidth=2*w/min(sx,sy)
 if(stroke){c.strokeStyle=stroke;c.strokeText(str,0,y0+depth/sy);c.strokeText(str,0,y0)}
 if(color)c.fillStyle=color;c.fillText(str,0,y0)},sy);c.restore()
}
function strip(str:string,x:number,y:number,width:number,h:number,col:Paint=ink,fg:Paint=cream,r=-.045){
 at(x,y,r,1,()=>{let w=width/2;path('M'+(-w)+' '+(-h/2)+'h'+width+'l-10 '+h+'h-'+width+'Z',col,null)
 text(str,-4,0,width-49,h*.62,fg,null,0,'Barlow Condensed')})
}
function logo(x:number,y:number,s:number,angle=-.09){at(x,y,angle,s,()=>{
 text(film.brand.split(' ')[0],0,-70,545,116,cream,ink,9)
 text(film.brand.split(' ').slice(1).join(' ')||'★',-6,66,400,160,gold,ink,10)
 bolt(-253,71,-.24,.92,red);bolt(247,63,.32,.95,red)
 path('M-177 171Q-40 148 191 157Q63 169 -177 182Z',red,ink,4)
})}
const dots=document.createElement('canvas'),dc=dots.getContext('2d')!
dots.width=dots.height=36
for(let i of [0,1]){dc.fillStyle='#21182529';dc.beginPath();dc.arc(i*18+8,i*18+8,4,0,T);dc.fill()}
const pat=c.createPattern(dots,'repeat')!
function bg(base:string,alt:string,x=360,y=655){
 rect(0,0,W,H,base)
 at(x,y,t*.12,1,()=>{for(let i=0;i<19;i++){let a=i*T/19,b=a+.12;path('M0 0L'+cos(a)*1500+' '+sin(a)*1500+'L'+cos(b)*1500+' '+sin(b)*1500+'Z',alt,null)}})
 rect(0,0,W,H,pat)
 for(let j=0;j<40;j++){let a=rand(j+5)*T,d=365+rand(j+33)*450-38*pulse
 line(x+cos(a)*d,y+sin(a)*d,x+cos(a)*(d+150),y+sin(a)*(d+150),'#fff7d878',2+rand(33*j)*6)}
}
function check(y:number,r:number,col:Paint=ink){
 at(360,y,r,1,()=>{rect(-620,0,1240,68,cream);for(let i=-20;i<=20;i++)rect(i*34+(t*94)%68,abs(i%2)*34,34,34,col);line(-600,0,600,0,ink,5);line(-600,68,600,68,ink,5)})
}
function scatter(col:Paint=cream){
 for(let i=0;i<14;i++){
 const x=i%2?640+rand(i)*84:rand(i)*88,y=70+((i*151+120*t)%1150)
 star(x,y,9+rand(i*13)*19+pulse*5,col,i%3?4:5,.35,i+t*.8,3)}
}
function chili(x:number,y:number,a:number,s:number){
 at(x,y,a,s,()=>{
 path('M-65 26C-20 34 7 -50 55 -28C100 -4 1 61 -65 26Z',red,ink,5)
 path('M-20 19Q17 10 30 -15',null,cream,4)
 path('M40 -24Q54 -37 62 -28Q70 -48 88 -44L89 -35Q73 -37 70 -20L72 -2L59 -11L48 -4L51 -19Z',green,ink,5)
 })
}
function onions(x:number,y:number,s:number,r:number){
 at(x,y,r,s,()=>{el(0,0,16,9,green);el(0,-3,15,8,mint,green,3);el(0,-3,8,3,green)})
}
function fritter(seed=4){
 const p=new Path2D
 for(let i=0;i<105;i++){
  let a=T*i/105, u=cos(a),v=sin(a),k=1+rand(i+seed)*.087
  p.lineTo(161*Math.sign(u)*abs(u)**.48*k,112*Math.sign(v)*abs(v)**.48*k)
 }
 p.closePath()
 at(0,15,0,1,()=>draw(p,tan,ink,9));draw(p,gold,ink,8)
 c.save();c.clip(p)
 el(-9,-17,179,118,light)
 for(let j=0;j<115;j++){
  let x=rand(j+19*seed)*350-175,y=rand(21*j+seed)*242-121
  let z=rand(j*91+seed)
  at(x,y,j,z+.25,()=>{el(0,0,14,8,j%3?'#f9a724':'#e77a19');el(-2,-3,11,6,j%4?'#ffca3c':'#ffec94')})
 }
 for(let j=0;j<19;j++){let x=rand(seed+j)*314-157,y=rand(j*45+seed)*204-102;onions(x,y,.42+rand(j)*.4,j)}
 path('M-144 -38Q-144 -85 -95 -88M-80 -91L-61 -93',null,'#fff4a0',8)
 c.restore()
}
function glove(x:number,y:number,s:number,r:number){at(x,y,r,s,()=>{
 path('M-30 7C-54 -10 -33 -42 -14 -31C-9 -52 18 -45 19 -29C47 -37 55 -3 39 7C47 35 0 47 -24 27C-46 28 -53 9 -30 7Z',cream,ink,6)
 path('M-28 6Q5 -18 9 4Q9 12 -4 16M-13 -29L-9 -18M19 -27L19 -14',null,ink,4)
})}
function shoe(x:number,y:number,a:number,s:number){at(x,y,a,s,()=>{
 path('M-41 -15L13 -16Q18 0 48 0Q84 1 78 38L-44 39Q-55 18 -41 -15Z',red,ink,7)
 path('M25 30Q35 -3 60 5Q81 7 78 33Z',cream,ink,5)
 path('M-48 25Q22 34 80 24L80 42Q30 50 -49 42Z',cream,ink,5)
 line(6,-4,2,8,cream,5);line(17,0,14,11,cream,5);star(-23,5,13,cream,5,.46,0,2)
},abs(s))}
function guitar(){
 path('M-50 -29Q-94 -84 -133 -55Q-161 -42 -146 4C-241 25 -197 116 -127 80Q-93 67 -76 75Q-12 88 4 24L46 -11Q13 -39 -50 -29Z',red,ink,8)
 path('M-130 -15Q-75 -42 -18 -11L-34 32L-81 49L-86 6L-126 13Z',cream,ink,4)
 path('M-55 -15L210 -17L210 14L-55 15Z',brown,ink,6)
 for(let i=0;i<14;i++)line(-25+i*17,-12,-25+i*17,11,gold,2)
 path('M197 -16L267 -35L289 -15L250 8L197 18Z',red,ink,6)
 for(let i=0;i<5;i++)el(208+13*i,-23-i*3,5,6,cream,ink,3)
 rect(-115,-22,13,49,ink)
 for(let i=-1;i<2;i++)line(-114,i*6,217,i*6,cream,1.5)
 bolt(-150,44,.26,.42,light);el(-57,55,7,7,gold,ink,3)
}
function face(){
 // Angular shades and the open singing mouth.
 for(let k of [-1,1])at(k*69,-26,0,k,()=>{
 path('M-64 -27L64 -31Q64 35 16 37Q-53 43 -64 -27Z',ink,ink,7)
 path('M-41 -16L-8 -17L-33 13Z','#736280',null)
 path('M-1 -17L15 -17L-14 17L-27 17Z','#736280',null)
 },1)
 line(-9,-36,10,-36,ink,12);star(103,-46,19,cream,4,.24,.3,0)
 at(1,52,-.09,1,()=>{path('M-49 -13Q0 -2 49 -18Q36 35 -1 32Q-30 34 -49 -13Z',ink)
 path('M-34 -7Q0 0 32 -9L25 3Q0 13 -29 2Z',cream,null);el(3,21,17,7,red)},.67+.42*abs(sin(beat*2)))
}
function hero(x:number,y:number,size:number,r:number){
 at(x,y,r,size,()=>{
 const step=sin(beat/2)
 for(let k of [-1,1]){
 let fx=k*(113+step*27),fy=217+step*k*23
 path('M'+k*53+' 78Q'+k*120+' 141 '+fx+' '+fy,null,ink,28)
 shoe(fx,fy,k*.14+.22*step,k)
 }
 at(0,0,.07*rock,1,()=>{
 path('M-130 -61Q-225 -49 -254 -116Q-181 -92 -142 -104Q-217 -140 -192 -180Q-164 -147 -131 -129Z',red,ink,7)
 fritter()
 path('M-158 -95Q-13 -81 138 -137L161 -103Q15 -53 -160 -62Z',red,ink,6)
 for(let j=0;j<7;j++)el(-134+44*j,-78-38*(j/7)**2,5,5,cream)
 face()
 })
 at(-11,136,-.38-.12*rock,1,()=>{
 path('M193 13Q300 -102 178 -72',null,ink,25)
 guitar()
 glove(153,5,1,.24)
 let strum=28*sin(beat*2)
 path('M-103 -123Q-250 -74 -90 '+strum,null,ink,26)
 glove(-90,strum,1.05,-.5)
 })
 })
}
function sauce(x:number,y:number,s:number){
 at(x,y,0,s,()=>{
 path('M-213 0Q-200 159 -67 164L-60 177H60L67 164Q200 159 213 0Z',cream,ink,9)
 path('M-206 27Q-175 167 -56 161H69Q150 152 175 102Q-116 192 -206 27Z','#f2be7f',null)
 path('M-198 54Q-33 175 198 54',null,green,13)
 el(0,0,215,78,cream,ink,9);el(0,3,197,64,'#441a1c',ink,5)
 el(-4,2,183,51,brown)
 path('M-181 1Q-135 -41 -26 -42M-160 19Q-148 33 -124 34M105 32Q168 26 172 3',null,'#bd603a',6)
 for(let i=0;i<17;i++){const f=rand(i*8)*T,v=.25+rand(i+6)*.65
 at(172*cos(f)*v,50*sin(f)*v,i*.25,.55+rand(i)*.48,()=>{
 el(0,0,19,10,i%3?red:green,ink,3);el(2,1,12,6,i%3?'#b62311':mint)
 el(7,1,3,2,cream);el(0,4,3,2,gold)
 })}
 })
}
function steam(x:number,y:number,s:number){
 for(let i=-1;i<=1;i++){
 let v=(t*1.35+i*.31+4)%1
 c.save();c.globalAlpha=.9*sin(v*PI)
 at(x+s*(i*85+10*sin(v*T)),y-v*115*s,0,s,()=>path('M0 0 Q-30 -25 0 -61T0 -132',null,cream,12));c.restore()
 }
}
function plate(x:number,y:number,s:number){
 at(x,y,-.035,s,()=>{
 el(0,28,294,154,ink);el(0,13,294,154,cream,ink,8);el(0,7,268,130,cream,green,7)
 path('M-254 17Q-235 -113 245 -96Q183 137 -254 110Z',green,ink,6)
 for(let i=0;i<9;i++)line(-205+i*46,50-i*10,-177+i*44,-36-i*6,'#26a16b',3)
 at(4,-28,.06,1.08,()=>fritter(6),.68)
 at(-51,-76,-.13,1.06,()=>fritter(8),.67)
 at(23,-130,.14,1.09,()=>fritter(2),.69)
 chili(-160,39,.28,1.12);chili(-42,76,-.3,.94);sauce(132,32,.53)
 })
}
function splash(x:number,y:number,u:number){
 if(u<0||u>.7)return
 let q=u/.7
 at(x,y,0,1,()=>{
 for(let j=0;j<22;j++){let a=rand(j)*PI,d=180+rand(j+8)*300
 const xx=cos(a)*d*q,yy=-sin(a)*d*3*q+1100*q*q
 at(xx,yy,Math.atan2(yy,xx),1-q,()=>{
 if(j%3===0)onions(0,0,1.4,j+7*q)
 else if(j%4===0)chili(0,0,5*q,.55)
 else {el(0,0,29,14,brown,ink,4);el(-8,-5,12,3,cream)}
 })}
 })
}
function dip(u:number){

 let q=clamp((u-.26)/.53),d=sin(PI*q),v=clamp((u-.45)/.72)
 sauce(360,885,1.32)
 const ox=310+50*sin(u*5),oy=507+190*d-30*v
 at(ox,oy,-.52+.24*d,1.18,()=>{
 line(-28,-4,497,-430,ink,26);line(-28,-4,497,-430,'#eb994e',15)
 at(0,56,.18,1,()=>fritter(9))
 if(u>.5) {
 path('M-162 90Q-136 103 -103 82Q-84 64 -63 95T0 111L-8 176Q-110 175 -159 127Z',brown,ink,5)
 el(-60,165+((t*190)%94),9,15,brown)
 }
 line(-22,26,650,-328,ink,25);line(-22,26,650,-328,'#f8b55d',15)
 })
 if(d>.56)path('M113 890Q290 999 603 893Q370 1050 113 890Z',brown,null)
 splash(353,864,u-.4)
 chili(93,587,-1+u,.96);chili(606,1013,u*.74,.91)
}
function wrap(x:number,y:number,s:number){
 at(x,y,.05*rock,s,()=>{
 at(-71,-62,-.32,1,()=>fritter(1),.85)
 at(74,-76,.33,.94,()=>fritter(3),.86)
 path('M-219 -57L-161 184Q9 214 161 183L219 -57L0 29Z',cream,ink,9)
 path('M-219 -57L-4 27L-154 168Z','#f6ae65',ink,5)
 path('M219 -57L-163 184L161 184Z','#ffd399',ink,6)
 el(4,69,124,98,ink);el(4,69,114,88,red,cream,5)
 logo(3,65,.326,-.09)
 chili(159,-172,.45,.95)
 })
}
function artwork(index:number,u:number){
 if(film.logo){
  const img=film.logo,k=440/max(img.width,img.height)
  at(0,0,.06*rock,k*(1+.06*pulse),()=>c.drawImage(img,-img.width/2,-img.height/2))
 }else if(!film.mascot){
  for(let j=-12;j<=12;j++){
   const h=22+min(1,(film.score.wave[Math.floor(t*100)+j]||0)*4)*260
   rect(j*20-7,-h/2,14,h,j%2?cream:gold)
  }
 }else if(film.style==='ad'&&index===film.cues.length-1&&index>0){
  steam(0,-162,.8);wrap(0,0,1.05+.03*pulse)
 }else if(film.style==='ad'&&/sambal|kecap|sauce|dip/i.test(film.cues[index].text)){
  at(-304,-650,0,.86,()=>dip(u))
 }else if(film.style==='ad'&&/panas|hangat|gurih|hot|fresh/i.test(film.cues[index].text)){
  steam(0,-184,1);plate(0,30,.95)
 }else{
  if(index%2===0&&index){
   for(const k of [-1,1])el(k*150,239,28,28,mint,ink,10)
   path('M-237 180Q-233 233 -128 228L169 229Q232 219 255 170L170 203L-134 201Z',red,ink,8)
  }
  hero(rock*25,-54-abs(sin(beat/2))*45,1+.055*pulse,.1*rock)
 }
}
return (time:number)=>{
 t=time
 const {score,style,cues,brand}=film
 const phase=(time-score.offset)/score.period
 beat=phase*T;rock=sin(beat);pulse=Math.exp(-7*(phase-Math.floor(phase)))
 const index=indexAt(cues,t),cue=cues[index],u=t-cue.start
 const wide=canvas.width>canvas.height,square=canvas.width===canvas.height
 const width=wide?1920:square?1280:720,scale=canvas.width/width,height=canvas.height/scale
 c.setTransform(scale,0,0,scale,0,0)
 if(style==='kajian'){
  c.save()
  const wash=c.createLinearGradient(0,0,width,height)
  wash.addColorStop(0,'#103e42');wash.addColorStop(1,'#071721')
  c.fillStyle=wash;c.fillRect(0,0,width,height)
  c.textAlign='center';c.textBaseline='middle'
  c.fillStyle=film.color;c.font='bold 30px sans-serif'
  c.fillText(brand,width/2,height*.16,width*.8)
  const from=Math.floor(index/4)*4
  const rows=cues.slice(from,from+4)
  const spacing=height*.128
  rows.forEach((row,i)=>{
    const active=from+i===index&&time>=row.start&&
      (row.end===undefined||row.end<=row.start||time<row.end)
    c.fillStyle=active?film.color:'#ecf3ec'
    c.font=(active?'bold ':'')+Math.round(spacing*.59)+'px serif'
    c.direction=/[\u0600-\u06ff]/.test(row.text)?'rtl':'ltr'
    c.fillText(row.text,width/2,height/2+(i-(rows.length-1)/2)*spacing,width*.86)
  })
  rect(width*.15,height*.86,width*.7,4,'#ffffff33')
  rect(width*.15,height*.86,width*.7*clamp(time/film.duration),4,film.color)
  c.restore()
  return
 }
 const x=wide?width*.70:width/2,y=wide?height*.48:300
 const base=style==='explain'?cream:style==='lyrics'?ink:[red,green,gold,ink][index%4]
 at(0,0,0,width/W,()=>bg(base,style==='explain'?'#ffe8ac':'#ffffff14',360,640*height/1280*W/width),height/H)
 if(style==='comic'||style==='ad'){
  check(height-66,.015);scatter()
  if(square||wide)at(width-720,0,0,1,()=>{check(height-66,.015);scatter()})
 }
 const lyric=style==='lyrics'
 const ax=wide?width*.245:width/2,ay=wide?height*.51:lyric?921:780
 at(ax,ay+65*(1-ease(u*4)),0,(wide?1.24:lyric?.49:1)*(.95+.05*pop(u*4)),()=>{
  if(style==='comic')star(0,0,335,red,15,.72,.08*rock,9)
  artwork(index,u)
 })
 strip(brand,x,90,Math.min(540,180+brand.length*18),68,base===ink?gold:ink,base===ink?ink:cream,-.025)
 const words=(cue.text.trim()||brand).split(/\s+/)
 const count=Math.min(style==='lyrics'?4:3,Math.ceil(words.length/2))
 const step=Math.ceil(words.length/count)
 const lines=Array.from({length:count},(_,j)=>words.slice(j*step,(j+1)*step).join(' ')).filter(Boolean)
 const center=lyric&&!wide?555:y
 const gap=lyric||wide?143:103
 if(style==='explain'){
  el(x,wide?204:159,37,37,red,ink,5)
  text(String(index+1),x,wide?204:159,33,39,cream,ink,3)
 }
 lines.forEach((line,j)=>{
  const k=.85+.15*pop((u-.06*j)*6)+.03*pulse
  at(x,center+(j-(lines.length-1)/2)*gap,style==='explain'?0:-.055+.02*rock,k,()=>{
   text(line,0,0,min(wide?855:square?915:560,115*line.length),gap*.8,j%2?gold:cream,ink,7,style==='explain'?'Barlow Condensed':'Bangers')
  })
 })
 if((film.captions||film.karaoke)&&cue.text.trim()){
  c.font='800 39px "Barlow Condensed"';c.textAlign='center';c.textBaseline='middle'
  const w=min(width*.91,c.measureText(cue.text).width+50)
  rect((width-w)/2,height-173,w,67,ink)
  const label=()=>c.fillText(cue.text,width/2,height-138,w-26)
  c.fillStyle=cream;label()
  if(film.karaoke){
   const progress=fraction(cue.start,cues[index+1]?.start??film.duration,t)
   const span=min(w-26,c.measureText(cue.text).width)
   c.save();c.beginPath()
   c.rect((width-span)/2,height-173,span*progress,67)
   c.clip();c.fillStyle=gold;label()
   rect((width-span)/2,height-117,span,4,gold)
   c.restore()
  }
 }
}
}
