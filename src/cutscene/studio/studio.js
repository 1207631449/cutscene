'use strict';
const $ = s => document.querySelector(s);
const raw=$('#raw'), video=$('video'), list=$('#list'), issues=$('#issues');
let state, story, index=0, tab='edit', owner='raw', dirty=false, revision=0, timer, toastTimer, result;
let vars=[], collapsed=false, busy=false;
const scenes=()=>story.scenes;
const scene=()=>scenes()[index];
function el(tag,text,cls){
  const e=document.createElement(tag);
  if(text!=null)e.textContent=text;
  if(cls)e.className=cls;
  return e;
}
function row(...children){
  const e=el('div',null,'row'); e.append(...children);return e;
}
function button(text,fn,cls){
  const e=el('button',text,cls);e.onclick=fn;return e;
}
function toast(text){
  const e=$('#toast');e.textContent=text;e.hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>e.hidden=true,3500);
}
async function request(url,body){
  const options=body===undefined?{}:{method:'POST',headers:{'Content-Type':body instanceof File?'application/octet-stream':'application/json'},body:body instanceof File?body:JSON.stringify(body)};
  const res=await fetch(url,options);
  if(res.ok && url.startsWith('/api/export-zip'))return res;
  const data=await res.json();
  if(!res.ok)throw Error(data.error||res.statusText);
  return data;
}
async function action(fn,message){
  if(busy)return;
  busy=true;
  if(message)toast(message);
  for(const e of document.querySelectorAll('header,nav,main,footer'))e.inert=true;
  try{await fn()}catch(e){toast(e.message)}
  finally{
    busy=false;
    for(const e of document.querySelectorAll('header,nav,main,footer'))e.inert=false;
  }
}
function options(e,items,value){
  e.replaceChildren();
  for(const [key,label] of items)e.add(new Option(label,key));
  if(value && !items.some(([k])=>k===value))e.add(new Option(value,value));
  e.value=value??'';
}
function field(title,obj,key,type='text',items=[],callback,placeholder=''){
  const label=el('label',title), e=el(type==='area'?'textarea':type==='select'?'select':'input');
  e.setAttribute('aria-label',title);
  e.dataset.field=key;
  if(type==='select')options(e,items,obj[key]);
  else{
    if(type!=='area')e.type=type;
    if(type==='number')e.step='any';
    if(type==='checkbox'){e.checked=!!obj[key];label.prepend(e)}
    else e.value=obj[key]??'';
    e.placeholder=placeholder;
    if(key.endsWith('_text')||key==='id')e.className='mono';
  }
  e.oninput=()=>{
    const previous=obj[key];
    obj[key]=type==='checkbox'?e.checked:type==='number'?(e.value===''?null:e.valueAsNumber):e.value;
    callback?.(obj[key],previous);
    change();
  };
  if(type!=='checkbox')label.append(e);
  return label;
}
function targets(){return [['','选择目标场景'],...scenes().map(s=>[s.id,s.title+' · '+s.id])]}
function setStory(data){
  story=data;
  vars=Object.entries(story.vars).map(([name,value])=>({name,value,type:typeof value==='boolean'?'bool':typeof value}));
  index=Math.max(0,Math.min(index,scenes().length-1));
}
function setDirty(value){
  dirty=value;$('#dirty').textContent=value?'● 未保存':'';
}
function change(){
  if(owner==='raw'&&tab==='edit')state.raw_markdown=raw.value;
  owner=tab==='raw'?'raw':'form';
  setDirty(true);revision++;clearTimeout(timer);
  $('#status').textContent='正在体检…';
  timer=setTimeout(()=>inspect().catch(e=>toast(e.message)),330);
}
function payload(){
  if(owner==='raw')return {markdown:raw.value};
  story.vars=Object.fromEntries(vars.map(v=>[v.name,v.value]));
  return {story};
}
async function inspect(){
  clearTimeout(timer);
  const id=++revision;
  const data=await request('/api/check',{...payload(),project_dir:state.project_dir});
  if(id!==revision)return false;
  apply(data);return true;
}
function apply(data){
  if(owner==='form' && new Set(vars.map(v=>v.name)).size!==vars.length){
    data.diagnostics.unshift({code:'E001',line:1,message:'变量名不能重复'});
  }
  result=data;
  if(owner==='raw')setStory(data.story);
  else raw.value=data.raw_markdown;
  $('#film').textContent=story.title;
  $('#format').textContent=story.resolution+'   /   '+story.fps+' FPS   ·   '+(state.ffmpeg?'FFmpeg 就绪':'未找到 FFmpeg');
  showList();diagnose();
  if(tab==='map')graph();
}
function load(data){
  clearTimeout(timer);revision++;state=data;index=0;owner='raw';tab='edit';
  raw.value=data.raw_markdown;setDirty(false);
  options($('#projects'),data.projects.map(p=>[p,p.split(/[\\/]/).pop()]),data.project_dir);
  $('#projects').title=data.project_dir;
  apply(data);
  if(!scene()||syntaxError())tab='raw';
  render();
}
function syntaxError(){
  return result.diagnostics.some(d=>['E001','E002','E006','E009'].includes(d.code));
}
function position(line){
  return result.story.scenes.reduce((n,s,i)=>s.line<=line?i:n,-1);
}
function problems(i){
  return result.diagnostics.filter(d=>position(d.line)===i);
}
const error=d=>d.code.startsWith('E');
function diagnose(){
  const ds=result.diagnostics, errors=ds.filter(error).length;
  const status=$('#status');
  status.className=errors?'error':ds.length?'warn':'ok';
  status.textContent=(ds.length?(collapsed?'▸':'▾'):'✓')+'  剧本体检　'+errors+' errors, '+(ds.length-errors)+' warnings';
  issues.replaceChildren();issues.hidden=collapsed;
  for(const d of ds){
    issues.append(button(d.code+'　L'+d.line+'　'+d.message,()=>{
      const i=position(d.line);
      if(tab!=='raw'&&i>=0&&scenes()[i]&&!syntaxError())selectScene(i);
      else{
        tab='raw';render();
        const lines=raw.value.split('\n');
        const start=lines.slice(0,d.line-1).reduce((n,l)=>n+l.length+1,0);
        raw.focus();raw.setSelectionRange(start,start+(lines[d.line-1]?.length||0));
        raw.scrollTop=Math.max(0,(d.line-4)*parseFloat(getComputedStyle(raw).lineHeight));
      }
    },error(d)?'error':'warn'));
  }
}
$('#status').onclick=()=>{collapsed=!collapsed;diagnose()};
function showList(){
  list.replaceChildren();$('#count').textContent=scenes().length+' 场';
  scenes().forEach((s,i)=>{
    const b=button('',()=>switchView('edit',i),'scene'+(i===index?' active':''));
    const label=el('span',s.title||s.id);
    label.append(el('small',s.id));
    b.append(el('i',String(i+1).padStart(2,'0')),label);
    if(s.id===story.start)b.append(el('b','开场'));
    if(s.ending)b.append(el('b','结局','gold'));
    else if(s.next)b.append(el('b','过场'));
    const ds=problems(i),n=ds.filter(error).length;
    if(n)b.append(el('small','●'+n,'error'));
    if(ds.length>n)b.append(el('small','●'+(ds.length-n),'warn'));
    list.append(b);
  });
}
function selectScene(i){
  index=i;tab='edit';render();
  for(const a of document.querySelectorAll('article,#edit'))a.scrollTop=0;
  $('.scene.active')?.scrollIntoView({block:'nearest'});
}
function switchView(next,i=index){
  action(async()=>{
    if(dirty && !await inspect())return;
    if(next==='raw' && owner==='form' && new Set(vars.map(v=>v.name)).size!==vars.length)
      throw Error('请先修复重复的变量名');
    if(next==='edit' && owner==='raw' && syntaxError())throw Error('请先在源码中修复语法错误，避免丢失内容');
    if(next==='edit')selectScene(i);
    else{tab=next;render()}
  });
}
function render(){
  for(const b of document.querySelectorAll('[data-tab]')){
    b.classList.toggle('active',tab===b.dataset.tab);
    $('#'+b.dataset.tab).hidden=tab!==b.dataset.tab;
  }
  if(tab!=='edit')video.pause();
  for(const id of ['config','add','end'])$('#'+id).inert=tab!=='edit';
  $('#settings').hidden=tab!=='edit';
  $('#add').disabled=$('#end').disabled=tab!=='edit';
  showList();
  if(tab==='map')graph();
  if(tab!=='edit')return;
  settings();
  $('#edit').hidden=!scene();
  if(scene()){properties();exits();monitor()}
}
for(const b of document.querySelectorAll('[data-tab]'))b.onclick=()=>switchView(b.dataset.tab);
function settings(){
  const config=$('#config');
  config.replaceChildren(field('标题',story,'title'),field('副标题',story,'subtitle'),
    field('开场场景',story,'start','select',targets()),
    row(field('分辨率',story,'resolution'),field('帧率',story,'fps','number')),
    row(el('b','变量'),button('＋ 添加变量',()=>{
      vars.push({name:'var_'+(vars.length+1),type:'number',value:0});change();settings();
    })));
  vars.forEach((v,i)=>{
    const box=el('div',null,'variable');
    const name=field('变量名',v,'name').lastChild;
    const type=field('类型',v,'type','select',['number','bool','string'].map(t=>[t,t]),t=>{
      v.value={bool:false,number:0,string:''}[t];settings();
    }).lastChild;
    let value;
    if(v.type==='bool'){
      value=el('select');value.setAttribute('aria-label','初始值');
      options(value,[['true','true'],['false','false']],String(v.value));
      value.onchange=()=>{v.value=value.value==='true';change()};
    }else value=field('初始值',v,'value',v.type==='number'?'number':'text').lastChild;
    box.append(name,type,button('×',()=>{vars.splice(i,1);change();settings()}),value);
    config.append(box);
  });
}
function addScene(ending){
  let i=1,id;
  do{id=(ending?'ending_':'scene_')+i++}while(scenes().some(s=>s.id===id));
  scenes().push({id,title:ending?'新结局':'新场景',ending,choices:[],prompt_at:-3.5,video:''});
  if(!story.start)story.start=id;
  selectScene(scenes().length-1);change();
}
$('#add').onclick=()=>addScene(false);
$('#end').onclick=()=>addScene(true);
$('#remove').onclick=()=>{
  if(scenes().length<=1)return toast('请至少保留一个场景');
  if(!confirm('删除当前场景？指向它的分支会保留，方便重新指定目标。'))return;
  scenes().splice(index,1);selectScene(Math.max(0,index-1));change();
};
function properties(){
  const s=scene(),original=s.id;
  const id=field('场景 ID',s,'id');
  id.lastChild.onchange=()=>{
    if(!/^[a-zA-Z_]\w*$/.test(s.id)||scenes().some(x=>x!==s&&x.id===s.id)){
      s.id=original;toast('场景 ID 需唯一，以字母或下划线开头');
    }else{
      if(story.start===original)story.start=s.id;
      for(const x of scenes()){
        for(const k of ['next','default'])if(x[k]===original)x[k]=s.id;
        for(const c of x.choices)if(c.target===original)c.target=s.id;
      }
    }
    change();properties();settings();exits();
  };
  $('#properties').replaceChildren(row(id,field('场景标题',s,'title')),field('简介 · caption',s,'caption','area'),
    field('进入时改变量 · on_enter',s,'on_enter_text','text',[],null,'exposure += 1'));
}

