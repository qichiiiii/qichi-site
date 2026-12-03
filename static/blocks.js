(() => {
  'use strict';
  const calm = document.body.dataset.bg === 'reading';
  const canvas = document.querySelector('#world');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const THEMES = {
    light:{palette:['#ff6b6b','#ffa94d','#ffd43b','#ff8787','#f59f00'],grid:'#1e1b2610',inner:'#ffffff',innerA:.26,veil:['#ffffffb8','#ffffff5c','#ffffff00'],boardA:.62,pieceA:1},
    dark:{palette:['#d2b0f3','#bca3e8','#edb8e6','#abaddf','#efd18c'],grid:'#aa83db1d',inner:'#38254b',innerA:.43,veil:['#241d3dc9','#241d3d66','#241d3d00'],boardA:.36,pieceA:.9}
  };
  let T = THEMES.light, palette = T.palette;
  function readTheme(){
    T = THEMES[document.documentElement.dataset.theme] || THEMES.light;
    palette = T.palette;
  }
  readTheme();
  const shapes = [[[0,0],[1,0],[2,0],[3,0]],[[0,0],[1,0],[0,1],[1,1]],[[1,0],[0,1],[1,1],[2,1]],[[0,0],[0,1],[1,1],[2,1]],[[2,0],[0,1],[1,1],[2,1]],[[1,0],[2,0],[0,1],[1,1]],[[0,0],[1,0],[1,1],[2,1]]];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let paused = reduced.matches, total = 0, width, height, size, field, motes = [], previous = 0, time = 0;
  function tile(g,x,y,s,color,alpha=1){
    g.globalAlpha=alpha;g.fillStyle=color;g.fillRect(x+1,y+1,s-2,s-2);
    g.fillStyle=T.inner;g.globalAlpha=alpha*T.innerA;g.fillRect(x+s*.26,y+s*.26,s*.48,s*.48);
    g.strokeStyle=color;g.globalAlpha=alpha*.85;g.lineWidth=.7;g.strokeRect(x+s*.39,y+s*.39,s*.22,s*.22);g.globalAlpha=1;
  }
  function wordmark(){
    const c=document.querySelector('#wordmark');if(!c)return;const g=c.getContext('2d');
    const font={Q:['01110','11011','11011','11011','11011','01110','00011'],I:['111','010','010','010','010','010','111'],C:['01111','11000','11000','11000','11000','11000','01111'],H:['11011','11011','11011','11111','11011','11011','11011']};
    let x=36;g.clearRect(0,0,c.width,c.height);
    for(const letter of 'QICHI'){
      font[letter].forEach((row,y)=>[...row].forEach((v,col)=>{if(v==='1')for(let a=0;a<3;a++)for(let b=0;b<3;b++){
        const n=(x+col*42+a*14+y*13+b*7)%43;
        tile(g,x+col*42+a*14, y*38+b*12+8,12,n===0?palette[4]:n<5?palette[2]:palette[0],.85+((col+y)%3)*.05);
      }}));x+=(font[letter][0].length+1)*42;
    }
  }
  function rotate(shape){const p=shape.map(([x,y])=>[-y,x]),mx=Math.min(...p.map(p=>p[0])),my=Math.min(...p.map(p=>p[1]));return p.map(([x,y])=>[x-mx,y-my]);}
  function fits(board,shape,x,y){return shape.every(([dx,dy])=>x+dx>=0&&x+dx<board[0].length&&y+dy<board.length&&(y+dy<0||!board[y+dy][x+dx]));}
  function overlaps(shape,x,y,other){
    return shape.some(([dx,dy])=>other.shape.some(([ox,oy])=>x+dx===other.x+ox&&y+dy===other.y+oy));
  }
  function spawn(scatter=false){
    const preferred=Math.floor(Math.random()*shapes.length);
    const board=field.board,heights=Array(field.cols).fill(0);
    for(let x=0;x<field.cols;x++){const y=board.findIndex(row=>row[x]);heights[x]=y<0?0:field.rows-y;}
    const pressure=Math.max(...heights)/field.rows;
    let chosen=null;
    // Choose a real, reachable landing. Never write cells while planning.
    for(let kind=0;kind<shapes.length;kind++){
      let shape=shapes[kind];
      for(let rotation=0;rotation<4;rotation++,shape=rotate(shape)){
        const span=Math.max(...shape.map(p=>p[0]))+1;
        for(let x=0;x<=field.cols-span;x++){
          const gap=field.pieces.reduce((nearest,p)=>{
            const right=p.x+Math.max(...p.shape.map(cell=>cell[0]))+1;
            return Math.min(nearest,Math.max(p.x-(x+span),x-right));
          },field.cols);
          if(gap<(width<700?1:2))continue;
          if(!fits(board,shape,x,0))continue;
          let landing=0;while(fits(board,shape,x,landing+1))landing++;
          const cells=shape.map(([dx,dy])=>[x+dx,landing+dy]);
          // Reject placements that seal an empty space underneath them.
          let holes=0;
          for(let col=x;col<x+span;col++){
            const column=cells.filter(c=>c[0]===col);if(!column.length)continue;
            const top=Math.min(...column.map(c=>c[1]));
            for(let y=top;y<field.rows;y++)if(!board[y][col]&&!cells.some(c=>c[0]===col&&c[1]===y))holes++;
          }
          if(holes)continue;
          const next=heights.slice();for(const [cx,cy] of cells)next[cx]=Math.max(next[cx],field.rows-cy);
          const rough=next.slice(1).reduce((n,h,i)=>n+Math.abs(h-next[i]),0);
          const full=[...new Set(cells.map(c=>c[1]))].filter(y=>board[y].every((v,c)=>v||cells.some(p=>p[0]===c&&p[1]===y))).length;
          const score=full*(30+pressure*100)-next.reduce((a,b)=>a+b,0)*.5-rough*.9-Math.max(...next)*(2+pressure*8)+(kind===preferred?3:0)+Math.random()*2;
          if(!chosen||score>chosen.score)chosen={shape:shape.map(p=>p.slice()),kind,x,landing,score};
        }
      }
    }
    if(!chosen)return false;
    const y=scatter?Math.min(chosen.landing-2,Math.floor(((field.pieces.length*.618+Math.random()*.16)%1)*field.rows*.5)):-4;
    field.pieces.push({...chosen,y,elapsed:0,steps:0,interval:.52+Math.random()*.42,color:Math.random()<.06?5:1+Math.floor(Math.random()*4)});
    return true;
  }
  function seed(){
    field.board=Array.from({length:field.rows},()=>Array(field.cols).fill(0));
    // An irregular skyline, within one continuous full-width board.
    for(let x=0;x<field.cols;x++){
      const base=2+Math.floor((Math.sin(x*.43)+1)*1.8+Math.random()*3);
      for(let y=field.rows-base;y<field.rows;y++)if(y>=0)field.board[y][x]=1+Math.floor(Math.random()*4);
    }
    // Never start with already completed rows.
    for(const row of field.board)if(row.every(Boolean))row[Math.floor(field.cols*.7)]=0;
    field.pieces=[];field.flash=0;field.full=[];field.clearedCells=[];field.spawnWait=0;
    for(let i=0;i<field.count;i++)spawn(true);
  }
  function setup(){
    width=canvas.clientWidth||innerWidth;height=canvas.clientHeight||innerHeight;const dpr=Math.min(devicePixelRatio||1,2);canvas.width=width*dpr;canvas.height=height*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);
    const cols=Math.max(18,Math.round(width/22));size=width/cols;
    const rows=Math.floor(height/size);
    field={rows,cols,offsetY:height-rows*size,ceiling:Math.floor(rows*.55),count:width<700?3:Math.min(10,Math.max(5,Math.round(width/165)))};
    if(calm){field.rows=0;field.board=[];field.pieces=[];field.full=[];field.flash=0;field.spawnWait=1e9;}else seed();
    // 雨点：横向均匀铺开（每条一列，只做小幅抖动），避免挤成一堆
    const moteCount = width<700?17:96;
    motes=Array.from({length:moteCount},(_,i)=>({
      x: ((i + .18 + Math.random()*.64) / moteCount) * width,
      y: Math.random()*height,
      s: 4+Math.random()*4,
      v: 40+Math.random()*70,
      elapsed: Math.random()*.6,
      interval: .8+Math.random()*.7,
      elapsed: Math.random()*.6,
      interval: .8+Math.random()*.7,
      shape: shapes[Math.floor(Math.random()*7)],
      color: (Math.random()<.12?4:Math.floor(Math.random()*4)),
      alpha: .2+Math.random()*.26
    }));draw();
  }
  function beginClear(rows){
    // One gate for EVERY clear path: a single empty cell rejects the entire request.
    if(!rows.length||field.flash>0||rows.some(y=>!field.board[y]||!field.board[y].every(Boolean)))return false;
    field.full=[...new Set(rows)];
    field.clearedCells=field.full.map(y=>({y,cells:field.board[y].slice()}));
    field.flash=.65;
    return true;
  }
  function finishClear(){
    const rows=field.full;
    // Validate again before deletion; keep the actual full row visible during the flash.
    if(rows.some(y=>!field.board[y].every(Boolean)))throw new Error('Refusing to remove an incomplete row');
    field.board=field.board.filter((_,y)=>!rows.includes(y));
    while(field.board.length<field.rows)field.board.unshift(Array(field.cols).fill(0));
    for(const p of field.pieces){
      const bottom=p.y+Math.max(...p.shape.map(cell=>cell[1]));
      p.y+=rows.filter(y=>y>bottom).length;
    }
    total+=rows.length;field.full=[];field.clearedCells=[];
  }
  function update(dt){time+=dt;
    motes.forEach(p=>{p.elapsed+=dt;while(p.elapsed>=p.interval){p.elapsed-=p.interval;p.y+=p.s;if(p.y>height+40)p.y=-40;}});
    if(calm)return;
    const l=field;
    if(l.flash>0){l.flash=Math.max(0,l.flash-dt);if(!l.flash)finishClear();}
    l.pieces.sort((a,b)=>b.y-a.y);
    for(const p of [...l.pieces]){
      p.elapsed+=dt;
      const interval=p.interval*(p.steps%4===3?1.5:1);
      if(p.elapsed<interval)continue;
      p.elapsed-=interval;p.steps++;
      if(!fits(l.board,p.shape,p.x,p.y+1)){
        if(p.shape.some(([,y])=>p.y+y<0))continue;
        p.shape.forEach(([x,y])=>l.board[y+p.y][x+p.x]=p.color);
        l.pieces.splice(l.pieces.indexOf(p),1);
      }else if(!l.pieces.some(other=>other!==p&&overlaps(p.shape,p.x,p.y+1,other))){p.y++;}
    }
    // Spawn replacements even while a row is glowing.
    l.spawnWait-=dt;
    if(l.spawnWait<=0){while(l.pieces.length<l.count){if(!spawn())break;}l.spawnWait=.8;}
    if(!l.flash){
      const full=l.board.map((row,y)=>row.every(Boolean)?y:-1).filter(y=>y>=0);
      if(full.length)beginClear(full);
    }
  }
  function draw(){ctx.clearRect(0,0,width,height);
    ctx.strokeStyle=T.grid;ctx.lineWidth=1;const grid=width<700?94:156;
    for(let x=width/2%grid;x<width;x+=grid){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,height);ctx.stroke();}
    for(let y=36;y<height;y+=grid){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(width,y);ctx.stroke();}
    for(let i=0;i<14;i++){ctx.fillStyle='#ffffff00';ctx.fillRect((i*173)%width,(i*127+time*2)%height,70+(i%4)*60,22+(i%3)*15);}
    motes.forEach(p=>p.shape.forEach(([x,y])=>tile(ctx,p.x+x*p.s,p.y+y*p.s,p.s,palette[p.color],p.alpha)));
    const l=field;
    if(!calm){
    l.board.forEach((row,y)=>row.forEach((v,x)=>{if(v)tile(ctx,x*size,l.offsetY+y*size,size,palette[v-1],T.boardA);}));
    if(l.flash>0){l.full.forEach(y=>{ctx.fillStyle=`rgba(242,210,255,${l.flash*.9})`;ctx.shadowColor='#e3a9ff';ctx.shadowBlur=20;ctx.fillRect(0,l.offsetY+y*size,width,size);ctx.shadowBlur=0;});}
    l.pieces.forEach(p=>p.shape.forEach(([x,y])=>{const px=(p.x+x)*size,py=l.offsetY+(p.y+y)*size;ctx.shadowColor=palette[p.color-1];ctx.shadowBlur=10;tile(ctx,px,py,size,palette[p.color-1],T.pieceA);ctx.shadowBlur=0;}));
    }
    // Keep a calm, readable area behind the introduction.
    const veil=ctx.createRadialGradient(width/2,height*.55,0,width/2,height*.55,width*.66);veil.addColorStop(0,T.veil[0]);veil.addColorStop(.5,T.veil[1]);veil.addColorStop(1,T.veil[2]);ctx.fillStyle=veil;ctx.fillRect(0,0,width,height);
  }
  function frame(now){const dt=Math.min((now-previous)/1000,.05);previous=now;if(!paused&&!document.hidden){update(dt);draw();}requestAnimationFrame(frame);}
  addEventListener('themechange',()=>{readTheme();draw();});
  let resizeTimer=0;
  addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(setup,160);},{passive:true});
  reduced.addEventListener('change',e=>{paused=e.matches;});wordmark();setup();requestAnimationFrame(frame);
})();
