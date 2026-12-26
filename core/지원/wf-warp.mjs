// WeddingFit 보정 엔진 — 화면 미리보기(renderer)와 내보내기(main)가 같은 코드를 쓴다.
// 좌표 단위: 사진 폭 = 1 (x: 0~1, y: 0~h/w). 변위장은 격자 칸 단위이고 "결과(p) = 원본(p + d(p))".

export const GRID_LONG = 640;
export const gridSize = (w, h) => (w >= h ? [GRID_LONG, Math.max(8, Math.round(GRID_LONG * h / w))] : [Math.max(8, Math.round(GRID_LONG * w / h)), GRID_LONG]);

export const BODY_DEFS = [
  { key: 'jaw', group: '얼굴', label: '얼굴 갸름하게', hint: '턱선·볼을 안쪽으로' },
  { key: 'chin', group: '얼굴', label: '턱 넣기', hint: '턱 끝을 위로 (음수는 길게)' },
  { key: 'head', group: '얼굴', label: '머리 작게', hint: '머리 전체 크기' },
  { key: 'eye', group: '얼굴', label: '눈두덩 그늘 밝게', hint: '눈구덩이 그늘 완화' },
  { key: 'undereye', group: '얼굴', label: '눈밑 그늘 밝게', hint: '다크서클 완화' },
  { key: 'neck', group: '상체', label: '목 가늘게', hint: '목 옆선을 안쪽으로' },
  { key: 'shoulder', group: '상체', label: '어깨 올리기', hint: '어깨 끝을 위로' },
  { key: 'shoulderW', group: '상체', label: '어깨 넓이', hint: '양수는 넓게, 음수는 좁게' },
  { key: 'trap', group: '상체', label: '승모근 줄이기', hint: '목~어깨 경사를 아래로' },
  { key: 'arm', group: '상체', label: '팔 슬림', hint: '팔 윤곽을 안쪽으로' },
  { key: 'dressTop', group: '옷', label: '드레스 윗단 올리기', hint: '피부와 맞닿는 드레스 윗선을 위로 (작업자가 가장 자주 하는 옷 보정)' },
  { key: 'dressSide', group: '옷', label: '옷 옆선 넓히기', hint: '팔 옆 옷 경계를 피부 쪽으로 (겨드랑이 살 가림)' },
  { key: 'waist', group: '하체', label: '허리 슬림', hint: '허리선을 안쪽으로' },
  { key: 'hip', group: '하체', label: '골반 라인', hint: '양수는 바깥으로 (S라인)' },
  { key: 'legs', group: '하체', label: '다리 길게', hint: '골반 아래를 늘림' },
];
export const SKIN_DEFS = [
  { key: 'smooth', label: '피부 결 정리', hint: '얼룩·요철만 줄이고 모공 질감은 그대로 둡니다' },
  { key: 'blemish', label: '잡티 완화', hint: '작고 어두운 점·트러블 자국을 옅게' },
  { key: 'tone', label: '피부톤 균일', hint: '붉은기·얼룩진 색을 고르게 (밝기는 그대로)' },
  { key: 'bright', label: '피부 밝게', hint: '피부 영역만 살짝 밝게' },
];
export const emptySkin = () => Object.fromEntries(SKIN_DEFS.map((d) => [d.key, 0]));
export const emptyBody = () => Object.fromEntries(BODY_DEFS.map((d) => [d.key, 0]));
export const TOOL_LABEL = { push: '밀기', pucker: '오목', bloat: '볼록', recon: '복원', smooth: '매끄럽게', freeze: '고정 마스크', thaw: '고정 해제', light: '밝기 브러시', heal: '스팟 힐', patch: '패치', line: '직선 펴기', shift: '윤곽 이동' };

const fall = (t) => (t >= 1 ? 0 : (1 - t * t) * (1 - t * t));
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