function exits(){
  const s=scene(), panel=$('#exits');
  panel.replaceChildren(row(el('h3','场景模式'),el('small','STORY / '+String(index+1).padStart(2,'0'))));
  const mode=s.ending?2:s.next||s.transition?1:0;
  const modes=el('div',null,'modes');
  ['分支抉择','自动过场','结局'].forEach((label,i)=>modes.append(button(label,()=>{
    if(i===mode)return;
    if(s.choices.length&&!confirm('切换模式将清除当前选项，继续吗？'))return;
    Object.assign(s,{ending:i===2,transition:i===1,next:'',default:'',choices:[],countdown:null,prompt:'',prompt_at:-3.5,ending_title:'',lines:{}});
    exits();change();
  },i===mode?'active':'')));
  panel.append(modes);
  $('#mark').disabled=mode!==0||!s.video;
  if(mode===2)return panel.append(field('结局称号 · ending_title',s,'ending_title'));
  if(mode===1)return panel.append(field('自动跳转目标 · next',s,'next','select',targets()));
  panel.append(field('提示语 · prompt',s,'prompt'),
    row(field('弹出时机 (秒) · prompt_at',s,'prompt_at','number'),field('倒计时 (秒) · countdown',s,'countdown','number')),
    el('small','负数表示距片尾的秒数，倒计时留空则不限时。'),
    row(el('h3','分支选项 · '+s.choices.length),button('＋ 添加选项',()=>{
      const target=scenes().find(x=>x!==s&&x.ending)||scenes().find(x=>x!==s);
      s.choices.push({text:'新选项',target:target?.id||''});exits();change();
      panel.lastChild.querySelector('input').select();
    })));
  if(!s.choices.length)panel.append(el('small','添加选项连接下一个场景，或切换为结局。'));
  s.choices.forEach((c,i)=>{
    const card=el('div',null,'choice');
    function move(offset){
      if(!s.choices[i+offset])return;
      s.choices.splice(i,1);s.choices.splice(i+offset,0,c);change();exits();
    }
    const selected=c.default||(!s.choices.some(x=>x.default)&&!!s.default&&s.default===c.target);
    const toggle=field('默认分支',{selected},'selected','checkbox',[],value=>{
      s.default='';for(const x of s.choices)x.default=x===c&&value;
      exits();
    });
    card.append(row(el('code','OPTION '+String(i+1).padStart(2,'0')),el('span','','space'),
      button('↑',()=>move(-1)),button('↓',()=>move(1)),button('删除',()=>{
        if(selected)s.default='';
        s.choices.splice(i,1);exits();change();
      })),
      field('选项文案',c,'text'),field('目标场景',c,'target','select',targets(),value=>{if(selected&&s.default)s.default=value}),
      row(field('条件 · when',c,'when_text','text',[],null,'trust >= 2'),field('改变量 · set',c,'set_text','text',[],null,'trust += 1')),toggle);
    panel.append(card);
  });
}
function monitor(){
  const s=scene();
  options($('#videos'),[['','选择项目视频'],...state.videos.map(v=>[v,v])],s.video);
  const parts=(s.video||'').replaceAll('\\','/').split('/');
  const url=s.video&&!parts.includes('..')?'/media/'+parts.map(encodeURIComponent).join('/')+'?project='+encodeURIComponent(state.project_dir):'';
  if(video.getAttribute('src')!==url){
    if(url)video.src=url;
    else{video.removeAttribute('src');video.load()}
  }
  $('#empty').hidden=!!url;
  $('#mark').disabled=!url||s.ending||!!s.next||!!s.transition;
}
video.ontimeupdate=()=>{
  const t=video.currentTime;
  $('#clock').textContent=String(Math.floor(t/60)).padStart(2,'0')+':'+(t%60).toFixed(3).padStart(6,'0');
};
video.onerror=()=>toast('浏览器无法播放此素材，请检查路径或转为 H.264 MP4');
$('#videos').onchange=e=>{scene().video=e.target.value;monitor();change()};
$('#mark').onclick=()=>{
  scene().prompt_at=Number(video.currentTime.toFixed(3));exits();change();toast('已标记 '+scene().prompt_at+' 秒');
};
$('#upload').onclick=$('#empty').onclick=()=>$('#file').click();
function upload(file){
  if(!file)return;
  action(async()=>{
    const params=new URLSearchParams({filename:file.name,project_dir:state.project_dir});
    const data=await request('/api/upload?'+params,file);
    state.videos=data.videos;scene().video=data.video;monitor();change();
    video.play().catch(()=>{});
    toast('已导入 '+data.video+' · '+data.duration.toFixed(2)+' 秒');
  },'正在导入视频…');
}
$('#file').onchange=e=>{upload(e.target.files[0]);e.target.value=''};
const drop=$('#drop');
drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
drop.ondragleave=()=>drop.classList.remove('over');
drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');upload(e.dataTransfer.files[0])};

