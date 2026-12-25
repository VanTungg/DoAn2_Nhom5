#include "local_portal.h"
#include "config.h"
#include "espnow_rx.h"

#include <Arduino.h>
#include <WebServer.h>
#include <WiFi.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#if LOCAL_PORTAL_ENABLE

static WebServer     g_server(80);
static bool          g_routesReady       = false;
static bool          g_apActive          = false;
static int8_t        g_forcedMode        = -1; // -1 = auto, 1 = force ON, 0 = force OFF
static uint32_t      g_offlineSinceMs    = 0;
static uint32_t      g_onlineIdleSinceMs = 0;
static SharedState   g_portalState       = {};
static RemoteCommand g_portalCmd         = {};

static const char INDEX_HTML[] PROGMEM = R"HTML(<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ho Ca Ro Phi - Cuc Bo</title>
<style>
*{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif}
body{margin:0;padding:12px;background:#0b1520;color:#e6f1f8}
.wrap{max-width:560px;margin:0 auto}
.card{background:#132333;border:1px solid #223b54;border-radius:12px;padding:12px;margin-bottom:12px}
h1{font-size:18px;margin:0 0 8px;color:#5cd6ff}
.badges{display:flex;flex-wrap:wrap;gap:6px;font-size:12px}
.b{padding:3px 8px;border-radius:999px;background:#1d344a;border:1px solid #2e5170}
.ok{background:#133d2d;border-color:#278a5f;color:#7ff0b8}
.warn{background:#472f10;border-color:#b37219;color:#ffd080}
.bad{background:#4b161b;border-color:#a82e3b;color:#ff9ba5}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.tile{background:#0f1c29;border:1.5px solid #20374d;border-radius:10px;padding:10px}
.tile.ok{border-color:#278a5f}
.tile.warn{border-color:#d97706;background:#261a0a}
.tile.crit{border-color:#dc2626;background:#2b1115}
.thdr{display:flex;justify-content:space-between;align-items:center;gap:4px;margin-bottom:4px}
.lbl{font-size:12px;color:#8fb0ca}
.tag{font-size:10px;font-weight:700;padding:2px 6px;border-radius:999px;background:#1d344a;color:#9fc2dc}
.tag.ok{background:#133d2d;color:#7ff0b8}
.tag.warn{background:#5c3a0c;color:#ffd080}
.tag.crit{background:#5f171f;color:#ff9ba5}
.val{font-size:20px;font-weight:700}
.panel{border-radius:10px;padding:10px 12px;margin-bottom:10px;border:1px solid #223b54;background:#132333}
.panel h2{font-size:13px;margin:0 0 6px;color:#9bc5e2;text-transform:uppercase;letter-spacing:.3px}
.panel ul{margin:0;padding-left:18px;font-size:13px;line-height:1.5}
.panel.ok{border-color:#278a5f;background:#102920}
.panel.warn{border-color:#b37219;background:#2a1d0c}
.panel.bad{border-color:#a82e3b;background:#2e1216}
.row{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid #1e3347}
.row:last-child{border-bottom:none}
button{border:none;border-radius:8px;padding:10px 14px;font-size:14px;font-weight:600;cursor:pointer;color:#fff;background:#264561}
button.on{background:#198754}
button.auto{background:#0d6efd;width:100%;padding:12px;font-size:15px}
button.man{background:#d97706;width:100%;padding:12px;font-size:15px}
button.danger{background:#b91c1c;width:100%;margin-top:8px}
button:disabled{opacity:.45;cursor:not-allowed}
input{background:#0f1c29;color:#fff;border:1px solid #2e5170;border-radius:8px;padding:8px;width:96px;font-size:14px}
.msg{padding:10px;border-radius:8px;margin-bottom:10px;font-size:13px;display:none}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1>NHOM 5 - DIEU KHIEN CUC BO (OFFLINE)</h1>
    <div class="badges">
      <span id="bNet" class="b">Blynk: --</span>
      <span id="bC6" class="b">Node C6: --</span>
      <span id="bMode" class="b">Che do: --</span>
    </div>
  </div>

  <div id="mFb" class="msg warn"></div>

  <div class="card">
    <div class="grid">
      <div id="tT" class="tile"><div class="thdr"><span class="lbl">Nhiet do</span><span id="sT" class="tag">--</span></div><div id="vT" class="val">--</div></div>
      <div id="tP" class="tile"><div class="thdr"><span class="lbl">Do pH</span><span id="sP" class="tag">--</span></div><div id="vP" class="val">--</div></div>
      <div id="tU" class="tile"><div class="thdr"><span class="lbl">Do duc</span><span id="sU" class="tag">--</span></div><div id="vU" class="val">--</div></div>
      <div id="tW" class="tile"><div class="thdr"><span class="lbl">Muc nuoc be</span><span id="sW" class="tag">--</span></div><div id="vW" class="val">--</div></div>
      <div id="tR" class="tile" style="grid-column:span 2"><div class="thdr"><span class="lbl">Bon nuoc du phong</span><span id="sR" class="tag">--</span></div><div id="vR" class="val">--</div></div>
    </div>
  </div>

  <div id="pEnv" class="panel ok">
    <h2>Canh bao chat luong nuoc</h2>
    <ul id="lEnv"><li>Moi truong nuoc: AN TOAN</li></ul>
  </div>

  <div id="pDiag" class="panel ok">
    <h2>Chan doan cam bien & Khoa an toan</h2>
    <ul id="lDiag"><li>Cam bien: OK · Khong khoa bom</li></ul>
  </div>

  <div class="card">
    <button id="btnMode" class="auto" onclick="toggleMode()">CHUYEN CHE DO</button>
    <p id="modeHint" style="font-size:12px;color:#9ab6cd;margin:8px 0 0"></p>
  </div>

  <div class="card">
    <div class="row"><div><b>1. Bom cap nuoc</b><div class="lbl">Relay 1 (IO12)</div></div><button id="r0" onclick="togRel(0)">--</button></div>
    <div class="row"><div><b>2. Bom xa / Loc</b><div class="lbl">Relay 2 (IO13)</div></div><button id="r1" onclick="togRel(1)">--</button></div>
    <div class="row"><div><b>3. May suc khi</b><div class="lbl">Relay 3 (IO14)</div></div><button id="r2" onclick="togRel(2)">--</button></div>
    <div class="row"><div><b>4. Quat lam mat (AUX)</b><div class="lbl">Relay 4 (IO15)</div></div><button id="r3" onclick="togRel(3)">--</button></div>
    <button class="danger" onclick="post('/api/unlock','')">Mo khoa Timeout bom</button>
  </div>

  <div class="card">
    <div class="row">
      <div><b>Tu ve AUTO khi mat mang</b><div class="lbl">Giay (0 = tat, 30..86400)</div></div>
      <div style="display:flex;gap:6px"><input id="fbIn" type="number" min="0" max="86400"><button onclick="saveFb()">Luu</button></div>
    </div>
  </div>
</div>

<script>
let st = null;
function fmt(ok, v, u){ return ok ? (v + ' ' + u) : 'LOI CB'; }
async function post(url, body){
  await fetch(url,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:body});
  setTimeout(load,150);
}
function toggleMode(){ if(st) post('/api/mode','auto=' + (st.auto ? '0' : '1')); }
function togRel(i){
  if(!st || st.auto) return;
  const arr = [st.in, st.out, st.air, st.fan];
  post('/api/relay','idx=' + i + '&val=' + (arr[i] ? '0' : '1'));
}
function saveFb(){
  const s = document.getElementById('fbIn').value;
  post('/api/fallback','sec=' + encodeURIComponent(s));
}
function setTile(tid, sid, cls, label){
  document.getElementById(tid).className = 'tile ' + cls;
  const s = document.getElementById(sid);
  s.className = 'tag ' + cls;
  s.textContent = label;
}
function fillList(id, items){
  const ul = document.getElementById(id);
  ul.innerHTML = '';
  for(const t of items){ const li = document.createElement('li'); li.textContent = t; ul.appendChild(li); }
}
async function load(){
  try{
    const r = await fetch('/api/state');
    st = await r.json();
    document.getElementById('bNet').textContent = st.blynk ? 'Blynk: OK' : 'Blynk: OFFLINE';
    document.getElementById('bNet').className = 'b ' + (st.blynk ? 'ok' : 'warn');
    document.getElementById('bC6').textContent = st.c6Online ? 'Node C6: OK' : 'Node C6: MAT TIN HIEU';
    document.getElementById('bC6').className = 'b ' + (st.c6Online ? 'ok' : 'bad');
    document.getElementById('bMode').textContent = st.auto ? 'Che do: AUTO' : 'Che do: MANUAL';
    document.getElementById('bMode').className = 'b ' + (st.auto ? 'ok' : 'warn');

    document.getElementById('vT').textContent = fmt(st.tempOk, st.temp.toFixed(1), 'C');
    document.getElementById('vP').textContent = st.phOk ? st.ph.toFixed(2) : 'LOI CB';
    document.getElementById('vU').textContent = fmt(st.turbOk, st.turb.toFixed(0), 'NTU');
    document.getElementById('vW').textContent = fmt(st.wlOk, st.wl, '%');
    document.getElementById('vR').textContent = fmt(st.resOk, st.res, '%');

    if(!st.tempOk) setTile('tT','sT','crit','LOI CB');
    else if(st.tHi) setTile('tT','sT', st.sev>=2 ? 'crit' : 'warn', 'QUA NONG');
    else if(st.tLo) setTile('tT','sT', st.sev>=2 ? 'crit' : 'warn', 'QUA LANH');
    else setTile('tT','sT','ok','OK');

    if(!st.phOk) setTile('tP','sP','crit','LOI CB');
    else if(st.pHi) setTile('tP','sP', st.sev>=2 ? 'crit' : 'warn', 'pH CAO');
    else if(st.pLo) setTile('tP','sP', st.sev>=2 ? 'crit' : 'warn', 'pH THAP');
    else setTile('tP','sP','ok','OK');

    if(!st.turbOk) setTile('tU','sU','crit','LOI CB');
    else if(st.uHi) setTile('tU','sU', st.sev>=2 ? 'crit' : 'warn', 'NUOC DUC');
    else setTile('tU','sU','ok','OK');

    if(!st.wlOk) setTile('tW','sW','crit','LOI CB');
    else if(st.wHi) setTile('tW','sW', st.sev>=2 ? 'crit' : 'warn', 'SAP TRAN');
    else if(st.wLo) setTile('tW','sW', st.sev>=2 ? 'crit' : 'warn', 'SAP CAN');
    else setTile('tW','sW','ok','OK');

    if(!st.resOk) setTile('tR','sR','crit','LOI CB');
    else if(st.rLo) setTile('tR','sR','crit','BON DP THAP');
    else setTile('tR','sR','ok','OK');

    const envItems = [];
    if(st.tHi) envItems.push('Nhiet do QUA CAO: ' + st.temp.toFixed(1) + ' C');
    if(st.tLo) envItems.push('Nhiet do QUA THAP: ' + st.temp.toFixed(1) + ' C');
    if(st.pHi) envItems.push('Do pH QUA CAO: ' + st.ph.toFixed(2));
    if(st.pLo) envItems.push('Do pH QUA THAP: ' + st.ph.toFixed(2));
    if(st.uHi) envItems.push('Nuoc DUC CAO: ' + st.turb.toFixed(0) + ' NTU');
    if(st.wHi) envItems.push('Muc nuoc be CAO: ' + st.wl + '%');
    if(st.wLo) envItems.push('Muc nuoc be THAP: ' + st.wl + '%');
    if(st.rLo) envItems.push('Bon nuoc du phong THAP: ' + st.res + '%');
    const pEnv = document.getElementById('pEnv');
    if(envItems.length){
      pEnv.className = 'panel ' + (st.sev>=2 ? 'bad' : 'warn');
      fillList('lEnv', envItems);
    } else {
      pEnv.className = 'panel ok';
      fillList('lEnv', ['Moi truong nuoc: AN TOAN']);
    }

    const diagItems = [];
    if(!st.c6Online) diagItems.push('MAT KET NOI Node cam bien ESP32-C6 (>8s)');
    else {
      const badCb = [];
      if(!st.tempOk) badCb.push('DS18B20 (Nhiet do)');
      if(!st.phOk) badCb.push('Cam bien pH');
      if(!st.turbOk) badCb.push('Cam bien Do duc');
      if(!st.wlOk) badCb.push('Muc nuoc be');
      if(!st.resOk) badCb.push('Muc nuoc bon DP');
      if(badCb.length) diagItems.push('LOI CAM BIEN: ' + badCb.join(', '));
    }
    if(st.interlock) diagItems.push('KHOA AN TOAN: ' + st.reason);
    const pDiag = document.getElementById('pDiag');
    if(diagItems.length){
      pDiag.className = 'panel bad';
      fillList('lDiag', diagItems);
    } else {
      pDiag.className = 'panel ok';
      fillList('lDiag', ['Cam bien 5/5 OK · Khong khoa bom']);
    }

    const mFb = document.getElementById('mFb');
    if(!st.auto && !st.blynk && st.fbSec > 0){
      mFb.style.display='block';
      mFb.textContent='Mat mang o MANUAL: tu ve AUTO sau ' + st.fbRemain + 's (thao tac se reset bo dem)';
    } else mFb.style.display='none';

    const bm = document.getElementById('btnMode');
    bm.className = st.auto ? 'auto' : 'man';
    bm.textContent = st.auto ? 'DANG O AUTO -> BAM DE SANG MANUAL' : 'DANG O MANUAL -> BAM DE VE AUTO';
    document.getElementById('modeHint').textContent = st.auto
      ? 'Dang o AUTO: he thong tu dieu khien. Chuyen MANUAL de bat/tat tay.'
      : 'Dang o MANUAL: ban co the bat/tat doc lap 4 kenh ben duoi (van ap dung khoa chong tran/chay kho).';

    const vals = [st.in, st.out, st.air, st.fan];
    for(let i=0;i<4;i++){
      const b = document.getElementById('r'+i);
      b.disabled = st.auto;
      b.className = vals[i] ? 'on' : '';
      b.textContent = vals[i] ? 'DANG BAT' : 'DANG TAT';
    }
    const fi = document.getElementById('fbIn');
    if(document.activeElement !== fi) fi.value = st.fbSec;
  }catch(e){}
}
load();
setInterval(load, 2000);
</script>
</body>
</html>)HTML";

static void sanitizeJsonStr(const char* src, char* dst, size_t dstSize) {
  size_t w = 0;
  for (size_t r = 0; src != nullptr && src[r] != '\0' && w + 1 < dstSize; r++) {
    char c = src[r];
    if (c == '"' || c == '\\') c = ' ';
    if ((unsigned char)c < 0x20) c = ' ';
    dst[w++] = c;
  }
  dst[w] = '\0';
}

static void handleRoot() {
  g_server.send_P(200, "text/html; charset=utf-8", INDEX_HTML);
}

static void handleStateJson() {
  const SharedState& s = g_portalState;
  char safeReason[96];
  sanitizeJsonStr(s.actuators.interlockReason, safeReason, sizeof(safeReason));

  bool c6Online = true;
#if SENSOR_SOURCE_ESPNOW
  c6Online = espnowRxIsOnline();
#endif

  float temp = isfinite(s.reading.tempC) ? s.reading.tempC : 0.0f;
  float ph   = isfinite(s.reading.ph) ? s.reading.ph : 0.0f;
  float turb = isfinite(s.reading.turbidityNtu) ? s.reading.turbidityNtu : 0.0f;

  char json[768];
  snprintf(json, sizeof(json),
           "{\"temp\":%.1f,\"tempOk\":%s,\"ph\":%.2f,\"phOk\":%s,"
           "\"turb\":%.1f,\"turbOk\":%s,\"wl\":%d,\"wlOk\":%s,"
           "\"res\":%d,\"resOk\":%s,\"in\":%s,\"out\":%s,\"air\":%s,\"fan\":%s,"
           "\"auto\":%s,\"interlock\":%s,\"reason\":\"%s\","
           "\"tLo\":%s,\"tHi\":%s,\"pLo\":%s,\"pHi\":%s,\"uHi\":%s,"
           "\"wLo\":%s,\"wHi\":%s,\"rLo\":%s,\"sev\":%u,"
           "\"c6Online\":%s,\"blynk\":%s,\"wifi\":%s,"
           "\"fbSec\":%lu,\"fbRemain\":%lu,\"clients\":%u}",
           temp, s.reading.tempValid ? "true" : "false",
           ph, s.reading.phValid ? "true" : "false",
           turb, s.reading.turbValid ? "true" : "false",
           s.reading.waterLevelPct, s.reading.wlValid ? "true" : "false",
           s.reading.reserveWlPct, s.reading.reserveWlValid ? "true" : "false",
           s.actuators.pumpIn ? "true" : "false",
           s.actuators.pumpOut ? "true" : "false",
           s.actuators.aerator ? "true" : "false",
           s.actuators.aux ? "true" : "false",
           s.actuators.autoMode ? "true" : "false",
           s.actuators.interlockTripped ? "true" : "false",
           safeReason,
           s.alerts.tempLow ? "true" : "false",
           s.alerts.tempHigh ? "true" : "false",
           s.alerts.phLow ? "true" : "false",
           s.alerts.phHigh ? "true" : "false",
           s.alerts.turbHigh ? "true" : "false",
           s.alerts.wlLow ? "true" : "false",
           s.alerts.wlHigh ? "true" : "false",
           s.alerts.reserveLow ? "true" : "false",
           (unsigned)s.alerts.severity,
           c6Online ? "true" : "false",
           s.status.blynkConnected ? "true" : "false",
           s.status.wifiConnected ? "true" : "false",
           (unsigned long)s.config.fallbackSec,
           (unsigned long)s.status.offlineFallbackRemainSec,
           (unsigned)WiFi.softAPgetStationNum());
  g_server.send(200, "application/json", json);
}

static void handleMode() {
  if (!g_server.hasArg("auto")) {
    g_server.send(400, "application/json", "{\"ok\":false}");
    return;
  }
  g_portalCmd.hasModeCmd = true;
  g_portalCmd.autoMode = (g_server.arg("auto").toInt() != 0);
  g_portalCmd.fromLocalPortal = true;
  g_server.send(200, "application/json", "{\"ok\":true}");
}

static void handleRelay() {
  if (!g_server.hasArg("idx") || !g_server.hasArg("val")) {
    g_server.send(400, "application/json", "{\"ok\":false}");
    return;
  }
  int idx = g_server.arg("idx").toInt();
  if (idx < 0 || idx > 3) {
    g_server.send(400, "application/json", "{\"ok\":false}");
    return;
  }
  g_portalCmd.hasActuatorCmd[idx] = true;
  g_portalCmd.actuatorVal[idx] = (g_server.arg("val").toInt() != 0);
  g_portalCmd.fromLocalPortal = true;
  g_server.send(200, "application/json", "{\"ok\":true}");
}

static void handleUnlock() {
  g_portalCmd.hasUnlockCmd = true;
  g_portalCmd.fromLocalPortal = true;
  g_server.send(200, "application/json", "{\"ok\":true}");
}

static void handleFallback() {
  if (!g_server.hasArg("sec")) {
    g_server.send(400, "application/json", "{\"ok\":false}");
    return;
  }
  long sec = g_server.arg("sec").toInt();
  if (sec != 0 && (sec < 30 || sec > 86400)) {
    g_server.send(400, "application/json", "{\"ok\":false,\"err\":\"0 or 30..86400\"}");
    return;
  }
  g_portalCmd.hasFallbackSecCmd = true;
  g_portalCmd.fallbackSec = (uint32_t)sec;
  g_portalCmd.fromLocalPortal = true;
  g_server.send(200, "application/json", "{\"ok\":true}");
}

static void registerRoutesOnce() {
  if (g_routesReady) return;
  g_server.on("/", HTTP_GET, handleRoot);
  g_server.on("/api/state", HTTP_GET, handleStateJson);
  g_server.on("/api/mode", HTTP_POST, handleMode);
  g_server.on("/api/relay", HTTP_POST, handleRelay);
  g_server.on("/api/unlock", HTTP_POST, handleUnlock);
  g_server.on("/api/fallback", HTTP_POST, handleFallback);
  g_server.onNotFound(handleRoot);
  g_routesReady = true;
}

static void startSoftAp() {
  if (g_apActive) return;
  uint8_t ch = (uint8_t)WiFi.channel();
  if (ch < 1 || ch > 13) ch = 1;

  if (WiFi.getMode() != WIFI_AP_STA) {
    WiFi.mode(WIFI_AP_STA);
  }
  if (WiFi.softAP(LOCAL_PORTAL_AP_SSID, LOCAL_PORTAL_AP_PASS, ch, 0, 4)) {
    registerRoutesOnce();
    g_server.begin();
    g_apActive = true;
    Serial.printf("[PORTAL] Da mo Wi-Fi cuc bo '%s' (pass: %s) tai http://%s | Ch=%u\n",
                  LOCAL_PORTAL_AP_SSID, LOCAL_PORTAL_AP_PASS,
                  WiFi.softAPIP().toString().c_str(), ch);
  } else {
    Serial.println(F("[PORTAL] LOI khoi tao Wi-Fi SoftAP!"));
  }
}

static void stopSoftAp() {
  if (!g_apActive) return;
  g_server.stop();
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_STA);
  g_apActive = false;
  Serial.println(F("[PORTAL] Da tat Wi-Fi cuc bo, quay lai che do STA."));
}

void localPortalInit() {
  g_apActive          = false;
  g_forcedMode        = -1;
  g_offlineSinceMs    = 0;
  g_onlineIdleSinceMs = 0;
  memset(&g_portalCmd, 0, sizeof(g_portalCmd));
}

void localPortalForce(int8_t mode) {
  g_forcedMode = mode;
  if (mode == 1) {
    startSoftAp();
  } else if (mode == 0) {
    stopSoftAp();
  }
}

bool localPortalIsActive() {
  return g_apActive;
}

void localPortalLoop(const SharedState& snapshot,
                     bool blynkConnected,
                     bool wifiConfigured,
                     RemoteCommand& outCmd) {
  g_portalState = snapshot;
  uint32_t nowMs = millis();

  if (g_forcedMode == 1) {
    if (!g_apActive) startSoftAp();
  } else if (g_forcedMode == 0) {
    if (g_apActive) stopSoftAp();
  } else {
    if (blynkConnected) {
      g_offlineSinceMs = 0;
      if (g_apActive) {
        if (WiFi.softAPgetStationNum() == 0) {
          if (g_onlineIdleSinceMs == 0) g_onlineIdleSinceMs = nowMs;
          if ((nowMs - g_onlineIdleSinceMs) >= 15000UL) {
            stopSoftAp();
            g_onlineIdleSinceMs = 0;
          }
        } else {
          g_onlineIdleSinceMs = 0;
        }
      }
    } else {
      g_onlineIdleSinceMs = 0;
      if (g_offlineSinceMs == 0) g_offlineSinceMs = nowMs;
      uint32_t delayMs = wifiConfigured ? LOCAL_PORTAL_ACTIVATION_DELAY_MS : 2000UL;
      if (!g_apActive && (nowMs - g_offlineSinceMs) >= delayMs) {
        startSoftAp();
      }
    }
  }

  if (g_apActive) {
    g_server.handleClient();
  }

  outCmd = g_portalCmd;
  memset(&g_portalCmd, 0, sizeof(g_portalCmd));
}

#else

void localPortalInit() {}
void localPortalForce(int8_t mode) { (void)mode; }
bool localPortalIsActive() { return false; }
void localPortalLoop(const SharedState& snapshot,
                     bool blynkConnected,
                     bool wifiConfigured,
                     RemoteCommand& outCmd) {
  (void)snapshot;
  (void)blynkConnected;
  (void)wifiConfigured;
  memset(&outCmd, 0, sizeof(outCmd));
}

#endif