export class Field {
  constructor(gw, gh) { this.gw = gw; this.gh = gh; const n = gw * gh; this.dx = new Float32Array(n); this.dy = new Float32Array(n); this.fz = new Float32Array(n); this.lt = new Float32Array(n); this.tx = new Float32Array(n); this.ty = new Float32Array(n); this.amt = 1; this.B = null; this.pm = null; this.sep = false; this.act = null; this.pxw = 0; } // amt: 리퀴파이 강도(전체 변형에 곱하는 배율)
  reset() { this.dx.fill(0); this.dy.fill(0); this.fz.fill(0); this.lt.fill(0); this.B?.reset(); }
  // 인물 마스크 값 (0~1, 흐린 가장자리). 좌표는 폭 단위
  pmAt(xn, yn) { const m = this.pm; if (!m) return 0; const x = clamp(xn * m.w - 0.5, 0, m.w - 1), y = clamp(yn * m.w - 0.5, 0, m.h - 1), x0 = x | 0, y0 = y | 0, x1 = Math.min(m.w - 1, x0 + 1), y1 = Math.min(m.h - 1, y0 + 1), fx = x - x0, fy = y - y0, d = m.data; return (d[y0 * m.w + x0] * (1 - fx) + d[y0 * m.w + x1] * fx) * (1 - fy) + (d[y1 * m.w + x0] * (1 - fx) + d[y1 * m.w + x1] * fx) * fy; }
  // 인물 변형이 있는 곳(원본 px 기준 이동량을 넓히고 흐린 값). 배경 분리 합성은 여기서만 일어난다
  makeAct() {
    const { gw, gh, dx, dy, tx, ty } = this, n = gw * gh, a = this.act ||= new Float32Array(n), k = this.amt / gw * (this.pxw || gw), R = 5;
    for (let i = 0; i < n; i++) tx[i] = Math.hypot(dx[i], dy[i]) * k;
    for (let y = 0; y < gh; y++) for (let x = 0; x < gw; x++) { let m = 0; for (let q = Math.max(0, x - R); q <= Math.min(gw - 1, x + R); q++) { const v = tx[y * gw + q]; if (v > m) m = v; } ty[y * gw + x] = m; }
    for (let x = 0; x < gw; x++) for (let y = 0; y < gh; y++) { let m = 0; for (let q = Math.max(0, y - R); q <= Math.min(gh - 1, y + R); q++) { const v = ty[q * gw + x]; if (v > m) m = v; } a[y * gw + x] = m; }
    return a;
  }
  bil(a, x, y) {
    const gw = this.gw, gh = this.gh; x = clamp(x, 0, gw - 1); y = clamp(y, 0, gh - 1);
    const x0 = x | 0, y0 = y | 0, x1 = x0 + 1 < gw ? x0 + 1 : x0, y1 = y0 + 1 < gh ? y0 + 1 : y0, fx = x - x0, fy = y - y0;
    const p = a[y0 * gw + x0], q = a[y0 * gw + x1], r = a[y1 * gw + x0], s = a[y1 * gw + x1];
    return (p + (q - p) * fx) * (1 - fy) + (r + (s - r) * fx) * fy;
  }
  // 화면(결과) 좌표 → 원본 좌표 (폭 단위)
  toSrc(xn, yn) {
    const gx = xn * this.gw - 0.5, gy = yn * this.gw - 0.5, g = this.gw, B = this.B, bx = B ? B.bil(B.dx, gx, gy) / g : 0, by = B ? B.bil(B.dy, gx, gy) / g : 0, fx = xn + bx + this.bil(this.dx, gx, gy) * this.amt / g, fy = yn + by + this.bil(this.dy, gx, gy) * this.amt / g;
    return this.sep && this.pmAt(fx, fy) < 0.4 ? [xn + bx, yn + by] : [fx, fy]; // 배경 분리 중 인물이 아닌 곳은 배경 좌표
  }
  // 내용물을 m(p)만큼 옮긴다: d'(p) = d(p − m) − m. mv(x, y, out)가 격자 칸 단위 이동을 채운다.
  compose(x0, y0, x1, y1, mv, useFreeze = true) {
    const { gw, gh, dx, dy, tx, ty, fz } = this; x0 = clamp(Math.floor(x0), 0, gw - 1); y0 = clamp(Math.floor(y0), 0, gh - 1); x1 = clamp(Math.ceil(x1), 0, gw - 1); y1 = clamp(Math.ceil(y1), 0, gh - 1);
    const o = [0, 0];
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const i = y * gw + x; o[0] = 0; o[1] = 0; mv(x, y, o); let mx = o[0], my = o[1];
      if (useFreeze && fz[i] > 0) { const k = 1 - fz[i]; mx *= k; my *= k; }
      if (mx === 0 && my === 0) { tx[i] = dx[i]; ty[i] = dy[i]; } else { tx[i] = this.bil(dx, x - mx, y - my) - mx; ty[i] = this.bil(dy, x - mx, y - my) - my; }
    }
    for (let y = y0; y <= y1; y++) { const a = y * gw + x0, b = y * gw + x1 + 1; dx.set(tx.subarray(a, b), a); dy.set(ty.subarray(a, b), a); }
    return [x0, y0, x1, y1];
  }
  each(cx, cy, r, fn) {
    const { gw, gh } = this; const x0 = clamp(Math.floor(cx - r), 0, gw - 1), x1 = clamp(Math.ceil(cx + r), 0, gw - 1), y0 = clamp(Math.floor(cy - r), 0, gh - 1), y1 = clamp(Math.ceil(cy + r), 0, gh - 1);
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) { const w = fall(Math.hypot(x - cx, y - cy) / r); if (w > 0) fn(y * gw + x, w, x, y); }
  }
  // 붓 한 번 찍기 (격자 좌표). vx, vy는 밀기에서만 쓴다.
  dab(t, cx, cy, r, p, vx = 0, vy = 0) {
    const { gw, dx, dy, fz, lt } = this; r = Math.max(r, 1.2);
    if (t === 'push') this.compose(cx - r, cy - r, cx + r, cy + r, (x, y, o) => { const w = fall(Math.hypot(x - cx, y - cy) / r) * p; o[0] = vx * w; o[1] = vy * w; });
    else if (t === 'pucker' || t === 'bloat') { const k = (t === 'pucker' ? 0.07 : -0.07) * p; this.compose(cx - r, cy - r, cx + r, cy + r, (x, y, o) => { const w = fall(Math.hypot(x - cx, y - cy) / r) * k; o[0] = (cx - x) * w; o[1] = (cy - y) * w; }); }
    else if (t === 'recon') this.each(cx, cy, r, (i, w) => { const k = 1 - Math.min(1, w * 0.18 * p) * (1 - fz[i]); dx[i] *= k; dy[i] *= k; });
    else if (t === 'smooth') {
      const { tx, ty, gh } = this; const list = [];
      this.each(cx, cy, r, (i, w, x, y) => { let sx = 0, sy = 0, n = 0; for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) { const xx = x + a, yy = y + b; if (xx < 0 || yy < 0 || xx >= gw || yy >= gh) continue; sx += dx[yy * gw + xx]; sy += dy[yy * gw + xx]; n++; } const k = Math.min(1, w * 0.6 * p) * (1 - fz[i]); tx[i] = dx[i] + (sx / n - dx[i]) * k; ty[i] = dy[i] + (sy / n - dy[i]) * k; list.push(i); });
      for (const i of list) { dx[i] = tx[i]; dy[i] = ty[i]; }
    } else if (t === 'freeze') this.each(cx, cy, r, (i, w) => { fz[i] = Math.min(1, fz[i] + w * p * 0.5); });
    else if (t === 'thaw') this.each(cx, cy, r, (i, w) => { fz[i] = Math.max(0, fz[i] - w * p * 0.5); });
    else if (t === 'light') this.each(cx, cy, r, (i, w) => { lt[i] = clamp(lt[i] + w * p * 0.05, -1.2, 1.2); });
  }
  // 붓질 한 구간 (폭 단위 좌표). 밀기는 구간을 잘게 나눠 따라가고, 나머지는 끝점에 찍는다.
  seg(t, ax, ay, bx, by, rn, p) {
    const g = this.gw, r = rn * g, x0 = ax * g - 0.5, y0 = ay * g - 0.5, x1 = bx * g - 0.5, y1 = by * g - 0.5;
    const len = Math.hypot(x1 - x0, y1 - y0);
    if (t === 'push') { if (len < 1e-6) return; const n = Math.max(1, Math.ceil(len / Math.max(0.6, r * 0.2))), vx = (x1 - x0) / n, vy = (y1 - y0) / n; for (let i = 0; i < n; i++) this.dab(t, x0 + vx * (i + 0.5), y0 + vy * (i + 0.5), r, p, vx, vy); } else { const n = Math.max(1, Math.ceil(len / Math.max(0.6, r * 0.25))); for (let i = 1; i <= n; i++) this.dab(t, x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, r, p); }
  }
  // 커널 묶음 한 번에 적용. k: {x,y,r, vx,vy} 이동 / {x,y,r,s} 중심으로 모으기 / {ramp:[y0,y1], vy} 세로 늘리기
  kernels(list, normalize = false, useFreeze = false) {
    if (!list.length) return; const { gw, gh } = this, n = gw * gh, mx = new Float32Array(n), my = new Float32Array(n), ws = normalize ? new Float32Array(n) : null; let any = false;
    for (const k of list) {
      if (k.ramp) { const a = k.ramp[0] * gw, b = k.ramp[1] * gw, v = k.vy * gw; if (!v || b <= a) continue; any = true; for (let y = 0; y < gh; y++) { let t = clamp((y - a) / (b - a), 0, 1); t = t * t * (3 - 2 * t); const m = v * (k.keepBottom ? t - 1 : t); if (m) for (let x = 0; x < gw; x++) my[y * gw + x] += m; } continue; }
      if (k.pl) { // 선(폴리라인)에서의 거리로 가중 → 선 전체가 같은 양만큼 평행 이동해 울지 않는다
        const q = k.pl.map((v) => v * gw - 0.5), m = q.length / 2, r = Math.max(1.5, k.r * gw), vx = k.vx * gw, vy = k.vy * gw; if (m < 1 || !(vx || vy)) continue; any = true;
        let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (let i = 0; i < m; i++) { x0 = Math.min(x0, q[2 * i]); x1 = Math.max(x1, q[2 * i]); y0 = Math.min(y0, q[2 * i + 1]); y1 = Math.max(y1, q[2 * i + 1]); }
        x0 = clamp(Math.floor(x0 - r), 0, gw - 1); x1 = clamp(Math.ceil(x1 + r), 0, gw - 1); y0 = clamp(Math.floor(y0 - r), 0, gh - 1); y1 = clamp(Math.ceil(y1 + r), 0, gh - 1);
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) { let d = 1e9; if (m === 1) d = Math.hypot(x - q[0], y - q[1]); for (let i = 0; i + 1 < m; i++) { const ax = q[2 * i], ay = q[2 * i + 1], bx = q[2 * i + 2] - ax, by = q[2 * i + 3] - ay, L = bx * bx + by * by, t = L ? clamp(((x - ax) * bx + (y - ay) * by) / L, 0, 1) : 0, e = Math.hypot(x - ax - bx * t, y - ay - by * t); if (e < d) d = e; } const w = fall(d / r); if (w > 0) { const i = y * gw + x; mx[i] += vx * w; my[i] += vy * w; if (ws) ws[i] += w; } }
        continue;
      }
      const cx = k.x * gw - 0.5, cy = k.y * gw - 0.5, r = Math.max(1.5, k.r * gw); if (!(r > 0) || !isFinite(cx + cy)) continue; any = true;
      this.each(cx, cy, r, (i, w, x, y) => { if (k.s != null) { mx[i] += (cx - x) * k.s * w; my[i] += (cy - y) * k.s * w; } else { mx[i] += k.vx * gw * w; my[i] += k.vy * gw * w; } if (ws) ws[i] += w; });
    }
    if (!any) return;
    if (ws) for (let i = 0; i < n; i++) if (ws[i] > 1) { mx[i] /= ws[i]; my[i] /= ws[i]; }
    this.compose(0, 0, gw - 1, gh - 1, (x, y, o) => { const i = y * gw + x; o[0] = mx[i]; o[1] = my[i]; }, useFreeze);
  }
  // 변위장을 부드럽게 (자동 보정의 잔물결 제거). R칸 상자 흐림을 n번
  blur(R = 3, n = 2) {
    const { gw, gh, tx } = this;
    for (const a of [this.dx, this.dy]) for (let p = 0; p < n; p++) {
      for (let y = 0; y < gh; y++) { let s = 0; const o = y * gw; for (let x = -R; x <= R; x++) s += a[o + clamp(x, 0, gw - 1)]; for (let x = 0; x < gw; x++) { tx[o + x] = s / (2 * R + 1); s += a[o + clamp(x + R + 1, 0, gw - 1)] - a[o + clamp(x - R, 0, gw - 1)]; } }
      for (let x = 0; x < gw; x++) { let s = 0; for (let y = -R; y <= R; y++) s += tx[clamp(y, 0, gh - 1) * gw + x]; for (let y = 0; y < gh; y++) { a[y * gw + x] = s / (2 * R + 1); s += tx[clamp(y + R + 1, 0, gh - 1) * gw + x] - tx[clamp(y - R, 0, gh - 1) * gw + x]; } }
    }
  }
  maxShift() { let m = 0; const { dx, dy } = this; for (let i = 0; i < dx.length; i++) { const v = dx[i] * dx[i] + dy[i] * dy[i]; if (v > m) m = v; } const b = this.B ? this.B.maxShift() : 0; return Math.max(Math.sqrt(m) * this.amt / this.gw, b); }
}