function graph(){
  const root=$('#map');
  root.replaceChildren();
  function svg(tag,attrs,parent=root,text){
    const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);
    if(text!=null)e.textContent=text;
    parent.append(e);return e;
  }
  const nodes=scenes().map((s,i)=>({s,i,rank:0,degree:0}));
  const ids=new Map(nodes.map(n=>[n.s.id,n]));
  for(const n of nodes){
    n.to=[...new Set([n.s.next,...n.s.choices.map(c=>c.target)].map(k=>ids.get(k)).filter(Boolean))];
    for(const target of n.to)target.degree++;
  }
  // Kahn layering. Break cycles for layout only, keeping every edge visible.
  const queue=nodes.filter(n=>!n.degree);
  const layers=[];
  while(queue.length||nodes.some(n=>!n.done)){
    const n=queue.shift()||nodes.find(n=>!n.done&&n.s.id===story.start)||nodes.find(n=>!n.done);
    n.done=true;
    (layers[n.rank]??=[]).push(n);
    for(const target of n.to){
      if(target.done)continue;
      target.rank=Math.max(target.rank,n.rank+1);
      if(!--target.degree)queue.push(target);
    }
  }
  const width=Math.max(root.clientWidth-32,Math.max(1,...layers.map(l=>l.length))*222);
  const canvas=svg('svg',{width,height:layers.length*134+40});
  const marker=svg('marker',{id:'arrow',markerWidth:8,markerHeight:8,refX:7,refY:4,orient:'auto'},canvas);
  svg('path',{d:'M0 0 L8 4 L0 8Z',fill:'#6898ae'},marker);
  for(const layer of layers)layer.forEach((n,i)=>{
    n.x=width/2+(i-(layer.length-1)/2)*222;n.y=24+n.rank*134;
  });
  for(const n of nodes)for(const t of n.to){
    const y=n.y+68;
    const d=t.y>n.y?'M'+n.x+' '+y+' C'+n.x+' '+(y+38)+' '+t.x+' '+(t.y-38)+' '+t.x+' '+(t.y-3):
      'M'+n.x+' '+y+' C'+(n.x+143)+' '+(y+72)+' '+(t.x+143)+' '+(t.y-60)+' '+t.x+' '+(t.y-2);
    svg('path',{d,stroke:'#527d93','stroke-width':1.6,fill:'none','marker-end':'url(#arrow)'},canvas);
  }
  for(const {s,i,x,y} of nodes){
    const ds=problems(i), start=s.id===story.start;
    const stroke=ds.some(error)?'#ff8093':ds.length?'#ffcc79':start?'#70ffed':s.ending?'#ffc365':'#436383';
    const g=svg('g',{transform:'translate('+x+' '+y+')',tabindex:0,role:'button'},canvas);
    svg('rect',{x:-94,width:188,height:68,rx:9,fill:'#101e34',stroke,'stroke-width':2},g);
    svg('title',{},g,[s.title,s.id,...ds.map(d=>d.code+' '+d.message)].join('\n'));
    svg('text',{y:27,fill:'white','text-anchor':'middle'},g,s.title.slice(0,12));
    svg('text',{y:49,fill:stroke,'text-anchor':'middle','font-size':12},g,(start?'开场 · ':s.ending?'结局 · ':'')+s.id.slice(0,19));
    g.onclick=()=>switchView('edit',i);g.onkeydown=e=>{if(e.key==='Enter')g.onclick()};
  }
}

