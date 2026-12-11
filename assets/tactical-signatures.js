/* Project-owned tactical SVG geometry and drawing rules, regulation 52.003 chapter 3. */
globalThis.tacticalSignatures = (() => {
  const R=6371008.8,rad=Math.PI/180,escape=value=>String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let serial=0;
  const settings=(entry,values)=>({...entry.defaults,...values});
  const num=(value,fallback)=>Number.isFinite(Number(value)) && value!==''?Number(value):fallback;
  function distance(a,b) {
    const p=a[0]*rad,q=b[0]*rad,dp=q-p,dl=(b[1]-a[1])*rad;
    return 2*R*Math.asin(Math.min(1,Math.sqrt(Math.sin(dp/2)**2+Math.cos(p)*Math.cos(q)*Math.sin(dl/2)**2)));
  }
  function bearing(a,b) {
    const p=a[0]*rad,q=b[0]*rad,dl=(b[1]-a[1])*rad;
    return (Math.atan2(Math.sin(dl)*Math.cos(q),Math.cos(p)*Math.sin(q)-Math.sin(p)*Math.cos(q)*Math.cos(dl))/rad+360)%360;
  }
  function destination(a,metres,degrees) {
    const p=a[0]*rad,l=a[1]*rad,d=metres/R,t=degrees*rad;
    const q=Math.asin(Math.sin(p)*Math.cos(d)+Math.cos(p)*Math.sin(d)*Math.cos(t));
    return [q/rad,((l+Math.atan2(Math.sin(t)*Math.sin(d)*Math.cos(p),Math.cos(d)-Math.sin(p)*Math.sin(q)))/rad+540)%360-180];
  }
  function offsets(points,width) {
    return [-1,1].map(side=>points.map((p,i)=>{
      const a=points[Math.max(0,i-1)],b=points[Math.min(points.length-1,i+1)];
      const dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy)||1;
      return {x:p.x-side*dy/len*width/2,y:p.y+side*dx/len*width/2};
    }));
  }
  function geometry(entry,controls,values={}) {
    const v=settings(entry,values);
    if (!controls.length) return [];
    if (entry.mode==='fix' && controls.length===2) {
      const a=controls[0],b=controls[1],center=destination(a,distance(a,b)/2,bearing(a,b));
      const start=bearing(center,a),turn=v.side==='right'?-180:180;
      return Array.from({length:33},(_,i)=>destination(center,distance(a,b)/2,start+turn*i/32));
    }
    if (entry.draw==='circle' || entry.draw==='sector') {
      if (controls.length<2) return controls;
      const radius=distance(controls[0],controls[1]);
      if (entry.draw==='circle') return Array.from({length:72},(_,i)=>destination(controls[0],radius,i*5));
      if (controls.length<3) return controls;
      const start=bearing(controls[0],controls[1]),opening=Math.max(1,Math.min(359,(bearing(controls[0],controls[2])-start+360)%360));
      const steps=Math.max(8,Math.ceil(opening/5));
      return [controls[0],...Array.from({length:steps+1},(_,i)=>destination(controls[0],radius,start+opening*i/steps))];
    }
    if (entry.draw==='rectangle') {
      if (controls.length<2) return controls;
      const a=controls[0],b=controls[1],center=[(a[0]+b[0])/2,(a[1]+b[1])/2];
      return [[a[0],a[1]],[a[0],b[1]],[b[0],b[1]],[b[0],a[1]]].map(p=>destination(center,distance(center,p),bearing(center,p)+num(v.direction,0)));
    }
    if (entry.draw==='corridor') {
      if (controls.length<2) return controls;
      const center=controls[0],cos=Math.max(.01,Math.cos(center[0]*rad));
      const xy=controls.map(p=>({x:(p[1]-center[1])*rad*R*cos,y:-(p[0]-center[0])*rad*R}));
      const [left,right]=offsets(xy,num(v.width,300));
      return [...left,...right.reverse()].map(p=>[center[0]-p.y/R/rad,center[1]+p.x/(R*cos)/rad]);
    }
    return controls;
  }
  function syncParameters(entry,points,values,changed='') {
    if (!points.length) return;
    if (['circle','sector'].includes(entry.draw) && points.length>=2) {
      if (changed==='radius') points[1]=destination(points[0],Math.max(1,num(values.radius,250)),bearing(points[0],points[1]));
      else values.radius=String(Math.max(1,Math.round(distance(points[0],points[1]))));
      if (entry.draw==='sector' && points.length>=3) {
        const start=bearing(points[0],points[1]);
        if (changed==='opening' || changed==='radius') points[2]=destination(points[0],num(values.radius,250),start+num(values.opening,60));
        else values.opening=String(Math.min(359,Math.max(1,Math.round((bearing(points[0],points[2])-start+360)%360))));
      }
    }
  }
  function moveControl(entry,points,index,next) {
    if(index===0 && ['circle','sector'].includes(entry.draw)) {
      const previous=points[0];
      for(let i=1;i<points.length;i++)points[i]=destination(next,distance(previous,points[i]),bearing(previous,points[i]));
    }
    points[index]=next;
  }
  function metrics(points) {
    const lengths=[0];
    for (let i=1;i<points.length;i++) lengths.push(lengths.at(-1)+Math.hypot(points[i].x-points[i-1].x,points[i].y-points[i-1].y));
    const total=lengths.at(-1)||0;
    function at(distance) {
      distance=Math.max(0,Math.min(total,distance));
      let i=1;while(i<points.length-1 && lengths[i]<distance)i++;
      const a=points[i-1] || points[0],b=points[i] || a,len=Math.hypot(b.x-a.x,b.y-a.y)||1,t=(distance-(lengths[i-1]||0))/len;
      return {x:a.x+(b.x-a.x)*t,y:a.y+(b.y-a.y)*t,angle:Math.atan2(b.y-a.y,b.x-a.x)/rad,dx:(b.x-a.x)/len,dy:(b.y-a.y)/len};
    }
    return {lengths,total,at};
  }
  function intersection(a,b,c,d) {
    const dx=b.x-a.x,dy=b.y-a.y,ex=d.x-c.x,ey=d.y-c.y,den=dx*ey-dy*ex;
    if (Math.abs(den)<1e-8) return null;
    const t=((c.x-a.x)*ey-(c.y-a.y)*ex)/den,u=((c.x-a.x)*dy-(c.y-a.y)*dx)/den;
    return t>=0 && t<=1 && u>=0 && u<=1?t:null;
  }
  const path=points=>points.map((p,i)=>(i?'L':'M')+p.x.toFixed(2)+' '+p.y.toFixed(2)).join(' ');
  const text=(value,x,y,size=13)=>'<text x="'+x+'" y="'+y+'" text-anchor="middle" font-family="system-ui" font-size="'+size+'" stroke="none" fill="currentColor">'+escape(value)+'</text>';
  const glyph=(markup,p,rotation=0)=>'<g transform="translate('+p.x+' '+p.y+') rotate('+(p.angle+rotation)+')">'+markup+'</g>';
  const openArrow='<path d="m-12-8 12 8-12 8"/>';
  const solidArrow='<path d="M-13-7 0 0-13 7Z" fill="currentColor"/>';
  const circle=(x,y,r,filled=false)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'"'+(filled?' fill="currentColor"':'')+'/>';
  function pointDrawing(entry,v) {
    const mode=entry.mode;
    const pin='<path d="M30 20H60V62L45 82 30 62ZM30 62H60" fill="white"/>';
    let mark='',anchor={x:45,y:82};
    if (['pin','checkpoint','command','logistics-point','patients'].includes(mode)) {
      mark=pin;
      if(mode==='command')mark+='<rect x="36" y="10" width="18" height="10" fill="'+(v.permanence==='temporary'?'white':'currentColor')+'"/>';
      if(mode==='checkpoint')mark+=text(v.number,45,48,18);
      if(mode==='pin')mark+=text(v.number || v.designation,80,28,15);
      if(mode==='logistics-point')mark+='<path d="M30 56H60"/>'+text(v.classes || '',45,44,10);
      if(mode==='patients')mark+='<path d="M45 20V62M30 41H60"/>';
    } else if(mode==='junction') {
      anchor={x:45,y:45};mark=circle(45,45,28)+'<path d="m25 25 40 40m-40 0 40-40"/>';
    } else if(mode==='nuclear' || mode==='release' && v.hazard==='N') {
      anchor={x:45,y:82};mark='<path d="M15 48a30 30 0 0 1 60 0ZM34 48V82H56V48"/>'+text('N',45,73,16);
    } else if(mode==='release') {
      anchor={x:45,y:50};
      mark=v.hazard==='R'?'<path d="M45 12 70 50 45 88 20 50Z"/>':v.hazard==='B'?'<path d="M35 12H55V45L70 85H20L35 45Z"/>':'<path d="M35 12H55V45a25 25 0 1 1-20 0Z"/>';
      mark+=text(v.hazard,45,64,16);
    } else if(mode.startsWith('demolition')) {
      anchor={x:45,y:45};mark=circle(45,45,32)+'<path d="M23 70 70 23M18 65 65 18"'+(mode==='demolition-planned'?' stroke-dasharray="7 4"':'')+'/>';
      if(mode==='demolition-blown')mark+='<path d="M23 18 70 65M18 23 65 70"/>';
    } else if(mode==='cratering') {
      anchor={x:45,y:45};mark=circle(45,45,28)+'<path d="M45 8V23M45 67V82M8 45H23M67 45H82"/>';
    } else if(mode.startsWith('charge-')) {
      anchor={x:30,y:50};mark=circle(30,50,17)+'<path d="M47 50 103 30Q112 50 103 70Z"/>';
      if(mode==='charge-heavy')mark+='<path d="M30 33a17 17 0 0 0 0 34Z" fill="currentColor"/>';
    }
    const rotation=num(v.direction,0)+(mode.startsWith('charge-')?-90:0);
    const caption=!['pin','checkpoint'].includes(mode)?text(v.designation || '',84,20,13):'';
    return {mark:'<g transform="translate('+(110-anchor.x)+' '+(100-anchor.y)+')"><g transform="rotate('+rotation+' '+anchor.x+' '+anchor.y+')">'+mark+'</g>'+caption+'</g>',anchor:{x:110,y:100}};
  }
  function renderPoint(entry,values={}) {
    const v=settings(entry,values),drawing=pointDrawing(entry,v),scale=num(v.size,72)/80;
    const color=v.lineColor || '#171717';
    const labelLength=Math.max(String(v.designation || '').length,String(v.number || '').length)*8;
    const minX=Math.min(0,145-labelLength/2-10),maxX=Math.max(240,150+labelLength/2+10),width=maxX-minX;
    const condition=v.status==='damaged'?'<path d="M80 100 140 40"/>':v.status==='destroyed'?'<path d="M80 100 140 40M80 40 140 100"/>':'';
    return {svg:'<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+minX+' 0 '+width+' 150" width="'+width*scale+'" height="'+150*scale+'" role="img" aria-label="'+escape(entry.label)+'"><g fill="none" stroke="'+escape(color)+'" color="'+escape(color)+'" stroke-width="'+num(v.lineWidth,2)+'" stroke-linejoin="round"'+(v.status==='planned'?' stroke-dasharray="6 4"':'')+'>'+drawing.mark+condition+'</g></svg>',
      size:{width:width*scale,height:150*scale},anchor:{x:(drawing.anchor.x-minX)*scale,y:drawing.anchor.y*scale}};
  }
  function draw(entry,worldPoints,values={},context={}) {
    const v=settings(entry,values),mode=entry.mode;
    const margin=Math.max(70,Math.min(210,String(v.designation).length*7),Math.max(String(v.unitLeft || '').length,String(v.unitRight || '').length)*4+35,
      mode==='axis'?num(v.objectiveRadius,100)*(context.pxPerMetre || .1)*1.4:0,
      ['main-attack','secondary-attack','feint','aborted','in-position','air-attack','air-assault'].includes(mode)?num(v.width,300)*(context.pxPerMetre || .1)*1.2:0,
      ['assigned','attack-sector'].includes(mode)?160:0);
    const minX=Math.min(...worldPoints.map(p=>p.x))-margin,minY=Math.min(...worldPoints.map(p=>p.y))-margin;
    const maxX=Math.max(...worldPoints.map(p=>p.x))+margin,maxY=Math.max(...worldPoints.map(p=>p.y))+margin;
    const points=worldPoints.map(p=>({x:p.x-minX,y:p.y-minY}));
    const controls=(context.controls || worldPoints).map(p=>({x:p.x-minX,y:p.y-minY}));
    const width=maxX-minX,height=maxY-minY,closed=entry.kind==='area';
    const contour=closed?[...points,points[0]]:points,m=metrics(contour),center=points.reduce((c,p)=>({x:c.x+p.x/points.length,y:c.y+p.y/points.length}),{x:0,y:0});
    const id='tactical-'+(++serial),color=v.lineColor || '#171717',weight=num(v.lineWidth,2),spacing=Math.max(18,num(v.spacing,36));
    const definitions=[],labels=[],marks=[];
    let body='',d=path(contour),mask='',fill=closed?color:'none',opacity=closed?num(v.areaOpacity,0):0;
    const dash=v.status==='planned'?' stroke-dasharray="8 5"':'';
    function line(data=d,options='') { return '<path d="'+data+'" fill="none"'+dash+' '+options+'/>'; }
    function repeat(mark,step=spacing,rotate=0) {
      for(let distance=step/2,count=0;distance<m.total && count<1500;distance+=step,count++)marks.push(glyph(mark,m.at(distance),rotate));
    }
    function arrow(end=true,solid=false) { marks.push(glyph(solid?solidArrow:openArrow,m.at(end?m.total:0),end?0:180)); }
    function label(value,at=m.total*num(v.labelPosition,50)/100,boundary=false) {
      if(!value && !boundary)return;
      const p=m.at(at),upright=p.angle>90 || p.angle< -90?180:0;
      const textWidth=Math.max(18,String(value).length*8)+10;
      masks.push(glyph('<rect x="'+(-textWidth/2)+'" y="-11" width="'+textWidth+'" height="22" fill="black" stroke="none"/>',p,upright));
      labels.push(glyph(text(value,0,5),p,upright));
      if(boundary) labels.push(glyph(text(v.unitLeft,0,-15,11)+text(v.unitRight,0,27,11),p,upright));
    }
    const masks=[];
    if(!closed) {
      if(mode==='boundary') {
        const cuts=[0,m.total];
        for(const boundary of context.boundaries || []) for(let i=1;i<worldPoints.length;i++) for(let j=1;j<boundary.length;j++) {
          const t=intersection(worldPoints[i-1],worldPoints[i],boundary[j-1],boundary[j]);
          if(t!==null)cuts.push(m.lengths[i-1]+t*(m.lengths[i]-m.lengths[i-1]));
        }
        const ordered=[...new Set(cuts.map(n=>Math.round(n*10)/10))].sort((a,b)=>a-b);
        for(let i=1;i<ordered.length;i++)if(ordered[i]-ordered[i-1]>8)label(v.C,ordered[i-1]+(ordered[i]-ordered[i-1])*num(v.labelPosition,50)/100,true);
        body=line();
      } else if(mode==='label' || mode==='patient-line' || mode==='evacuate') {
        label(v.designation || (mode==='evacuate'?'EVAC':''));body=line();
        if(mode==='patient-line')for(const p of [m.at(0),m.at(m.total)])marks.push(glyph('<path d="M0-8V8"/>',p));
        if(mode==='evacuate')arrow(false);
      } else if(mode==='front-own' || mode==='front-enemy') {
        repeat('<path d="M-9 0a9 9 0 0 '+(v.side==='right'?0:1)+' 18 0"/>'+(mode==='front-enemy'?'<path d="M-5 0a5 5 0 0 '+(v.side==='right'?0:1)+' 10 0"/>':''),20);
      } else if(['obstacle','blocking','fix','fortified','infiltrate','monitor'].includes(mode)) {
        const side=v.side==='right'?-1:1;
        if(mode==='obstacle')repeat('<path d="M-5-8 5 8M-5 8 5-8"/>',20);
        else if(mode==='blocking' || mode==='fix') {body=line();repeat('<path d="M0 0V'+(mode==='fix'?-9:9)*side+'"/>',14);}
        else if(mode==='fortified')repeat('<path d="M-12 0v-10h12v10h12"/>',24);
        else if(mode==='infiltrate') {repeat('<path d="M-16 0q8-14 16 0t16 0"/>',32);arrow(true,true);}
        else {repeat('<path d="m-15 0 10-8-2 16 12-16-2 16 12-8"/>',35);arrow(true,true);arrow(false,true);}
      } else if(['main-attack','secondary-attack','feint','aborted','in-position','air-attack','air-assault','open','keep-open','canalise'].includes(mode)) {
        const thickness=Math.max(8,num(v.width,300)*(context.pxPerMetre || .1));
        const [left,right]=offsets(points,thickness),end=m.at(m.total),head=m.at(Math.max(0,m.total-thickness));
        if(['open','keep-open','canalise'].includes(mode)) {
          body=line(path(left))+line(path(right));
          if(mode!=='keep-open')body+=line(path([left[0],right[0]]));
          for(const edge of [left,right])for(const endIndex of mode==='keep-open'?[0,edge.length-1]:[edge.length-1])marks.push(glyph('<path d="m-6-7 12 14"/>',{...edge[endIndex],angle:m.at(endIndex?m.total:0).angle+(mode==='canalise'?90:0)}));
        } else {
          const leftHead={x:head.x-end.dy*thickness,y:head.y+end.dx*thickness},rightHead={x:head.x+end.dy*thickness,y:head.y-end.dx*thickness};
          body=line(path([...left.slice(0,-1),{x:head.x-end.dy*thickness/2,y:head.y+end.dx*thickness/2},leftHead,end,rightHead,{x:head.x+end.dy*thickness/2,y:head.y-end.dx*thickness/2},...right.slice(0,-1).reverse()]));
          if(mode==='main-attack')marks.push(glyph('<path d="m-20-17 19 17-19 17"/>',{...end,x:end.x+end.dx*7,y:end.y+end.dy*7}));
          if(mode==='feint')marks.push(glyph('<path d="m-25-25 27 25-27 25" stroke-dasharray="6 4"/>',end));
          if(mode==='aborted' || mode==='in-position')marks.push(glyph('<path d="M-8-23 3-15-8-7 3 1-8 9 3 17-8 25"/>'+(mode==='in-position'?'<path d="M12-32H24V32H12"/>':''),end));
          if(mode==='air-attack' || mode==='air-assault')marks.push(glyph('<path d="m-22-18 44 36m-44 0 44-36"/>',m.at(m.total*.55)));
          if(mode==='air-assault')marks.push(glyph('<rect x="-17" y="-12" width="34" height="24"/><path d="m-17-12 34 24m-34 0 34-24"/>',m.at(0)));
        }
      } else {
        body=line();
        if(mode==='axis') {
          arrow(true);
          const radius=Math.max(12,num(v.objectiveRadius,100)*(context.pxPerMetre || .1));
          for(const [caption,percent] of [[v.objective1,num(v.objective1At,35)],[v.objective2,num(v.objective2At,65)],[v.objectiveFinal,100]])if(caption){
            const p=m.at(m.total*percent/100);marks.push('<ellipse cx="'+p.x+'" cy="'+p.y+'" rx="'+radius*1.25+'" ry="'+radius+'" fill="white"/>');labels.push(text(caption,p.x,p.y+4));
          }
        } else if(mode==='attrit' || mode==='fire-direction') {
          marks.push(glyph(circle(0,0,6,true),m.at(m.total)));
          if(mode==='attrit')marks.push(glyph('<path d="M0-20V20M0-20-8-30M0 20-8 30"/>',m.at(0)));
        } else if(mode==='clear' || mode==='search') {
          marks.push(glyph('<rect x="-25" y="-25" width="50" height="50"/>'+openArrow,m.at(m.total)));
          if(mode==='search')marks.push(glyph('<path d="M-40 0h20l-15 10h25"/>',m.at(m.total)));
        } else if(['electronic','sensors','effectors','reconnoiter'].includes(mode)) {
          arrow(true);if(mode!=='reconnoiter')arrow(false);
          const p=m.at(m.total*.5);marks.push(glyph('<path d="M-15-8H6L-8 8H15" fill="white"/>',p));
          if(mode==='sensors' || mode==='effectors')marks.push(glyph('<path d="M-10-12V'+(mode==='sensors'?-30:4)+'m6-16v16m6-16v16m6-16v16"/>',p));
        } else if(mode==='delay' || mode==='withdraw') {
          arrow(mode==='delay');const p=m.at(mode==='delay'?0:m.total);
          marks.push(glyph('<path d="M0 0c-28 0-28-32-8-36"/>',p,mode==='delay'?0:180));
          if(mode==='delay')marks.push(glyph('<path d="M-18-8V8M-12-8V8"/>',m.at(m.total)));
        } else {
          arrow(true,mode==='intervene');if(mode==='ferry')arrow(false);
          const p=m.at(m.total*.5),symbols={motorized:circle(-6,10,4)+circle(6,10,4),mechanized:'<rect x="-15" y="6" width="30" height="9" rx="4"/>',
            'fixed-wing':'<path d="M0 8C-25-8-25 26 0 8C25-8 25 26 0 8Z" fill="currentColor"/>',
            'rotary-wing':'<path d="M-14 3 0 11-14 19ZM14 3 0 11 14 19Z" fill="currentColor"/>',
            rail:'<path d="M-30 10H30m-26-5v10m8-10v10m8-10v10m8-10v10m8-10v10m8-10v10m8-10v10"/>',
            foot:'<path d="m-5 16 5-10 5 10"/>',animals:'<path d="m-10 16 5-10 5 10 5-10 5 10"/>',ferry:'<path d="M-24 6q24 18 48 0Z"/>'};
          if(symbols[mode])marks.push(glyph(symbols[mode],p,v.side==='right'?180:0));
          if(mode==='intervene')marks.push(glyph(solidArrow,m.at(Math.max(0,m.total-12))));
        }
      }
      if(v.designation && !['label','patient-line','evacuate','boundary'].includes(mode))label(v.designation,m.total*.5);
    } else {
      const polygon=path(contour)+'Z';
      definitions.push('<clipPath id="'+id+'-clip"><path d="'+polygon+'"/></clipPath>');
      const patternSymbols={
        'fire-area':circle(12,12,7)+'<path d="m8 8 8 8m-8 0 8-8"/>',
        devastated:'<path d="m4 4 16 16m-16 0 16-16m-20 0 16 16m-16 0 16-16m-8-8 16 16m-16 0 16-16"/>',
        'mined-personnel':circle(12,12,5,true)+'<path d="m8 8-3-6m11 6 3-6"/>',
        'mined-tank':circle(12,12,6,true),
      };
      if(patternSymbols[mode]) {
        const step=Math.max(24,spacing);definitions.push('<pattern id="'+id+'-pattern" width="'+step+'" height="'+step+'" patternUnits="userSpaceOnUse"><g stroke="'+escape(color)+'" fill="none" stroke-width="1.5">'+patternSymbols[mode]+'</g></pattern>');
        fill='url(#'+id+'-pattern)';opacity=1;
      }
      if(['contaminated','fire-zone','rubble'].includes(mode)) {
        definitions.push('<pattern id="'+id+'-pattern" width="12" height="12" patternUnits="userSpaceOnUse"><path d="M-3 12 12-3M3 15 15 3" stroke="'+escape(color)+'" stroke-width="1"/></pattern>');
        fill='url(#'+id+'-pattern)';opacity=1;
        if(mode==='fire-zone' || mode==='rubble')marks.push('<g clip-path="url(#'+id+'-clip)"><rect x="'+(center.x-50)+'" y="'+(center.y-20)+'" width="32" height="38" fill="black"/><rect x="'+(center.x+10)+'" y="'+(center.y+8)+'" width="45" height="28" fill="black"/></g>');
      }
      const areaDash=mode==='assigned'?' stroke-dasharray="8 5"':dash;
      body='<path d="'+polygon+'" fill="'+fill+'" fill-opacity="'+opacity+'"'+areaDash+'/>';
      const winding=points.reduce((sum,p,i)=>{const next=points[(i+1)%points.length];return sum+p.x*next.y-next.x*p.y;},0)>=0?1:-1;
      if(['guard','hold','blocking','landslide'].includes(mode))repeat('<path d="M0 0V'+(-10*winding)+'"/>',14);
      if(['secure','isolate'].includes(mode))repeat('<path d="M-6 0 0 '+(mode==='isolate'?10:-10)*winding+' 6 0"/>',24);
      if(mode==='key-terrain')marks.push(glyph(circle(0,0,13)+'<path d="M-8 8 8-8m-8 0h8v8m-8 0h-8v-8"/>',{...points[0],angle:0}));
      if(['mined','mined-personnel','mined-tank','explosive-ordnance'].includes(mode)) {
        for(const at of [m.total*.2,m.total*.7]) {
          const p=m.at(at);labels.push(glyph(text(mode==='explosive-ordnance'?'EO':'M',0,4,11),p));
        }
      }
      if(mode.startsWith('minefield')) {
        for(const offset of [-.22,0,.22]) {
          const x=center.x+(maxX-minX-2*margin)*offset,y=center.y;
          marks.push(circle(x,y,7,mode!=='minefield'));
          if(mode==='minefield-personnel')marks.push('<path d="M'+(x-4)+' '+(y-5)+'l-4-6m12 6 4-6"/>');
        }
      }
      if(mode==='safe-zones') {
        const radius=Math.max(...points.map(p=>Math.hypot(p.x-center.x,p.y-center.y)));
        marks.push(circle(center.x,center.y,radius*.8)+circle(center.x,center.y,radius*.6));
        labels.push(text(v.hazard,center.x,center.y+4));
      }
      if(mode==='contaminated') {
        const event=pointDrawing({mode:v.hazard==='N'?'nuclear':'release'},v);
        marks.push('<g transform="translate('+(center.x-110)+' '+(center.y-65)+')">'+event.mark+'</g>');
      }
      if(mode.startsWith('sector-')) {
        const c=controls[0];
        if(mode==='sector-observation')body=line(path([points[1],c,points.at(-1)]));
        else labels.push('<g transform="translate('+points[Math.floor(points.length/2)].x+' '+points[Math.floor(points.length/2)].y+')">'+circle(0,0,12)+text(mode==='sector-primary'?'P':'S',0,5)+'</g>');
      }
      if(mode==='air-corridor' || mode==='attack-sector') {
        if(controls.length>=2) {
          const cm=metrics(controls),[left,right]=offsets(controls,num(v.width,300)*(context.pxPerMetre || .1));
          body=line(path(left))+line(path(right));
          for(const edge of [left,right])marks.push(glyph(mode==='air-corridor'?'<path d="M-8-5 0 0-8 5ZM8-5 0 0 8 5Z" fill="currentColor"/>':text(v.C,0,4),{...edge[Math.floor(edge.length/2)],angle:cm.at(cm.total*.5).angle}));
          if(mode==='attack-sector')marks.push(glyph(openArrow,cm.at(cm.total*.7)));
        }
      }
      if(mode==='flooded' || mode==='landslide')for(const offset of [-10,10])marks.push(glyph('<path d="M-18 0H12"/>'+solidArrow,{x:center.x+offset,y:center.y+25,angle:num(v.direction,0)-90}));
      if(v.designation)labels.push(text(v.designation,center.x,center.y+5));
      if(mode==='assigned' || mode==='attack-sector') {
        if(v.responsible && v.responsible!=='none') {
          const formation=signatureLibrary.catalogue.symbols[v.responsible];
          if(formation)marks.push('<g transform="translate('+(center.x-45)+' '+(center.y-25)+')">'+signatureLibrary.render(formation,{C:v.C,G:v.responsibleNumber || '',size:'60'}).svg+'</g>');
        }
      }
    }
    if(masks.length) {
      definitions.push('<mask id="'+id+'-mask" maskUnits="userSpaceOnUse" x="0" y="0" width="'+width+'" height="'+height+'"><rect width="'+width+'" height="'+height+'" fill="white"/>'+masks.join('')+'</mask>');
      mask=' mask="url(#'+id+'-mask)"';
    }
    const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+width+' '+height+'" width="'+width+'" height="'+height+'"><defs>'+definitions.join('')+'</defs><g fill="none" stroke="'+escape(color)+'" color="'+escape(color)+'" stroke-width="'+weight+'" stroke-linejoin="round" stroke-linecap="round"'+dash+'><g'+mask+'>'+body+'</g>'+marks.join('')+labels.join('')+'</g></svg>';
    return {svg,minX,minY,maxX,maxY};
  }
  function layer(L,map,entry,controls,values={},boundaries=[],editable=false) {
    if(entry.draw==='point') {
      const rendered=renderPoint(entry,values);
      return L.marker(controls[0],{interactive:editable,bubblingMouseEvents:false,icon:L.divIcon({className:'signature-map-icon',html:rendered.svg,iconSize:[rendered.size.width,rendered.size.height],iconAnchor:[rendered.anchor.x,rendered.anchor.y]})});
    }
    if(controls.length<entry.minimum)return L.polyline(controls,{color:values.lineColor || '#171717',dashArray:'4 4',interactive:false});
    const shape=geometry(entry,controls,values),project=p=>map.project(p),base=project(controls[0]),east=project(destination(controls[0],1000,90));
    const result=draw(entry,shape.map(project),values,{controls:controls.map(project),pxPerMetre:Math.hypot(east.x-base.x,east.y-base.y)/1000,boundaries:boundaries.map(line=>line.map(project))});
    const svg=new DOMParser().parseFromString(result.svg,'image/svg+xml').documentElement;
    const artwork=L.svgOverlay(svg,L.latLngBounds(map.unproject([result.minX,result.maxY]),map.unproject([result.maxX,result.minY])),{interactive:false});
    if(!editable)return artwork;
    const hitStyle={color:values.lineColor || '#171717',weight:Math.max(16,Number(values.lineWidth || 2)+12),opacity:.001,fillOpacity:.001,interactive:true,bubblingMouseEvents:false};
    const hit=entry.kind==='area'?L.polygon(shape,hitStyle):L.polyline(shape,hitStyle);
    return L.featureGroup([artwork,hit]);
  }
  function preview(entry,values={}) {
    if(entry.draw==='point')return renderPoint(entry,values).svg;
    let points=entry.kind==='area'?[{x:50,y:30},{x:220,y:45},{x:200,y:160},{x:65,y:145}]:[{x:40,y:125},{x:120,y:60},{x:240,y:60}];
    let controls=points;
    if(entry.draw==='circle') {
      points=Array.from({length:64},(_,i)=>({x:135+65*Math.cos(i*Math.PI/32),y:100+65*Math.sin(i*Math.PI/32)}));controls=[{x:135,y:100},{x:200,y:100}];
    } else if(entry.draw==='sector') {
      const center={x:45,y:100};points=[center,...Array.from({length:25},(_,i)=>({x:center.x+155*Math.cos((-40+i*80/24)*rad),y:center.y+155*Math.sin((-40+i*80/24)*rad)}))];controls=[center,points[1],points.at(-1)];
    } else if(entry.draw==='rectangle') {
      points=[{x:50,y:70},{x:230,y:70},{x:230,y:125},{x:50,y:125}];controls=[points[0],points[2]];
    } else if(entry.draw==='corridor') {
      controls=[{x:40,y:125},{x:120,y:60},{x:240,y:60}];const [left,right]=offsets(controls,36);points=[...left,...right.reverse()];
    }
    return draw(entry,points,values,{controls,pxPerMetre:.12}).svg;
  }
  function along(controls,percent,map) {
    if(map) {
      const m=metrics(controls.map(point=>map.project(point))),p=m.at(m.total*percent/100),position=map.unproject([p.x,p.y]);
      return [position.lat,position.lng];
    }
    const lengths=[0];for(let i=1;i<controls.length;i++)lengths.push(lengths.at(-1)+distance(controls[i-1],controls[i]));
    const target=lengths.at(-1)*percent/100;let i=1;while(i<controls.length-1 && lengths[i]<target)i++;
    return destination(controls[i-1],target-lengths[i-1],bearing(controls[i-1],controls[i]));
  }
  function nearestPercent(map,controls,position) {
    const xy=controls.map(p=>map.project(p)),p=map.project(position),m=metrics(xy);let best=Infinity,result=0;
    for(let i=1;i<xy.length;i++) {
      const a=xy[i-1],b=xy[i],dx=b.x-a.x,dy=b.y-a.y,len=dx*dx+dy*dy;
      const t=len?Math.max(0,Math.min(1,((p.x-a.x)*dx+(p.y-a.y)*dy)/len)):0;
      const d=Math.hypot(p.x-a.x-dx*t,p.y-a.y-dy*t);
      if(d<best){best=d;result=(m.lengths[i-1]+Math.sqrt(len)*t)/(m.total||1)*100;}
    }
    return Math.max(1,Math.min(99,Math.round(result)));
  }
  return {geometry,layer,preview,renderPoint,syncParameters,moveControl,along,nearestPercent};
})();