// ───────────── 체형 슬라이더 → 커널 ─────────────
// 체형 자동을 적용할 사람: 신부가 가려지면(흰 드레스) 신부에게만, 아니면 모두
export const targetPeople = (people) => { const l = (people || []).filter(Boolean), b = l.filter((P) => P.role === 'bride'); return b.length ? b : l; };
export function bodyKernels(people, body) {
  const warp = [], light = [];
  targetPeople(people).forEach((P, pi) => {
    const b = Array.isArray(body) ? body[pi] : body; if (!P || !b) return; const a = (k) => (b[k] || 0) / 100, up = P.up || [0, -1], sw = P.sw;
    const mv = (pt, vx, vy, r) => { if (pt && r > 0 && (vx || vy)) warp.push({ x: pt[0], y: pt[1], vx, vy, r }); };
    const F = P.face;
    if (F) {
      if (a('jaw')) { F.jaw?.forEach((j) => { const d = F.c[0] - j[0]; mv(j, Math.sign(d) * a('jaw') * 0.05 * F.w, 0, 0.5 * F.w); }); F.cheek?.forEach((j) => { const d = F.c[0] - j[0]; mv(j, Math.sign(d) * a('jaw') * 0.035 * F.w, 0, 0.42 * F.w); }); }
      if (a('chin')) mv(F.chin, up[0] * a('chin') * 0.05 * F.w, up[1] * a('chin') * 0.05 * F.w, 0.45 * F.w);
      if (a('undereye')) F.eyes?.forEach((e) => light.push({ x: e[0] - up[0] * 0.3 * F.ed, y: e[1] - up[1] * 0.3 * F.ed, r: 0.42 * F.ed, a: a('undereye') * 0.35 }));
      if (a('eye')) F.eyes?.forEach((e) => light.push({ x: e[0] + up[0] * 0.12 * F.ed, y: e[1] + up[1] * 0.12 * F.ed, r: 0.5 * F.ed, a: a('eye') * 0.45 }));
    }
    if (a('head') && P.head) warp.push({ x: P.head.c[0], y: P.head.c[1], r: P.head.r * 1.6, s: a('head') * 0.1 });
    P.sh?.forEach((s, i) => { const o = P.out[i]; mv(s, up[0] * a('shoulder') * 0.04 * sw + o[0] * a('shoulderW') * 0.04 * sw, up[1] * a('shoulder') * 0.04 * sw + o[1] * a('shoulderW') * 0.04 * sw, 0.32 * sw); });
    if (a('neck') && P.neck) P.neck.forEach((q) => { const d = P.neckC[0] - q[0]; mv(q, Math.sign(d) * a('neck') * 0.035 * sw, 0, 0.2 * sw); });
    if (a('trap')) P.trap?.forEach((side) => { if (side.length) warp.push({ pl: side.flat(), vx: -up[0] * a('trap') * 0.04 * sw, vy: -up[1] * a('trap') * 0.04 * sw, r: 0.2 * sw }); });
    if (a('arm')) P.arms?.forEach((e) => {
      if (!e || !e.e) return; // 예전 형식은 쓰지 않는다 — 다시 인식하면 바뀐다
      const A = [e.a[0] + (e.b[0] - e.a[0]) * 0.12, e.a[1] + (e.b[1] - e.a[1]) * 0.12], B = [e.a[0] + (e.b[0] - e.a[0]) * 0.88, e.a[1] + (e.b[1] - e.a[1]) * 0.88], wd = e.e[0] != null && e.e[1] != null ? e.e[0] - e.e[1] : 0.3 * sw, r = Math.min(0.3 * sw, Math.max(0.12 * sw, 0.9 * wd));
      e.e.forEach((o, i) => { if (o == null) return; const sg = i ? 1 : -1, ox = e.n[0] * o, oy = e.n[1] * o; warp.push({ pl: [A[0] + ox, A[1] + oy, B[0] + ox, B[1] + oy], vx: e.n[0] * sg * a('arm') * 0.025 * sw, vy: e.n[1] * sg * a('arm') * 0.025 * sw, r }); });
    });
    if (a('dressTop') && P.dressTop?.length) warp.push({ pl: P.dressTop.flat(), vx: up[0] * a('dressTop') * 0.05 * sw, vy: up[1] * a('dressTop') * 0.05 * sw, r: 0.16 * sw });
    if (a('dressSide')) P.dressSide?.forEach((sd, i) => { if (sd.length) warp.push({ pl: sd.flat(), vx: P.out[i][0] * a('dressSide') * 0.03 * sw, vy: P.out[i][1] * a('dressSide') * 0.03 * sw, r: 0.1 * sw }); });
    if (a('waist') && P.waist) P.waist.forEach((q) => { const dx = P.waistC[0] - q[0], dy = P.waistC[1] - q[1], l = Math.hypot(dx, dy) || 1; mv(q, dx / l * a('waist') * 0.05 * sw, dy / l * a('waist') * 0.05 * sw, 0.4 * sw); });
    if (a('hip') && P.hip) P.hip.forEach((q) => { const dx = q[0] - P.hipC[0], dy = q[1] - P.hipC[1], l = Math.hypot(dx, dy) || 1; mv(q, dx / l * a('hip') * 0.04 * sw, dy / l * a('hip') * 0.04 * sw, 0.35 * sw); });
    if (a('legs') && P.legs) warp.push({ ramp: [P.legs.y0, P.legs.y1], vy: a('legs') * 0.05 * (P.legs.y1 - P.legs.y0), keepBottom: !!P.legs.keepBottom });
  });
  return { warp, light };
}

