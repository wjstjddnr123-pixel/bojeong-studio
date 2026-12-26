#!/usr/bin/env python3
"""이보토 완료본 ↔ 최종본 쌍을 비교해 학습용 데이터셋을 만든다 (macOS / Windows 공용).

사용:
  python pair_pipeline.py <촬영 폴더> <출력 dataset 폴더> [--only 2_IMG_7710 ...] [--jobs 4]

촬영 폴더 구조(세트 폴더마다):
  <세트>/<이름에 '이보토'가 들어간 폴더>/IMG_1234-1.jpg      ← 이보토 완료본
  <세트>/<숫자로만 된 폴더, 예 01_ 또는 02>/IMG_1234-*.jpg    ← 최종 수정본

출력:
  pairs.csv, xmp/<세트>_<IMG>.xmp, flow/<세트>_<IMG>.flow.csv,
  flow_preview/<세트>_<IMG>.jpg, diffmaps/<세트>_<IMG>.jpg
"""
import argparse
import csv
import os
import re
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

FLOW_W = 720          # 이동 벡터를 재는 작업 폭(px)
BLOCK = 16
ACR_KEYS = ["Exposure2012", "Contrast2012", "Highlights2012", "Shadows2012", "Whites2012", "Blacks2012",
            "IncrementalTemperature", "IncrementalTint", "Texture", "Clarity2012", "Vibrance", "Saturation",
            "SaturationAdjustmentRed", "SaturationAdjustmentOrange", "SaturationAdjustmentYellow",
            "LuminanceAdjustmentOrange", "CropAngle", "PerspectiveVertical", "PerspectiveScale", "What",
            "LocalExposure2012", "LocalHighlights2012", "LocalShadows2012", "LocalWhites2012", "LocalTemperature",
            "ZeroX", "ZeroY", "FullX", "FullY"]
GEOM_COLS = ["evoW", "evoH", "finW", "finH", "keep_sx", "keep_sy", "off_tx", "off_ty", "rot_deg", "scale_adj",
             "aniso_adj", "keystone_x", "keystone_y", "n_global_pts", "n_blocks", "n_moved", "moved_pct",
             "max_move_permille", "mean_move_permille", "moved_cx", "moved_cy",
             "top_n", "top_dx", "top_dy", "mid_n", "mid_dx", "mid_dy", "low_n", "low_dx", "low_dy"]
TONE_COLS = [f"{t}_{k}" for t in ("evo", "fin") for k in ("L", "p5", "p50", "p95", "p99", "R", "G", "B")]
COLS = (["set", "img", "evo_file", "fin_file"] + GEOM_COLS + TONE_COLS
        + ["focal_mm", "focus_dist_m", "ps_saved", "acr_stage"] + ["acr_" + k for k in ACR_KEYS])


def nfc(s):
    """macOS 는 한글 파일명을 풀어쓴 형태(NFD)로 돌려줄 수 있어 비교 전에 합친다."""
    return unicodedata.normalize("NFC", s)


def imread(path):
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def imwrite(path, img, q=88):
    cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tofile(path)


def gray(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)


# ---------------------------------------------------------------- 쌍 찾기 / XMP

def discover(root, evo_key="이보토"):
    pairs = []
    for s in sorted(os.listdir(root)):
        sdir = os.path.join(root, s)
        if not os.path.isdir(sdir):
            continue
        subs = [d for d in os.listdir(sdir) if os.path.isdir(os.path.join(sdir, d))]
        evo = next((d for d in subs if evo_key in nfc(d)), None)
        fin = next((d for d in subs if re.fullmatch(r"\d+_?", nfc(d))), None)
        if not evo or not fin:
            continue
        fins = [f for f in sorted(os.listdir(os.path.join(sdir, fin))) if f.lower().endswith((".jpg", ".jpeg"))]
        for e in sorted(os.listdir(os.path.join(sdir, evo))):
            if not e.lower().endswith((".jpg", ".jpeg")):
                continue
            img = re.sub(r"-1$", "", os.path.splitext(e)[0])
            f = next((x for x in fins if os.path.splitext(x)[0].startswith(img + "-")), None)
            if f:
                pairs.append(dict(set=nfc(s), img=img, evo_file=e, fin_file=f,
                                  evo_path=os.path.join(sdir, evo, e), fin_path=os.path.join(sdir, fin, f)))
    return pairs


def read_xmp(path):
    data = open(path, "rb").read()
    i = data.find(b"<x:xmpmeta")
    if i < 0:
        return ""
    j = data.find(b"</x:xmpmeta>", i)
    return data[i:j + 12].decode("utf-8", "replace")


