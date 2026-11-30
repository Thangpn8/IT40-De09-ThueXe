'use strict';
const $=s=>document.querySelector(s), content=$('#content'), modal=$('#modal');
let user=null, db=null, tab='overview', timeout;
const role={admin:'Quản trị',staff:'Nhân viên',viewer:'Chỉ xem'};
const statusName={booked:'Đã đặt',out:'Đang thuê',done:'Đã trả',cancelled:'Đã hủy',ready:'Khai thác',maintenance:'Bảo trì',inactive:'Ngừng hoạt động',overdue:'Quá hạn'};
const kinds={group:'Nhóm / cá nhân',company:'Tổ chức',other:'Khác'};
const esc=(v)=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const money=v=>new Intl.NumberFormat('vi-VN',{style:'currency',currency:'VND'}).format(v);
const fmt=s=>s?s.split('-').reverse().join('/'):'—';
const rid=i=>`PT-${String(i).padStart(4,'0')}`;
const tag=k=>`<span class="tag ${k}">${esc(statusName[k]||k)}</span>`;
const writer=()=>user.role!=='viewer';
function button(label,action,id='',primary=false){return `<button type="button" ${primary?'class="primary"':''} data-action="${action}" data-id="${id}">${esc(label)}</button>`;}
function nextDay(d){let n=new Date(d+'T00:00:00Z');n.setUTCDate(n.getUTCDate()+1);return n.toISOString().slice(0,10);}
function toast(msg){const t=$('#toast');t.textContent=msg;t.hidden=false;clearTimeout(timeout);timeout=setTimeout(()=>t.hidden=true,4000);}
async function api(path,data){
 const options=data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-CSRF':user?.csrf||''},body:JSON.stringify(data)};
 const response=await fetch('/api/'+path,options), out=await response.json();
 if(!response.ok){if(response.status===401&&user){showLogin();}throw Error(out.error||'Không tải được dữ liệu.');}return out;
}
function showLogin(){if(modal.open)modal.close();user=null;db=null;$('#app').hidden=true;$('#login').hidden=false;$('#login-form').reset();}
async function refresh(){db=await api('data');$('#today').textContent='Ngày '+fmt(db.today)+' · Giờ Việt Nam';render();}
async function openApp(){await refresh();$('#user').textContent=`${user.username} · ${role[user.role]}`;$('#login').hidden=true;$('#app').hidden=false;}
$('#login-form').addEventListener('submit',async e=>{e.preventDefault();const f=e.currentTarget,b=f.querySelector('button');b.disabled=true;$('#login-error').textContent='';try{user=await api('login',Object.fromEntries(new FormData(f)));tab='overview';await openApp();f.reset();}catch(err){$('#login-error').textContent=err.message;}finally{b.disabled=false;}});
$('#logout').onclick=async()=>{try{await api('logout',{});showLogin();}catch(e){toast(e.message);}};
$('.side nav').onclick=e=>{const t=e.target.closest('[data-tab]');if(t){tab=t.dataset.tab;render();}};
function heading(title,sub,action=''){return `<div class="page-head"><div><p class="eyebrow">VELO GO / VẬN HÀNH</p><h1>${title}</h1><p>${sub}</p></div>${action}</div>`;}
function table(cols,rows){return rows.length?`<div class="table-scroll" tabindex="0"><table><thead><tr>${cols.map(x=>`<th scope="col">${x}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`:'<p class="empty">Không có dữ liệu phù hợp.</p>';}
function rentalTable(rows){return table(['Phiếu','Phương tiện / Khách','Lịch thuê','Trạng thái','Tổng tiền','Chi tiết'],rows.map(r=>`<tr><td><strong>${rid(r.id)}</strong></td><td>${esc(r.vehicle)}<small>${esc(r.customer)}</small></td><td>${fmt(r.start)} → ${fmt(r.end)}</td><td>${tag(r.overdue?'overdue':r.status)}</td><td>${r.status==='cancelled'?'—':money(r.total)}</td><td>${button('Mở','detail',r.id)}</td></tr>`));}
function render(){
 document.querySelectorAll('[data-tab]').forEach(b=>{const active=b.dataset.tab===tab;b.classList.toggle('active',active);if(active)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});
 const make=writer()?button('+ Tạo phiếu','new-rental','',true):'';
 if(tab==='overview'){
  const booked=db.rentals.filter(r=>r.status==='booked').length,out=db.rentals.filter(r=>r.status==='out'),total=db.rentals.filter(r=>r.status==='done').reduce((s,r)=>s+r.total,0);
  const metrics=[['Đội xe',db.vehicles.length,'Tổng số phương tiện','ready'],['Đã đặt',booked,'Phiếu chưa giao','booked'],['Đang thuê',out.length,`${out.filter(r=>r.overdue).length} phiếu quá hạn`,'out'],['Giá trị đã quyết toán',money(total),'Tổng tiền phiếu đã trả','done']];
  content.innerHTML=`<div class="hero"><div><p class="eyebrow">TỔNG QUAN · ĐỘI XE VÀ LỊCH THUÊ</p><h1>Bảng điều hành</h1><p>Theo dõi các lượt đặt xe, bàn giao và trả xe.</p></div>${make}</div><section class="stats" aria-label="Chỉ số">${metrics.map(([label,n,h,k])=>`<article class="metric"><span class="tag ${k}">${label}</span><strong>${n}</strong><small>${h}</small></article>`).join('')}</section><section class="panel"><div class="panel-head"><h2>Phiếu tạo gần đây</h2><div class="actions">${button('Làm mới','refresh')}${button('Xem tất cả','all')}</div></div>${rentalTable(db.rentals.slice(0,5))}</section>`;
 }else if(tab==='rentals'){
  content.innerHTML=heading('Phiếu thuê','Đặt lịch, bàn giao, nhận trả và in phiếu.',make)+`<section class="panel"><div class="tools"><input id="q" type="search" aria-label="Tìm phiếu" placeholder="Tìm mã phiếu, tên xe, khách hàng…"><select id="filter" aria-label="Trạng thái"><option value="">Tất cả trạng thái</option>${['booked','out','overdue','done','cancelled'].map(k=>`<option value="${k}">${statusName[k]}</option>`).join('')}</select>${button('Làm mới','refresh')}</div><div id="list"></div></section>`;
  const draw=()=>{const q=$('#q').value.trim().toLowerCase(),f=$('#filter').value;$('#list').innerHTML=rentalTable(db.rentals.filter(r=>(!f||(f==='overdue'?r.overdue:r.status===f))&&`${rid(r.id)} ${r.vehicle} ${r.customer} ${r.vehicle_code} ${r.customer_code}`.toLowerCase().includes(q)));};$('#q').oninput=draw;$('#filter').onchange=draw;draw();
 }else if(tab==='vehicles'){
  content.innerHTML=heading('Đội xe','Quản lý phương tiện, đơn giá và tình trạng khai thác.',user.role==='admin'?button('+ Thêm xe','vehicle','',true):'')+`<section class="vehicle-grid">${db.vehicles.map(v=>`<article class="vehicle"><div class="vehicle-code"><span class="tag">${esc(v.code)}</span>${tag(db.rentals.some(r=>r.vid===v.id&&r.status==='out')?'out':v.state)}</div><h2>${esc(v.name)}</h2><small>${esc(v.kind)}</small><p><strong>${money(v.rate)}</strong> / ngày</p><div class="actions">${user.role==='admin'?button('Sửa','vehicle',v.id):''}${writer()&&v.state==='ready'?button('Chọn xe','new-rental',v.id):''}</div></article>`).join('')||'<p class="empty">Chưa có phương tiện.</p>'}</section>`;
 }else{
  content.innerHTML=heading('Khách hàng','Quản lý hồ sơ sử dụng cho phiếu thuê.',writer()?button('+ Thêm khách','customer','',true):'')+`<section class="panel"><div class="tools"><input id="q" type="search" aria-label="Tìm khách hàng" placeholder="Tìm theo mã hoặc tên…"></div><div id="list"></div></section>`;
  const draw=()=>{$('#list').innerHTML=table(['Mã','Tên hiển thị','Loại','Số phiếu','Thao tác'],db.customers.filter(k=>`${k.code} ${k.name}`.toLowerCase().includes($('#q').value.trim().toLowerCase())).map(k=>`<tr><td>${esc(k.code)}</td><td>${esc(k.name)}</td><td>${esc(kinds[k.kind])}</td><td>${db.rentals.filter(r=>r.cid===k.id).length}</td><td>${writer()?button('Sửa','customer',k.id):'—'}</td></tr>`));};$('#q').oninput=draw;draw();
 }
}
function openModal(title,html){$('#modal-title').textContent=title;$('#modal-body').innerHTML=html;if(!modal.open)modal.showModal();}
$('#close').onclick=()=>modal.close();
function form(title,fields,label,save,after){
 openModal(title,`<form id="edit">${fields}<p class="error" role="alert"></p><button class="primary">${label}</button></form>`);
 const f=$('#edit'); f.onsubmit=async e=>{e.preventDefault();const b=f.querySelector('button'),error=f.querySelector('.error');b.disabled=true;error.textContent='';let result;
 try{result=await save(Object.fromEntries(new FormData(f)));}catch(err){error.textContent=err.message;b.disabled=false;return;}
 modal.close();toast('Đã lưu thay đổi.');try{await refresh();if(after)after(result);}catch(err){toast('Đã lưu nhưng chưa thể làm mới: '+err.message);}};
}
const input=(label,name,value,attrs='')=>`<label>${label}<input name="${name}" value="${esc(value)}" ${attrs} required></label>`;
const select=(label,name,items,value)=>`<label>${label}<select name="${name}" required>${items.map(([k,v])=>`<option value="${esc(k)}" ${String(k)===String(value)?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`;
function editEntity(type,i){
 const isV=type==='vehicle',key=isV?'vehicles':'customers',r=db[key].find(x=>x.id===i)||{};
 const fields=input('Mã','code',r.code,'maxlength="20"')+input(isV?'Tên xe':'Tên hiển thị','name',r.name,'maxlength="80"')+(isV?select('Loại xe','kind',[['Ô tô','Ô tô'],['Xe máy','Xe máy']],r.kind)+input('Đơn giá/ngày (VND)','rate',r.rate,'type="number" min="1" max="100000000"')+select('Tình trạng','state',['ready','maintenance','inactive'].map(k=>[k,statusName[k]]),r.state):select('Loại khách','kind',Object.entries(kinds),r.kind));
 form(`${i?'Sửa':'Thêm'} ${isV?'phương tiện':'khách hàng'}`,fields,'Lưu',o=>api(key+(i?'/'+i:''),isV?{...o,rate:Number(o.rate)}:o));
}
function newRental(i){
 const available=db.vehicles.filter(v=>v.state==='ready');
 if(!available.length||!db.customers.length){openModal('Chưa thể tạo phiếu','<p>Cần ít nhất một khách hàng và một xe đang khai thác.</p>');return;}
 form('Tạo phiếu thuê',select('Phương tiện','vid',available.map(v=>[v.id,`${v.code} · ${v.name} · ${money(v.rate)}/ngày`]),i)+select('Khách hàng','cid',db.customers.map(k=>[k.id,`${k.code} · ${k.name}`]))+`<div class="two">${input('Ngày nhận','start',db.today,`type="date" min="${db.today}"`)}${input('Ngày trả','end',nextDay(db.today),'type="date"')}</div>`+input('Tiền cọc (VND)','deposit',0,'type="number" min="0" max="100000000"')+'<p id="estimate" class="muted"></p>','Tạo phiếu',o=>api('rentals',{...o,vid:Number(o.vid),cid:Number(o.cid),deposit:Number(o.deposit)}),r=>detail(r.id));
 const f=$('#edit'), update=()=>{const data=new FormData(f),n=(Date.parse(data.get('end'))-Date.parse(data.get('start')))/86400000,v=available.find(a=>a.id===+data.get('vid'));$('#estimate').textContent=n>0&&v?`Tạm tính: ${n} ngày × ${money(v.rate)} = ${money(n*v.rate)} (chưa trừ cọc).`:'Ngày trả phải sau ngày nhận.';};f.oninput=update;update();
}
function details(r){
 const common=[['Phương tiện',`${r.vehicle_code} · ${r.vehicle}`],['Khách thuê',`${r.customer_code} · ${r.customer}`],['Nhận / trả dự kiến',`${fmt(r.start)} → ${fmt(r.end)}`],['Trạng thái',statusName[r.overdue?'overdue':r.status]],['Bàn giao thực tế',fmt(r.handed)],['Trả thực tế',fmt(r.returned)],['Số ngày / đơn giá',`${r.days} / ${money(r.rate)}`],['Tiền thuê cơ bản',money(r.base)],['Tiền cọc ghi trên phiếu',money(r.deposit)],['Phí trễ / Phí khác',`${money(r.late)} / ${money(r.extra)}`],['Người lập',r.operator]];
 if(r.status==='done')common.push(['Tổng quyết toán',money(r.total)],['Còn thu',money(r.due)],['Hoàn cọc',money(r.refund)]);else if(r.status!=='cancelled')common.push(['Tạm tính còn thu',money(r.due)]);
 return `<div class="detail">${common.map(([k,v])=>`<div><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join('')}</div>`;
}
function detail(i){const r=db.rentals.find(x=>x.id===i);if(!r)return;let actions=button('In phiếu','print',i);if(writer()&&r.status==='booked'){if(r.start<=db.today&&db.today<r.end)actions+=button('Giao xe','handover',i,true);actions+=button('Hủy phiếu','cancel',i);}if(writer()&&r.status==='out')actions+=button('Nhận trả xe','return',i,true);openModal('Phiếu '+rid(i),details(r)+`<div class="actions">${actions}</div>`);}
function print(i){const r=db.rentals.find(x=>x.id===i);if(!r)return;modal.close();$('#printout').innerHTML=`<p class="eyebrow">VELOGO · BIỂU MẪU NGHIỆP VỤ DEMO</p><h1>${r.status==='done'?'Phiếu trả xe / quyết toán':'Phiếu thuê phương tiện'}</h1><p>${rid(i)} · In ngày ${fmt(db.today)}</p>${details(r)}<div class="signature"><p>Đại diện bên thuê<br><small>(Ký, ghi rõ họ tên)</small></p><p>Nhân viên xử lý<br><small>(Ký, ghi rõ họ tên)</small></p></div>`;document.body.classList.add('printing');window.print();}
window.addEventListener('afterprint',()=>document.body.classList.remove('printing'));
async function actions(e){const b=e.target.closest('[data-action]');if(!b)return;const i=Number(b.dataset.id),a=b.dataset.action;if(a==='all'){tab='rentals';render();}else if(a==='refresh'){try{await refresh();toast('Đã cập nhật dữ liệu.');}catch(err){toast(err.message);}}else if(a==='new-rental')newRental(i);else if(['vehicle','customer'].includes(a))editEntity(a,i);else if(a==='detail')detail(i);else if(a==='print')print(i);else if(['handover','return','cancel'].includes(a)){const labels={handover:'Xác nhận bàn giao',return:'Xác nhận trả xe',cancel:'Xác nhận hủy phiếu'};form(labels[a]+' · '+rid(i),a==='return'?input('Phí phát sinh ngoài phí trễ (VND)','extra',0,'type="number" min="0" max="100000000"'):`<p>${a==='cancel'?'Hủy sẽ giải phóng lịch đặt xe; ứng dụng không xử lý giao dịch hoàn cọc.':'Xác nhận đã kiểm tra và bàn giao xe cho khách.'}</p>`,labels[a],o=>api(`rentals/${i}/${a}`,a==='return'?{extra:Number(o.extra)}:{}),()=>detail(i));}}
content.addEventListener('click',actions);$('#modal-body').addEventListener('click',actions);
(async()=>{try{user=await api('me');await openApp();}catch{showLogin();}})();
