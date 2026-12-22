const $=q=>document.querySelector(q), all=q=>[...document.querySelectorAll(q)]
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
// Each leaf is drawn on its own stem, from the stem base at (0,0) toward the tip.
const blade='<path d="M0 0C-34 -53 -55 -128 0 -232C12 -188 46 -155 39 -103L24 -122L36 -91Q33 -54 0 0Z" fill="currentColor"/><path d="M0 0Q-7 -94 0 -232Q-48 -131 0 0" fill="#042d2a" opacity=".17"/>'
const split='<path fill="currentColor" d="M0 0C-75 -1 -98 -68 -96 -113Q-70 -83 -37 -82Q-77 -100 -92 -138Q-85 -181 -66 -195Q-50 -164 -26 -158Q-49 -173 -54 -211Q-33 -242 0 -272Q11 -256 37 -234Q54 -207 33 -179Q62 -197 62 -211Q84 -195 90 -153Q84 -131 50 -116Q81 -120 96 -137Q109 -78 62 -63Q79 -61 91 -71Q73 1 0 0Z"/><path d="M0 1Q-9 -104 0 -270Q12 -116 0 1" fill="#003826" opacity=".23"/>'
function decorate(){
 let small=$('.hero').offsetWidth<821
 const width=small?400:1440, height=small?910:800
 let art='<svg viewBox="0 0 '+width+' '+height+'" preserveAspectRatio="none"><defs><g id="blade">'+blade+'</g><g id="split">'+split+'</g></defs>'
 function leaf(x,y,angle,size,col,type='split',opacity=1){art+='<use href="#'+type+'" transform="translate('+x+' '+y+') rotate('+angle+') scale('+size+')" style="color:var(--'+col+')" opacity="'+opacity+'"/>'}
 function spray(x,y,s,angle){
  for(const [a,scale,col,kind] of [[-72,.89,'tree'],[15,1.1,'leaf'],[-28,1,'leaf2'],[-53,1.16,'leaf','blade'],[4,.93,'tree','blade'],[-86,.97,'leaf2','blade'],[-62,.71,'leaf'],[-39,.63,'near','blade']])
   leaf(x,y,angle+a,scale*s,col,kind)
 }
 function vine(x,y,scale,flip=1){
  art+='<g transform="translate('+x+' '+y+') scale('+flip*scale+' '+scale+')"><path d="M0 0Q-87 113 -22 205T-32 371" stroke="var(--vine)" stroke-width="4" fill="none"/>'
  for(const [i,j,k] of [[-29,52,224],[-41,114,142],[-33,175,241],[-11,226,137],[6,284,228],[-12,339,205]])leaf(i,j,k,.23,'leaf2','blade',.82)
  art+='</g>'
 }
 if(!small){
  vine(1420,-15,1.24);vine(1255,-52,.68,-1);vine(-10,-52,.86,-1)
  for(const [x,y,a,s,col] of [[1120,-65,210,.91,'leaf'],[1194,-60,148,.85,'tree'],[1370,-65,222,1,'leaf2'],[1445,54,213,.96,'leaf'],[1500,32,260,1.21,'tree'],[957,-60,144,.89,'tree'],[970,-75,222,.86,'leaf'],[31,-105,159,.9,'leaf'],[-50,-24,145,.96,'tree']])leaf(x,y,a,s,col)
  spray(1515,585,1.18,7);spray(1340,863,1.36,-4);spray(1150,869,.86,-21);spray(906,865,.74,-12)
  leaf(730,863,17,.62,'leaf2');leaf(680,837,-47,.63,'tree')
  leaf(-77,599,28,.79,'tree');leaf(-80,680,27,.73,'leaf')
  spray(-49,845,1.08,80);leaf(206,884,-14,.68,'tree')
 }else{
  vine(398,-85,.84);leaf(392,-3,233,.55,'leaf');leaf(-21,57,133,.48,'tree')
  spray(-10,937,.7,63);spray(435,914,.68,0);spray(462,700,.5,20)
  leaf(-32,712,53,.45,'leaf');leaf(10,970,41,.52,'tree')
 }
 $('.canopy').innerHTML=art+'</svg>'
 const container=$('.lights')
 container.replaceChildren()
 let seed=3811
 const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
 for(let i=0;i<130;i++){
  const x=random()*100,y=random()*100
  if(small?y<51:(x<50&&x>3&&y<86))continue
  let light=document.createElement('i'),size=random()**3*5+2
  if(i%8===0){light.className='shine';size=12+random()*14}
  light.style.cssText='left:'+x+'%;top:'+y+'%;width:'+size+'px;height:'+size+'px;animation-delay:-'+random()*8+'s;animation-duration:'+(3+random()*3)+'s'
  container.append(light)
 }
}
decorate()
matchMedia('(max-width:820px)').addEventListener('change',decorate)
const face=$('.luna')
let smileTimer
face.onclick=()=>{
 clearTimeout(smileTimer);face.classList.add('joy')
 smileTimer=setTimeout(()=>face.classList.remove('joy'),1300)
}
$('.hero').addEventListener('pointermove',ev=>{
 if(reduced.matches)return
 const bounds=face.getBoundingClientRect()
 face.style.setProperty('--x',10*Math.tanh((ev.clientX-bounds.x-bounds.width/2)/145)+'px')
 face.style.setProperty('--y',10*Math.tanh((ev.clientY-bounds.y-bounds.height/2)/125)+'px')
})
$('.hero').addEventListener('pointerleave',()=>face.removeAttribute('style'))
all('[data-time]').forEach(btn=>btn.onclick=()=>{
 document.documentElement.classList.toggle('night',btn.dataset.time==='night')
 all('[data-time]').forEach(b=>b.setAttribute('aria-pressed',String(btn===b)))
})
const menu=$('.menu'),nav=$('#mainnav')
function showMenu(open){
 menu.setAttribute('aria-expanded',String(open))
 menu.setAttribute('aria-label',open?'Menü schließen':'Menü öffnen')
 nav.classList.toggle('open',open)
}
menu.onclick=()=>showMenu(!nav.classList.contains('open'))
document.addEventListener('click',e=>{
 if(!e.target.closest('header')||e.target.closest('a'))showMenu(false)
 all('header details').forEach(el=>{if(!el.contains(e.target)||e.target.closest('a'))el.open=false})
})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){
  const opened=$('header details[open]')
  if(opened){opened.open=false;opened.querySelector('summary').focus()}
  else if(nav.classList.contains('open')){showMenu(false);menu.focus()}
 }
})
// The same Luna says goodbye at the end of the page.
const goodbye=$('.face').cloneNode(true)
goodbye.querySelector('defs').remove()
$('.hello').append(goodbye)
all('.glints').forEach((frame,k)=>{
 let seed=163+k
 const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
 const sparks=document.createElement('span')
 sparks.setAttribute('aria-hidden','true')
 sparks.className='sparks'
 const fire=frame.classList.contains('fire')
 for(let i=0;i<22;i++){
  const el=document.createElement('i')
  const x=fire?42+rand()*19:rand()*100,y=fire?80+rand()*10:rand()*94
  el.style.cssText='left:'+x+'%;top:'+y+'%;--radius:'+(2+rand()*4)+'px;animation-delay:-'+rand()*6+'s;animation-duration:'+(3+rand()*3)+'s'
  sparks.append(el)
 }
 frame.append(sparks)
})