def frac(xmp, name):
    m = re.search(name + r'(?:>|=")(\d+)/(\d+)', xmp)
    return float(m.group(1)) / float(m.group(2)) if m and float(m.group(2)) else ""


def xmp_info(evo_xmp, fin_xmp, evo_file):
    crs = dict(re.findall(r'crs:(\w+)="([^"]*)"', fin_xmp))
    agents = re.findall(r'softwareAgent="([^"]*)"', fin_xmp)
    ps = [k for k, a in enumerate(agents) if re.match(r"Adobe Photoshop \d", a)]
    ps_saved = bool(ps)
    has = "Exposure2012" in crs
    raw = crs.get("RawFileName", "")
    if ps_saved and ps[-1] < len(agents) - 1 and has:
        stage = "after_ps"            # 포토샵 저장 뒤 Camera Raw 로 다시 저장
    elif ps_saved and has and not raw:
        stage = "inside_ps"           # 포토샵 안에서 Camera Raw 필터
    elif not ps_saved and has and raw == evo_file:
        stage = "acr_only"            # 포토샵 없이 Camera Raw 만
    else:
        stage = "none"                # 이보토 이전 단계의 설정이 남아 있을 뿐
    out = {"focal_mm": frac(evo_xmp, "FocalLength"), "focus_dist_m": frac(evo_xmp, "ApproximateFocusDistance"),
           "ps_saved": ps_saved, "acr_stage": stage}
    for k in ACR_KEYS:
        out["acr_" + k] = crs.get(k, "") if stage != "none" else ""
    return out


# ---------------------------------------------------------------- 전역 정렬 (크롭·스케일)

def ncc_score(gA, gB, sx, sy, tx, ty):
    """최종본 화면 (u,v)∈[0,1] → 이보토본 (tx+u·sx, ty+v·sy) 로 놓았을 때의 정규화 상관."""
    ah, aw = gA.shape
    bh, bw = gB.shape
    M = np.float32([[sx * aw / bw, 0, (tx + 0.5 * sx / bw) * aw - 0.5],
                    [0, sy * ah / bh, (ty + 0.5 * sy / bh) * ah - 0.5]])
    wa = cv2.warpAffine(gA, M, (bw, bh), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=-1000)
    m = wa >= 0
    if m.sum() < 0.8 * m.size:
        return -2.0
    a, b = wa[m], gB[m]
    va, vb = a.var(), b.var()
    if va < 1e-6 or vb < 1e-6:
        return -2.0
    return float(((a - a.mean()) * (b - b.mean())).mean() / np.sqrt(va * vb))


