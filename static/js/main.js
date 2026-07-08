/* 방랑자의 지도 — Three.js 3D 대한민국 지도 + 랜덤 여행지 룰렛 */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

// ============ 상수 ============
const CENTER = [127.8, 36.0];          // 투영 기준점 (경도, 위도)
const SCALE = 14;                       // 도(deg) → 씬 유닛 배율
const EXTRUDE_DEPTH = 0.85;             // 지역 두께
const POP_SCALE = 2.6;                  // 당첨 지역이 솟는 배율
const COS_LAT = Math.cos(CENTER[1] * Math.PI / 180);

// 시도별 파스텔 팔레트 (통계청 코드 앞 2자리 기준)
const PROVINCE_COLORS = {
  '11': 0x8fb4ff, '21': 0x6fd3c7, '22': 0xf2a2b8, '23': 0x9ed08c,
  '24': 0xc9a6f2, '25': 0xffc98a, '26': 0x88c8f0, '29': 0xb8e07d,
  '31': 0x7fa8f0, '32': 0x84d6a8, '33': 0xe8c07a, '34': 0xf0b090,
  '35': 0xd8a8e0, '36': 0x78c8d8, '37': 0xe0b878, '38': 0x90c090,
  '39': 0xf59f8a,
};
const VISITED_COLOR = 0xffb84d;         // 방문한 지역 색 (스탬프)

// ============ 전역 상태 ============
let scene, camera, renderer, controls, raycaster, pointer;
let mapGroup;                            // 모든 지역 메쉬의 부모
const meshesByCode = new Map();          // 시군구 코드 → 메쉬
const meshesByDest = new Map();          // 여행지 id → [메쉬...]
let destinations = [];                   // /api/destinations 결과
let hoveredMesh = null;
let selectedDest = null;                 // 현재 선택된 여행지 (info 포함)
let spinning = false;
const tweens = [];                       // 진행 중인 애니메이션
const visited = new Set();               // 로그인 사용자의 방문완료 여행지 id (서버 DB 동기화)
let currentUser = null;                  // { id, username } | null

const $ = (id) => document.getElementById(id);

// ============ 유틸 ============
function project([lon, lat]) {
  return [(lon - CENTER[0]) * COS_LAT * SCALE, (lat - CENTER[1]) * SCALE];
}

function easeInOutCubic(t) { return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
function easeOutBack(t) { const c = 1.70158; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); }

function addTween({ duration, onUpdate, onComplete, ease = easeInOutCubic }) {
  tweens.push({ start: performance.now(), duration, onUpdate, onComplete, ease });
}

function updateTweens(now) {
  for (let i = tweens.length - 1; i >= 0; i--) {
    const tw = tweens[i];
    const t = Math.min((now - tw.start) / tw.duration, 1);
    tw.onUpdate(tw.ease(t), t);
    if (t >= 1) { tweens.splice(i, 1); tw.onComplete && tw.onComplete(); }
  }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ============ 씬 구성 ============
function initScene() {
  const container = $('scene-container');
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0b1026);
  scene.fog = new THREE.Fog(0x0b1026, 120, 260);

  camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 500);
  camera.position.set(0, 62, 52);

  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(innerWidth, innerHeight);
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  container.appendChild(renderer.domElement);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.minDistance = 15;
  controls.maxDistance = 150;
  controls.maxPolarAngle = Math.PI * 0.47;
  controls.target.set(0, 0, 2);

  // 조명
  scene.add(new THREE.AmbientLight(0xaabbff, 0.55));
  const sun = new THREE.DirectionalLight(0xfff4e0, 1.6);
  sun.position.set(-45, 70, 35);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  const s = 70;
  Object.assign(sun.shadow.camera, { left: -s, right: s, top: s, bottom: -s, far: 220 });
  scene.add(sun);
  const rim = new THREE.DirectionalLight(0x6688ff, 0.5);
  rim.position.set(50, 30, -40);
  scene.add(rim);

  // 바다 (은은한 원판)
  const sea = new THREE.Mesh(
    new THREE.CircleGeometry(160, 64),
    new THREE.MeshStandardMaterial({ color: 0x101b3f, roughness: 0.85, metalness: 0.1 })
  );
  sea.rotation.x = -Math.PI / 2;
  sea.position.y = -0.35;
  sea.receiveShadow = true;
  scene.add(sea);

  // 별
  const starGeo = new THREE.BufferGeometry();
  const starPos = new Float32Array(600 * 3);
  for (let i = 0; i < 600; i++) {
    const r = 180 + Math.random() * 60;
    const th = Math.random() * Math.PI * 2;
    const ph = Math.random() * Math.PI * 0.5;
    starPos[i * 3] = r * Math.sin(ph) * Math.cos(th);
    starPos[i * 3 + 1] = r * Math.cos(ph) * 0.6 + 10;
    starPos[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
  }
  starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3));
  scene.add(new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0x8899cc, size: 0.5, sizeAttenuation: true })));

  raycaster = new THREE.Raycaster();
  pointer = new THREE.Vector2(-10, -10);

  addEventListener('resize', () => {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  });
}

