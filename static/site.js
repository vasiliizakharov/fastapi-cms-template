// Theme toggle
(function(){
  const btn=document.getElementById('themeToggleBtn');
  function apply(t){document.body.classList.remove('light','dark');document.body.classList.add(t);
    if(btn)btn.textContent=t==='dark'?'☀':'🌙';
    try{localStorage.setItem('theme',t)}catch(e){}}
  let saved;try{saved=localStorage.getItem('theme')}catch(e){}
  apply(saved||'dark');
  if(btn)btn.addEventListener('click',()=>apply(document.body.classList.contains('dark')?'light':'dark'));
})();
// Mobile menu
(function(){
  const btn=document.getElementById('mobileMenuBtn'),list=document.getElementById('mainNavList');
  if(!btn||!list)return;
  btn.addEventListener('click',()=>{list.classList.toggle('open');btn.textContent=list.classList.contains('open')?'✕':'☰'});
  list.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{list.classList.remove('open');btn.textContent='☰'}));
})();
// Scroll-to-top
(function(){
  const btn=document.getElementById('scrollTopBtn');if(!btn)return;
  window.addEventListener('scroll',()=>btn.classList.toggle('visible',window.scrollY>400));
  btn.addEventListener('click',()=>window.scrollTo({top:0,behavior:'smooth'}));
})();