// 기준점이 있어 실제로 듣는 슬라이더
export function bodyAvail(people) {
  const k = new Set();
  for (const P of targetPeople(people)) { if (P.dressTop?.length) k.add('dressTop'); if (P.dressSide?.some((s) => s.length)) k.add('dressSide'); const F = P.face; if (F) { if (F.jaw?.length || F.cheek?.length) k.add('jaw'); if (F.chin) k.add('chin'); if (F.eyes?.length) { k.add('eye'); k.add('undereye'); } } if (P.head) k.add('head'); if (P.neck?.length) k.add('neck'); if (P.sh?.length) { k.add('shoulder'); k.add('shoulderW'); } if (P.trap?.some((s) => s.length)) k.add('trap'); if (P.arms?.some((e) => e.e && e.e.some((v) => v != null))) k.add('arm'); if (P.waist?.length) k.add('waist'); if (P.hip?.length) k.add('hip'); if (P.legs) k.add('legs'); }
  return k;
}
// 직선 펴기: 찍은 점들을 첫 점~끝 점 직선 위로 옮긴다
export function lineKernels(pts, r) {
  const n = pts.length / 2; if (n < 3) return []; const ax = pts[0], ay = pts[1], bx = pts[2 * n - 2], by = pts[2 * n - 1], dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy; if (L < 1e-10) return [];
  const out = [], step = Math.max(r * 0.4, 1e-4);
  for (let i = 0; i < n - 1; i++) {
    const x0 = pts[2 * i], y0 = pts[2 * i + 1], x1 = pts[2 * i + 2], y1 = pts[2 * i + 3], m = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0) / step));
    for (let j = i ? 1 : 0; j <= m; j++) { const x = x0 + (x1 - x0) * j / m, y = y0 + (y1 - y0) * j / m, t = clamp(((x - ax) * dx + (y - ay) * dy) / L, 0, 1), qx = ax + dx * t, qy = ay + dy * t; if (Math.hypot(qx - x, qy - y) > 1e-6) out.push({ x: qx, y: qy, vx: qx - x, vy: qy - y, r }); }
  }
  return out;
}

export function applyOp(F0, op) {
  const p = op.pts || [], n = p.length / 2, warp = !['heal', 'patch', 'light', 'freeze', 'thaw'].includes(op.t), F = op.bg && warp && F0.B ? F0.B : F0; // bg: 배경만 움직이는 작업
  if (op.t === 'shift') { F.kernels([{ pl: p, vx: op.v[0], vy: op.v[1], r: op.r }], false, true); F.blur(2, 1); return; }
  if (op.t === 'line') { F.kernels(lineKernels(p, op.r), true, true); return; }
  if (op.t === 'heal' || op.t === 'patch') return;
  if (n === 1) { if (op.t !== 'push') F.seg(op.t, p[0], p[1], p[0], p[1], op.r, op.p); return; }
  for (let i = 1; i < n; i++) F.seg(op.t, p[2 * i - 2], p[2 * i - 1], p[2 * i], p[2 * i + 1], op.r, op.p);
}
// prep: prepMask() 결과. 있으면(그리고 photo.sep이 꺼져 있지 않으면) 배경 분리 합성을 쓴다
export function buildField(F, photo, prep = null) {
  F.B ||= new Field(F.gw, F.gh); F.reset(); F.amt = Math.max(0, Math.min(1, (photo.amt ?? 100) / 100)); F.pxw = photo.w; F.pm = prep?.person || null; F.sep = !!(F.pm && prep.has && photo.sep !== false);
  const k = bodyKernels(photo.people, photo.body); F.kernels(k.warp); if (k.warp.length) F.blur(3, 2);
  for (const l of k.light) { const g = F.gw; F.each(l.x * g - 0.5, l.y * g - 0.5, Math.max(1.5, l.r * g), (i, w) => { F.lt[i] = clamp(F.lt[i] + w * l.a, -1.2, 1.2); }); }
  for (const op of photo.ops || []) applyOp(F, op);
  F.makeAct(); return F;
}
export const hasSkin = (photo) => Object.values(photo.skin || {}).some((v) => v);
export const hasWarp = (photo) => (photo.ops || []).some((o) => !['heal', 'patch', 'light', 'freeze', 'thaw'].includes(o.t)) || bodyKernels(photo.people, photo.body).warp.length > 0;
export const hasRetouch = (photo) => (photo.ops || []).some((o) => ['heal', 'patch', 'light'].includes(o.t)) || bodyKernels(photo.people, photo.body).light.length > 0 || hasSkin(photo);