// ============ GeoJSON → 3D 지도 ============
function buildMap(geojson) {
  mapGroup = new THREE.Group();
  mapGroup.rotation.x = -Math.PI / 2; // z-up(돌출) → y-up

  for (const feat of geojson.features) {
    const { code, name } = feat.properties;
    const geom = feat.geometry;
    const polys = geom.type === 'Polygon' ? [geom.coordinates] : geom.coordinates;

    const shapes = [];
    for (const rings of polys) {
      const outer = rings[0].map((c) => new THREE.Vector2(...project(c)));
      const shape = new THREE.Shape(outer);
      for (let h = 1; h < rings.length; h++) {
        shape.holes.push(new THREE.Path(rings[h].map((c) => new THREE.Vector2(...project(c)))));
      }
      shapes.push(shape);
    }

    const geometry = new THREE.ExtrudeGeometry(shapes, {
      depth: EXTRUDE_DEPTH, bevelEnabled: true,
      bevelThickness: 0.06, bevelSize: 0.04, bevelSegments: 1,
    });

    const baseColor = new THREE.Color(PROVINCE_COLORS[code.slice(0, 2)] || 0x999999);
    const material = new THREE.MeshStandardMaterial({
      color: baseColor.clone(), roughness: 0.65, metalness: 0.12,
      emissive: 0x000000, transparent: true, opacity: 1,
    });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.userData = { code, name, baseColor };
    mapGroup.add(mesh);
    meshesByCode.set(code, mesh);

    // 상단 외곽선
    const lineMat = new THREE.LineBasicMaterial({ color: 0x0b1026, transparent: true, opacity: 0.5 });
    for (const rings of polys) {
      const pts = rings[0].map((c) => {
        const [x, y] = project(c);
        return new THREE.Vector3(x, y, EXTRUDE_DEPTH + 0.07);
      });
      mesh.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), lineMat));
    }
  }
  scene.add(mapGroup);
}

// 여행지 id → 메쉬 목록 연결, 방문 표시 반영
function linkDestinations() {
  for (const d of destinations) {
    const meshes = d.codes.map((c) => meshesByCode.get(c)).filter(Boolean);
    meshes.forEach((m) => { m.userData.destId = d.id; m.userData.destName = d.name; m.userData.province = d.province; });
    meshesByDest.set(d.id, meshes);
  }
  updateVisitedUI();
}

function paintAllVisited() {
  for (const m of mapGroup.children) m.material.color.copy(m.userData.baseColor);
  visited.forEach((id) => paintVisited(id, true));
}

function paintVisited(destId, isVisited) {
  const meshes = meshesByDest.get(destId) || [];
  for (const m of meshes) {
    const target = isVisited ? new THREE.Color(VISITED_COLOR) : m.userData.baseColor;
    m.material.color.copy(target);
  }
}

// ============ 하이라이트 / 선택 ============
function setDestEmissive(destId, color, intensity = 1) {
  for (const m of meshesByDest.get(destId) || []) {
    m.material.emissive.setHex(color);
    m.material.emissiveIntensity = intensity;
  }
}

function clearSelection() {
  if (!selectedDest) return;
  const id = selectedDest.id;
  setDestEmissive(id, 0x000000);
  for (const m of meshesByDest.get(id) || []) {
    addTween({
      duration: 500,
      onUpdate: (e) => { m.scale.z = m.scale.z + (1 - m.scale.z) * e; },
      onComplete: () => { m.scale.z = 1; },
    });
  }
  selectedDest = null;
}

