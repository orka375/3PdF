/* Project-owned SVG renderer. Field positions follow regulation 52.003, 2.1.1. */
globalThis.signatureLibrary = (() => {
  const catalogue = globalThis.SIGNATURE_CATALOGUE;
  const escape = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const cache = new Map();
  function render(entry,values={}) {
    const v={...entry.defaults,...values}, key=JSON.stringify([entry.id,v]);
    if (cache.has(key)) return cache.get(key);
    const wrap = value => String(value || '').split(/\n/).flatMap(line=>line.match(/.{1,22}(?:\s|$)|.{1,22}/g) || ['']).map(line=>line.trim());
    const texts={};
    for (const slot of ['C','D','E','F','G','H','J','K','L']) texts[slot]=wrap(slot==='C' ? v.Ctext || v.C : v[slot]);
    const font=12,step=15;
    const leftWidth=Math.max(20,...['D','E','F','G'].flatMap(slot=>texts[slot].map(t=>t.length*7.3)));
    const rightWidth=Math.max(20,...['H','J','K','L'].flatMap(slot=>texts[slot].map(t=>t.length*7.3)));
    const top=Math.max(30,Math.max(texts.D.length,texts.C.length,texts.H.length)*step+12);
    const first=Math.max(texts.E.length,texts.J.length)*step;
    const second=Math.max(texts.F.length,texts.K.length)*step;
    const height=Math.max(64,first+second+14), x=leftWidth+14,w=104,y=top;
    const bottom=y+height+18, tail=v.M==='true'?48:0;
    const width=x+w+rightWidth+20, totalHeight=bottom+Math.max(texts.G.length,texts.L.length)*step+tail+12;
    const colors={friend:['#154e9d','#cdeeff'],hostile:['#b92032','#ffd3d6'],neutral:['#15803d','#d7edcb'],unknown:['#9b8100','#fff3a0']};
    const palette=colors[v.affiliation] || colors.friend;
    const color=v.fill==='monochrome'?'#171717':palette[0],fill=v.fill==='filled'?palette[1]:'#fff';
    let frame;
    if (v.affiliation==='hostile') frame='<path d="M52 -8 112 32 52 72 -8 32Z"/>';
    else if (v.affiliation==='neutral') frame='<rect x="14" y="-6" width="76" height="76"/>';
    else if (v.affiliation==='unknown') frame='<path d="M28 8C22-12 80-12 76 8C112 4 124 58 88 58C92 84 18 84 24 58C-12 64-12 2 28 8Z"/>';
    else frame='<rect width="104" height="64"/>';
    const group=(markup,transform='')=>'<g'+(transform?' transform="'+transform+'"':'')+'>'+markup+'</g>';
    const art1=catalogue.artSigns[v.A]?.mark || '',art2=catalogue.artSigns[v.A2]?.mark || '';
    const both=v.A2 && v.A2!=='none';
    let icon=both?group(art1,'translate(4 4) scale(.48 .75)')+group(art2,'translate(53 4) scale(.48 .75)'):group(art1,'translate(2 2)');
    const b1=catalogue.complements[v.B]?.mark || '',b2=catalogue.complements[v.B2]?.mark || '';
    icon+=v.B2 && v.B2!=='none'?group(b1,'translate(-15 8)')+group(b2,'translate(15 8)'):group(b1,'translate(0 8)');
    const inside=(text,cy)=>'<text x="52" y="'+cy+'" text-anchor="middle" font-family="system-ui" font-size="12" stroke="none" fill="currentColor">'+escape(text)+'</text>';
    if (v.Atext) icon+=inside(v.Atext,23);
    if (v.Btext) icon+=inside(v.Btext,57);
    let body='<g transform="translate('+x+' '+y+') scale(1 '+height/64+')" stroke="'+color+'" stroke-width="2" fill="none" color="'+color+'" stroke-linejoin="round">'+
      '<g fill="'+fill+'"'+(v.status==='planned'?' stroke-dasharray="6 4"':'')+'>'+frame+'</g>'+icon;
    if (v.status==='damaged' || v.status==='destroyed') body+='<path d="M0 64 104 0"/>';
    if (v.status==='destroyed') body+='<path d="M0 0 104 64"/>';
    body+='</g>';
    const text=(slot,tx,ty,anchor)=>'<text data-signature-slot="'+slot+'" x="'+tx+'" y="'+ty+'" text-anchor="'+anchor+'" font-family="system-ui" font-size="'+font+'" fill="#171717">'+texts[slot].map((line,i)=>'<tspan x="'+tx+'" dy="'+(i?step:0)+'">'+escape(line)+'</tspan>').join('')+'</text>';
    body+=text('D',x-10,12,'end')+text('C',x+w/2,12,'middle')+text('H',x+w+10,12,'start');
    body+=text('E',x-10,y+14,'end')+text('J',x+w+10,y+14,'start');
    const secondRow=y+Math.max(first+14,height-second+6);
    body+=text('F',x-10,secondRow,'end')+text('K',x+w+10,secondRow,'start');
    body+=text('G',x-10,bottom,'end')+text('L',x+w+10,bottom,'start');
    if (v.M==='true') body+='<path data-signature-slot="M" d="M'+x+' '+(y+height)+'v'+(totalHeight-y-height-8)+'" fill="none" stroke="'+color+'" stroke-width="2"/>';
    const factor=Number(v.size || 72)/104;
    const result={svg:'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+width+' '+totalHeight+'" width="'+width*factor+'" height="'+totalHeight*factor+'" role="img" aria-label="'+escape(entry.label)+'">'+body+'</svg>',
      size:{width:width*factor,height:totalHeight*factor},anchor:{x:(v.M==='true'?x:x+w/2)*factor,y:(v.M==='true'?totalHeight-8:y+height/2)*factor}};
    if (cache.size>300) cache.clear();
    cache.set(key,result);
    return result;
  }
  function properties(entry) { return {renderer:entry.renderer,rendererVersion:catalogue.rendererVersion,reference:entry.reference || catalogue.reference}; }
  function normalise(symbol,values={},kind='room') {
    if (catalogue.symbols[symbol]) return {symbol,values};
    if (!symbol) return {symbol:'',values:{}};
    if (kind!=='room') return {symbol:kind==='area'?'svg:area':'svg:line',values:{lineColor:values.lineColor || '#171717',lineWidth:values.lineWidth || '3',lineStyle:values.lineStyle || 'solid'}};
    const hierarchy={'00':'','11':'●','12':'●●','13':'●●','14':'●●●','15':'Ⅰ','16':'Ⅱ','17':'Ⅲ','18':'X','21':'XX','22':'XXX','23':'XXXX'};
    const affiliation={'1':'unknown','3':'friend','4':'neutral','6':'hostile'};
    const status={'0':'present','1':'planned','2':'present','3':'damaged','4':'destroyed'};
    const mapped={affiliation:affiliation[values.affiliation] || 'friend',status:status[values.milStatus] || values.status || 'present',
      C:values.echelon || hierarchy[values.milEchelon] || '●●●',D:values.dtg || '',E:values.location || '',F:values.type || '',G:values.uniqueDesignation || values.number || '',
      H:values.reinforcedReduced?.includes('+')?'+' : values.reinforcedReduced?.includes('-')?'−':'',J:values.staffComments || '',K:values.additionalInformation || '',L:values.higherFormation || '',
      M:['2','3','6','7'].includes(values.hq)?'true':'false'};
    return {symbol:'svg:formation',values:mapped};
  }
  return {catalogue,render,properties,normalise};
})();