// ───────────── 힐 · 패치 (픽셀 작업, 원본 좌표) ─────────────
function healMask(w, h, op) {
  const patch = op.t === 'patch', pts = patch ? op.poly : op.pts, n = pts.length / 2, r = patch ? 0 : Math.max(1.5, op.r * w); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  const P = new Float32Array(pts.length); for (let i = 0; i < n; i++) { const x = pts[2 * i] * w, y = pts[2 * i + 1] * w; P[2 * i] = x; P[2 * i + 1] = y; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  const f = Math.max(1, Math.ceil(Math.max(x1 - x0 + 2 * r, y1 - y0 + 2 * r) / 96)), pad = r + f + 3;
  x0 = clamp(Math.floor(x0 - pad), 0, w - 1); y0 = clamp(Math.floor(y0 - pad), 0, h - 1); x1 = clamp(Math.ceil(x1 + pad), 0, w - 1); y1 = clamp(Math.ceil(y1 + pad), 0, h - 1);
  const bw = x1 - x0 + 1, bh = y1 - y0 + 1, A = new Float32Array(bw * bh);
  if (patch) {
    for (let y = 0; y < bh; y++) { const py = y + y0 + 0.5, xs = []; for (let i = 0, j = n - 1; i < n; j = i++) { const ya = P[2 * i + 1], yb = P[2 * j + 1]; if ((ya > py) !== (yb > py)) xs.push(P[2 * i] + (py - ya) / (yb - ya) * (P[2 * j] - P[2 * i])); } xs.sort((a, b) => a - b); for (let k = 0; k + 1 < xs.length; k += 2) for (let x = Math.max(0, Math.ceil(xs[k] - x0 - 0.5)); x <= Math.min(bw - 1, Math.floor(xs[k + 1] - x0 - 0.5)); x++) A[y * bw + x] = 1; }
  } else {
    const q = [P[0], P[1]]; for (let i = 1; i < n; i++) if (Math.hypot(P[2 * i] - q[q.length - 2], P[2 * i + 1] - q[q.length - 1]) > r * 0.3 || i === n - 1) q.push(P[2 * i], P[2 * i + 1]);
    const m = q.length / 2, soft = Math.max(1, r * 0.3);
    for (let s = 0; s < Math.max(1, m - 1); s++) {
      const ax = q[2 * s], ay = q[2 * s + 1], bx = m > 1 ? q[2 * s + 2] : ax, by = m > 1 ? q[2 * s + 3] : ay, dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
      const u0 = clamp(Math.floor(Math.min(ax, bx) - r) - x0, 0, bw - 1), u1 = clamp(Math.ceil(Math.max(ax, bx) + r) - x0, 0, bw - 1), v0 = clamp(Math.floor(Math.min(ay, by) - r) - y0, 0, bh - 1), v1 = clamp(Math.ceil(Math.max(ay, by) + r) - y0, 0, bh - 1);
      for (let y = v0; y <= v1; y++) for (let x = u0; x <= u1; x++) { const px = x + x0 + 0.5, py = y + y0 + 0.5, t = L ? clamp(((px - ax) * dx + (py - ay) * dy) / L, 0, 1) : 0, d = Math.hypot(px - ax - dx * t, py - ay - dy * t), a = clamp((r - d) / soft, 0, 1); if (a > A[y * bw + x]) A[y * bw + x] = a; }
    }
  }
  return { A, x0, y0, bw, bh, f };
}
// 자동 소스 찾기: 경계가 가장 잘 이어지는 이웃 자리. 결과는 폭 단위 오프셋 [ox, oy]
export function findHealSource(img, w, h, ch, op) {
  const { A, x0, y0, bw, bh } = healMask(w, h, op); const ring = [], inside = []; let ex0 = bw, ex1 = 0, ey0 = bh, ey1 = 0;
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) { const i = y * bw + x; if (A[i] > 0) { if (x < ex0) ex0 = x; if (x > ex1) ex1 = x; if (y < ey0) ey0 = y; if (y > ey1) ey1 = y; if (A[i] > 0.5) inside.push(x, y); } else if ((x > 1 && A[i - 2] > 0) || (x < bw - 2 && A[i + 2] > 0) || (y > 1 && A[i - 2 * bw] > 0) || (y < bh - 2 && A[i + 2 * bw] > 0)) ring.push(x, y); }
  if (!ring.length || !inside.length) return [0, 0];
  const sub = (a, m) => { const st = Math.max(1, Math.floor(a.length / 2 / m)), o = []; for (let i = 0; i < a.length / 2; i += st) o.push(a[2 * i], a[2 * i + 1]); return o; };
  const R = sub(ring, 300), I = sub(inside, 300), ew = ex1 - ex0 + 1, eh = ey1 - ey0 + 1, lum = (x, y) => { const i = (y * w + x) * ch; return img[i] * 0.3 + img[i + 1] * 0.59 + img[i + 2] * 0.11; };
  let best = null, bs = Infinity;
  for (const mul of [1.15, 1.7, 2.6, 4]) {
    for (let k = 0; k < 16; k++) {
      const an = k * Math.PI / 8, c = Math.cos(an), s = Math.sin(an), dist = Math.min(Math.abs(c) > 1e-3 ? ew / Math.abs(c) : 1e9, Math.abs(s) > 1e-3 ? eh / Math.abs(s) : 1e9) * mul + 2, ox = Math.round(c * dist), oy = Math.round(s * dist); let ok = true;
      for (let i = 0; i < I.length && ok; i += 2) { const x = I[i] + ox, y = I[i + 1] + oy, gx = x + x0, gy = y + y0; if (gx < 0 || gy < 0 || gx >= w || gy >= h) ok = false; else if (x >= 0 && y >= 0 && x < bw && y < bh && A[y * bw + x] > 0) ok = false; }
      if (!ok) continue; let sm = 0, sq = 0, n = 0;
      for (let i = 0; i < R.length; i += 2) { const gx = R[i] + x0, gy = R[i + 1] + y0, sx = gx + ox, sy = gy + oy; if (sx < 0 || sy < 0 || sx >= w || sy >= h) { ok = false; break; } const d = lum(gx, gy) - lum(sx, sy); sm += d; sq += d * d; n++; }
      if (!ok || !n) continue; let m2 = 0, q2 = 0;
      for (let i = 0; i < I.length; i += 2) { const v = lum(I[i] + x0 + ox, I[i + 1] + y0 + oy); m2 += v; q2 += v * v; }
      const k2 = I.length / 2, score = (sq / n - (sm / n) ** 2) + 0.35 * (q2 / k2 - (m2 / k2) ** 2) + 0.05 * Math.abs(sm / n) + dist * 0.02;
      if (score < bs) { bs = score; best = [ox, oy]; }
    }
    if (best) break;
  }
  return best ? [best[0] / w, best[1] / w] : [0, 0];
}
// 소스 질감 + 경계에 맞춘 완만한 톤 차이(멤브레인)로 이음새 없이 덮는다. 바뀐 영역 [x0,y0,x1,y1] 반환
export function healOp(img, w, h, ch, op) {
  if (!op.off || (!op.off[0] && !op.off[1])) return null;
  const { A, x0, y0, bw, bh, f } = healMask(w, h, op), ox = Math.round(op.off[0] * w), oy = Math.round(op.off[1] * w);
  const S = new Uint8Array(bw * bh * 3);
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) { const sx = clamp(x + x0 + ox, 0, w - 1), sy = clamp(y + y0 + oy, 0, h - 1), i = (sy * w + sx) * ch, j = (y * bw + x) * 3; S[j] = img[i]; S[j + 1] = img[i + 1]; S[j + 2] = img[i + 2]; }
  const cw = Math.ceil(bw / f), chh = Math.ceil(bh / f), cn = cw * chh, known = new Uint8Array(cn), M = new Float32Array(cn * 3), cnt = new Float32Array(cn), mean = [0, 0, 0]; let kn = 0;
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) { if (A[y * bw + x] > 0) continue; const c = ((y / f) | 0) * cw + ((x / f) | 0), i = ((y + y0) * w + x + x0) * ch, j = (y * bw + x) * 3; M[c * 3] += img[i] - S[j]; M[c * 3 + 1] += img[i + 1] - S[j + 1]; M[c * 3 + 2] += img[i + 2] - S[j + 2]; cnt[c]++; }
  for (let c = 0; c < cn; c++) if (cnt[c] > 0) { known[c] = 1; for (let k = 0; k < 3; k++) { M[c * 3 + k] /= cnt[c]; mean[k] += M[c * 3 + k]; } kn++; }
  if (!kn) return null; for (let c = 0; c < cn; c++) if (!known[c]) for (let k = 0; k < 3; k++) M[c * 3 + k] = mean[k] / kn;
  for (let it = 0; it < 250; it++) for (let y = 0; y < chh; y++) for (let x = 0; x < cw; x++) { const c = y * cw + x; if (known[c]) continue; for (let k = 0; k < 3; k++) { let s = 0, n = 0; if (x > 0) { s += M[(c - 1) * 3 + k]; n++; } if (x < cw - 1) { s += M[(c + 1) * 3 + k]; n++; } if (y > 0) { s += M[(c - cw) * 3 + k]; n++; } if (y < chh - 1) { s += M[(c + cw) * 3 + k]; n++; } M[c * 3 + k] += 1.6 * (s / n - M[c * 3 + k]); } }
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
    const a = A[y * bw + x]; if (a <= 0) continue; const gx = clamp((x + 0.5) / f - 0.5, 0, cw - 1), gy = clamp((y + 0.5) / f - 0.5, 0, chh - 1), u0 = gx | 0, v0 = gy | 0, u1 = Math.min(cw - 1, u0 + 1), v1 = Math.min(chh - 1, v0 + 1), fx = gx - u0, fy = gy - v0, i = ((y + y0) * w + x + x0) * ch, j = (y * bw + x) * 3;
    for (let k = 0; k < 3; k++) { const m = (M[(v0 * cw + u0) * 3 + k] * (1 - fx) + M[(v0 * cw + u1) * 3 + k] * fx) * (1 - fy) + (M[(v1 * cw + u0) * 3 + k] * (1 - fx) + M[(v1 * cw + u1) * 3 + k] * fx) * fy; img[i + k] = clamp(Math.round(img[i + k] + a * (S[j + k] + m - img[i + k])), 0, 255); }
  }
  return [x0, y0, x0 + bw - 1, y0 + bh - 1];
}