function popDestination(destId) {
  for (const m of meshesByDest.get(destId) || []) {
    const from = m.scale.z;
    addTween({
      duration: 900, ease: easeOutBack,
      onUpdate: (e) => { m.scale.z = from + (POP_SCALE - from) * e; },
    });
  }
  setDestEmissive(destId, 0xff9a3c, 0.55);
}

// 여행지 중심으로 카메라 비행
function flyTo(destId) {
  const box = new THREE.Box3();
  for (const m of meshesByDest.get(destId) || []) box.expandByObject(m);
  const center = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3()).length();
  const dist = Math.max(size * 2.2, 18);

  const camFrom = camera.position.clone();
  const camTo = center.clone().add(new THREE.Vector3(0, dist * 0.85, dist * 0.7));
  const tgtFrom = controls.target.clone();

  addTween({
    duration: 1400,
    onUpdate: (e) => {
      camera.position.lerpVectors(camFrom, camTo, e);
      controls.target.lerpVectors(tgtFrom, center, e);
    },
  });
}

// ============ 결과 패널 ============
function showResult(dest) {
  const info = dest.info;
  $('r-province').textContent = dest.province;
  $('r-name').textContent = dest.name;
  $('r-tagline').textContent = info.tagline || '';
  $('r-desc').textContent = info.description || '';

  const fillChips = (ulId, wrapId, items) => {
    const ul = $(ulId);
    ul.innerHTML = '';
    (items || []).forEach((s) => {
      const li = document.createElement('li');
      li.textContent = s;
      ul.appendChild(li);
    });
    $(wrapId).style.display = items && items.length ? '' : 'none';
  };
  fillChips('r-spots', 'r-spots-wrap', info.spots);
  fillChips('r-foods', 'r-foods-wrap', info.foods);

  $('r-season').textContent = info.season ? `🌸 추천 시기: ${info.season}` : '';
  $('r-tags').textContent = (info.tags || []).map((t) => `#${t}`).join(' ');

  const q = dest.province === dest.name ? dest.name : `${dest.province} ${dest.name}`;
  $('r-naver').href = `https://search.naver.com/search.naver?query=${encodeURIComponent(q + ' 여행')}`;
  $('r-map').href = `https://map.naver.com/p/search/${encodeURIComponent(q)}`;

  updateVisitButton(dest.id);
  $('result-panel').classList.remove('hidden');
}

function updateVisitButton(destId) {
  const btn = $('visit-toggle');
  const done = visited.has(destId);
  btn.textContent = done ? '⭐ 정복 완료! (취소하려면 클릭)' : '🏁 여기 가봤어요!';
  btn.classList.toggle('visited', done);
}

function updateVisitedUI() {
  $('visited-count').textContent = visited.size;
  $('dest-total').textContent = destinations.length;
  const pct = destinations.length ? (visited.size / destinations.length) * 100 : 0;
  $('progress-bar').style.width = `${pct}%`;
}

// ============ 선택 로직 ============
async function selectDestination(dest, { fly = true, pop = true } = {}) {
  clearSelection();
  selectedDest = dest;
  if (pop) popDestination(dest.id);
  else setDestEmissive(dest.id, 0xff9a3c, 0.4);
  if (fly) flyTo(dest.id);
  showResult(dest);
}

// ============ 룰렛 (랜덤 뽑기) ============
async function spinRandom() {
  if (spinning || !destinations.length) return;
  spinning = true;
  const btn = $('spin-btn');
  btn.disabled = true;
  btn.classList.add('spinning');
  $('result-panel').classList.add('hidden');
  clearSelection();

  const params = new URLSearchParams();
  const prov = $('province-select').value;
  const seas = $('season-select').value;
  if (prov) params.set('province', prov);
  if (seas) params.set('season', seas);
  if ($('curated-only').checked) params.set('curated_only', '1');
  if ($('exclude-visited').checked && visited.size) params.set('exclude', [...visited].join(','));

  let target;
  try {
    const res = await fetch(`/api/random?${params}`);
    if (!res.ok) throw new Error((await res.json()).error || '추첨 실패');
    target = await res.json();
  } catch (err) {
    alert(err.message || '여행지를 불러오지 못했습니다.');
    spinning = false; btn.disabled = false; btn.classList.remove('spinning');
    return;
  }

  // 룰렛: 필터 풀 안에서 점점 느리게 하이라이트
  let pool = destinations;
  if (prov) pool = pool.filter((d) => d.province === prov);
  if (pool.length < 2) pool = destinations;

  const STEPS = 20;
  let last = null;
  for (let i = 0; i < STEPS; i++) {
    if (last) setDestEmissive(last.id, 0x000000);
    last = pool[Math.floor(Math.random() * pool.length)];
    setDestEmissive(last.id, 0xffffff, 0.8);
    await sleep(55 + 320 * Math.pow(i / STEPS, 2.2));
  }
  if (last) setDestEmissive(last.id, 0x000000);

  await selectDestination(target, { fly: true, pop: true });
  spinning = false;
  btn.disabled = false;
  btn.classList.remove('spinning');
}

