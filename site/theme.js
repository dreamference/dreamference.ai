(function(){var r=document.documentElement,k="df-theme",s=null;try{s=localStorage.getItem(k)}catch(e){}
if(s)r.dataset.theme=s;
function cur(){return r.dataset.theme||(matchMedia("(prefers-color-scheme:dark)").matches?"dark":"light")}
function sync(){var b=document.querySelector(".theme");if(b)b.setAttribute("aria-pressed",cur()==="dark")}
document.addEventListener("DOMContentLoaded",sync);
document.addEventListener("click",function(e){if(!e.target.closest(".theme"))return;
var d=cur()==="dark"?"light":"dark";r.dataset.theme=d;try{localStorage.setItem(k,d)}catch(x){}sync()})})();
