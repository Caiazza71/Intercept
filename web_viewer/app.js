const canvas = document.querySelector("#scene");
const gl = canvas.getContext("webgl");
const status = document.querySelector("#status");
const details = document.querySelector("#details");
const eventsNode = document.querySelector("#events");
let state = null, events = [], yaw = .72, pitch = -.52, distance = 1500, drag = null;

const vertex = `attribute vec3 p; attribute vec3 c; uniform mat4 m; varying vec3 v; void main(){gl_Position=m*vec4(p,1.);gl_PointSize=12.;v=c;}`;
const fragment = `precision mediump float; varying vec3 v; void main(){gl_FragColor=vec4(v,1.);}`;
function shader(type, text) { const s=gl.createShader(type); gl.shaderSource(s,text); gl.compileShader(s); return s; }
const program=gl.createProgram(); gl.attachShader(program,shader(gl.VERTEX_SHADER,vertex)); gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fragment)); gl.linkProgram(program);
const pLoc=gl.getAttribLocation(program,"p"), cLoc=gl.getAttribLocation(program,"c"), mLoc=gl.getUniformLocation(program,"m");
function resize(){ canvas.width=canvas.clientWidth*devicePixelRatio; canvas.height=canvas.clientHeight*devicePixelRatio; gl.viewport(0,0,canvas.width,canvas.height); }
function matrix(){ const a=Math.cos(yaw), b=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch), s=1/distance;
  return new Float32Array([a*s,b*sp*s,b*cp*s,0, -b*s,a*sp*s,a*cp*s,0, 0,-cp*s,sp*s,0, 0,0,0,1]); }
function render(){
  resize(); gl.clearColor(.043,.11,.145,1); gl.clear(gl.COLOR_BUFFER_BIT); if(!state)return;
  const data=[], color=[]; for(let n=-500;n<=1000;n+=50){ data.push(n,0,0,n,1000,0,0,n,0,1000,n,0); for(let i=0;i<4;i++)color.push(.14,.28,.32); }
  const add=(v,c)=>{data.push(...v);color.push(...c);}; add(state.pursuer_position_m,[.95,.74,.29]); add(state.target_position_m,[.89,.34,.27]);
  const buffer=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,buffer); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.STATIC_DRAW);
  gl.useProgram(program); gl.uniformMatrix4fv(mLoc,false,matrix()); gl.enableVertexAttribArray(pLoc); gl.vertexAttribPointer(pLoc,3,gl.FLOAT,false,0,0);
  const cb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,cb);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(color),gl.STATIC_DRAW);gl.enableVertexAttribArray(cLoc);gl.vertexAttribPointer(cLoc,3,gl.FLOAT,false,0,0);
  gl.drawArrays(gl.LINES,0,data.length/3-2);gl.drawArrays(gl.POINTS,data.length/3-2,2);
}
async function poll(){
 try { [state,events]=await Promise.all([fetch("/api/state").then(r=>r.json()),fetch("/api/events").then(r=>r.json())]);
  status.textContent=`seq ${state.sequence} · t ${state.time_s.toFixed(2)} s · ${state.status}`;
  details.textContent=`Pursuer: ${state.pursuer_position_m.map(x=>x.toFixed(1)).join(", ")}\nTarget: ${state.target_position_m.map(x=>x.toFixed(1)).join(", ")}`;
  eventsNode.textContent=events.length?events.map(e=>e.event).join("\n"):"None"; render();
 } catch(e){status.textContent="Host unavailable";} finally {setTimeout(poll,100);}
}
canvas.addEventListener("pointerdown",e=>{drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId);});
canvas.addEventListener("pointermove",e=>{if(!drag)return;yaw+=(e.clientX-drag[0])*.008;pitch=Math.max(-1.25,Math.min(1.25,pitch+(e.clientY-drag[1])*.008));drag=[e.clientX,e.clientY];render();});
canvas.addEventListener("pointerup",()=>drag=null);canvas.addEventListener("wheel",e=>{distance=Math.max(100,Math.min(10000,distance*(e.deltaY>0?1.15:.87)));render();});
poll();