// ───────────── 픽셀 렌더 (내보내기 · Claude 확인용) ─────────────
const lightLut = (L) => { const g = Math.pow(2, L), t = new Uint8Array(256); for (let i = 0; i < 256; i++) { const c = i / 255; t[i] = Math.round(255 * c * g / (1 + c * (g - 1))); } return t; };
export function applyLight(img, w, h, ch, F) {
  const { gw, gh, lt } = F; let any = false; for (let i = 0; i < lt.length; i++) if (lt[i] !== 0) { any = true; break; } if (!any) return false;
  const luts = new Map(), sx = gw / w, sy = gh / h;
  for (let y = 0; y < h; y++) { const gy = (y + 0.5) * sy - 0.5; for (let x = 0; x < w; x++) { const L = F.bil(lt, (x + 0.5) * sx - 0.5, gy); if (Math.abs(L) < 0.004) continue; const q = Math.round(L * 128); let t = luts.get(q); if (!t) luts.set(q, t = lightLut(q / 128)); const i = (y * w + x) * ch; img[i] = t[img[i]]; img[i + 1] = t[img[i + 1]]; img[i + 2] = t[img[i + 2]]; } }
  return true;
}
const cr = (t, o) => { const t2 = t * t, t3 = t2 * t; o[0] = -0.5 * t3 + t2 - 0.5 * t; o[1] = 1.5 * t3 - 2.5 * t2 + 1; o[2] = -1.5 * t3 + 2 * t2 + 0.5 * t; o[3] = 0.5 * t3 - 0.5 * t2; };
export function renderWarp(src, w, h, ch, F) {
  const out = new Uint8Array(src.length), { gw, gh, dx, dy } = F, sx = gw / w, sy = gh / h, kx = w / gw * F.amt, ky = h / gh * F.amt, wx = [0, 0, 0, 0], wy = [0, 0, 0, 0];
  for (let y = 0; y < h; y++) {
    const gy = (y + 0.5) * sy - 0.5;
    for (let x = 0; x < w; x++) {
      const gx = (x + 0.5) * sx - 0.5, ddx = F.bil(dx, gx, gy) * kx, ddy = F.bil(dy, gx, gy) * ky, o = (y * w + x) * ch;
      if (Math.abs(ddx) < 0.01 && Math.abs(ddy) < 0.01) { for (let k = 0; k < ch; k++) out[o + k] = src[o + k]; continue; }
      const fx = clamp(x + ddx, 0, w - 1), fy = clamp(y + ddy, 0, h - 1), ix = Math.floor(fx), iy = Math.floor(fy); cr(fx - ix, wx); cr(fy - iy, wy);
      for (let k = 0; k < ch; k++) { let v = 0; for (let b = 0; b < 4; b++) { const yy = clamp(iy + b - 1, 0, h - 1) * w; let r = 0; for (let a = 0; a < 4; a++) r += src[(yy + clamp(ix + a - 1, 0, w - 1)) * ch + k] * wx[a]; v += r * wy[b]; } out[o + k] = v < 0 ? 0 : v > 255 ? 255 : Math.round(v); }
    }
  }
  return out;
}
// ───────────── 인물 마스크 (0 배경 1 머리 2 몸 피부 3 얼굴 피부 4 옷 5 기타) ─────────────
function boxBlur(a, w, h, r, n = 1, tmp = new Float32Array(a.length)) {
  if (r < 1) return a; const d = 2 * r + 1;
  for (let p = 0; p < n; p++) {
    for (let y = 0; y < h; y++) { const o = y * w; let s = 0; for (let x = -r; x <= r; x++) s += a[o + clamp(x, 0, w - 1)]; for (let x = 0; x < w; x++) { tmp[o + x] = s / d; s += a[o + clamp(x + r + 1, 0, w - 1)] - a[o + clamp(x - r, 0, w - 1)]; } }
    for (let x = 0; x < w; x++) { let s = 0; for (let y = -r; y <= r; y++) s += tmp[clamp(y, 0, h - 1) * w + x]; for (let y = 0; y < h; y++) { a[y * w + x] = s / d; s += tmp[clamp(y + r + 1, 0, h - 1) * w + x] - tmp[clamp(y - r, 0, h - 1) * w + x]; } }
  }
  return a;
}
export function prepMask(mask) {
  if (!mask?.data) return null; const { w, h, data } = mask, n = w * h, person = new Float32Array(n), skin = new Float32Array(n); let has = 0;
  for (let i = 0; i < n; i++) { const c = data[i]; if (c) { person[i] = 1; has++; } if (c === 2 || c === 3) skin[i] = 1; }
  boxBlur(person, w, h, Math.max(2, Math.round(Math.max(w, h) * 0.008)), 2); boxBlur(skin, w, h, 1, 2);
  return { has: has > n * 0.002, person: { w, h, data: person }, skin: { w, h, data: skin } };
}
const mapAt = (m, u, v) => { const x = clamp(u * m.w - 0.5, 0, m.w - 1), y = clamp(v * m.h - 0.5, 0, m.h - 1), x0 = x | 0, y0 = y | 0, x1 = Math.min(m.w - 1, x0 + 1), y1 = Math.min(m.h - 1, y0 + 1), fx = x - x0, fy = y - y0, d = m.data; return (d[y0 * m.w + x0] * (1 - fx) + d[y0 * m.w + x1] * fx) * (1 - fy) + (d[y1 * m.w + x0] * (1 - fx) + d[y1 * m.w + x1] * fx) * fy; };
const sst = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

