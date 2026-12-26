#!/usr/bin/env python
"""이보토 완료본 → 최종본의 손질을 '무슨 의도였나' 기준으로 다시 잰다.

블록 이동량을 그대로 흉내 내면 결과가 어긋난다(직접 조작 시험에서 확인). 그래서 두 가지를 따로 잰다.

1) 윤곽선: 인물 실루엣을 따라 '윤곽이 안으로 들어갔나/밖으로 나왔나'(법선 방향 이동)와
   '그 자리가 원래 튀어나온 곳이었나/꺼진 곳이었나'(매끈한 곡선과의 차)를 함께 본다.
   튀어나온 곳을 누르고 꺼진 곳을 채웠으면 '곡선 다듬기', 양쪽을 고르게 넣었으면 '줄이기'다.
   머리는 윗부분 윤곽이 원에 얼마나 가까워졌는지 따로 잰다.
2) 배경: 리퀴파이 이동과 밝기 차를 빼고도 남는 차이 중, 이보토본에는 있고 최종본에는 없는 것을 전부 적는다.

사용:
  ../../보정도구.command 루이엔젤/학습/tools/intent_learn.py "루이엔젤/학습/261213.루이엔젤" "루이엔젤/학습/분석" [--only 1_IMG_7760 ...] [--jobs 4]
결과: datasets/<이름>/intent/  (segments.csv, cuts.csv, bg.csv, contours/*.png, bg_crops/*.jpg)
윤곽 그림에는 사진 픽셀이 없고, 배경 조각은 인물 부분을 회색으로 덮는다.
이동량은 화면에서 역추정한 근사치다.
"""
import argparse
import csv
import json
import math
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pair_pipeline as P  # noqa: E402
import body_parts as BP  # noqa: E402

WK = 1400          # 작업 폭(px). 최종본 화면 기준
STEP = 2.0         # 윤곽 표본 간격(px)
ACTIVE = 1.5       # 이 이상 법선 이동이 있으면 손댄 구간으로 본다(작업 px)

_models = None


def models():
    global _models
    if _models is None:
        _models = BP.load_models()
    return _models


# ---------------------------------------------------------------- 맞추기

