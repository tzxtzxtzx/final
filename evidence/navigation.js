(()=>{
const nav=document.createElement('div')
nav.style.cssText='display:flex;flex-wrap:wrap;gap:6px;padding-bottom:16px;border-bottom:1px solid #cedcdb;margin-bottom:18px'
const links=[['index','审计首页'],['audit','版本归属'],['review15','测试变化'],['field','真实补丁'],['scope','范围与断言'],['coverage','用例替代'],['independence','预期核查'],['transfer','划分反例'],['finite','同分实验'],['../thesis/defense','开题答辩']]
const here=location.pathname.split('/').pop().replace('.html','')
for(const [page,name] of links){
 const a=document.createElement('a');a.textContent=name;a.href=page+'.html';a.dataset.page=page
 a.style.cssText='font:500 14px/1.5 system-ui;padding:7px 12px;border-radius:7px;text-decoration:none;color:#135653;background:#e2efeb'
 if(page===here){a.setAttribute('aria-current','page');a.style.background='#124b49';a.style.color='#fff'}
 nav.append(a)
}
document.body.prepend(nav)
window.auditContext=t=>{
 const key=t&&/^[\w.-]+__[-\w.]+-\d+$/.test(t)?t:''
 nav.firstChild.href='index.html'+(key?'?task='+encodeURIComponent(key):'')
 nav.firstChild.textContent=key?'同题索引 · '+key.split('-').pop():'审计首页'
}
if(here==='audit')window.auditContext(task.value)
if(here==='field')window.auditContext(task)
if(here==='review15')window.auditContext(document.querySelector('article h2')?.textContent)
const t=new URLSearchParams(location.search).get('task')
if(!t||!/^[-\w.]+__[-\w.]+-\d+$/.test(t))return
if(here==='audit'&&Object.hasOwn(archive,t))demo(t)
if(here==='review15'){
 document.querySelector('#find').value=t
 switchTo(new URLSearchParams(location.search).get('view')==='runs'?'runs':'traces')
}
if(here==='field'){
 document.querySelector('#kind').value=''
 document.querySelector('#search').value=t+'|'
 filter()
}

})()
