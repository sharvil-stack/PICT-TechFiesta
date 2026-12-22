/* CultivAI integration adapter: static HTML -> Spring Boot core + Paali AI service. */
(() => {
  'use strict';
  const RUNTIME_CONFIG = window.CULTIVAI_CONFIG || {};
  const BACKEND = (RUNTIME_CONFIG.API_BASE_URL || localStorage.getItem('cultivai.api.base') || window.location.origin).replace(/\/$/, '');
  const AI_BASE = (RUNTIME_CONFIG.AI_BASE_URL || localStorage.getItem('cultivai.ai.base') || 'http://localhost:8000').replace(/\/$/, '');
  const TOKEN_KEY = 'cultivai.auth.token';
  const SESSION_KEY = 'cultivai.ai.session';
  const AREA_M2_PER_ACRE = 4046.8564224;
  const SOIL_UI = { SAND:'Sandy', SANDY_LOAM:'Sandy loam', LOAM:'Loamy', SILT_LOAM:'Silt loam', CLAY_LOAM:'Clay loam', CLAY:'Clay' };
  const SOIL_API = Object.fromEntries(Object.entries(SOIL_UI).map(([k,v]) => [v,k]));
  const STAGE_TO_API = { Initial:'INITIAL', Vegetative:'DEVELOPMENT', Flowering:'MID_SEASON', Fruiting:'MID_SEASON', Harvest:'LATE_SEASON' };
  const STAGE_FROM_API = { INITIAL:'Initial', DEVELOPMENT:'Vegetative', MID_SEASON:'Flowering', LATE_SEASON:'Harvest' };
  const CROP_VISUAL = { tomato:'tomato', zucchini:'zucchini', blueberry:'blueberry', wheat:'wheat', maize:'maize', onion:'onion', sugarcane:'sugarcane', cotton:'cotton', soybean:'soybean', grapes:'grapes', chickpea:'chickpea' };
  const $ = (id) => document.getElementById(id);
  let toastTimer = null;
  let loginMode = 'login';
  let aiSessionId = localStorage.getItem(SESSION_KEY);
  if (!aiSessionId) {
    aiSessionId = (window.crypto && crypto.randomUUID ? crypto.randomUUID() : `cv-${Date.now()}-${Math.random().toString(36).slice(2)}`).replace(/[^A-Za-z0-9_-]/g,'').slice(0,64);
    localStorage.setItem(SESSION_KEY, aiSessionId);
  }

  // The backend catalogue includes these crops; map each to an existing farm-map visual.
  CROPS.zucchini = { ...CROPS.tomato, n:'Zucchini' };
  CROPS.blueberry = { ...CROPS.grapes, n:'Blueberry' };
  CROPS.maize = { ...CROPS.wheat, n:'Maize' };
  CROPS.cotton = { ...CROPS.onion, n:'Cotton' };
  CROPS.soybean = { ...CROPS.wheat, n:'Soybean', f:'#6e8b45' };
  CROPS.chickpea = { ...CROPS.onion, n:'Chickpea', f:'#78934a' };
  SOIL['Silt loam'] = SOIL['Loamy'];

  const API = {
    token: localStorage.getItem(TOKEN_KEY) || '', user: null, farmRows: [],
    cropOptions: [], soilOptions: [], health: { spring:false, ai:false, ready:false, modelsLoaded:0 },
    async request(path, options = {}) {
      const headers = new Headers(options.headers || {});
      if (this.token) headers.set('Authorization', `Bearer ${this.token}`);
      if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type','application/json');
      const res = await fetch(`${BACKEND}${path}`, { ...options, headers });
      const raw = res.status === 204 ? '' : await res.text();
      let data = null;
      try { data = raw ? JSON.parse(raw) : null; } catch { data = raw; }
      if (!res.ok) throw new Error((data && (data.message || data.error || data.detail || (Array.isArray(data) ? data.map(x=>x.msg||x.message).join('; ') : ''))) || `${res.status} ${res.statusText}`);
      return data;
    },
    async ai(path, options = {}) {
      const headers = new Headers(options.headers || {});
      if (this.token) headers.set('Authorization', `Bearer ${this.token}`);
      if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type','application/json');
      const res = await fetch(`${AI_BASE}${path}`, { ...options, headers });
      const raw = res.status === 204 ? '' : await res.text();
      let data = null;
      try { data = raw ? JSON.parse(raw) : null; } catch { data = raw; }
      if (!res.ok) throw new Error((data && (data.message || data.error || data.detail || (Array.isArray(data) ? data.map(x=>x.msg||x.message).join('; ') : ''))) || `${res.status} ${res.statusText}`);
      return data;
    },
    toast(message, isError = false) {
      const el = $('cv-api-toast'); if (!el) return;
      el.textContent = message; el.className = isError ? 'error' : ''; el.style.display = 'block';
      clearTimeout(toastTimer); toastTimer = setTimeout(() => { el.style.display = 'none'; }, 5200);
    },
    authView(mode = 'login', message = '') {
      loginMode = mode;
      document.body.classList.remove('cv-authenticated');
      $('cv-auth-gate').innerHTML = `<section class="cv-auth-card">
        <div class="cv-auth-brand">CultivAI</div>
        <div class="cv-auth-sub">Farm intelligence and irrigation management</div>
        <form class="cv-auth-form" id="cv-auth-form">
          ${mode === 'register' ? '<label>Full name<input name="fullName" autocomplete="name" required maxlength="100" placeholder="Your name"></label>' : ''}
          <label>Email address<input name="email" type="email" required autocomplete="username" placeholder="name@example.com"></label>
          <label>Password<input name="password" type="password" required minlength="8" autocomplete="current-password" placeholder="At least 8 characters"></label>
          ${mode === 'register' ? '<label>Preferred language<select name="language"><option value="en">English</option><option value="mr">Marathi</option><option value="hi">Hindi</option></select></label>' : ''}
          <div class="cv-auth-error" id="cv-auth-error">${esc(message)}</div>
          <button class="pri" type="submit">${mode === 'register' ? 'Create account' : 'Sign in'}</button>
        </form>
        <div class="cv-auth-foot">${mode === 'register' ? 'Already have an account?' : 'New to CultivAI?'}<button class="cv-auth-link" id="cv-auth-toggle">${mode === 'register' ? 'Sign in' : 'Create an account'}</button></div>
        <div class="cv-auth-services"><span>Spring Boot core</span><span>AI model service</span><span>Secure session</span></div>
      </section>`;
      $('cv-auth-form').addEventListener('submit', async (ev) => {
        ev.preventDefault(); const fd = new FormData(ev.currentTarget); const values = Object.fromEntries(fd.entries());
        const error = $('cv-auth-error'); const button = ev.currentTarget.querySelector('button[type="submit"]');
        button.disabled = true; button.textContent = 'Connecting…'; error.textContent = '';
        try {
          if (mode === 'register') {
            await this.request('/api/auth/register', { method:'POST', body:JSON.stringify({fullName:values.fullName,email:values.email,password:values.password,language:values.language}) });
          }
          const result = await this.request('/api/auth/login', { method:'POST', body:JSON.stringify({email:values.email,password:values.password}) });
          this.token = result.token; localStorage.setItem(TOKEN_KEY, this.token);
          await this.enter();
        } catch (err) {
          error.textContent = err.message || 'Unable to sign in.'; button.disabled = false; button.textContent = mode === 'register' ? 'Create account' : 'Sign in';
        }
      });
      $('cv-auth-toggle').addEventListener('click', () => this.authView(mode === 'register' ? 'login' : 'register'));
    },
    farmView(message = '') {
      const alreadySignedIn = document.body.classList.contains('cv-authenticated');
      if (alreadySignedIn) document.body.classList.add('cv-farm-open');
      $('cv-auth-gate').innerHTML = `<section class="cv-auth-card cv-farm-dialog">
        <div class="cv-auth-brand">Set up your farm</div><div class="cv-auth-sub">Add the farm that CultivAI should manage. You can add plots after setup.</div>${alreadySignedIn ? '<button type="button" id="cv-farm-cancel" class="sm" style="float:right;margin-top:-56px">Cancel</button>' : ''}
        <form class="cv-auth-form" id="cv-farm-create">
          <label>Farm name<input name="name" required maxlength="100" value="My Farm"></label>
          <label>Location<input name="location" required maxlength="200" placeholder="Village, district or city"></label>
          <label>Total farm area (acres)<input name="area" type="number" required min="0.1" step="0.1" value="5"></label>
          <label>Water source<select name="waterSource"><option>Borewell</option><option>Canal</option><option>River</option><option>Well</option><option>Tank</option></select></label>
          <label>Available water (litres)<input name="water" type="number" required min="0" step="100" value="150000"></label>
          <div class="cv-auth-error" id="cv-farm-error">${esc(message)}</div>
          <button class="pri" type="submit">Create farm and continue</button>
        </form>
        <div class="cv-auth-services"><span>Data saved to MySQL</span><span>Plots can be added next</span></div>
      </section>`;
      if (alreadySignedIn) $('cv-farm-cancel').addEventListener('click',()=>{document.body.classList.remove('cv-farm-open');$('cv-auth-gate').innerHTML='';});
      $('cv-farm-create').addEventListener('submit', async (ev) => {
        ev.preventDefault(); const fd = new FormData(ev.currentTarget); const v = Object.fromEntries(fd.entries());
        const btn = ev.currentTarget.querySelector('button[type="submit"]'); btn.disabled = true; btn.textContent = 'Creating…';
        try {
const created = await this.request('/api/farms', {
            method: 'POST',
            body: JSON.stringify({
              name: v.name,
              location: v.location,
              totalAreaM2: Math.round(Number(v.area) * AREA_M2_PER_ACRE * 100) / 100,
              waterSource: v.waterSource,
              availableWaterLitres: Number(v.water)
            })
          });
          await this.loadFarmList(created?.id);
        } catch (err) { $('cv-farm-error').textContent = err.message; btn.disabled = false; btn.textContent = 'Create farm and continue'; }
      });
    },
    async enter() {
      try {
        this.user = await this.request('/api/auth/me');
        await this.loadCatalogues();
        await this.loadFarmList();
      } catch (err) {
        this.token = ''; localStorage.removeItem(TOKEN_KEY); this.authView('login', err.message || 'Your session could not be restored.');
      }
    },
    async loadCatalogues() {
      const [crops, soils] = await Promise.all([this.request('/api/crops'), this.request('/api/soils')]);
      this.cropOptions = (crops || []).map(c => {
        const key = CROP_VISUAL[String(c.name).toLowerCase()];
        if (!key || !CROPS[key]) return null;
        CROPS[key].n = c.name; CROPS[key].rd = Number(c.maxRootDepthM || 0.6) * 1000;
        return {key, label:c.name, apiName:c.name, maxRootDepthM:Number(c.maxRootDepthM || 0.6)};
      }).filter(Boolean);
      this.soilOptions = (soils || []).map(s => {
        const ui = SOIL_UI[s.soilType] || s.soilType;
        if (!SOIL[ui]) SOIL[ui] = SOIL['Loamy'];
        SOIL[ui] = {fc:Number(s.fieldCapacity || 0.25)*100,pwp:Number(s.permanentWiltingPoint || 0.12)*100};
        return {apiName:s.soilType,ui};
      });
      if (!this.cropOptions.length || !this.soilOptions.length) throw new Error('Crop or soil catalogue is empty. Check Spring Boot migrations.');
      if (!S.fm) S.fm = blank();
      if (!this.cropOptions.some(c => c.key === S.fm.crop)) {
        S.fm.crop = this.cropOptions[0].key;
        S.fm.rd = CROPS[S.fm.crop]?.rd || Math.round(this.cropOptions[0].maxRootDepthM * 1000) || 600;
      }
    },
    async loadFarmList(preferredFarmId = null) {
      const rows = await this.request('/api/farms'); this.farmRows = rows || [];
      if (!this.farmRows.length) { this.farmView(); return; }
      S.farms = this.farmRows.map(f => ({id:String(f.id),backendId:f.id,name:f.name,loc:f.location,src:f.waterSource,avail:Number(f.availableWaterLitres || 0),plots:[],totalAreaM2:Number(f.totalAreaM2 || 0)}));
      S.cf = String(S.farms.find(f=>String(f.backendId)===String(preferredFarmId))?.id || S.farms[0].id); S.sel = null; S.dsc = null; S.chat = []; S.pend = null;
      await this.loadFarmData(S.cf);
      document.body.classList.remove('cv-farm-open');
      document.body.classList.add('cv-authenticated');
      $('cv-auth-gate').innerHTML = '';
      this.applyBranding();
    },
    async loadFarmData(uiFarmId) {
      S.cf = String(uiFarmId); S.sel = null; S.dsc = null;
      const farm = F(); if (!farm) return;
      const id = farm.backendId;
      const safe = async (path, fallback) => { try { return await this.request(path); } catch { return fallback; } };
      const [zones, health, calculations, control, active, recent, dailyUsage, weeklyUsage, monthlyUsage, notifications] = await Promise.all([
        safe(`/api/farms/${id}/zones`, []),
        safe(`/api/farms/${id}/sensors/overview`, []),
        safe(`/api/farms/${id}/irrigation/calculation`, []),
        safe(`/api/farms/${id}/control/state`, null),
        safe(`/api/farms/${id}/control/events/active`, []),
        safe(`/api/farms/${id}/irrigation/events`, []),
        safe(`/api/farms/${id}/analytics/water/daily?days=7`, {periods:[],totalLitres:0}),
        safe(`/api/farms/${id}/analytics/water/weekly?weeks=4`, {periods:[],totalLitres:0}),
        safe(`/api/farms/${id}/analytics/water/monthly?months=6`, {periods:[],totalLitres:0}),
        safe(`/api/notifications?limit=30`, [])
      ]);
      const healthByZone = new Map((health || []).map(h => [Number(h.zoneId),h]));
      const calcByZone = new Map((calculations || []).map(c => [Number(c.zoneId),c]));
      farm.plots = (zones || []).map((z, index) => {
        const h = healthByZone.get(Number(z.id)) || {}; const reading = h.latestReading || null;
        const cropKey = CROP_VISUAL[String(z.crop).toLowerCase()] || 'tomato';
        const soilUi = SOIL_UI[z.soilType] || 'Loamy'; const stageUi = STAGE_FROM_API[z.growthStage] || 'Vegetative';
        const area = Number(z.areaM2 || 0) / AREA_M2_PER_ACRE;
        const p = mk(`P${index+1}`, cropKey, area, soilUi, stageUi, Number(reading?.soilMoisturePct || 0));
        Object.assign(p, {
          name:z.name || `Plot ${index+1}`, backendId:Number(z.id), backendCrop:z.crop, backendSoil:z.soilType,
          rd:Number(z.rootDepthM || 0.6)*1000, eff:Number(z.irrigationEfficiency || 0.9)*100,
          pump:z.pumpId || 'MAIN_PUMP', pumpId:z.pumpId || 'MAIN_PUMP', valve:z.valveId || `VALVE_${z.id}`,
          valveId:z.valveId || `VALVE_${z.id}`, sn:reading?.sensorId || (h.sensorCount ? `Sensor ${z.id}` : 'Not registered'),
          ss:h.onlineSensors > 0 ? 'Online' : (h.sensorCount > 0 ? 'Offline' : 'Not registered'),
          ts:reading?.recordedAt ? Date.parse(reading.recordedAt) : Date.now(), backendCalculation:calcByZone.get(Number(z.id)) || null,
          hasReading:!!reading, status:z.status
        });
        return p;
      });
      S.res = {soil:{},water:{},pump:null,alloc:null,rep:null};
      S.run = {};
      for (const ev of active || []) {
        const p = farm.plots.find(x => x.backendId === Number(ev.zoneId));
        if (p) S.run[p.id] = {t:Number(ev.targetVolumeLitres || 0),d:Number(ev.waterDeliveredLitres || 0),backendEventId:ev.id};
      }
      if (control) { S.mode = control.mode === 'AUTONOMOUS' ? 'auto' : 'manual'; S.estop = !!control.emergencyStopped; }
      S.act = (recent || []).slice(0,8).map(e => ({t:`${e.status || 'Irrigation'} · ${farm.plots.find(p=>p.backendId===Number(e.zoneId))?.id || 'Plot'}`,ts:e.startedAt ? Date.parse(e.startedAt) : Date.now()}));
      if (!S.act.length) S.act = [{t:'Farm data loaded from Spring Boot',ts:Date.now()}];
      S.notes = (notifications || []).map(n=>({id:n.id,t:`${n.title}: ${n.message}`,r:n.status!=='NEW',a:n.status!=='NEW',severity:n.severity}));
      S.waterHistory = {
        daily:(dailyUsage.periods || []).map(p=>Number(p.litres || 0)),
        weekly:(weeklyUsage.periods || []).map(p=>Number(p.litres || 0)),
        monthly:(monthlyUsage.periods || []).map(p=>Number(p.litres || 0))
      };
      S.used = Number((dailyUsage.periods || []).slice(-1)[0]?.litres || 0); S.wf = 100; S.fe = '';
      await this.refreshHealth();
      lastPg = ''; draw(); this.applyBranding();
    },
    async refreshHealth() {
      const [spring, ai] = await Promise.allSettled([
        fetch(`${BACKEND}/actuator/health`).then(r=>r.ok?r.json():Promise.reject(new Error('Spring health failed'))),
        fetch(`${AI_BASE}/ready`).then(r=>r.ok?r.json():Promise.reject(new Error('AI readiness failed')))
      ]);
      this.health.spring = spring.status === 'fulfilled' && spring.value.status === 'UP';
      this.health.ai = ai.status === 'fulfilled' && !!ai.value.coreReachable;
      this.health.ready = ai.status === 'fulfilled' && !!ai.value.ready;
      this.health.modelsLoaded = ai.status === 'fulfilled' ? Object.values(ai.value.models || {}).filter(Boolean).length : 0;
    },
    applyBranding() {
      // Keep these updates idempotent. This method is called by a MutationObserver
      // watching the header, so writing identical text would retrigger it forever.
      document.querySelectorAll('.demo').forEach(el => {
        if (el.textContent !== 'Connected') el.textContent = 'Connected';
      });
      const avatar = (this.user?.fullName || 'U').trim().slice(0, 1).toUpperCase();
      document.querySelectorAll('.av').forEach(el => {
        if (el.textContent !== avatar) el.textContent = avatar;
      });
      document.querySelectorAll('.pill').forEach(el => {
        if (el.textContent.includes('Demo assistant')) el.textContent = 'AI assistant';
      });
      const menu = S.dd === 'u' ? document.querySelector('#hd .dd') : null;
      if (menu && !menu.querySelector('[data-a="signout"]')) {
        const row = document.createElement('div'); row.style.cssText='border-top:1px solid var(--bd);margin-top:10px;padding-top:10px;display:flex;align-items:center;justify-content:space-between;gap:10px';
        const name = document.createElement('span'); name.textContent = this.user?.fullName || this.user?.email || 'Account'; name.style.cssText='font-size:12px;color:var(--mu);overflow:hidden;text-overflow:ellipsis';
        const out = document.createElement('button'); out.className='sm'; out.dataset.a='signout'; out.textContent='Sign out';
        row.append(name,out); menu.append(row);
      }
    },
    async markNotificationRead(id) {
      try {
        await this.request(`/api/notifications/${id}/read`,{method:'POST'});
        const row=S.notes.find(n=>String(n.id)===String(id)); if(row) { row.r=true; row.a=true; }
        draw();
      } catch(err) { this.toast(err.message,true); }
    },
    async markAllNotificationsRead() {
      const unread = (S.notes || []).filter(n => !n.r && n.id != null);
      for (const item of unread) {
        try { await this.markNotificationRead(item.id); }
        catch (err) { this.toast(err.message || 'Could not mark all notifications as read.', true); return; }
      }
      draw();
    },

    async addFarm() {
      this.farmView();
    },
    async saveFarm() {
      const f = F(); if (!f) return;
      const req = {name:f.name,location:f.loc,totalAreaM2:Math.round((Number(f.totalAreaM2)||1)*100)/100,waterSource:f.src,availableWaterLitres:Number(f.avail)};
      await this.request(`/api/farms/${f.backendId}`,{method:'PUT',body:JSON.stringify(req)});
      this.toast('Farm details saved to the backend.'); await this.loadFarmList(f.backendId);
    },
    async ensureHardware(farmId, pumpId, valveId) {
      await this.request(`/api/farms/${farmId}/control/pumps`,{method:'PUT',body:JSON.stringify({pumpId,flowRateLpm:312,maxVolumeLitres:250000,maxDurationMinutes:1440,controllerStatus:'ONLINE'})});
      await this.request(`/api/farms/${farmId}/control/valves`,{method:'PUT',body:JSON.stringify({valveId,controllerStatus:'ONLINE'})});
    },
    async savePlot() {
      const f=F(), x=S.fm || {}, area=Number(x.area);
      if (!f || !(area>0)) { S.fe='Enter a valid plot area.'; draw(); return; }
      const existing = S.edit ? pl(S.edit) : null;
      const crop = this.cropOptions.find(c=>c.key===x.crop); const soil = this.soilOptions.find(s=>s.ui===x.soil);
      if (!crop || !soil) { S.fe='Select a crop and soil type from the backend catalogue.'; draw(); return; }
      const pumpId = existing?.pumpId || 'MAIN_PUMP';
      const valveId = existing?.valveId || `VALVE_${Date.now().toString().slice(-8)}`;
      try {
        await this.ensureHardware(f.backendId,pumpId,valveId);
        const body = {name:(x.name || (existing?.name || `Plot ${f.plots.length+1}`)),areaM2:Math.round(area*AREA_M2_PER_ACRE*100)/100,crop:crop.apiName,soilType:soil.apiName,
          growthStage:STAGE_TO_API[x.stage] || 'DEVELOPMENT',rootDepthM:Number(x.rd || 600)/1000,
          irrigationEfficiency:Math.min(1,Math.max(0.1,Number(x.eff || 90)/100)),pumpId,valveId,status:'ACTIVE'};
        if (existing) await this.request(`/api/farms/${f.backendId}/zones/${existing.backendId}`,{method:'PUT',body:JSON.stringify(body)});
        else await this.request(`/api/farms/${f.backendId}/zones`,{method:'POST',body:JSON.stringify(body)});
        S.edit=null; S.fm=blank(); await this.loadFarmData(f.id); S.pg='home'; S.tab='pl'; lastPg=''; draw();
        this.toast(existing ? 'Plot updated.' : 'Plot created in Spring Boot.');
      } catch(err) { S.fe=err.message; draw(); }
    },
    async deletePlot(uiId) {
      const f=F(), p=pl(uiId); if (!f || !p) return;
      await this.request(`/api/farms/${f.backendId}/zones/${p.backendId}`,{method:'DELETE'});
      await this.loadFarmData(f.id); this.toast(`${uiId} deleted.`);
    },
    async simulateAll() {
      const f=F(); if (!f || !f.plots.length) { this.toast('Add a plot before simulating sensor readings.',true); return; }
      const results = await Promise.allSettled(f.plots.map(p=>this.request(`/api/farms/${f.backendId}/zones/${p.backendId}/sensors/readings/simulate`,{method:'POST'})));
      const failed = results.filter(r=>r.status==='rejected').length;
      await this.loadFarmData(f.id);
      this.toast(failed ? `Readings updated with ${failed} plot(s) requiring attention.` : 'Sensor readings updated in Spring Boot.');
    },
    async runModel(kind, uiId) {
      const p=pl(uiId); if (!p?.backendId) return;
      const key = (kind==='soil'?'s':'w')+uiId; BUSY[key]=1; draw();
      try {
        const path = kind==='soil' ? '/v1/ml/soil-moisture/predict' : '/v1/ml/water-demand/predict';
        const result = await this.ai(path,{method:'POST',body:JSON.stringify({zoneId:p.backendId})});
        if (kind==='soil') {
          S.res.soil[uiId]={m24:Number(result.predictedSoilMoisturePct),d:Number(result.predictedChange),ts:Date.now(),model:result};
        } else {
          S.res.water[uiId]={L:Number(result.predictedNext24hL),ts:Date.now(),model:result};
        }
        log(`${kind==='soil'?'Soil moisture':'Water demand'} model run for ${uiId}`);
      } catch(err) { this.toast(err.message,true); }
      finally { delete BUSY[key]; draw(); }
    },
    telemetry() {
      const x=S.px; const channels=['Accelerometer1RMS','Accelerometer2RMS','Current','Pressure','Temperature','Thermocouple','Voltage','Volume Flow RateRMS'];
      const normal={Accelerometer1RMS:2.1,Accelerometer2RMS:2.0,Current:12.4,Pressure:2.8,Temperature:42,Thermocouple:42,Voltage:415,'Volume Flow RateRMS':5.2};
      const target={Accelerometer1RMS:Number(x.vib),Accelerometer2RMS:Number(x.vib)*.96,Current:Number(x.cur),Pressure:Number(x.pre),Temperature:Number(x.tmp),Thermocouple:Number(x.tmp),Voltage:Number(x.vol),'Volume Flow RateRMS':Number(x.flo)};
      const spread={Accelerometer1RMS:.22,Accelerometer2RMS:.22,Current:.8,Pressure:.15,Temperature:2.5,Thermocouple:2.5,Voltage:5,'Volume Flow RateRMS':.2};
      const make=(values,n,scale)=>Array.from({length:n},(_,i)=>Object.fromEntries(channels.map((c,j)=>[c,values[c]+Math.sin((i+1)*(j+2)*.71)*spread[c]*scale])));
      return {baseline:make(normal,400,.55),window:make(target,60,.10)};
    },
    async runPump() {
      const f=F(), p=pl(S.sel) || P()[0];
      try {
        const result=await this.ai('/v1/ml/sensor-anomaly/score',{method:'POST',body:JSON.stringify({zoneId:p?.backendId || undefined,pumpTelemetry:this.telemetry()})});
        S.res.pump={...result,cls:result.label || 'OK',pr:Number(result.score || 0),rules:(result.reasons || []).filter(x=>x.startsWith('rule:'))};
        log(`Pump anomaly model: ${S.res.pump.cls}`); draw();
      } catch(err) { this.toast(err.message,true); }
    },
    async allocate() {
      const f=F(); if (!f) return;
      try {
        const available=Math.round(Number(f.avail||0)*Number(S.wf||0)/100);
        const data=await this.request(`/api/farms/${f.backendId}/irrigation/allocation?availableLitres=${available}`);
        const a=data.allocation || {}; const rows=(a.allocations || []).map(row=>{
          const p=f.plots.find(x=>x.backendId===Number(row.zoneId));
          const e=p?eng(p):{L:Number(row.demandLitres||0),pri:String(row.priority||'LOW').toLowerCase()};
          e.pri = ({HIGH:'High',MEDIUM:'Medium',LOW:'Low'})[row.priority] || e.pri;
          return {p:p || {id:String(row.zoneName||row.zoneId)},e,a:Number(row.allocatedLitres||0)};
        });
        S.res.alloc={got:Number(a.totalAllocatedLitres||0),dem:Number(a.totalDemandLitres||0),un:Number(a.totalUnmetLitres||0),rows};
        draw();
      } catch(err) { this.toast(err.message,true); }
    },
    async weeklyReport() {
      const f=F(); if (!f) return;
      try {
        const data=await this.ai('/v1/reports/weekly',{method:'POST',body:JSON.stringify({farmId:f.backendId,language:S.lang || 'en'})});
        S.res.rep=[data.narrative || 'Weekly report generated.',...(data.recommendations || [])];
        draw();
      } catch(err) { this.toast(err.message,true); }
    },
    async chat(message) {
      const text=String(message||'').trim(); if (!text) return;
      const f=F(); if (!f) return;
      S.chat.push({q:text,a:'Working with your farm data…',tr:[]}); draw();
      try {
        const data=await this.ai('/v1/chat',{method:'POST',body:JSON.stringify({sessionId:aiSessionId,farmId:f.backendId,zoneId:pl(S.sel)?.backendId || null,language:S.lang || 'auto',message:text,channel:'text'})});
        S.chat[S.chat.length-1]={q:text,a:data.reply || 'No response was returned.',tr:(data.toolTrace||[]).map(x=>x.tool).filter(Boolean),pend:!!data.pendingAction};
        S.pend=data.pendingAction ? {actionId:data.pendingAction.actionId,type:data.pendingAction.type,summary:data.pendingAction.summary} : null;
        if (S.speak && data.reply && typeof speak === 'function') speak(data.reply);
      } catch(err) { S.chat[S.chat.length-1]={q:text,a:`AI service error: ${err.message}`,tr:[]}; }
      S.chat=S.chat.slice(-30); draw();
    },
    async start(uiId) {
      const f=F(),p=pl(uiId); if (!f || !p?.backendId) return;
      const e=eng(p); if (!(e.L>0)) { this.toast(e.message || 'The backend has no irrigation recommendation for this plot.',true); return; }
      try {
        await this.request(`/api/farms/${f.backendId}/control/zones/${p.backendId}/irrigation/start`,{method:'POST',body:JSON.stringify({targetVolumeLitres:e.L,manualOverride:false})});
        await this.loadFarmData(f.id); this.toast(`Irrigation started for ${uiId}. Actuator gateway is simulated.`);
      } catch(err) { this.toast(err.message,true); }
    },
    async stop(uiId) {
      const f=F(),p=pl(uiId); if (!f || !p?.backendId) return;
      try { await this.request(`/api/farms/${f.backendId}/control/zones/${p.backendId}/irrigation/stop`,{method:'POST',body:JSON.stringify({reason:'Stopped from CultivAI dashboard'})}); await this.loadFarmData(f.id); }
      catch(err) { this.toast(err.message,true); }
    },
    async setMode(mode) {
      const f=F(); if (!f) return;
      try { const control=await this.request(`/api/farms/${f.backendId}/control/mode`,{method:'PUT',body:JSON.stringify({mode:mode==='auto'?'AUTONOMOUS':'MANUAL'})}); S.mode=control.mode==='AUTONOMOUS'?'auto':'manual'; S.estop=!!control.emergencyStopped; draw(); }
      catch(err) { this.toast(err.message,true); draw(); }
    },
    async emergency(reset=false) {
      const f=F(); if (!f) return;
      try { const path=reset?'emergency-stop/reset':'emergency-stop'; const control=await this.request(`/api/farms/${f.backendId}/control/${path}`,{method:'POST'}); S.estop=!!control.emergencyStopped; S.mode=control.mode==='AUTONOMOUS'?'auto':'manual'; await this.loadFarmData(f.id); this.toast(reset?'Emergency stop reset.':'Emergency stop activated.'); }
      catch(err) { this.toast(err.message,true); }
    },
    async signOut() {
      try { if (this.token) await this.request('/api/auth/logout',{method:'POST'}); } catch {}
      this.token=''; this.user=null; localStorage.removeItem(TOKEN_KEY); S.farms=[]; S.chat=[]; document.body.classList.remove('cv-farm-open'); this.authView('login');
    },
    async handle(action, button) {
      const value=button?.dataset?.v;
      if (action==='run') return this.runModel(button.dataset.k,value);
      if (action==='runp') return this.runPump();
      if (action==='alloc') return this.allocate();
      if (action==='rep') return this.weeklyReport();
      if (action==='savep') return this.savePlot();
      if (action==='delp') { if (CF!==value) { CF=value; draw(); return; } CF=null; return this.deletePlot(value); }
      if (action==='farmadd') return this.addFarm();
      if (action==='savefarm') return this.saveFarm();
      if (action==='simall') return this.simulateAll();
      if (action==='start') return this.start(value);
      if (action==='stop') return this.stop(value);
      if (action==='mode') return this.setMode(value);
      if (action==='estop') return this.emergency(false);
      if (action==='ereset') return this.emergency(true);
      if (action==='send') { const input=$('aq'); const q=input?.value||''; if(input) input.value=''; return this.chat(q); }
      if (action==='ask') return this.chat(value);
      if (action==='confirm') { S.pend=null; return this.chat('yes'); }
      if (action==='cancel') { S.pend=null; return this.chat('no'); }
      if (action==='note-read') return this.markNotificationRead(value);
      if (action==='signout') return this.signOut();
      if (action==='nread') return this.markAllNotificationsRead();
      if (action==='nack') { const item=S.notes[Number(value)]; return item?.id != null ? this.markNotificationRead(item.id) : undefined; }
      if (action==='lang') {
        S.lang=value; S.dd=null; draw();
        try { await this.request('/api/auth/me/language',{method:'PUT',body:JSON.stringify({language:value})}); }
        catch(err) { this.toast(err.message,true); }
        return;
      }
      if (action==='reset') { this.toast('Reset is disabled for connected farms. Backend records have not been changed.',true); return; }
    }
  };
  window.CULTIVAI_API = API;
  window.CULTIVAI_API_CONNECTED = false;

  // Server-derived calculations replace the original browser-only estimate whenever available.
  const localEngine = eng;
  eng = function(p) {
    const c=p?.backendCalculation;
    if (!c) return localEngine(p);
    const r=c.result || {};
    const status=c.status || 'SENSOR_UNAVAILABLE';
    const priority=({HIGH:'High',MEDIUM:'Medium',LOW:'Low'})[r.priority] || (status==='IRRIGATE'?'Low':'None');
    const L=status==='IRRIGATE' ? Number(r.volumeLitres||0) : 0;
    return {etc:Number(r.etcMm||0),taw:Number(r.totalAvailableWaterMm||0),raw:Number(r.readilyAvailableWaterMm||0),
      dr:Number(r.currentDepletionMm||0),net:Number(r.netIrrigationMm||0),gross:Number(r.grossIrrigationMm||0),L,pri:priority,
      min:Number(r.estimatedDurationMinutes || (L/(Number(c.flowRateLpm)||312))),status,message:c.message || ''};
  };
  runModel = (kind,id) => API.runModel(kind,id);
  ask = (q) => API.chat(q);

  // Intercept server-backed operations before the demo handler processes them locally.
  document.addEventListener('click', async (event) => {
    const button=event.target.closest('[data-a]'); if (!button) return;
    const action=button.dataset.a;
    const serverActions=new Set(['run','runp','alloc','rep','savep','delp','farmadd','savefarm','simall','start','stop','mode','estop','ereset','send','ask','confirm','cancel','note-read','signout','nread','nack','lang','reset']);
    if (!serverActions.has(action)) return;
    event.preventDefault(); event.stopImmediatePropagation();
    try { await API.handle(action,button); } catch(err) { API.toast(err.message || 'Request failed.',true); }
  }, true);

  document.addEventListener('change', async (event) => {
    const target=event.target;
    if ('sf' in target.dataset && API.token) {
      event.stopImmediatePropagation();
      const farm=S.farms.find(f=>f.id===target.value);
      if (farm) { await API.loadFarmData(farm.id); draw(); }
    }
  }, true);
  document.addEventListener('keydown', (event) => {
    if (event.target?.id==='aq' && event.key==='Enter') { event.preventDefault(); event.stopImmediatePropagation(); const q=event.target.value; event.target.value=''; API.chat(q); }
  }, true);

  // After each redraw, replace demo labels and inject account controls into the existing menu.
  const brandObserver = new MutationObserver(() => { if (document.body.classList.contains('cv-authenticated')) API.applyBranding(); });
  brandObserver.observe($('hd'),{childList:true});
  document.addEventListener('change',e=>{if('lang' in e.target.dataset && API.token){API.request('/api/auth/me/language',{method:'PUT',body:JSON.stringify({language:e.target.value})}).catch(err=>API.toast(err.message,true));}});

  async function boot() {
    if (location.protocol === 'file:') {
      API.authView('login','Open CultivAI through http://localhost:8080/ so the Spring and AI services can communicate.'); return;
    }
    if (!API.token) { API.authView('login'); return; }
    document.body.classList.remove('cv-authenticated');
    $('cv-auth-gate').innerHTML='<section class="cv-auth-card"><div class="cv-auth-brand">CultivAI</div><div class="cv-auth-sub">Connecting to Spring Boot and AI services…</div></section>';
    await API.enter();
    if (API.user && S.farms?.length) { document.body.classList.add('cv-authenticated'); window.CULTIVAI_API_CONNECTED=true; API.applyBranding(); }
  }

  // Keep local simulation disabled for the integrated session.
  Object.defineProperty(window,'CULTIVAI_API_CONNECTED',{get:()=>document.body.classList.contains('cv-authenticated'),set:()=>{},configurable:true});
  boot().catch(err => API.authView('login',err.message || 'Unable to connect to the backend.'));
})();