def to_final_frame(evo, fin):
    """이보토본을 최종본 화면(폭 WK)에 겹친다. 크롭·회전·원근은 여기서 빠진다."""
    w = WK
    h = round(w * fin.shape[0] / fin.shape[1])
    B = cv2.resize(fin, (w, h), interpolation=cv2.INTER_AREA)
    s0 = w / fin.shape[1]
    E = cv2.resize(evo, None, fx=s0, fy=s0, interpolation=cv2.INTER_AREA)

    def feats(img):
        s = 1100 / max(img.shape[:2])
        g = cv2.cvtColor(cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        g = cv2.createCLAHE(2.0, (8, 8)).apply(g)
        k, d = cv2.SIFT_create(8000, contrastThreshold=0.02).detectAndCompute(g, None)
        return np.float32([p.pt for p in k]) / s, d

    pa, da = feats(E)
    pb, db = feats(B)
    Hm, n_in = None, 0
    if da is not None and db is not None and len(da) > 30 and len(db) > 30:
        mm = cv2.BFMatcher().knnMatch(da, db, k=2)
        good = [m for m, n in (x for x in mm if len(x) == 2) if m.distance < 0.75 * n.distance]
        if len(good) >= 30:
            a = pa[[m.queryIdx for m in good]]
            b = pb[[m.trainIdx for m in good]]
            Hm, inl = cv2.findHomography(a, b, cv2.RANSAC, 2.0, maxIters=5000, confidence=0.999)
            if Hm is not None:
                inl = inl.ravel().astype(bool)
                n_in = int(inl.sum())
                if n_in >= 30:  # 덜 움직인 점만으로 다시
                    H2, _ = cv2.findHomography(a[inl], b[inl], cv2.LMEDS)
                    if H2 is not None:
                        Hm = H2
    if Hm is None or n_in < 30:  # 특징점이 모자라면 키트의 기존 맞춤
        p, _ = P.align(evo, fin)
        A, B2, valid = P.warp_to_final(evo, fin, p, w)
        return A, B2, valid, 0, None
    A = cv2.warpPerspective(E, Hm, (w, h), flags=cv2.INTER_LINEAR)
    valid = cv2.warpPerspective(np.full(E.shape[:2], 255, np.uint8), Hm, (w, h)) > 250
    return A, B, valid, n_in, Hm


def band_profiles(flow, valid, person, tex, U, Hm, nby=40, nbx=28):
    """화면 전체를 띠 단위로 늘인 변형(예: 아래쪽을 세로로 늘여 하체를 길게)을 따로 잰다.
    v(y)=가로줄 띠마다 배경이 세로로 움직인 양, u(x)=세로줄 띠마다 가로로 움직인 양.
    리퀴파이는 인물 주변에만 있으므로 인물에서 먼 배경의 중앙값을 쓴다."""
    h, w = valid.shape
    k = max(15, int(0.5 * U)) | 1
    far = ~cv2.dilate(person.astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)
    okm = tex & valid

    def prof(n, axis, ch):
        out = np.full(n, np.nan)
        size = h if axis == 0 else w
        for i in range(n):
            a, b = i * size // n, (i + 1) * size // n
            sl = (slice(a, b), slice(None)) if axis == 0 else (slice(None), slice(a, b))
            m = okm[sl] & far[sl]
            if m.sum() > 400:
                out[i] = np.median(flow[sl][m][:, ch])
            elif person[sl].mean() < 0.35 and okm[sl].sum() > 400:
                out[i] = np.median(flow[sl][okm[sl]][:, ch])
        good = ~np.isnan(out)
        if good.sum() < 3:
            return np.zeros(n), good
        out = np.interp(np.arange(n), np.flatnonzero(good), out[good])
        pad = np.concatenate([out[:1], out, out[-1:]])
        out = np.array([np.median(pad[i:i + 3]) for i in range(n)])
        return out, good

    v, gv = prof(nby, 0, 1)
    u, gu = prof(nbx, 1, 0)
    info = {}
    # 이보토 원본 px 대비 최종본 px 의 절대 배율(띠별). 1.00이면 손대지 않은 띠.
    if Hm is not None:
        Hi = np.linalg.inv(Hm)

        def back(q):
            e = Hi @ np.array([q[0], q[1], 1.0])
            return e[:2] / e[2]
        sy = np.full(nby, np.nan)
        for i in range(2, nby - 2):
            y0, y1 = (i - 2 + 0.5) * h / nby, (i + 2 + 0.5) * h / nby
            d = np.linalg.norm(back((w / 2, y1)) - back((w / 2, y0)))
            sy[i] = (y1 - y0 + v[i + 2] - v[i - 2]) / max(d, 1e-6)
        sx = np.full(nbx, np.nan)
        for i in range(2, nbx - 2):
            x0, x1 = (i - 2 + 0.5) * w / nbx, (i + 2 + 0.5) * w / nbx
            d = np.linalg.norm(back((x1, h / 2)) - back((x0, h / 2)))
            sx[i] = (x1 - x0 + u[i + 2] - u[i - 2]) / max(d, 1e-6)
        t = nby // 3
        info = dict(sy_top=round(float(np.nanmean(sy[2:t])), 4), sy_mid=round(float(np.nanmean(sy[t:2 * t])), 4),
                    sy_bot=round(float(np.nanmean(sy[2 * t:nby - 2])), 4),
                    sy_min=round(float(np.nanmin(sy)), 4), sy_max=round(float(np.nanmax(sy)), 4),
                    sy_argmax=round(float((np.nanargmax(sy) + 0.5) / nby), 2),
                    sx_min=round(float(np.nanmin(sx)), 4), sx_max=round(float(np.nanmax(sx)), 4),
                    sx_left=round(float(np.nanmean(sx[2:nbx // 3])), 4), sx_mid=round(float(np.nanmean(sx[nbx // 3:2 * nbx // 3])), 4),
                    sx_right=round(float(np.nanmean(sx[2 * nbx // 3:nbx - 2])), 4),
                    v_range=round(float(v.max() - v.min()), 1), u_range=round(float(u.max() - u.min()), 1),
                    v_bands_ok=int(gv.sum()), u_bands_ok=int(gu.sum()))
        info["_sy"], info["_sx"] = sy, sx
    vy = np.interp(np.arange(h), (np.arange(nby) + 0.5) * h / nby, v).astype(np.float32)
    ux = np.interp(np.arange(w), (np.arange(nbx) + 0.5) * w / nbx, u).astype(np.float32)
    return ux, vy, u, v, info


def tone_match_gray(gA, gB, valid):
    """밝기 차(Camera Raw)를 대강 지운다: 전체 히스토그램 맞춤 + 넓은 영역 밝기 비."""
    a = gA[valid]
    b = gB[valid]
    ha = np.cumsum(np.bincount(a, minlength=256)) / max(1, len(a))
    hb = np.cumsum(np.bincount(b, minlength=256)) / max(1, len(b))
    lut = np.searchsorted(hb, ha).clip(0, 255).astype(np.uint8)
    m = lut[gA].astype(np.float32)
    gain = (cv2.GaussianBlur(gB.astype(np.float32), (0, 0), 30) + 4) / (cv2.GaussianBlur(m, (0, 0), 30) + 4)
    return np.clip(m * np.clip(gain, 0.75, 1.35), 0, 255).astype(np.uint8)


def dense_flow(gA, gB):
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    dis.setFinestScale(1)
    dis.setVariationalRefinementIterations(8)
    return dis.calc(gA, gB, None)  # A(x) ≈ B(x + flow(x))


# ---------------------------------------------------------------- 인물

def seg_conf(seg, crop):
    res = seg.segment(BP.mp_image(crop))
    return np.stack([cv2.resize(m.numpy_view().astype(np.float32).squeeze(), (crop.shape[1], crop.shape[0]),
                                interpolation=cv2.INTER_LINEAR) for m in res.confidence_masks], axis=-1)


def person_classes(seg, img):
    """화면 전체로 한 번 찾고, 인물 상자를 정사각 조각으로 나눠 다시 분할해 윤곽을 촘촘히 한다."""
    h, w = img.shape[:2]
    cls = seg_conf(seg, img).argmax(-1).astype(np.uint8)
    person = cls != BP.BG
    if person.sum() < 0.003 * h * w:
        return cls
    ys, xs = np.nonzero(person)
    bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    px, py = int(0.12 * bw) + 16, int(0.06 * bh) + 16
    x0, x1 = max(0, xs.min() - px), min(w, xs.max() + px)
    y0, y1 = max(0, ys.min() - py), min(h, ys.max() + py)
    side = x1 - x0
    acc = np.zeros((y1 - y0, x1 - x0, 6), np.float32)
    wsum = np.zeros((y1 - y0, x1 - x0, 1), np.float32)
    if y1 - y0 <= 1.3 * side:
        tiles = [(y0, y1)]
    else:
        n = int(math.ceil((y1 - y0 - side) / (0.5 * side))) + 1
        tiles = [(int(t), int(t) + side) for t in np.linspace(y0, y1 - side, n)]
    for ta, tb in tiles:
        c = seg_conf(seg, img[ta:tb, x0:x1])
        wy = np.minimum(np.arange(tb - ta) + 1, np.arange(tb - ta)[::-1] + 1).astype(np.float32)
        wy = np.clip(wy / (0.25 * (tb - ta)), 0.05, 1.0)[:, None, None]
        if ta == y0:
            wy[: (tb - ta) // 2] = 1.0
        if tb == y1:
            wy[(tb - ta) // 2:] = 1.0
        acc[ta - y0:tb - y0] += c * wy
        wsum[ta - y0:tb - y0] += wy
    out = cls.copy()
    out[y0:y1, x0:x1] = (acc / np.maximum(wsum, 1e-6)).argmax(-1).astype(np.uint8)
    return out


def circ_gauss(v, sig):
    """닫힌 곡선을 따라 가우시안 평활(원형 경계)."""
    if sig <= 0.3:
        return v.copy()
    n = len(v)
    r = int(min(4 * sig, n // 2 - 1))
    if r < 1:
        return v.copy()
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
    k /= k.sum()
    pad = np.concatenate([v[-r:], v, v[:r]], axis=0)
    if v.ndim == 1:
        return np.convolve(pad, k, mode="valid")
    return np.stack([np.convolve(pad[:, i], k, mode="valid") for i in range(v.shape[1])], axis=1)


def resample_closed(pts, step):
    d = np.linalg.norm(np.diff(np.vstack([pts, pts[:1]]), axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(d)])
    n = max(16, int(s[-1] / step))
    t = np.linspace(0, s[-1], n, endpoint=False)
    p = np.vstack([pts, pts[:1]])
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], axis=1)


def bilinear(img, pts):
    m = cv2.remap(img, pts[:, 0].astype(np.float32)[None], pts[:, 1].astype(np.float32)[None], cv2.INTER_LINEAR,
                  borderMode=cv2.BORDER_REPLICATE)
    return m[0]


def normals(P_, mask):
    t = np.roll(P_, -1, axis=0) - np.roll(P_, 1, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6)
    n = np.stack([t[:, 1], -t[:, 0]], axis=1)
    out_val = bilinear(mask.astype(np.float32), P_ + 4 * n)
    in_val = bilinear(mask.astype(np.float32), P_ - 4 * n)
    if np.mean(out_val) > np.mean(in_val):  # 법선이 인물 안쪽을 보면 뒤집는다
        n = -n
    return n


def signed_dev(P_, sig):
    """sig(표본 수)로 평활한 '매끈한 곡선'에서 얼마나 튀어나왔나(+)/꺼졌나(−). 바깥 방향이 +."""
    Q = circ_gauss(P_, sig)
    return Q


def contours_of(mask):
    cs, hier = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    if hier is None:
        return out
    areas = [cv2.contourArea(c) for c in cs]
    big = max(areas) if areas else 0
    for c, a, hr in zip(cs, areas, hier[0]):
        hole = hr[3] >= 0
        if (not hole and a >= 0.15 * big) or (hole and a >= 400):
            out.append((c[:, 0, :].astype(np.float64), hole, a))
    return out


def part_of(cls_in, y, x, lm, U):
    """윤곽 점의 부위 이름. 포즈가 없으면 분할 클래스만 쓴다."""
    if cls_in == BP.HAIR:
        return "머리"
    if cls_in == BP.FACE:
        return "얼굴선"
    if lm is None:
        return {BP.BODY: "피부", BP.CLOTH: "옷", BP.OTHER: "소품"}.get(cls_in, "기타")
    sh_y = lm[[11, 12], 1].mean()
    hip_y = lm[[23, 24], 1].mean()
    T = max(hip_y - sh_y, 1.0)
    t = (y - sh_y) / T
    if cls_in == BP.BODY:
        if t < 0.0:
            return "목·어깨선"
        return "팔·손" if t < 1.6 else "다리"
    if t < -0.02:
        return "어깨 위"
    if t < 0.40:
        return "가슴·등"
    if t < 0.85:
        return "허리"
    if t < 1.35:
        return "골반"
    return "치마"


# ---------------------------------------------------------------- 한 쌍

def analyze(pair, out_dir, save_fig=True):
    key = f'{pair["set"]}_{pair["img"]}'
    evo, fin = P.imread(pair["evo_path"]), P.imread(pair["fin_path"])
    A, B, valid, n_in, Hm = to_final_frame(evo, fin)
    h, w = B.shape[:2]
    full = fin.shape[1] / w  # 작업 px → 최종본 원본 px
    gA0 = cv2.cvtColor(A, cv2.COLOR_BGR2GRAY)
    gB = cv2.cvtColor(B, cv2.COLOR_BGR2GRAY)
    gA = tone_match_gray(gA0, gB, valid)
    flow = dense_flow(gA, gB)
    flow[~valid] = 0

    pose, seg = models()
    cls = person_classes(seg, A)
    person = cls != BP.BG
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    person = cv2.morphologyEx(person.astype(np.uint8), cv2.MORPH_OPEN, k5)
    person = cv2.morphologyEx(person, cv2.MORPH_CLOSE, k5).astype(bool)

    pr = pose.detect(BP.mp_image(A))
    lm = None
    if pr.pose_landmarks:
        lm = np.array([[p.x * w, p.y * h, p.visibility] for p in pr.pose_landmarks[0]])
    if lm is not None:
        U = float(np.hypot(*(lm[11, :2] - lm[12, :2])))
        if U < 0.03 * w:
            U = 0.0
    else:
        U = 0.0
    if U <= 0:
        U = 0.30 * math.sqrt(max(float(person.sum()), 1.0))

    # 배경 쪽 흐름의 치우침(맞춤 오차)을 뺀다
    far_bg = ~cv2.dilate(person.astype(np.uint8), np.ones((61, 61), np.uint8)).astype(bool) & valid
    tex = cv2.GaussianBlur(np.abs(cv2.Laplacian(gA.astype(np.float32), cv2.CV_32F)), (0, 0), 4) > 2.0
    ux, vy, u_prof, v_prof, binfo = band_profiles(flow, valid, person, tex, U, Hm)
    flow_all = flow.copy()
    flow = flow.copy()
    flow[..., 0] -= ux[None, :]
    flow[..., 1] -= vy[:, None]
    sel = far_bg & tex
    bias = np.median(flow[sel], axis=0) if sel.sum() > 500 else np.zeros(2, np.float32)
    flow = flow - bias
    fl = cv2.GaussianBlur(flow, (0, 0), 2)
    grad = cv2.GaussianBlur(gA.astype(np.float32), (0, 0), 1.5)
    gmag = np.hypot(cv2.Sobel(grad, cv2.CV_32F, 1, 0), cv2.Sobel(grad, cv2.CV_32F, 0, 1))

    cut = dict(set=pair["set"], img=pair["img"], inliers=n_in, U=round(U, 1), full_per_px=round(full, 3),
               bias_x=round(float(bias[0]), 2), bias_y=round(float(bias[1]), 2), pose=int(lm is not None),
               person_frac=round(float(person.mean()), 3))
    sy_arr, sx_arr = binfo.pop("_sy", None), binfo.pop("_sx", None)
    for k_ in ("v_range", "u_range"):
        if k_ in binfo:
            binfo[k_ + "_px"] = round(binfo.pop(k_) * full, 1)
    cut.update(binfo)
    segs = []
    fig = None
    drawn = []
    sig1, sig2 = 0.10 * U / STEP, 0.22 * U / STEP  # '매끈한 곡선'을 정하는 평활 길이(표본 수)
    allv = dict(n=[], d1=[], d2=[], dd1=[], dd2=[], act=[], part=[])
    keep = dict(P=[], N=[], n=[], ok=[], cls=[], cid=[], hole=[], t=[])
    if person.sum() > 0.003 * h * w:
        for ci, (c, hole, area) in enumerate(contours_of(person)):
            Pe = circ_gauss(resample_closed(c, STEP), 1.5)
            if len(Pe) < 60:
                continue
            N = normals(Pe, person)
            # 가장 센 경계로 붙인다(분할 윤곽은 몇 px 어긋난다)
            ks = np.arange(-8, 9)
            prof = np.stack([bilinear(gmag, Pe + k * N) * math.exp(-0.5 * (k / 5.0) ** 2) for k in ks], axis=1)
            off = ks[prof.argmax(1)].astype(np.float64)
            off = circ_gauss(np.array([np.median(np.take(off, range(i - 5, i + 6), mode="wrap")) for i in range(len(off))]), 3)
            Pe = Pe + off[:, None] * N
            N = normals(Pe, person)
            f = np.stack([bilinear(fl[..., 0], Pe), bilinear(fl[..., 1], Pe)], axis=1)
            Pf = Pe + f
            nrm = circ_gauss((f * N).sum(1), 2)  # 바깥(+)/안(−) 이동
            edge = (Pe[:, 0] < 5) | (Pe[:, 0] > w - 6) | (Pe[:, 1] < 5) | (Pe[:, 1] > h - 6)
            ok = ~edge & (bilinear(valid.astype(np.float32), Pe) > 0.9)
            d = {}
            for name, sg in (("1", sig1), ("2", sig2)):
                Qe, Qf = circ_gauss(Pe, sg), circ_gauss(Pf, sg)
                Nq = normals(Qe, person)
                d["e" + name] = ((Pe - Qe) * Nq).sum(1)
                d["f" + name] = ((Pf - Qf) * Nq).sum(1)
            cin = cls[np.clip(np.round(Pe[:, 1] - 5 * N[:, 1]).astype(int), 0, h - 1),
                      np.clip(np.round(Pe[:, 0] - 5 * N[:, 0]).astype(int), 0, w - 1)]
            parts = np.array([part_of(int(k), y, x, lm, U) for k, (x, y) in zip(cin, Pe)])
            act = (np.abs(nrm) > ACTIVE) & ok
            # 끊긴 구간 잇기(24px 이하)
            a8 = act.astype(np.uint8)
            gap = int(24 / STEP)
            closed = np.convolve(np.concatenate([a8[-gap:], a8, a8[:gap]]), np.ones(gap), "same")[gap:-gap] > 0
            act2 = closed & ok & (np.abs(nrm) > 0.5 * ACTIVE)
            keep["P"].append(Pe.astype(np.float32)); keep["N"].append(N.astype(np.float32)); keep["n"].append(nrm.astype(np.float32))
            keep["ok"].append(ok); keep["cls"].append(cin.astype(np.uint8)); keep["cid"].append(np.full(len(Pe), ci, np.int16))
            keep["hole"].append(np.full(len(Pe), hole, bool)); keep["t"].append(((f * np.stack([-N[:, 1], N[:, 0]], 1)).sum(1)).astype(np.float32))
            allv["n"].append(nrm[ok]); allv["d1"].append(d["e1"][ok]); allv["d2"].append(d["e2"][ok])
            allv["dd1"].append((d["f1"] - d["e1"])[ok]); allv["dd2"].append((d["f2"] - d["e2"])[ok])
            allv["act"].append(act2[ok]); allv["part"].append(parts[ok])
            # 구간별 기록
            n = len(act2)
            idx = np.flatnonzero(act2)
            runs = []
            if len(idx):
                start = idx[0]
                prev = idx[0]
                for i in idx[1:]:
                    if i != prev + 1:
                        runs.append((start, prev))
                        start = i
                    prev = i
                runs.append((start, prev))
                if len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == n - 1:
                    runs = [(runs[-1][0], runs[0][1] + n)] + runs[1:-1]
            for a, b in runs:
                ii = np.arange(a, b + 1) % n
                if len(ii) * STEP < 30:
                    continue
                ext = np.arange(a - int(sig1), b + int(sig1) + 1) % n
                nm = nrm[ii]
                vals, cnt = np.unique(parts[ii], return_counts=True)
                hp = nm - nm.mean()
                de = d["e1"][ii]
                corr = float(np.corrcoef(hp, de)[0, 1]) if len(ii) > 8 and hp.std() > 1e-3 and de.std() > 1e-3 else 0.0
                segs.append(dict(
                    set=pair["set"], img=pair["img"], contour=ci, hole=int(hole), part=vals[cnt.argmax()],
                    len_px=round(len(ii) * STEP * full), len_U=round(len(ii) * STEP / U, 3),
                    cx=round(float(Pe[ii, 0].mean()) / w, 3), cy=round(float(Pe[ii, 1].mean()) / h, 3),
                    n_mean_px=round(float(nm.mean()) * full, 1), n_peak_px=round(float(nm[np.abs(nm).argmax()]) * full, 1),
                    n_mean_U=round(float(nm.mean()) / U, 4), n_peak_U=round(float(nm[np.abs(nm).argmax()]) / U, 4),
                    d1_evo_px=round(float(de.mean()) * full, 1), d2_evo_px=round(float(d["e2"][ii].mean()) * full, 1),
                    d1_evo_at_peak_px=round(float(de[np.abs(nm).argmax()]) * full, 1),
                    rough1_evo=round(float(np.sqrt(np.mean(d["e1"][ext] ** 2))) * full, 2),
                    rough1_fin=round(float(np.sqrt(np.mean(d["f1"][ext] ** 2))) * full, 2),
                    rough2_evo=round(float(np.sqrt(np.mean(d["e2"][ext] ** 2))) * full, 2),
                    rough2_fin=round(float(np.sqrt(np.mean(d["f2"][ext] ** 2))) * full, 2),
                    corr_n_d=round(corr, 2)))
                drawn.append((len(segs), Pe[ii].mean(0)))
            if save_fig:
                if fig is None:
                    fig = np.full((h, w, 3), 255, np.uint8)
                cv2.polylines(fig, [np.round(Pe).astype(np.int32)], True, (170, 170, 170), 1, cv2.LINE_AA)
                Px = Pe + 3.0 * nrm[:, None] * N  # 이동을 3배로 과장
                for i in range(len(Pe)):
                    j = (i + 1) % len(Pe)
                    if not (ok[i] and ok[j]):
                        continue
                    col = (60, 60, 60) if abs(nrm[i]) <= 0.5 * ACTIVE else ((40, 40, 220) if nrm[i] < 0 else (220, 120, 20))
                    cv2.line(fig, tuple(np.round(Px[i]).astype(int)), tuple(np.round(Px[j]).astype(int)), col,
                             1 if abs(nrm[i]) <= 0.5 * ACTIVE else 2, cv2.LINE_AA)

    # 컷 요약
    if allv["n"]:
        nrm = np.concatenate(allv["n"]); d1 = np.concatenate(allv["d1"]); d2 = np.concatenate(allv["d2"])
        dd1 = np.concatenate(allv["dd1"]); dd2 = np.concatenate(allv["dd2"]); act = np.concatenate(allv["act"])
        cut.update(contour_px=round(len(nrm) * STEP * full), active_frac=round(float(act.mean()), 3),
                   n_abs_mean_px=round(float(np.abs(nrm).mean()) * full, 2),
                   inward_frac_active=round(float((nrm[act] < 0).mean()), 3) if act.sum() else "",
                   rough1_evo=round(float(np.sqrt(np.mean(d1 ** 2))) * full, 2),
                   rough1_fin=round(float(np.sqrt(np.mean((d1 + dd1) ** 2))) * full, 2),
                   rough2_evo=round(float(np.sqrt(np.mean(d2 ** 2))) * full, 2),
                   rough2_fin=round(float(np.sqrt(np.mean((d2 + dd2) ** 2))) * full, 2))
        if act.sum() > 30:
            for nm_, dv, ddv in (("1", d1, dd1), ("2", d2, dd2)):
                x, y = dv[act], ddv[act]
                if x.std() > 1e-3:
                    slope = float(np.cov(x, y)[0, 1] / x.var())
                    cut["slope" + nm_] = round(slope, 3)   # −1이면 튀어나온 만큼 정확히 눌렀다는 뜻
                    cut["corr" + nm_] = round(float(np.corrcoef(x, y)[0, 1]), 3)
            cut["rough1_evo_act"] = round(float(np.sqrt(np.mean(d1[act] ** 2))) * full, 2)
            cut["rough1_fin_act"] = round(float(np.sqrt(np.mean((d1 + dd1)[act] ** 2))) * full, 2)
            cut["rough2_evo_act"] = round(float(np.sqrt(np.mean(d2[act] ** 2))) * full, 2)
            cut["rough2_fin_act"] = round(float(np.sqrt(np.mean((d2 + dd2)[act] ** 2))) * full, 2)

    # 실루엣 안쪽(옷 주름·가슴선 등)과 인물 주변 배경이 얼마나 움직였나
    mag = np.hypot(fl[..., 0], fl[..., 1])
    er = max(3, int(0.06 * U)) | 1
    inner = cv2.erode(person.astype(np.uint8), np.ones((er, er), np.uint8)).astype(bool) & valid
    if inner.sum() > 500:
        cut["inner_moved_frac"] = round(float((mag[inner] > ACTIVE).mean()), 3)
        cut["inner_move_p95_px"] = round(float(np.percentile(mag[inner], 95)) * full, 1)
    ring = cv2.dilate(person.astype(np.uint8), np.ones((er * 4 + 1, er * 4 + 1), np.uint8)).astype(bool) & ~person & valid
    if ring.sum() > 500:
        cut["ring_moved_frac"] = round(float((mag[ring] > ACTIVE).mean()), 3)
    if keep["P"]:
        np.savez_compressed(os.path.join(out_dir, "contour_data", key + ".npz"),
                            **{k: np.concatenate(v) for k, v in keep.items()},
                            lm=lm if lm is not None else np.zeros((0, 3)), U=U, w=w, h=h, full=full,
                            v_prof=v_prof, u_prof=u_prof, sy=sy_arr if sy_arr is not None else np.zeros(0),
                            sx=sx_arr if sx_arr is not None else np.zeros(0),
                            person_rows=np.array([np.nonzero(person.any(1))[0].min(), np.nonzero(person.any(1))[0].max()]) if person.any() else np.zeros(2))

    # 머리 윗부분이 원에 얼마나 가까운가
    cut.update(head_measure(cls, person, fl, lm, full, w, h))

    if save_fig and fig is not None:
        for num, c in drawn:
            cv2.putText(fig, str(num), tuple(np.round(c).astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 130, 0), 2, cv2.LINE_AA)
        ys, xs = np.nonzero(person)
        x0, x1 = max(0, xs.min() - 60), min(w, xs.max() + 60)
        y0, y1 = max(0, ys.min() - 60), min(h, ys.max() + 60)
        cv2.imencode(".png", fig[y0:y1, x0:x1])[1].tofile(os.path.join(out_dir, "contours", key + ".png"))

    bg = background_changes(A, B, valid, flow_all, person, cls, key, pair, out_dir, full)
    cut["bg_removed"] = sum(1 for b in bg if b["kind"] == "지움" and b["where"] == "배경")
    cut["rim_removed"] = sum(1 for b in bg if b["kind"] == "지움" and b["where"].startswith("가장자리"))
    return cut, segs, bg


def circle_fit(p):
    A_ = np.column_stack([2 * p[:, 0], 2 * p[:, 1], np.ones(len(p))])
    b = (p ** 2).sum(1)
    sol, *_ = np.linalg.lstsq(A_, b, rcond=None)
    c = sol[:2]
    r = math.sqrt(max(sol[2] + c @ c, 1e-6))
    res = np.linalg.norm(p - c, axis=1) - r
    return c, r, res


def head_measure(cls, person, fl, lm, full, w, h):
    """머리(머리카락+얼굴) 윗부분 윤곽: 원 맞춤 잔차와 방향별 이동."""
    out = {}
    hm = ((cls == BP.HAIR) | (cls == BP.FACE)) & person
    if hm.sum() < 400:
        return out
    n, lab, st, cen = cv2.connectedComponentsWithStats(hm.astype(np.uint8), connectivity=8)
    if n < 2:
        return out
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    m = lab == k
    face = (cls == BP.FACE) & m
    ys, xs = np.nonzero(m)
    top = ys.min()
    if face.sum() > 100:
        fy, fx = np.nonzero(face)
        c0 = np.array([fx.mean(), fy.mean()])
    else:
        c0 = np.array([xs[ys < top + 0.4 * (ys.max() - top)].mean(), top + 0.25 * (ys.max() - top)])
    r0 = c0[1] - top
    if r0 < 20:
        return out
    cs = contours_of(person)
    pts, nv = [], []
    for c, hole, _a in cs:
        if hole:
            continue
        Pe = circ_gauss(resample_closed(c, STEP), 1.5)
        N = normals(Pe, person)
        keep = (Pe[:, 1] < c0[1] + 0.10 * r0) & (np.abs(Pe[:, 0] - c0[0]) < 2.0 * r0) & (Pe[:, 1] > 4)
        inside = cls[np.clip(np.round(Pe[:, 1] - 5 * N[:, 1]).astype(int), 0, h - 1),
                     np.clip(np.round(Pe[:, 0] - 5 * N[:, 0]).astype(int), 0, w - 1)]
        keep &= (inside == BP.HAIR) | (inside == BP.FACE)
        if keep.sum() < 20:
            continue
        f = np.stack([bilinear(fl[..., 0], Pe[keep]), bilinear(fl[..., 1], Pe[keep])], axis=1)
        pts.append(Pe[keep]); nv.append((f, N[keep]))
    if not pts:
        return out
    Pe = np.vstack(pts)
    f = np.vstack([a for a, _ in nv]); N = np.vstack([b for _, b in nv])
    Pf = Pe + f
    ce, re_, res_e = circle_fit(Pe)
    cf, rf, res_f = circle_fit(Pf)
    nrm = (f * N).sum(1)
    ang = np.degrees(np.arctan2(Pe[:, 0] - ce[0], -(Pe[:, 1] - ce[1])))  # 0=정수리, ±90=옆
    out.update(head_pts=len(Pe), head_r_px=round(re_ * full),
               head_circ_evo=round(float(np.sqrt(np.mean(res_e ** 2)) / re_ * 100), 2),   # 반지름 대비 %
               head_circ_fin=round(float(np.sqrt(np.mean(res_f ** 2)) / rf * 100), 2),
               head_r_change=round((rf / re_ - 1) * 100, 2),
               head_move_abs_px=round(float(np.abs(nrm).mean()) * full, 2))
    for name, lo, hi in (("top", 0, 30), ("upper", 30, 65), ("side", 65, 120)):
        s = (np.abs(ang) >= lo) & (np.abs(ang) < hi)
        if s.sum() >= 8:
            out["head_n_" + name] = round(float(nrm[s].mean()) * full, 2)
    # 원에서 벗어난 만큼을 되돌렸나: 잔차(+ 바깥) 대 법선 이동
    if len(Pe) > 30 and res_e.std() > 1e-3:
        out["head_corr_res_n"] = round(float(np.corrcoef(res_e, nrm)[0, 1]), 3)
        out["head_slope_res_n"] = round(float(np.cov(res_e, nrm)[0, 1] / res_e.var()), 3)
    return out


# ---------------------------------------------------------------- 배경

def background_changes(A, B, valid, flow, person, cls, key, pair, out_dir, full):
    """리퀴파이 이동과 밝기 차를 뺀 뒤 남는 차이. 이보토본에만 있는 구조 = 지운 것."""
    h, w = B.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    Bb = cv2.remap(B, gx + flow[..., 0], gy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    a = A.astype(np.float32)
    b = Bb.astype(np.float32)
    sig = 40
    la, lb = cv2.GaussianBlur(a, (0, 0), sig), cv2.GaussianBlur(b, (0, 0), sig)
    gain = np.clip((lb + 4) / (la + 4), 0.6, 1.8)
    am = np.clip(a * gain, 0, 255)                       # 최종본 밝기에 맞춘 이보토본
    ha = (am - cv2.GaussianBlur(am, (0, 0), sig)).mean(-1)
    hb = (b - lb).mean(-1)
    k3 = np.ones((3, 3), np.uint8)
    lo, hi = cv2.erode(hb, k3), cv2.dilate(hb, k3)       # 1px 어긋남은 봐준다
    diff = np.maximum(0, np.maximum(lo - ha, ha - hi))
    diff = cv2.GaussianBlur(diff, (0, 0), 1.0)
    ea = cv2.GaussianBlur(np.abs(ha), (0, 0), 3)
    eb = cv2.GaussianBlur(np.abs(hb), (0, 0), 3)
    near = cv2.dilate(person.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))).astype(bool)
    core = cv2.erode(person.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))).astype(bool)
    names = {BP.HAIR: "머리", BP.BODY: "피부", BP.FACE: "얼굴", BP.CLOTH: "옷", BP.OTHER: "소품"}
    # 가장 가까운 인물 픽셀의 클래스
    _d, lab_near = cv2.distanceTransformWithLabels((~person).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    py_, px_ = np.nonzero(person)
    near_cls = np.zeros(int(lab_near.max()) + 1, np.uint8)
    if len(py_):
        near_cls[lab_near[py_, px_]] = cls[py_, px_]
    ok = valid & (cv2.erode(valid.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0)
    m = ((diff > 5.0) & ok).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, lab, st, cen = cv2.connectedComponentsWithStats(m, connectivity=8)
    dist = cv2.distanceTransform((~person).astype(np.uint8), cv2.DIST_L2, 5)
    ys_p = np.nonzero(person.any(1))[0]
    p_top, p_bot = (ys_p.min(), ys_p.max()) if len(ys_p) else (0, h)
    recs = []
    for i in range(1, n):
        x, y, bw, bh, area = st[i]
        if area < 14:
            continue
        c = lab[y:y + bh, x:x + bw] == i
        dmean = float(diff[y:y + bh, x:x + bw][c].mean())
        sa = float(ea[y:y + bh, x:x + bw][c].mean())
        sb = float(eb[y:y + bh, x:x + bw][c].mean())
        if dmean * math.sqrt(area) < 45:      # 작고 흐린 것은 잡음
            continue
        kind = "지움" if sa > 1.6 * sb else ("생김" if sb > 1.6 * sa else "바뀜")
        pol = float(ha[y:y + bh, x:x + bw][c].mean())
        cx, cy = float(cen[i][0]), float(cen[i][1])
        sub = (slice(y, y + bh), slice(x, x + bw))
        f_core = float(core[sub][c].mean())
        f_near = float(near[sub][c].mean())
        if f_core > 0.6:
            k_ = np.bincount(cls[sub][c & core[sub]], minlength=6)[1:].argmax() + 1
            where = "안쪽 " + names.get(int(k_), "기타")
        elif f_near > 0.5:
            k_ = np.bincount(near_cls[lab_near[sub][c]], minlength=6)
            k_[0] = 0
            pk = np.bincount(cls[sub][c & person[sub]], minlength=6)
            pk[0] = 0
            where = "가장자리 " + names.get(int((k_ + pk).argmax()), "기타")
        else:
            where = "배경"
        if where != "배경" and dmean * math.sqrt(area) < 90:   # 인물 쪽은 더 엄격하게
            continue
        recs.append(dict(set=pair["set"], img=pair["img"], kind=kind, where=where,
                         cx=round(cx * full), cy=round(cy * full), w=round(bw * full), h=round(bh * full),
                         area=round(area * full * full), nx=round(cx / w, 3), ny=round(cy / h, 3),
                         diff=round(dmean, 1), evo_struct=round(sa, 1), fin_struct=round(sb, 1),
                         tone="어두움" if pol < 0 else "밝음",
                         elong=round(max(bw, bh) / max(1, min(bw, bh)), 1),
                         dist_person_px=round(float(dist[int(cy), int(cx)]) * full),
                         zone="머리 위" if cy < p_top else ("발 아래" if cy > p_bot else "옆"),
                         at_edge=int(x < 8 or y < 8 or x + bw > w - 8 or y + bh > h - 8),
                         _box=(x, y, bw, bh), _score=dmean * math.sqrt(area)))
    recs.sort(key=lambda r: -r["_score"])
    # 눈으로 볼 조각: 인물은 회색으로 덮는다
    cover = cv2.dilate(person.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    am8, b8 = am.astype(np.uint8), Bb.copy()
    am8[cover] = 128
    b8[cover] = 128
    for j, r in enumerate([r for r in recs if r["where"] == "배경"][:14]):
        x, y, bw, bh = r["_box"]
        side = int(max(bw, bh) * 1.6 + 80)
        x0 = int(np.clip(x + bw / 2 - side / 2, 0, max(0, w - side)))
        y0 = int(np.clip(y + bh / 2 - side / 2, 0, max(0, h - side)))
        ca, cb = am8[y0:y0 + side, x0:x0 + side], b8[y0:y0 + side, x0:x0 + side]
        s = 200 / max(ca.shape[:2])
        ca = cv2.resize(ca, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        cb = cv2.resize(cb, (ca.shape[1], ca.shape[0]), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        tile = np.hstack([ca, np.full((ca.shape[0], 4, 3), 255, np.uint8), cb])
        r["crop"] = f"{key}_{j:02d}.jpg"
        cv2.imencode(".jpg", tile, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tofile(os.path.join(out_dir, "bg_crops", r["crop"]))
    for r in recs:
        r.pop("_box"); r.pop("_score")
    return recs


# ---------------------------------------------------------------- 실행

def _job(args):
    pair, out_dir = args
    try:
        return analyze(pair, out_dir)
    except Exception as e:  # 한 컷이 죽어도 나머지는 돈다
        import traceback
        return dict(set=pair["set"], img=pair["img"], error=f"{type(e).__name__}: {e}", tb=traceback.format_exc()), [], []


def write_csv(path, rows):
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        wri = csv.DictWriter(fh, fieldnames=cols)
        wri.writeheader()
        wri.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--tag", default="intent")
    a = ap.parse_args()
    out_dir = os.path.join(a.out, a.tag)
    for d in ("contours", "bg_crops", "contour_data"):
        os.makedirs(os.path.join(out_dir, d), exist_ok=True)
    pairs = P.discover(a.root)
    if a.only:
        pairs = [p for p in pairs if f'{p["set"]}_{p["img"]}' in a.only]
    cuts, segs, bgs = [], [], []
    if a.jobs > 1 and len(pairs) > 1:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(a.jobs) as pool:
            for i, (c, s, b) in enumerate(pool.imap(_job, [(p, out_dir) for p in pairs])):
                cuts.append(c); segs += s; bgs += b
                print(f'[{i + 1}/{len(pairs)}] {c["set"]}_{c["img"]} 구간 {len(s)} 배경 {len(b)} {c.get("error", "")}', flush=True)
    else:
        for p in pairs:
            c, s, b = _job((p, out_dir))
            cuts.append(c); segs += s; bgs += b
            print(json.dumps(c, ensure_ascii=False), flush=True)
    write_csv(os.path.join(out_dir, "cuts.csv"), cuts)
    write_csv(os.path.join(out_dir, "segments.csv"), segs)
    write_csv(os.path.join(out_dir, "bg.csv"), bgs)
    print(f"컷 {len(cuts)} | 손댄 윤곽 구간 {len(segs)} | 배경 변화 {len(bgs)} → {out_dir}")


if __name__ == "__main__":
    main()