// ───────────── 피부 보정 (주파수 분리: 중간 주파수의 얼룩만 줄이고 고운 질감은 남긴다) ─────────────
// ref: 얼굴 폭(px). 클로즈업과 전신에서 같은 느낌이 되도록 주파수 대역을 얼굴 크기에 맞춘다
export const skinRef = (photo, w) => { const f = (photo.people || []).map((P) => P.face?.w).filter(Boolean).sort((a, b) => b - a)[0]; return f ? f * w : w * 0.1; };
export function applySkin(img, w, h, ch, skin, prep, ref = w * 0.1) {
  if (!prep || !skin || !Object.values(skin).some((v) => v)) return null; const m = prep.skin; let u0 = 1, v0 = 1, u1 = 0, v1 = 0;
  for (let y = 0; y < m.h; y++) for (let x = 0; x < m.w; x++) if (m.data[y * m.w + x] > 0.02) { u0 = Math.min(u0, x / m.w); u1 = Math.max(u1, (x + 1) / m.w); v0 = Math.min(v0, y / m.h); v1 = Math.max(v1, (y + 1) / m.h); } if (u1 <= u0) return null;
  const rL = Math.max(3, Math.round(ref * 0.09)), x0 = clamp(Math.floor(u0 * w) - rL, 0, w - 1), x1 = clamp(Math.ceil(u1 * w) + rL, 0, w - 1), y0 = clamp(Math.floor(v0 * h) - rL, 0, h - 1), y1 = clamp(Math.ceil(v1 * h) + rL, 0, h - 1), bw = x1 - x0 + 1, bh = y1 - y0 + 1, n = bw * bh;
  const Y = new Float32Array(n), Cb = new Float32Array(n), Cr = new Float32Array(n), Wt = new Float32Array(n), tmp = new Float32Array(n);
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) { const i = ((y + y0) * w + x + x0) * ch, j = y * bw + x, r = img[i], g = img[i + 1], b = img[i + 2]; Y[j] = 0.299 * r + 0.587 * g + 0.114 * b; Cb[j] = -0.168736 * r - 0.331264 * g + 0.5 * b; Cr[j] = 0.5 * r - 0.418688 * g - 0.081312 * b; Wt[j] = mapAt(m, (x + x0 + 0.5) / w, (y + y0 + 0.5) / h); }
  const rS = Math.max(2, Math.round(ref * 0.012)), rT = Math.max(1, Math.round(ref * 0.004)), ks = (skin.smooth || 0) / 100 * 0.85, kb = (skin.blemish || 0) / 100 * 0.8, kt = (skin.tone || 0) / 100 * 0.8, L = (skin.bright || 0) / 100 * 0.35, gL = Math.pow(2, L);
  // 큰 반경 흐림은 1/4 해상도에서 계산해 다시 키운다
  const small = (src, r) => { const f = 4, sw2 = Math.ceil(bw / f), sh2 = Math.ceil(bh / f), a = new Float32Array(sw2 * sh2), c = new Float32Array(sw2 * sh2); for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) { const k = ((y / f) | 0) * sw2 + ((x / f) | 0); a[k] += src[y * bw + x]; c[k]++; } for (let k = 0; k < a.length; k++) a[k] /= c[k] || 1; boxBlur(a, sw2, sh2, Math.max(1, Math.round(r / f)), 3); return { w: sw2, h: sh2, data: a }; };
  let YS = null, YL = null, YT = null;
  if (ks || kb) { YS = boxBlur(new Float32Array(Y), bw, bh, rS, 3, tmp); } if (ks) YL = small(Y, rL); if (kb) YT = boxBlur(new Float32Array(Y), bw, bh, rT, 2, tmp);
  const CbS = kt ? small(Cb, rS * 2) : null, CbL = kt ? small(Cb, Math.round(ref * 0.2)) : null, CrS = kt ? small(Cr, rS * 2) : null, CrL = kt ? small(Cr, Math.round(ref * 0.2)) : null;
  for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
    const j = y * bw + x, wt = Wt[j]; if (wt < 0.02) continue; let yy = Y[j], cb = Cb[j], cr = Cr[j]; const u = (x + 0.5) / bw, v = (y + 0.5) / bh;
    if (kb) { const d = YT[j] - YS[j]; if (d < 0) yy -= kb * wt * d * sst(2, 5, -d) * (1 - sst(18, 40, -d)); } // 주변보다 어두운 작은 점만
    if (ks) { const band = YS[j] - mapAt(YL, u, v); yy -= ks * wt * band * (1 - sst(6, 22, Math.abs(band))); } // 큰 차이(눈·입·윤곽)는 그대로
    if (kt) { const b1 = mapAt(CbS, u, v) - mapAt(CbL, u, v), b2 = mapAt(CrS, u, v) - mapAt(CrL, u, v), g = 1 - sst(5, 14, Math.max(Math.abs(b1), Math.abs(b2))); cb -= kt * wt * b1 * g; cr -= kt * wt * b2 * g; }
    if (L) { const c = yy / 255, t = c * gL / (1 + c * (gL - 1)) * 255; yy += (t - yy) * wt; }
    const i = ((y + y0) * w + x + x0) * ch, r = yy + 1.402 * cr, g = yy - 0.344136 * cb - 0.714136 * cr, b = yy + 1.772 * cb; img[i] = r < 0 ? 0 : r > 255 ? 255 : r + 0.5 | 0; img[i + 1] = g < 0 ? 0 : g > 255 ? 255 : g + 0.5 | 0; img[i + 2] = b < 0 ? 0 : b > 255 ? 255 : b + 0.5 | 0;
  }
  return [x0, y0, x1, y1];
}