// ============ 포인터 인터랙션 ============
function initPointerEvents() {
  const tooltip = $('tooltip');
  let downPos = null;

  renderer.domElement.addEventListener('pointermove', (e) => {
    pointer.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
    tooltip.style.left = `${e.clientX}px`;
    tooltip.style.top = `${e.clientY}px`;
  });

  renderer.domElement.addEventListener('pointerdown', (e) => { downPos = [e.clientX, e.clientY]; });

  renderer.domElement.addEventListener('pointerup', async (e) => {
    if (!downPos || spinning) return;
    const moved = Math.hypot(e.clientX - downPos[0], e.clientY - downPos[1]);
    downPos = null;
    if (moved > 6 || !hoveredMesh) return; // 드래그(회전)였으면 무시
    const destId = hoveredMesh.userData.destId;
    try {
      const res = await fetch(`/api/destination/${encodeURIComponent(destId)}`);
      if (res.ok) selectDestination(await res.json(), { fly: false, pop: true });
    } catch { /* 무시 */ }
  });
}

function updateHover() {
  if (!mapGroup || spinning) return;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(mapGroup.children, false);
  const mesh = hits.length ? hits[0].object : null;
  if (mesh === hoveredMesh) return;

  const tooltip = $('tooltip');
  if (hoveredMesh && (!selectedDest || hoveredMesh.userData.destId !== selectedDest.id)) {
    setDestEmissive(hoveredMesh.userData.destId, 0x000000);
  }
  hoveredMesh = mesh;
  if (mesh) {
    const { destId, destName, province, name } = mesh.userData;
    if (!selectedDest || destId !== selectedDest.id) setDestEmissive(destId, 0x445588, 0.9);
    // 여행지 이름과 실제 폴리곤 이름이 다르면(예: 울릉군 destination 안의 '독도') 함께 표기
    const label = (name !== destName && !name.startsWith(destName)) ? `${destName} (${name})` : destName;
    tooltip.innerHTML = `<span class="t-prov">${province}</span>${label}`;
    tooltip.classList.remove('hidden');
    document.body.style.cursor = 'pointer';
  } else {
    tooltip.classList.add('hidden');
    document.body.style.cursor = '';
  }
}

// ============ 로그인 / 방문완료(DB) ============
async function fetchMe() {
  const res = await fetch('/api/auth/me');
  return res.ok ? res.json() : null;
}

async function fetchVisited() {
  const res = await fetch('/api/visited');
  if (!res.ok) return [];
  return (await res.json()).visited;
}

function setAuthUI(user) {
  currentUser = user;
  $('auth-guest').classList.toggle('hidden', !!user);
  $('auth-user').classList.toggle('hidden', !user);
  if (user) $('auth-username').textContent = user.username;
}

async function refreshVisitedFromServer() {
  visited.clear();
  if (currentUser) (await fetchVisited()).forEach((id) => visited.add(id));
  paintAllVisited();
  updateVisitedUI();
  if (selectedDest) updateVisitButton(selectedDest.id);
}

let authMode = 'login'; // 'login' | 'register'

