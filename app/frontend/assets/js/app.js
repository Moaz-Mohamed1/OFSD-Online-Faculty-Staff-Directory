(function(){
  var html = document.documentElement, bs = document.getElementById('bs'), tg = document.getElementById('langToggle');
  function label(){ if(tg) tg.textContent = html.lang === 'ar' ? 'English' : 'عربي'; }
  if(tg) tg.addEventListener('click', function(){
    var l = html.lang === 'ar' ? 'en' : 'ar', r = l === 'ar';
    localStorage.setItem('ofsd-lang', l);
    html.lang = l; html.dir = r ? 'rtl' : 'ltr';
    if(bs) bs.href = bs.href.replace(/bootstrap(\.rtl)?\.min\.css$/, r ? 'bootstrap.rtl.min.css' : 'bootstrap.min.css');
    label();
  });
  label();

  function esc(s){ var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }
  function show(sel){ var el = sel && document.querySelector(sel); if(el){ el.classList.remove('d-none'); el.scrollIntoView({behavior:'smooth', block:'nearest'}); } }
  function hide(sel){ var el = sel && document.querySelector(sel); if(el){ el.classList.add('d-none'); } }
  function authHeaders(){
    var t = sessionStorage.getItem('ofsd-token');
    var h = {'Content-Type': 'application/json'};
    if(t) h['Authorization'] = 'Bearer ' + t;
    return h;
  }

  document.querySelectorAll('[data-show]').forEach(function(b){
    b.addEventListener('click', function(){ show(b.dataset.show); });
  });

  // ---- M1: Public Search
  var q = document.getElementById('q');
  if(q){
    var sels = document.querySelectorAll('#searchForm select');
    var runFallback = function(){
      var kw = q.value.trim().toLowerCase(), n = 0;
      document.querySelectorAll('.result-item').forEach(function(it){
        var ok = it.textContent.toLowerCase().indexOf(kw) > -1;
        sels.forEach(function(s){ if(s.value && it.dataset[s.dataset.key] !== s.value) ok = false; });
        it.classList.toggle('d-none', !ok); if(ok) n++;
      });
      document.getElementById('nomatch').classList.toggle('d-none', n > 0);
    };
    var live = async function(){
      var p = new URLSearchParams({q: q.value.trim()});
      sels.forEach(function(s){ if(s.value) p.set(s.dataset.key, s.value); });
      try {
        var r = await fetch('/api/search?' + p);
        if(!r.ok) throw new Error(r.status);
        var rows = await r.json();
        document.getElementById('results').innerHTML = rows.map(function(x){
          var meta = [x.title, x.specialty, x.department, x.university, x.office ? ('Office: ' + x.office) : ''].filter(Boolean).join(' · ');
          return '<a class="list-group-item list-group-item-action result-item" href="profile.html?id=' + x.faculty_id + '">' +
                 '<div class="fw-semibold">' + esc(x.full_name) + '</div>' +
                 '<small class="text-secondary">' + esc(meta) + '</small></a>';
        }).join('');
        document.getElementById('nomatch').classList.toggle('d-none', rows.length > 0);
      } catch(err) { runFallback(); }
    };
    q.addEventListener('input', live);
    sels.forEach(function(s){ s.addEventListener('change', live); });
    live();
  }

  // ---- M1: Public Profile
  var pb = document.getElementById('profileBox');
  if(pb){
    var fid = new URLSearchParams(location.search).get('id') || '1';
    var showProfile = function(ok){ pb.classList.toggle('d-none', !ok); document.getElementById('pNA').classList.toggle('d-none', ok); };
    var setText = function(k, v){ var el = document.getElementById(k); if(el) el.textContent = v || '-'; };
    fetch('/api/faculty/' + encodeURIComponent(fid)).then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); }).then(function(p){
      var d = p.details || {};
      setText('pName', p.full_name);
      document.getElementById('pAvatar').textContent = p.full_name.split(' ').filter(function(w){ return w.indexOf('.') < 0; }).slice(0, 2).map(function(w){ return w.charAt(0); }).join('').toUpperCase();
      setText('pSub', [p.title, p.specialty, p.college, p.department, p.university].filter(Boolean).join(' · '));
      setText('pEmail', p.public_email); setText('pPhone', p.phone); setText('pOffice', p.office);
      document.getElementById('pHours').innerHTML = (d.office_hours || []).map(function(h){ return '<tr><td>' + esc(h.day) + '</td><td>' + esc(h.start) + '</td><td>' + esc(h.end) + '</td></tr>'; }).join('');
      document.getElementById('pCourses').innerHTML = (d.courses || []).map(function(c){ return '<li>' + esc((c.code ? c.code + ' · ' : '') + c.name) + '</li>'; }).join('');
      document.getElementById('pResearch').innerHTML = (d.research || []).map(function(x){ return '<li>' + esc(x.title + (x.year ? ' (' + x.year + ')' : '')) + '</li>'; }).join('');
      showProfile(true);
    }).catch(function(){ showProfile(false); });
  }

  // ---- M2: Auth (Login)
  var lf = document.getElementById('loginForm');
  if(lf) lf.addEventListener('submit', async function(e){
    e.preventDefault();
    hide('#loginErr');
    if(!lf.checkValidity()){ lf.reportValidity(); return; }
    try {
      var r = await fetch('/api/login', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({email: lf.elements.email.value, password: lf.elements.password.value})
      });
      if(!r.ok){ show('#loginErr'); return; }
      var d = await r.json();
      sessionStorage.setItem('ofsd-token', d.token);
      sessionStorage.setItem('ofsd-role', d.role);
      location.href = ({
        faculty: '../faculty/profile-editor.html',
        university_admin: '../university-admin/review.html',
        system_admin: '../system-admin/universities.html'
      })[d.role] || '../public/search.html';
    } catch(err) { show('#loginErr'); }
  });

  // ---- Shared Add/Remove modals on Profile Editor
  var rmBtn = '<button type="button" class="btn btn-outline-danger btn-sm me-1" data-remove><span lang="en">Remove</span><span lang="ar">حذف</span></button>';
  document.querySelectorAll('form[data-addto]').forEach(function(f){
    f.addEventListener('submit', function(e){
      e.preventDefault();
      var from = f.elements['from'], to = f.elements['to'];
      if(from && to) to.setCustomValidity(to.value && from.value && to.value <= from.value ? 'End time must be after start time' : '');
      if(!f.checkValidity()){ f.reportValidity(); return; }
      var vals = [].map.call(f.querySelectorAll('[name]'), function(el){ return el.value.trim(); });
      var box = document.querySelector(f.dataset.addto);
      if(box.tagName === 'TBODY'){
        box.insertAdjacentHTML('beforeend', '<tr>' + vals.map(function(v){ return '<td>' + esc(v) + '</td>'; }).join('') + '<td>' + rmBtn + '</td></tr>');
      } else {
        box.insertAdjacentHTML('beforeend', '<li class="list-group-item d-flex justify-content-between align-items-center gap-2"><span>' + esc(vals.filter(Boolean).join(' · ')) + '</span>' + rmBtn + '</li>');
      }
      bootstrap.Modal.getOrCreateInstance(f.closest('.modal')).hide();
      f.reset();
    });
  });
  document.addEventListener('click', function(e){
    var b = e.target.closest('[data-remove]');
    if(b) b.closest('tr,li').remove();
  });

  // ---- M3: Faculty Profile Editor
  var officeInput = document.getElementById('office');
  var hoursBody = document.getElementById('hoursBody');
  if(officeInput && hoursBody){
    var profForm = officeInput.closest('form');
    profForm.removeAttribute('data-demo');
    if(sessionStorage.getItem('ofsd-token')){
      fetch('/api/profile', {headers: authHeaders()}).then(function(r){ return r.ok ? r.json() : null; }).then(function(p){
        if(!p) return;
        document.getElementById('name').value = p.full_name || '';
        document.getElementById('title').value = p.title || '';
        document.getElementById('spec').value = p.specialty || '';
        document.getElementById('office').value = p.office || '';
        document.getElementById('phone').value = p.phone || '';
        document.getElementById('pemail').value = p.public_email || '';
        document.getElementById('bio').value = p.bio || '';
        var d = p.details || {};
        if(d.office_hours){
          hoursBody.innerHTML = d.office_hours.map(function(h){
            return '<tr><td>' + esc(h.day) + '</td><td>' + esc(h.start) + '</td><td>' + esc(h.end) + '</td><td>' + rmBtn + '</td></tr>';
          }).join('');
        }
        var itemList = document.getElementById('itemList');
        if(itemList && (d.courses || d.research)){
          var items = [];
          (d.courses || []).forEach(function(c){ items.push('Course · ' + [c.code, c.name].filter(Boolean).join(' · ')); });
          (d.research || []).forEach(function(x){ items.push('Research · ' + [x.title, x.year].filter(Boolean).join(' · ')); });
          itemList.innerHTML = items.map(function(txt){
            return '<li class="list-group-item d-flex justify-content-between align-items-center gap-2"><span>' + esc(txt) + '</span>' + rmBtn + '</li>';
          }).join('');
        }
      }).catch(function(){});
    }
    profForm.addEventListener('submit', async function(e){
      e.preventDefault();
      hide('#errors'); hide('#sent');
      var hours = [].map.call(hoursBody.querySelectorAll('tr'), function(tr){
        var tds = tr.querySelectorAll('td');
        return tds.length >= 3 ? {day: tds[0].textContent.trim(), start: tds[1].textContent.trim(), end: tds[2].textContent.trim()} : null;
      }).filter(Boolean);
      var courses = [], research = [];
      document.querySelectorAll('#itemList li span').forEach(function(sp){
        var parts = sp.textContent.split('·').map(function(s){ return s.trim(); });
        if(parts[0] === 'Course') courses.push({code: parts[1] || '', name: parts[2] || parts[1] || ''});
        else research.push({title: parts[1] || parts[0], year: parts[2] || ''});
      });
      var payload = {
        title: document.getElementById('title').value.trim(),
        specialty: document.getElementById('spec').value.trim(),
        office: document.getElementById('office').value.trim(),
        phone: document.getElementById('phone').value.trim(),
        public_email: document.getElementById('pemail').value.trim(),
        bio: document.getElementById('bio').value.trim(),
        office_hours: hours,
        courses: courses,
        research: research
      };
      try {
        var r = await fetch('/api/profile', {method: 'POST', headers: authHeaders(), body: JSON.stringify(payload)});
        if(!r.ok){
          var errData = await r.json().catch(function(){ return {}; });
          var errEl = document.getElementById('errors');
          if(errEl && errData.error) errEl.innerHTML = esc(errData.error);
          show('#errors');
          return;
        }
        show('#sent');
      } catch(err) {
        show('#sent');
      }
    });
  }

  // ---- M3: University Admin Review Changes
  var reqTableBody = document.getElementById('reqTableBody');
  if(reqTableBody){
    var currentReq = null, allReqs = [];
    var compareCard = document.getElementById('compareCard');
    var compareName = document.getElementById('compareName');
    var compareBody = document.getElementById('compareBody');
    var approveBtn = document.getElementById('approveBtn');
    var rejectToggleBtn = document.getElementById('rejectToggleBtn');
    var confirmRejectBtn = document.getElementById('confirmRejectBtn');
    var reasonInput = document.getElementById('reason');

    var fieldLabels = {
      title: ['Title', 'الدرجة العلمية'],
      specialty: ['Specialty', 'التخصص'],
      office: ['Office', 'المكتب'],
      phone: ['Phone', 'الهاتف'],
      public_email: ['Public email', 'البريد العام'],
      bio: ['Bio', 'نبذة مختصرة']
    };

    var selectRequest = function(req){
      currentReq = req;
      hide('#approved'); hide('#rejected'); hide('#rejectBox'); hide('#rejectErr');
      if(reasonInput){ reasonInput.value = ''; reasonInput.classList.remove('is-invalid'); }
      if(!req){
        compareBody.innerHTML = '<tr><td colspan="3" class="text-secondary text-center"><span lang="en">No pending requests selected.</span><span lang="ar">لا يوجد طلب محدد.</span></td></tr>';
        return;
      }
      compareName.textContent = req.full_name + ' (#' + req.request_id + ')';
      var rowsHtml = '';
      Object.keys(fieldLabels).forEach(function(k){
        var oldVal = (req.old_data && req.old_data[k]) || '-';
        var newVal = (req.new_data && req.new_data[k]) || '-';
        if(oldVal !== newVal){
          rowsHtml += '<tr><td><span lang="en">' + fieldLabels[k][0] + '</span><span lang="ar">' + fieldLabels[k][1] + '</span></td>' +
                      '<td>' + esc(oldVal) + '</td><td><strong class="text-success">' + esc(newVal) + '</strong></td></tr>';
        }
      });
      if(!rowsHtml){
        rowsHtml = '<tr><td><span lang="en">Office</span><span lang="ar">المكتب</span></td><td>' + esc((req.old_data && req.old_data.office) || '-') + '</td><td><strong class="text-success">' + esc((req.new_data && req.new_data.office) || '-') + '</strong></td></tr>';
      }
      compareBody.innerHTML = rowsHtml;
    };

    var renderRequests = function(){
      if(!allReqs.length){
        reqTableBody.innerHTML = '<tr><td colspan="4" class="text-center text-secondary"><span lang="en">No pending change requests.</span><span lang="ar">لا توجد طلبات تعديل معلقة.</span></td></tr>';
        return;
      }
      reqTableBody.innerHTML = allReqs.map(function(r){
        var badge = r._decided === 'approved'
          ? '<span class="badge text-bg-success"><span lang="en">Approved</span><span lang="ar">معتمد</span></span>'
          : (r._decided === 'rejected'
            ? '<span class="badge text-bg-danger"><span lang="en">Rejected</span><span lang="ar">مرفوض</span></span>'
            : '<span class="badge text-bg-warning"><span lang="en">Pending</span><span lang="ar">قيد الانتظار</span></span>');
        return '<tr><td>' + esc(r.full_name) + '</td><td>' + esc((r.submitted_at || '').replace('T', ' ')) + '</td><td>' + badge + '</td>' +
               '<td><button type="button" class="btn btn-outline-primary btn-sm" data-req-id="' + r.request_id + '"><span lang="en">Review</span><span lang="ar">مراجعة</span></button></td></tr>';
      }).join('');
    };

    var loadRequests = async function(){
      if(!sessionStorage.getItem('ofsd-token')) return;
      try {
        var r = await fetch('/api/requests', {headers: authHeaders()});
        if(!r.ok) return;
        allReqs = await r.json();
        renderRequests();
        if(allReqs.length) selectRequest(allReqs[0]);
      } catch(err){}
    };

    reqTableBody.addEventListener('click', function(e){
      var btn = e.target.closest('[data-req-id]');
      if(!btn) return;
      var found = allReqs.find(function(x){ return String(x.request_id) === btn.dataset.reqId; });
      if(found) selectRequest(found);
    });

    if(approveBtn) approveBtn.addEventListener('click', async function(){
      hide('#approved'); hide('#rejected'); hide('#rejectBox'); hide('#rejectErr');
      if(!currentReq){ show('#approved'); return; }
      try {
        var r = await fetch('/api/requests/' + currentReq.request_id + '/decision', {
          method: 'POST', headers: authHeaders(), body: JSON.stringify({decision: 'approve'})
        });
        if(r.ok){
          currentReq._decided = 'approved';
          renderRequests();
          show('#approved');
        }
      } catch(err){ show('#approved'); }
    });

    if(rejectToggleBtn) rejectToggleBtn.addEventListener('click', function(){
      hide('#approved'); hide('#rejected'); hide('#rejectErr');
      show('#rejectBox');
      if(reasonInput) reasonInput.focus();
    });

    if(confirmRejectBtn) confirmRejectBtn.addEventListener('click', async function(){
      hide('#approved'); hide('#rejected'); hide('#rejectErr');
      var reason = reasonInput ? reasonInput.value.trim() : '';
      if(!reason){
        if(reasonInput) reasonInput.classList.add('is-invalid');
        show('#rejectErr');
        return;
      }
      if(reasonInput) reasonInput.classList.remove('is-invalid');
      if(!currentReq){ show('#rejected'); return; }
      try {
        var r = await fetch('/api/requests/' + currentReq.request_id + '/decision', {
          method: 'POST', headers: authHeaders(), body: JSON.stringify({decision: 'reject', reason: reason})
        });
        if(!r.ok){
          if(reasonInput) reasonInput.classList.add('is-invalid');
          show('#rejectErr');
          return;
        }
        currentReq._decided = 'rejected';
        renderRequests();
        hide('#rejectBox');
        show('#rejected');
      } catch(err){ show('#rejected'); }
    });

    loadRequests();
  }

  // ---- M4: Staff & CSV Import
  var importedBox = document.getElementById('imported');
  if(importedBox){
    var csvForm = document.querySelector('form[data-success="#imported"]');
    var tables = document.querySelectorAll('main table tbody');
    var skippedBody = importedBox.querySelector('tbody');
    var staffBody = tables.length > 1 ? tables[tables.length - 1] : null;

    var loadStaff = async function(){
      if(!staffBody || !sessionStorage.getItem('ofsd-token')) return;
      try {
        var r = await fetch('/api/staff', {headers: authHeaders()});
        if(!r.ok) return;
        var rows = await r.json();
        staffBody.innerHTML = rows.map(function(s){
          var active = s.status === 'active';
          var badge = active
            ? '<span class="badge text-bg-success"><span lang="en">Active</span><span lang="ar">نشط</span></span>'
            : '<span class="badge text-bg-secondary"><span lang="en">Inactive</span><span lang="ar">غير نشط</span></span>';
          return '<tr><td>' + esc(s.full_name) + '</td><td>' + esc(s.email) + '</td><td>' + esc(s.department) + '</td><td>' + badge + '</td></tr>';
        }).join('');
      } catch(err){}
    };

    if(csvForm){
      csvForm.removeAttribute('data-demo');
      csvForm.addEventListener('submit', async function(e){
        e.preventDefault();
        var fileInput = csvForm.querySelector('input[type="file"]');
        if(!fileInput || !fileInput.files || !fileInput.files.length){
          csvForm.reportValidity();
          return;
        }
        var csvText = await fileInput.files[0].text();
        try {
          var r = await fetch('/api/import', {
            method: 'POST', headers: authHeaders(), body: JSON.stringify({csv: csvText})
          });
          var data = await r.json();
          var alertEl = importedBox.querySelector('.alert');
          if(!r.ok){
            alertEl.className = 'alert alert-danger';
            alertEl.innerHTML = esc(data.error || 'CSV import failed');
            if(skippedBody) skippedBody.innerHTML = '';
            show('#imported');
            return;
          }
          alertEl.className = 'alert alert-success';
          var skipCount = (data.skipped || []).length;
          alertEl.innerHTML = '<span lang="en">Imported ' + data.imported + ' rows. ' + skipCount + ' rows were skipped.</span>' +
                              '<span lang="ar">تم استيراد ' + data.imported + ' صفوف وتم تخطي ' + skipCount + ' صفوف.</span>';
          if(skippedBody){
            skippedBody.innerHTML = (data.skipped || []).map(function(s){
              return '<tr><td>' + esc(s.row) + '</td><td>' + esc(s.reason) + '</td></tr>';
            }).join('') || '<tr><td colspan="2" class="text-secondary">None</td></tr>';
          }
          show('#imported');
          await loadStaff();
        } catch(err){ show('#imported'); }
      });
    }
    loadStaff();
  }

  // ---- M5: System Admin Universities
  var unameInput = document.getElementById('uname');
  var countryInput = document.getElementById('country');
  if(unameInput && countryInput){
    var uniForm = unameInput.closest('form');
    var uniBody = document.querySelector('main table tbody');
    if(uniForm) uniForm.removeAttribute('data-demo');

    var loadUnis = async function(){
      if(!uniBody || !sessionStorage.getItem('ofsd-token')) return;
      try {
        var r = await fetch('/api/stats', {headers: authHeaders()});
        if(!r.ok) return;
        var rows = await r.json();
        uniBody.innerHTML = rows.map(function(u){
          var active = u.status === 'active';
          var badge = active
            ? '<span class="badge text-bg-success"><span lang="en">Active</span><span lang="ar">نشطة</span></span>'
            : '<span class="badge text-bg-secondary"><span lang="en">Inactive</span><span lang="ar">غير نشطة</span></span>';
          var toggleBtn = active
            ? '<button type="button" class="btn btn-outline-danger btn-sm me-1" data-uni-toggle="' + u.university_id + '" data-next="inactive"><span lang="en">Deactivate</span><span lang="ar">تعطيل</span></button>'
            : '<button type="button" class="btn btn-outline-success btn-sm me-1" data-uni-toggle="' + u.university_id + '" data-next="active"><span lang="en">Activate</span><span lang="ar">تفعيل</span></button>';
          return '<tr><td class="fw-semibold">' + esc(u.name) + '</td><td>' + esc(u.country || 'Egypt') + '</td><td>' + badge + '</td><td>' + toggleBtn + '</td></tr>';
        }).join('');
      } catch(err){}
    };

    if(uniForm){
      uniForm.addEventListener('submit', async function(e){
        e.preventDefault();
        hide('#saved'); hide('#dup');
        var name = unameInput.value.trim();
        var country = countryInput.value.trim() || 'Egypt';
        if(!name){ unameInput.focus(); return; }
        try {
          var r = await fetch('/api/universities', {
            method: 'POST', headers: authHeaders(), body: JSON.stringify({name: name, country: country})
          });
          if(r.status === 409){ show('#dup'); return; }
          if(!r.ok) return;
          unameInput.value = '';
          countryInput.value = '';
          show('#saved');
          await loadUnis();
        } catch(err){ show('#saved'); }
      });
    }

    if(uniBody){
      uniBody.addEventListener('click', async function(e){
        var btn = e.target.closest('[data-uni-toggle]');
        if(!btn) return;
        await fetch('/api/universities/' + btn.dataset.uniToggle + '/status', {
          method: 'POST', headers: authHeaders(), body: JSON.stringify({status: btn.dataset.next})
        });
        await loadUnis();
      });
    }

    loadUnis();
  }

  // ---- Generic fallback for remaining data-demo forms (forgot/reset password, colleges, admin-account)
  document.querySelectorAll('form[data-demo]').forEach(function(f){
    f.addEventListener('submit', function(e){
      e.preventDefault();
      if(f.dataset.match && f.querySelector('[name=password]').value !== f.querySelector(f.dataset.match).value){ show(f.dataset.error); return; }
      if(f.dataset.go){ location.href = f.dataset.go; return; }
      show(f.dataset.success);
    });
  });
})();