// ───────────── 배경 분리 ─────────────
// 인물을 지운 배경판: 인물 영역을 둘레의 배경색으로 부드럽게 메운 저해상도 이미지. 인물이 줄어 생긴 틈을 채우는 데 쓴다.
export function makePlate(img, w, h, ch, prep) {
  const pm = prep.person, s = 320 / Math.max(w, h), pw = Math.max(8, Math.round(w * s)), ph = Math.max(8, Math.round(h * s)), n = pw * ph, P = new Float32Array(n * 3), known = new Uint8Array(n), mean = [0, 0, 0]; let kn = 0, ns = 0, nc = 0;
  for (let y = 0; y < ph; y++) for (let x = 0; x < pw; x++) {
    const c = y * pw + x; if (mapAt(pm, (x + 0.5) / pw, (y + 0.5) / ph) > 0.03) continue; known[c] = 1; kn++; const acc = [0, 0, 0]; let k = 0;
    for (let b = 0; b < 3; b++) for (let a = 0; a < 3; a++) { const px = clamp(Math.floor((x + (a + 0.5) / 3) / pw * w), 0, w - 1), py = clamp(Math.floor((y + (b + 0.5) / 3) / ph * h), 0, h - 1), i = (py * w + px) * ch; acc[0] += img[i]; acc[1] += img[i + 1]; acc[2] += img[i + 2]; k++; }
    for (let q = 0; q < 3; q++) { P[c * 3 + q] = acc[q] / k; mean[q] += acc[q] / k; }
    if ((c & 7) === 0) { const px = clamp(Math.floor((x + 0.5) / pw * w), 1, w - 2), py = clamp(Math.floor((y + 0.5) / ph * h), 1, h - 2), i = (py * w + px) * ch; ns += Math.abs(img[i + 1] - (img[i + 1 - ch] + img[i + 1 + ch] + img[i + 1 - w * ch] + img[i + 1 + w * ch]) / 4); nc++; }
  }
  if (!kn) return null; for (let c = 0; c < n; c++) if (!known[c]) for (let q = 0; q < 3; q++) P[c * 3 + q] = mean[q] / kn;
  for (let it = 0; it < 260; it++) for (let pass = 0; pass < 2; pass++) for (let y = 0; y < ph; y++) for (let x = (y + pass) & 1; x < pw; x += 2) { const c = y * pw + x; if (known[c]) continue; for (let q = 0; q < 3; q++) { let v = 0, k = 0; if (x > 0) { v += P[(c - 1) * 3 + q]; k++; } if (x < pw - 1) { v += P[(c + 1) * 3 + q]; k++; } if (y > 0) { v += P[(c - pw) * 3 + q]; k++; } if (y < ph - 1) { v += P[(c + pw) * 3 + q]; k++; } P[c * 3 + q] += 1.75 * (v / k - P[c * 3 + q]); } }
  return { w: pw, h: ph, data: P, noise: Math.min(6, nc ? ns / nc * 1.1 : 0) };
}
const hash = (x, y) => { let n = (x * 374761393 + y * 668265263) | 0; n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; };
// 최종 합성. 배경 분리가 켜져 있으면 인물만 변형하고, 배경은 제자리(배경 작업 B만 반영), 인물이 줄어든 틈은 배경판으로 채운다.
export function renderFinal(src, w, h, ch, F, prep) {
  const B = F.B, bAny = B && B.maxShift() > 1e-7; if (F.maxShift() <= 1e-7) return src;
  const out = new Uint8Array(src.length), { gw, gh, dx, dy } = F, sx = gw / w, sy = gh / h, kx = w / gw, ky = h / gh, wx = [0, 0, 0, 0], wy = [0, 0, 0, 0], A = h / w, c1 = [0, 0, 0], c2 = [0, 0, 0];
  const sep = F.sep && prep, plate = sep ? makePlate(src, w, h, ch, prep) : null, pm = sep ? prep.person : null;
  const samp = (fx, fy, o) => { fx = clamp(fx, 0, w - 1); fy = clamp(fy, 0, h - 1); const ix = Math.floor(fx), iy = Math.floor(fy); cr(fx - ix, wx); cr(fy - iy, wy); for (let k = 0; k < 3; k++) { let v = 0; for (let b = 0; b < 4; b++) { const yy = clamp(iy + b - 1, 0, h - 1) * w; let r = 0; for (let a = 0; a < 4; a++) r += src[(yy + clamp(ix + a - 1, 0, w - 1)) * ch + k] * wx[a]; v += r * wy[b]; } o[k] = v; } };
  for (let y = 0; y < h; y++) {
    const gy = (y + 0.5) * sy - 0.5;
    for (let x = 0; x < w; x++) {
      const gx = (x + 0.5) * sx - 0.5, o = (y * w + x) * ch, bx = bAny ? B.bil(B.dx, gx, gy) * kx : 0, by = bAny ? B.bil(B.dy, gx, gy) * ky : 0, t = sep && plate ? sst(0.3, 1.5, F.bil(F.act, gx, gy)) : 1;
      const px = F.bil(dx, gx, gy) * kx * F.amt, py = F.bil(dy, gx, gy) * ky * F.amt, moved = Math.abs(px) > 0.01 || Math.abs(py) > 0.01, bmoved = Math.abs(bx) > 0.01 || Math.abs(by) > 0.01;
      if (!bmoved && (!moved && (t <= 0 || !sep || !plate))) { for (let k = 0; k < ch; k++) out[o + k] = src[o + k]; continue; }
      if (!sep || !plate) { samp(x + px + bx, y + py + by, c1); } else {
        // 배경(제자리 + 배경 작업)
        if (bmoved) samp(x + bx, y + by, c1); else { c1[0] = src[o]; c1[1] = src[o + 1]; c1[2] = src[o + 2]; }
        if (t > 0) {
          const ub = (x + bx + 0.5) / w, vb = (y + by + 0.5) / h, hide = sst(0.04, 0.22, mapAt(pm, ub, vb)), fa = sst(0.3, 0.5, mapAt(pm, (x + px + bx + 0.5) / w, (y + py + by + 0.5) / h));
          let r = c1[0], g = c1[1], b = c1[2];
          if (hide > 0) { const u = clamp(ub * plate.w - 0.5, 0, plate.w - 1), v = clamp(vb * plate.h - 0.5, 0, plate.h - 1), u0 = u | 0, v0 = v | 0, u1 = Math.min(plate.w - 1, u0 + 1), v1 = Math.min(plate.h - 1, v0 + 1), fu = u - u0, fv = v - v0, D = plate.data, nz = (hash(x, y) - 0.5) * 2 * plate.noise, pl = (q) => (D[(v0 * plate.w + u0) * 3 + q] * (1 - fu) + D[(v0 * plate.w + u1) * 3 + q] * fu) * (1 - fv) + (D[(v1 * plate.w + u0) * 3 + q] * (1 - fu) + D[(v1 * plate.w + u1) * 3 + q] * fu) * fv + nz; r += (pl(0) - r) * hide; g += (pl(1) - g) * hide; b += (pl(2) - b) * hide; }
          if (fa > 0) { samp(x + px + bx, y + py + by, c2); r += (c2[0] - r) * fa; g += (c2[1] - g) * fa; b += (c2[2] - b) * fa; }
          c1[0] += (r - c1[0]) * t; c1[1] += (g - c1[1]) * t; c1[2] += (b - c1[2]) * t;
        }
      }
      for (let k = 0; k < 3; k++) { const v = c1[k]; out[o + k] = v < 0 ? 0 : v > 255 ? 255 : Math.round(v); } if (ch === 4) out[o + 3] = 255;
    }
  }
  return out;
}
// 힐 → 피부 → 밝기까지 (원본 좌표의 픽셀 작업). 변위장을 돌려준다
export function renderRetouch(img, w, h, ch, photo, prep) {
  for (const op of photo.ops || []) if (op.t === 'heal' || op.t === 'patch') healOp(img, w, h, ch, op);
  applySkin(img, w, h, ch, photo.skin, prep, skinRef(photo, w));
  const F = buildField(new Field(...gridSize(photo.w, photo.h)), photo, prep); applyLight(img, w, h, ch, F); return F;
}
// stage: 'retouch' = 힐·피부·밝기만, 'full' = 리퀴파이까지. mask: { w, h, data } 인물 분할(없으면 배경 분리 없이)
export function renderPixels(img, w, h, ch, photo, stage = 'full', mask = null) {
  const prep = prepMask(mask), F = renderRetouch(img, w, h, ch, photo, prep);
  return stage === 'full' ? renderFinal(img, w, h, ch, F, prep) : img;
}

// Photoshop 리퀴파이 메시(.msh) — 4px 격자, 값은 격자 칸 단위 (결과(p) = 원본(p + 4·d))
export function writeMsh(F, w, h) {
  const gw = Math.ceil(w / 4), gh = Math.ceil(h / 4), hdr = new Int32Array([2, 0x4c716679, 0x4d657368, 2, gw, gh, 0, 1, 0, 0, h, w, 0, 0, h, w]);
  const body = new DataView(new ArrayBuffer(gh * (8 + gw * 8))); let o = 0; const sx = F.gw / gw, sy = F.gh / gh, k = w / F.gw / 4 * F.amt;
  for (let y = 0; y < gh; y++) { body.setInt32(o, 0, true); body.setInt32(o + 4, gw, true); o += 8; const gy = (y + 0.5) * sy - 0.5; for (let x = 0; x < gw; x++) { const gx = (x + 0.5) * sx - 0.5; body.setFloat32(o, F.bil(F.dx, gx, gy) * k, true); body.setFloat32(o + 4, F.bil(F.dy, gx, gy) * k, true); o += 8; } }
  const out = new Uint8Array(64 + body.byteLength); out.set(new Uint8Array(hdr.buffer), 0); out.set(new Uint8Array(body.buffer), 64); return out;
}