function openAuthModal(mode) {
  authMode = mode;
  $('auth-error').classList.add('hidden');
  $('auth-form').reset();
  const isLogin = mode === 'login';
  $('auth-modal-title').textContent = isLogin ? '로그인' : '회원가입';
  $('auth-submit-btn').textContent = isLogin ? '로그인' : '회원가입';
  $('auth-email-field').classList.toggle('hidden', isLogin);
  $('auth-switch-text').textContent = isLogin ? '계정이 없으신가요?' : '이미 계정이 있으신가요?';
  $('auth-switch-link').textContent = isLogin ? '회원가입' : '로그인';
  $('auth-password-input').setAttribute('autocomplete', isLogin ? 'current-password' : 'new-password');
  $('auth-modal').classList.remove('hidden');
  $('auth-username-input').focus();
}

function closeAuthModal() { $('auth-modal').classList.add('hidden'); }

async function submitAuthForm(e) {
  e.preventDefault();
  const username = $('auth-username-input').value.trim();
  const password = $('auth-password-input').value;
  const email = $('auth-email-input').value.trim();
  const errBox = $('auth-error');
  errBox.classList.add('hidden');

  const endpoint = authMode === 'login' ? '/api/auth/login' : '/api/auth/register';
  const body = authMode === 'login' ? { username, password } : { username, password, email };

  try {
    const res = await fetch(endpoint, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || '처리 중 오류가 발생했습니다.');
    setAuthUI(data);
    await refreshVisitedFromServer();
    closeAuthModal();
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove('hidden');
  }
}

async function logout() {
  await fetch('/api/auth/logout', { method: 'POST' });
  setAuthUI(null);
  await refreshVisitedFromServer();
}

async function toggleVisit() {
  if (!selectedDest) return;
  if (!currentUser) { openAuthModal('login'); return; }
  const id = selectedDest.id;
  const already = visited.has(id);
  const res = await fetch(`/api/visited/${encodeURIComponent(id)}`, { method: already ? 'DELETE' : 'POST' });
  if (!res.ok) return;
  if (already) visited.delete(id); else visited.add(id);
  paintVisited(id, visited.has(id));
  updateVisitButton(id);
  updateVisitedUI();
}

// ============ UI 초기화 ============
function initUI(provinces, seasons) {
  const provSel = $('province-select');
  for (const p of provinces) {
    const opt = document.createElement('option');
    opt.value = p; opt.textContent = p;
    provSel.appendChild(opt);
  }
  const seasonSel = $('season-select');
  for (const s of seasons) {
    const opt = document.createElement('option');
    opt.value = s; opt.textContent = `${s === '봄' ? '🌸' : s === '여름' ? '🌊' : s === '가을' ? '🍁' : '❄️'} ${s}`;
    seasonSel.appendChild(opt);
  }

  $('spin-btn').addEventListener('click', spinRandom);
  $('close-result').addEventListener('click', () => {
    $('result-panel').classList.add('hidden');
    clearSelection();
  });
  $('visit-toggle').addEventListener('click', toggleVisit);

  $('open-login').addEventListener('click', () => openAuthModal('login'));
  $('open-register').addEventListener('click', () => openAuthModal('register'));
  $('logout-btn').addEventListener('click', logout);
  $('auth-modal-close').addEventListener('click', closeAuthModal);
  $('auth-modal').addEventListener('click', (e) => { if (e.target.id === 'auth-modal') closeAuthModal(); });
  $('auth-switch-link').addEventListener('click', (e) => {
    e.preventDefault();
    openAuthModal(authMode === 'login' ? 'register' : 'login');
  });
  $('auth-form').addEventListener('submit', submitAuthForm);
}

// ============ 렌더 루프 ============
function animate() {
  requestAnimationFrame(animate);
  updateTweens(performance.now());
  updateHover();
  controls.update();
  renderer.render(scene, camera);
}

// ============ 부트스트랩 ============
(async function main() {
  initScene();
  const [geoRes, destRes, me] = await Promise.all([fetch('/api/map'), fetch('/api/destinations'), fetchMe()]);
  const geojson = await geoRes.json();
  const destData = await destRes.json();
  destinations = destData.destinations;

  buildMap(geojson);
  linkDestinations();
  initUI(destData.provinces, destData.seasons);
  initPointerEvents();
  animate();

  setAuthUI(me);
  await refreshVisitedFromServer();

  // 등장 애니메이션: 지도가 아래에서 떠오름
  mapGroup.position.y = -6;
  const from = -6;
  addTween({ duration: 1200, ease: easeOutBack, onUpdate: (e) => { mapGroup.position.y = from * (1 - e); } });

  $('loading').classList.add('done');
})();