def align(evo, fin):
    aH, aW = evo.shape[:2]
    bH, bW = fin.shape[:2]
    arfix = (bH / bW) / (aH / aW)
    gE, gF = gray(evo), gray(fin)
    cw = 96
    B = cv2.resize(gF, (cw, round(cw * bH / bW)), interpolation=cv2.INTER_AREA)
    best = (-3.0, 1.0, 0.0, 0.0)
    for s in np.arange(0.70, 1.0001, 0.01):
        ew, eh = round(cw / s), round(B.shape[0] / (s * arfix))
        A = cv2.resize(gE, (ew, eh), interpolation=cv2.INTER_AREA)
        p = max(1, round(0.02 * ew))
        A = cv2.copyMakeBorder(A, p, p, p, p, cv2.BORDER_REPLICATE)
        if A.shape[0] < B.shape[0] or A.shape[1] < B.shape[1]:
            continue
        res = cv2.matchTemplate(A, B, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        if score > best[0]:
            best = (score, s, (loc[0] - p) / ew, (loc[1] - p) / eh)
    fw = 300
    fA = cv2.resize(gE, (fw, round(fw * aH / aW)), interpolation=cv2.INTER_AREA)
    fB = cv2.resize(gF, (fw, round(fw * bH / bW)), interpolation=cv2.INTER_AREA)
    p = [best[1], best[1] * arfix, best[2], best[3]]
    cur = ncc_score(fA, fB, *p)
    step = 0.004
    for _ in range(6):
        for _ in range(3):
            for k in range(4):
                moved = True
                while moved:
                    moved = False
                    for d in (step, -step):
                        q = list(p)
                        q[k] += d
                        sc = ncc_score(fA, fB, *q)
                        if sc > cur + 1e-7:
                            cur, p, moved = sc, q, True
                            break
        step /= 2
    return p, cur


def warp_to_final(evo, fin, p, w):
    """이보토본을 최종본 화면(폭 w)에 맞춰 놓는다. valid=False 는 이보토본 바깥."""
    sx, sy, tx, ty = p
    h = round(w * fin.shape[0] / fin.shape[1])
    rw, rh = round(w / sx), round(h / sy)
    RA = cv2.resize(evo, (rw, rh), interpolation=cv2.INTER_AREA)
    RB = cv2.resize(fin, (w, h), interpolation=cv2.INTER_AREA)
    ox, oy = round(tx * rw), round(ty * rh)
    WA = np.zeros_like(RB)
    valid = np.zeros((h, w), bool)
    x0, y0 = max(0, -ox), max(0, -oy)
    x1, y1 = min(w, rw - ox), min(h, rh - oy)
    if x1 > x0 and y1 > y0:
        WA[y0:y1, x0:x1] = RA[y0 + oy:y1 + oy, x0 + ox:x1 + ox]
        valid[y0:y1, x0:x1] = True
    return WA, RB, valid


# ---------------------------------------------------------------- 이동 벡터

def match(gA, gB, x0, y0, b, cdx, cdy, search, min_var, amb):
    """최종본 블록(x0,y0,b)이 이보토본의 어디서 왔는지. (dx, dy, ncc) 또는 None."""
    h, w = gB.shape
    blk = gB[y0:y0 + b, x0:x0 + b]
    if blk.var() < min_var:
        return None
    ax0, ay0 = x0 + cdx - search, y0 + cdy - search
    ax1, ay1 = ax0 + 2 * search + b, ay0 + 2 * search + b
    cx0, cy0, cx1, cy1 = max(0, ax0), max(0, ay0), min(w, ax1), min(h, ay1)
    if cx1 - cx0 < b or cy1 - cy0 < b:
        return None
    res = cv2.matchTemplate(gA[cy0:cy1, cx0:cx1], blk, cv2.TM_CCOEFF_NORMED)
    res = np.nan_to_num(res, nan=-2, posinf=-2, neginf=-2)
    res[res > 1.0001] = -2
    j, i = np.unravel_index(res.argmax(), res.shape)
    best = res[j, i]
    if best < 0.80:
        return None
    far = res.copy()
    far[max(0, j - amb):j + amb + 1, max(0, i - amb):i + amb + 1] = -2
    if far.max() > best - 0.03:        # 비슷하게 맞는 자리가 또 있으면(반복 무늬) 버린다
        return None
    sx = sy = 0.0
    if 0 < i < res.shape[1] - 1:
        l, r = res[j, i - 1], res[j, i + 1]
        den = l - 2 * best + r
        if l > -1 and r > -1 and den < -1e-9:
            sx = float(np.clip(0.5 * (l - r) / den, -0.5, 0.5))
    if 0 < j < res.shape[0] - 1:
        u, d = res[j - 1, i], res[j + 1, i]
        den = u - 2 * best + d
        if u > -1 and d > -1 and den < -1e-9:
            sy = float(np.clip(0.5 * (u - d) / den, -0.5, 0.5))
    return (cx0 + i + sx) - x0, (cy0 + j + sy) - y0, float(best)


def model(p, u, v):
    return (p[0] + p[1] * u + p[2] * v + p[6] * u * u + p[7] * u * v,
            p[3] + p[4] * u + p[5] * v + p[6] * u * v + p[7] * v * v)


def fit_global(pts):
    """이동 벡터들에서 전역 변환(이동·회전·스케일·원근)만 뽑는다. 몸처럼 따로 움직인 점은 가중치 0."""
    p = np.zeros(8)
    if len(pts) == 0:
        return p
    u, v, fx, fy = pts.T
    zero, one = np.zeros_like(u), np.ones_like(u)
    X = np.stack([one, u, v, zero, zero, zero, u * u, u * v], 1)
    Y = np.stack([zero, zero, zero, one, u, v, u * v, v * v], 1)
    for c in (8.0, 5.0, 3.5, 2.5, 2.0, 2.0):
        mx, my = model(p, u, v)
        r = np.hypot(fx - mx, fy - my)
        wt = np.where(r < c, (1 - (r / c) ** 2) ** 2, 0.0)
        if wt.sum() < 15:
            break
        A = (X * wt[:, None]).T @ X + (Y * wt[:, None]).T @ Y + 1e-6 * np.eye(8)
        bvec = (X * wt[:, None]).T @ fx + (Y * wt[:, None]).T @ fy
        try:
            p = np.linalg.solve(A, bvec)
        except np.linalg.LinAlgError:
            break
    return p


def tone(img, valid):
    px = img[valid].astype(np.float64)
    luma = np.floor(0.114 * px[:, 0] + 0.587 * px[:, 1] + 0.299 * px[:, 2])
    pc = np.percentile(luma, [5, 50, 95, 99], method="inverted_cdf")
    return [f"{(0.114 * px[:, 0] + 0.587 * px[:, 1] + 0.299 * px[:, 2]).mean():.1f}"] + [str(int(x)) for x in pc] + \
           [f"{px[:, 2].mean():.1f}", f"{px[:, 1].mean():.1f}", f"{px[:, 0].mean():.1f}"]


def diffmap(WA, RB, valid, path, gain=8):
    """[이보토 | 최종 | 톤 변화를 뺀 잔여 차이] 3분할 이미지."""
    res = np.zeros(valid.shape, np.float32)
    for c in range(3):
        a, b = WA[..., c][valid], RB[..., c][valid].astype(np.float64)
        cnt = np.bincount(a, minlength=256).astype(np.float64)
        s = np.bincount(a, weights=b, minlength=256)
        okv = cnt > 20
        lut = np.arange(256, dtype=np.float64)
        if okv.any():
            lut = np.interp(np.arange(256), np.flatnonzero(okv), (s[okv] / cnt[okv]))
        res = np.maximum(res, np.abs(RB[..., c].astype(np.float32) - lut[WA[..., c]].astype(np.float32)))
    res[~valid] = 0
    r = np.clip(res * gain / 255.0, 0, 1)[..., None]
    g = RB.mean(-1, keepdims=True) * 0.35
    heat = np.concatenate([g * (1 - r), g * (1 - r) + 200 * r * r, g * (1 - r) + 255 * r], -1)
    gap = np.zeros((RB.shape[0], 4, 3), np.uint8)
    imwrite(path, np.hstack([WA, gap, RB, gap, np.clip(heat, 0, 255).astype(np.uint8)]))


def analyze_pair(pair, out_dir):
    key = f'{pair["set"]}_{pair["img"]}'
    evo, fin = imread(pair["evo_path"]), imread(pair["fin_path"])
    evo_xmp, fin_xmp = read_xmp(pair["evo_path"]), read_xmp(pair["fin_path"])
    if fin_xmp:
        with open(os.path.join(out_dir, "xmp", key + ".xmp"), "w", encoding="utf-8", newline="") as fh:
            fh.write(fin_xmp)
    row = dict(set=pair["set"], img=pair["img"], evo_file=pair["evo_file"], fin_file=pair["fin_file"])
    row.update(xmp_info(evo_xmp, fin_xmp, pair["evo_file"]))

    p, _ = align(evo, fin)
    WA, RB, valid = warp_to_final(evo, fin, p, 420)
    diffmap(WA, RB, valid, os.path.join(out_dir, "diffmaps", key + ".jpg"))
    w = FLOW_W
    WA, RB, valid = warp_to_final(evo, fin, p, w)
    h = RB.shape[0]
    for t, img in (("evo", WA), ("fin", RB)):
        row.update(zip([f"{t}_{k}" for k in ("L", "p5", "p50", "p95", "p99", "R", "G", "B")], tone(img, valid)))
    gA, gB = gray(WA), gray(RB)

    pts = []
    for y0 in range(0, h - 24 + 1, 24):
        for x0 in range(0, w - 24 + 1, 24):
            m = match(gA, gB, x0, y0, 24, 0, 0, 20, 30, 6)
            if m:
                pts.append(((x0 + 12 - w / 2) / w, (y0 + 12 - h / 2) / w, -m[0], -m[1]))
    g = fit_global(np.array(pts).reshape(-1, 4))

    gx, gy = w // BLOCK, h // BLOCK
    recs = []
    for by in range(gy):
        for bx in range(gx):
            x0, y0 = bx * BLOCK, by * BLOCK
            mx, my = model(g, (x0 + BLOCK / 2 - w / 2) / w, (y0 + BLOCK / 2 - h / 2) / w)
            m = match(gA, gB, x0, y0, BLOCK, round(-mx), round(-my), 9, 20, 3)
            if m:
                recs.append((bx, by, -m[0] - mx, -m[1] - my, m[2]))
    with open(os.path.join(out_dir, "flow", key + ".flow.csv"), "w", newline="") as fh:
        fh.write("bx,by,u,v,res_dx_permille,res_dy_permille,ncc\n")
        for bx, by, rx, ry, ncc in recs:
            fh.write(f"{bx},{by},{(bx * BLOCK + BLOCK / 2) / w:.4f},{(by * BLOCK + BLOCK / 2) / h:.4f},"
                     f"{rx / w * 1000:.2f},{ry / w * 1000:.2f},{ncc:.3f}\n")

    prev = (RB * 0.5 + 45).astype(np.uint8)
    moved, bands = [], [[0.0, 0.0, 0] for _ in range(3)]
    for bx, by, rx, ry, _ in recs:
        r = float(np.hypot(rx, ry))
        cx, cy = bx * BLOCK + BLOCK / 2, by * BLOCK + BLOCK / 2
        if r < 1.0:
            cv2.circle(prev, (int(cx), int(cy)), 1, (128, 128, 128), -1)
        else:
            col = (50, 225, 255) if abs(ry) < abs(rx) else (60, 80, 255) if ry > 0 else (255, 200, 60)
            cv2.arrowedLine(prev, (round(cx - rx * 2), round(cy - ry * 2)), (round(cx + rx * 2), round(cy + ry * 2)),
                            col, 1, cv2.LINE_AA, tipLength=0.35)
        if r > 1.5:
            moved.append((r, cx / w, cy / h))
            t = min(2, by * 3 // gy)
            bands[t][0] += rx
            bands[t][1] += ry
            bands[t][2] += 1
    imwrite(os.path.join(out_dir, "flow_preview", key + ".jpg"), prev)

    gg = g.copy()
    gg[[1, 2, 4, 5, 6, 7]] /= w
    nm = len(moved)
    geo = [evo.shape[1], evo.shape[0], fin.shape[1], fin.shape[0],
           f"{p[0]:.4f}", f"{p[1]:.4f}", f"{p[2]:.4f}", f"{p[3]:.4f}",
           f"{np.degrees((gg[4] - gg[2]) / 2):.3f}", f"{1 + (gg[1] + gg[5]) / 2:.4f}", f"{gg[1] - gg[5]:.4f}",
           f"{gg[6]:.4f}", f"{gg[7]:.4f}", len(pts), len(recs), nm,
           f"{100 * nm / len(recs) if recs else 0:.1f}",
           f"{max((m[0] for m in moved), default=0) / w * 1000:.1f}",
           f"{(sum(m[0] for m in moved) / nm if nm else 0) / w * 1000:.1f}",
           f"{(sum(m[1] for m in moved) / nm if nm else 0):.2f}", f"{(sum(m[2] for m in moved) / nm if nm else 0):.2f}"]
    for sdx, sdy, n in bands:
        geo += [n, f"{(sdx / n if n else 0) / w * 1000:.1f}", f"{(sdy / n if n else 0) / w * 1000:.1f}"]
    row.update(zip(GEOM_COLS, geo))
    return row


def _job(args):
    pair, out_dir = args
    try:
        return analyze_pair(pair, out_dir)
    except Exception as e:                      # 한 컷이 실패해도 나머지는 계속
        return dict(set=pair["set"], img=pair["img"], evo_file=pair["evo_file"], fin_file=pair["fin_file"],
                    acr_stage=f"ERROR: {e}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("--only", nargs="*", default=[], help="처리할 컷만 지정 (예: 2_IMG_7710)")
    ap.add_argument("--evo-key", default="이보토", help="이보토 완료본 폴더 이름에 들어가는 글자")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--csv-name", default="pairs.csv")
    a = ap.parse_args()
    for d in ("xmp", "flow", "flow_preview", "diffmaps"):
        os.makedirs(os.path.join(a.out, d), exist_ok=True)
    pairs = discover(a.root, a.evo_key)
    if a.only:
        pairs = [p for p in pairs if f'{p["set"]}_{p["img"]}' in set(a.only)]
    print(f"{len(pairs)} 쌍 처리", flush=True)
    rows = []
    with ProcessPoolExecutor(a.jobs) as ex:
        for row in ex.map(_job, [(p, a.out) for p in pairs]):
            rows.append(row)
            print(f'{row["set"]}_{row["img"]} keep={row.get("keep_sx", "")} rot={row.get("rot_deg", "")} '
                  f'moved={row.get("moved_pct", "")}% {row.get("acr_stage", "")}', flush=True)
    with open(os.path.join(a.out, a.csv_name), "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, fieldnames=COLS, restval="")
        wr.writeheader()
        wr.writerows(rows)
    print("완료:", os.path.join(a.out, a.csv_name))


if __name__ == "__main__":
    sys.exit(main())