raw.oninput=change;
async function save(){
  clearTimeout(timer);revision++;
  if(owner==='form'){
    if(new Set(vars.map(v=>v.name)).size!==vars.length)throw Error('变量名不能重复');
    if(!await inspect())throw Error('草稿已更新，请重试');
    if(syntaxError())throw Error('请先修复语法错误，再保存表单');
    if(/<!--|(?:^|\s)#(?!#)/m.test(state.raw_markdown)&&!confirm('表单将规范化剧本，移除源码注释。继续保存吗？'))throw Error('已取消保存');
  }
  const data=await request(owner==='form'?'/api/save-structured':'/api/save-raw',{...payload(),project_dir:state.project_dir});
  state.raw_markdown=data.raw_markdown;
  setDirty(false);apply(data);render();toast('已保存 story.md');
}
$('#save').onclick=()=>action(save);
document.addEventListener('keydown',e=>{
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){
    e.preventDefault();if(state&&!$('dialog[open]'))action(save);
  }
});
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=''}};
$('#build').onclick=()=>action(async()=>{
  if(dirty)await save();
  toast('正在编译影片…');
  const data=await request('/api/build',{project_dir:state.project_dir});
  video.pause();$('iframe').src=data.preview_url;
  $('#play b').textContent='试玩预览　·　缓存命中 '+data.cache_hits+' / '+data.total_scenes;
  $('#play').showModal();
});
$('#play').onclose=()=>$('iframe').src='about:blank';
$('#close').onclick=()=>$('#play').close();
$('#full').onclick=()=>$('iframe').requestFullscreen().catch(()=>toast('请使用新标签页打开'));
$('#export').onclick=()=>action(async()=>{
  if(dirty)await save();
  toast('正在编译并打包…');
  const response=await request('/api/export-zip?project_dir='+encodeURIComponent(state.project_dir));
  const a=el('a');
  a.download=response.headers.get('Content-Disposition').split('"')[1];
  a.href=URL.createObjectURL(await response.blob());a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),60000);toast('已生成 '+a.download);
});
function canLeave(){return !dirty||confirm('放弃未保存的修改并切换项目？')}
$('#projects').onchange=e=>{
  const path=e.target.value;e.target.value=state.project_dir;
  if(canLeave())action(async()=>load(await request('/api/project/open',{path})));
};
const dialog=$('#project');
for(const id of ['open','create','demo'])$('#'+id).onclick=()=>{
  if(!canLeave())return;
  $('form').reset();
  $('#titleField').hidden=id!=='create';
  $('h2').textContent=$('#'+id).textContent;
  dialog.showModal();
  $('form').onsubmit=e=>{
    e.preventDefault();dialog.close();
    action(async()=>{
      load(await request('/api/project/'+(id==='open'?'open':'create'),{
        path:$('#path').value,title:$('#title').value,with_demo:id==='demo'
      }));toast('项目已打开');
    },id==='demo'?'正在生成七场景演示，请稍候…':'正在打开项目…');
  };
};
$('#cancel').onclick=()=>dialog.close();
action(async()=>load(await request('/api/state')));
