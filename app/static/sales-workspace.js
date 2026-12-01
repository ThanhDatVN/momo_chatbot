"use strict";
// Shared navigation context contains record IDs only. Credentials stay in the existing session store.
window.SalesWorkspace = (() => {
  let access = null;
  const read = (key, fallback = null) => {
    try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
  };
  function select(workspace, selection) {
    localStorage.setItem("sales.workflow.context." + workspace, JSON.stringify(selection));
    localStorage.setItem("sales.consult.selection." + workspace, JSON.stringify(selection));
  }
  function context(workspace) {
    return read("sales.workflow.context." + workspace, read("sales.consult.selection." + workspace, {}));
  }
  function show(workspace, customer = "", conversation = "") {
    const target = document.getElementById("workspace-context");
    if (target) target.textContent = workspace
      ? workspace.name + (customer ? " · " + customer : "") + (conversation ? " · Ca đang xử lý" : "")
      : "Chưa chọn cửa hàng · Mở Dữ liệu để bắt đầu";
  }
  function navigation() {
    document.body.classList.toggle("workspace-tools-enabled", new URLSearchParams(location.search).get("tools") === "1");
    const today = location.pathname === "/sales-consult" && location.hash === "#today-desk";
    const current = location.pathname === "/sales-consult" ? (today ? "today" : "sales")
      : location.pathname === "/sales-care" ? "care" : "data";
    document.querySelectorAll("[data-workspace-nav]").forEach(link => {
      if (link.dataset.workspaceNav === current) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }
  async function loadAccess(workspace) {
    access = null;
    if (!workspace) { applyAccess(); return; }
    const response = await fetch('/api/sales/'+workspace.id+'/access/me', {headers:{Authorization:'Bearer '+workspace.token}});
    if (!response.ok) {
      const capabilities = await (await fetch('/api/workspace')).json();
      if (!capabilities.workspace_access_supported) {
        access = {managed:false,permissions:['read','sell','data_edit','data_review','export','access_admin','migrate'],principal:{name:null,role:'owner'}};
      } else {
        applyAccess();throw Error('Khóa truy cập đã hết hạn, bị thu hồi hoặc không hợp lệ. Nội dung đang soạn được giữ.');
      }
    } else access = await response.json();
    applyAccess();
    return access;
  }
  function applyAccess() {
    document.querySelectorAll('[data-permission]').forEach(container=>{
      if (access?.permissions.includes(container.dataset.permission)) return;
      for(const control of [container,...container.querySelectorAll('input,select,textarea,button')])
        if ('disabled' in control) control.disabled=true;
    });
    if (access?.managed) {
      for(const id of ['reviewer-name','care-actor']) {
        const field=document.getElementById(id);
        if(field){field.value=access.principal.name;field.readOnly=true;}
      }
    } else {
      for(const id of ['reviewer-name','care-actor']) {const field=document.getElementById(id);if(field)field.readOnly=false;}
    }
    let target=document.getElementById('access-identity');
    const context=document.getElementById('workspace-context');
    if(!target&&context){target=document.createElement('p');target.id='access-identity';target.className='access-identity';context.after(target);}
    if(target){target.replaceChildren();const roles={owner:'Chủ cửa hàng',manager:'Quản lý dữ liệu',reviewer:'Người duyệt',seller:'Nhân viên bán hàng',viewer:'Chỉ xem'};
      target.append(document.createTextNode(access?.managed?access.principal.name+' · '+roles[access.principal.role]+' · ':access?'Khóa dùng chung · ':'Chưa xác thực quyền · '));
      const link=document.createElement('a');link.href='/sales-access';link.textContent='Thành viên và khóa truy cập';target.append(link);
    }
  }
  window.addEventListener("hashchange", navigation);
  navigation();
  return {select, context, show, loadAccess, applyAccess, access:()=>access};
})();
