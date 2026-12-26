"""이보토본·최종본 쌍에서 포즈/인물 분할로 부위별 수치를 뽑는다.

사용: python body_parts.py <pairs.csv> <원본 루트> <출력 폴더> [set_img ...]
  set_img 를 주면(예: 2_IMG_7710) 그 컷만 처리하고 확인용 오버레이를 저장한다.
"""
import csv
import math
import os
import sys
import unicodedata

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpp
from mediapipe.tasks.python import vision

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(os.path.dirname(HERE), "models")
BG, HAIR, BODY, FACE, CLOTH, OTHER = range(6)
LV = [round(0.15 + 0.05 * i, 2) for i in range(25)]  # 어깨선(0)~골반선(1) 기준 높이


def imread(path):
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def imwrite(path, img):
    cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(path)


def load_models():
    with open(os.path.join(MODELS, "pose_landmarker_heavy.task"), "rb") as f:
        pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=mpp.BaseOptions(model_asset_buffer=f.read()), min_pose_detection_confidence=0.3))
    with open(os.path.join(MODELS, "selfie_multiclass_256x256.tflite"), "rb") as f:
        seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=mpp.BaseOptions(model_asset_buffer=f.read()), output_confidence_masks=True))
    return pose, seg


def mp_image(bgr):
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))


def segment(seg, bgr, box):
    """box 영역을 잘라 분할하고, 잘라낸 해상도의 클래스 맵을 돌려준다."""
    x0, y0, x1, y1 = box
    crop = bgr[y0:y1, x0:x1]
    res = seg.segment(mp_image(crop))
    conf = np.stack([cv2.resize(m.numpy_view().astype(np.float32).squeeze(), (crop.shape[1], crop.shape[0]),
                                interpolation=cv2.INTER_LINEAR) for m in res.confidence_masks], axis=-1)
    return conf.argmax(-1).astype(np.uint8)


def run_at(mask_row, cx):
    """mask_row(bool) 에서 cx 를 포함하는(없으면 가장 가까운) 연속 구간."""
    n = len(mask_row)
    cx = int(min(max(cx, 0), n - 1))
    if not mask_row[cx]:
        idx = np.flatnonzero(mask_row)
        if len(idx) == 0:
            return None
        near = idx[np.abs(idx - cx).argmin()]
        if abs(near - cx) > 0.06 * n:
            return None
        cx = near
    l = cx
    while l > 0 and mask_row[l - 1]:
        l -= 1
    r = cx
    while r < n - 1 and mask_row[r + 1]:
        r += 1
    return l, r


def analyze(pose, seg, bgr):
    H, W = bgr.shape[:2]
    scale = 1600 / max(H, W)
    small = cv2.resize(bgr, (round(W * scale), round(H * scale)), interpolation=cv2.INTER_AREA)
    pr = pose.detect(mp_image(small))
    if not pr.pose_landmarks:
        return None
    lm = np.array([[p.x * W, p.y * H, p.visibility] for p in pr.pose_landmarks[0]])
    out = {"lm": lm, "W": W, "H": H}
    sh = lm[[11, 12]]
    hp = lm[[23, 24]]
    sm, hm = sh[:, :2].mean(0), hp[:, :2].mean(0)
    T = hm[1] - sm[1]
    shw = abs(sh[0, 0] - sh[1, 0])
    out.update(sm=sm, hm=hm, T=T, shw=shw, hip_vis=float(hp[:, 2].min()))
    if T <= 0 or shw <= 0:
        return out
    head = abs(sm[1] - lm[0, 1])
    pts = lm[[0, 7, 8, 11, 12, 13, 14, 23, 24], :2]
    x0 = int(max(0, pts[:, 0].min() - 0.45 * shw))
    x1 = int(min(W, pts[:, 0].max() + 0.45 * shw))
    y0 = int(max(0, lm[0, 1] - 1.3 * head))
    y1 = int(min(H, hm[1] + 0.55 * T))
    if x1 - x0 < 32 or y1 - y0 < 32:
        return out
    cls = segment(seg, bgr, (x0, y0, x1, y1))
    out.update(box=(x0, y0, x1, y1), cls=cls)
    cloth = (cls == CLOTH) | (cls == OTHER)
    person = cls != BG

    # 높이별 몸통(옷) 폭
    widths = {}
    for t in LV:
        y = sm[1] + t * T
        cx = sm[0] + t * (hm[0] - sm[0])
        ry = int(round(y - y0))
        if ry < 2 or ry >= cls.shape[0] - 2:
            continue
        row = cloth[ry - 2:ry + 3].sum(0) >= 3
        run = run_at(row, cx - x0)
        if run is None or run[0] <= 1 or run[1] >= cls.shape[1] - 2:
            continue
        widths[t] = (run[0] + x0, run[1] + x0 + 1, y)
    if widths:  # 팔·소품에 끊겨 비정상적으로 좁게 잡힌 줄은 버린다
        med = float(np.median([v[1] - v[0] for v in widths.values()]))
        widths = {t: v for t, v in widths.items() if 0.55 * med <= v[1] - v[0] <= 1.8 * med}
    out["widths"] = widths

    # 어깨선 바로 아래 전체 실루엣 폭(팔 포함)
    ry = int(round(sm[1] + 0.08 * T - y0))
    if 2 <= ry < cls.shape[0] - 2:
        run = run_at(person[ry], sm[0] - x0)
        if run and run[0] > 1 and run[1] < cls.shape[1] - 2:
            out["shoulder_span"] = (run[0] + x0, run[1] + x0 + 1, sm[1] + 0.08 * T)

    # 윗팔 두께 (어깨-팔꿈치 중간, 팔 축에 수직)
    arms = {}
    for name, a, b in (("A", 11, 13), ("B", 12, 14)):
        if lm[a, 2] < 0.5 or lm[b, 2] < 0.5 or not (0 <= lm[b, 1] < H):
            continue
        mid = (lm[a, :2] + lm[b, :2]) / 2
        axis = lm[b, :2] - lm[a, :2]
        L = np.linalg.norm(axis)
        if L < 10:
            continue
        nrm = np.array([-axis[1], axis[0]]) / L
        ks = np.arange(-0.6 * shw, 0.6 * shw)
        xs = np.round(mid[0] + ks * nrm[0] - x0).astype(int)
        ys = np.round(mid[1] + ks * nrm[1] - y0).astype(int)
        ok = (xs >= 0) & (xs < cls.shape[1]) & (ys >= 0) & (ys < cls.shape[0])
        prof = np.zeros(len(ks), bool)
        prof[ok] = cls[ys[ok], xs[ok]] == BODY
        run = run_at(prof, len(ks) // 2)
        if run and run[0] > 0 and run[1] < len(ks) - 1:
            arms[name] = (float(run[1] - run[0] + 1), float(mid[0]), float(mid[1]))
    out["arms"] = arms

    # 머리(머리카락+얼굴) 외곽
    headmask = (cls == HAIR) | (cls == FACE)
    headmask[int(max(0, sm[1] - y0)):] = False
    if headmask.sum() > 50:
        ys, xs = np.nonzero(headmask)
        out["head"] = (xs.min() + x0, ys.min() + y0, xs.max() + x0, ys.max() + y0)

    # 피부 톤
    for key, c in (("face", FACE), ("body", BODY)):
        m = cls == c
        if m.sum() > 200:
            px = bgr[y0:y1, x0:x1][m].astype(np.float64)
            luma = 0.114 * px[:, 0] + 0.587 * px[:, 1] + 0.299 * px[:, 2]
            out[key + "_tone"] = (luma.mean(), np.median(luma), px[:, 2].mean(), px[:, 1].mean(), px[:, 0].mean())
    return out


def load_flow(path):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rows.append((float(r["u"]), float(r["v"]), float(r["res_dx_permille"]), float(r["res_dy_permille"])))
    return np.array(rows) if rows else np.zeros((0, 4))


def flow_at(flow, W, H, x, y, rad=0.04):
    """(x,y) 주변 블록의 평균 이동(이미지 폭의 ‰)."""
    if len(flow) == 0:
        return None
    d = np.hypot(flow[:, 0] - x / W, (flow[:, 1] - y / H) * H / W)
    m = d < rad
    if m.sum() < 2:
        return None
    return float(flow[m, 2].mean()), float(flow[m, 3].mean()), int(m.sum())


def band(widths, lo, hi, fn):
    c = [(t, v[1] - v[0]) for t, v in widths.items() if lo <= t <= hi]
    return fn(c, key=lambda z: z[1]) if c else None


def f(v, nd=2):
    return "" if v is None else f"{v:.{nd}f}"


def overlay(bgr, a, path):
    img = bgr.copy()
    if "cls" in a:
        x0, y0, x1, y1 = a["box"]
        col = np.array([[0, 0, 0], [200, 120, 0], [0, 200, 255], [0, 255, 0], [255, 0, 255], [255, 255, 0]], np.uint8)[a["cls"]]
        roi = img[y0:y1, x0:x1]
        m = a["cls"] != BG
        roi[m] = (0.6 * roi[m] + 0.4 * col[m]).astype(np.uint8)
    th = max(2, img.shape[1] // 400)
    for x, y, v in a["lm"]:
        cv2.circle(img, (int(x), int(y)), th * 2, (0, 0, 255) if v > 0.5 else (120, 120, 120), -1)
    for t, (l, r, y) in a.get("widths", {}).items():
        cv2.line(img, (int(l), int(y)), (int(r), int(y)), (255, 255, 255), th)
    if "shoulder_span" in a:
        l, r, y = a["shoulder_span"]
        cv2.line(img, (int(l), int(y)), (int(r), int(y)), (0, 255, 255), th)
    s = 900 / img.shape[0]
    imwrite(path, cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA))


COLS = ["set", "img", "pose_ok", "hip_visible", "scale_evo_to_fin",
        "torso_len_ratio", "shoulder_lm_ratio", "shoulder_span_ratio",
        "bust_ratio", "waist_ratio", "hip_ratio", "waist_t_evo", "waist_t_fin",
        "arm_ratio_mean", "head_w_ratio", "head_h_ratio",
        "waist_over_shoulder_evo", "waist_over_shoulder_fin", "waist_over_hip_evo", "waist_over_hip_fin",
        "flow_waist_dw", "flow_waist_pct", "flow_hip_dw", "flow_hip_pct", "flow_bust_dw", "flow_bust_pct",
        "flow_shoulderL_dx", "flow_shoulderL_dy", "flow_shoulderR_dx", "flow_shoulderR_dy",
        "flow_trapL_dy", "flow_trapR_dy", "flow_headtop_dy", "flow_nose_dx", "flow_nose_dy",
        "evo_face_L", "fin_face_L", "evo_face_R", "evo_face_G", "evo_face_B", "fin_face_R", "fin_face_G", "fin_face_B",
        "evo_body_L", "fin_body_L", "evo_body_R", "evo_body_G", "evo_body_B", "fin_body_R", "fin_body_G", "fin_body_B",
        "face_frac_of_frame"] + [f"lv{t:.2f}" for t in LV]


def main():
    pairs_csv, root, out_dir = sys.argv[1:4]
    only = set(sys.argv[4:])
    os.makedirs(out_dir, exist_ok=True)
    pose, seg = load_models()
    with open(pairs_csv, newline="", encoding="utf-8-sig") as fh:
        pairs = list(csv.DictReader(fh))
    dirs = {}
    for s in sorted({p["set"] for p in pairs}):
        subs = [d for d in os.listdir(os.path.join(root, s)) if os.path.isdir(os.path.join(root, s, d))]
        # macOS 는 한글 폴더명을 풀어쓴 형태(NFD)로 줄 수 있어 합친 뒤 비교한다
        dirs[s] = (next(d for d in subs if "이보토" in unicodedata.normalize("NFC", d)),
                   next(d for d in subs if unicodedata.normalize("NFC", d).rstrip("_").isdigit()))
    rows = []
    for p in pairs:
        key = f'{p["set"]}_{p["img"]}'
        if only and key not in only:
            continue
        evo = imread(os.path.join(root, p["set"], dirs[p["set"]][0], p["evo_file"]))
        fin = imread(os.path.join(root, p["set"], dirs[p["set"]][1], p["fin_file"]))
        a, b = analyze(pose, seg, evo), analyze(pose, seg, fin)
        row = dict.fromkeys(COLS, "")
        row.update(set=p["set"], img=p["img"], pose_ok=int(bool(a and b and "cls" in a and "cls" in b)))
        k = fin.shape[1] / (float(p["keep_sx"]) * evo.shape[1]) * float(p["scale_adj"])
        row["scale_evo_to_fin"] = f(k, 4)
        if only:
            if a: overlay(evo, a, os.path.join(out_dir, key + "_evo.jpg"))
            if b: overlay(fin, b, os.path.join(out_dir, key + "_fin.jpg"))
        if row["pose_ok"]:
            row["hip_visible"] = f(min(a["hip_vis"], b["hip_vis"]))
            row["torso_len_ratio"] = f(b["T"] / (a["T"] * k), 4)
            row["shoulder_lm_ratio"] = f(b["shw"] / (a["shw"] * k), 4)
            if "shoulder_span" in a and "shoulder_span" in b:
                row["shoulder_span_ratio"] = f((b["shoulder_span"][1] - b["shoulder_span"][0]) / ((a["shoulder_span"][1] - a["shoulder_span"][0]) * k), 4)
            flow = load_flow(os.path.join(os.path.dirname(pairs_csv), "flow", key + ".flow.csv"))
            W, H = b["W"], b["H"]
            sel = {}
            common = {t: (a["widths"][t][1] - a["widths"][t][0], b["widths"][t][1] - b["widths"][t][0])
                      for t in a["widths"] if t in b["widths"]}
            for t, (wa, wb) in common.items():
                row[f"lv{t:.2f}"] = f(wb / (wa * k), 4)
            for name, lo, hi, fn in (("bust", 0.15, 0.45, max), ("waist", 0.45, 0.95, min), ("hip", 0.95, 1.35, max)):
                # 같은 높이(t)끼리 비교한 비율의 중앙값
                rs = [wb / (wa * k) for t, (wa, wb) in common.items() if lo <= t <= hi]
                ea = band({t: a["widths"][t] for t in common}, lo, hi, fn)
                eb = (ea[0], common[ea[0]][1]) if ea else None
                sel[name] = (ea, eb)
                if len(rs) >= 2:
                    row[name + "_ratio"] = f(float(np.median(rs)), 4)
                if eb:
                    l, r, y = b["widths"][eb[0]]
                    fl, fr = flow_at(flow, W, H, l, y), flow_at(flow, W, H, r, y)
                    if fl and fr:
                        dw = fr[0] - fl[0]
                        row[f"flow_{name}_dw"] = f(dw)
                        row[f"flow_{name}_pct"] = f(100 * dw * W / 1000 / (r - l))
            if sel["waist"][0] and sel["waist"][1]:
                row["waist_t_evo"], row["waist_t_fin"] = f(sel["waist"][0][0]), f(sel["waist"][1][0])
            for tag, d in (("evo", a), ("fin", b)):
                i = 0 if tag == "evo" else 1
                if sel["waist"][i] and "shoulder_span" in d:
                    row[f"waist_over_shoulder_{tag}"] = f(sel["waist"][i][1] / (d["shoulder_span"][1] - d["shoulder_span"][0]), 4)
                if sel["waist"][i] and sel["hip"][i]:
                    row[f"waist_over_hip_{tag}"] = f(sel["waist"][i][1] / sel["hip"][i][1], 4)
            ar = [b["arms"][n][0] / (a["arms"][n][0] * k) for n in ("A", "B") if n in a["arms"] and n in b["arms"]]
            if ar:
                row["arm_ratio_mean"] = f(sum(ar) / len(ar), 4)
            if "head" in a and "head" in b:
                row["head_w_ratio"] = f((b["head"][2] - b["head"][0]) / ((a["head"][2] - a["head"][0]) * k), 4)
                row["head_h_ratio"] = f((b["head"][3] - b["head"][1]) / ((a["head"][3] - a["head"][1]) * k), 4)
                row["face_frac_of_frame"] = f((b["head"][2] - b["head"][0]) / W, 3)
                v = flow_at(flow, W, H, (b["head"][0] + b["head"][2]) / 2, b["head"][1])
                if v: row["flow_headtop_dy"] = f(v[1])
            lmk = b["lm"]
            order = sorted((11, 12), key=lambda i: lmk[i, 0])
            ears = sorted((7, 8), key=lambda i: lmk[i, 0])
            for side, si, ei in (("L", order[0], ears[0]), ("R", order[1], ears[1])):
                v = flow_at(flow, W, H, lmk[si, 0], lmk[si, 1])
                if v: row[f"flow_shoulder{side}_dx"], row[f"flow_shoulder{side}_dy"] = f(v[0]), f(v[1])
                v = flow_at(flow, W, H, (lmk[si, 0] + lmk[ei, 0]) / 2, (lmk[si, 1] * 0.7 + lmk[ei, 1] * 0.3))
                if v: row[f"flow_trap{side}_dy"] = f(v[1])
            v = flow_at(flow, W, H, lmk[0, 0], lmk[0, 1])
            if v: row["flow_nose_dx"], row["flow_nose_dy"] = f(v[0]), f(v[1])
            for tag, d in (("evo", a), ("fin", b)):
                for part in ("face", "body"):
                    if part + "_tone" in d:
                        t = d[part + "_tone"]
                        row[f"{tag}_{part}_L"] = f(t[1], 1)
                        row[f"{tag}_{part}_R"], row[f"{tag}_{part}_G"], row[f"{tag}_{part}_B"] = f(t[2], 1), f(t[3], 1), f(t[4], 1)
        rows.append(row)
        print(key, "ok" if row["pose_ok"] else "POSE FAIL", "waist", row["waist_ratio"], "flow%", row["flow_waist_pct"], "hip", row["hip_ratio"], flush=True)
    name = "parts_test.csv" if only else "parts.csv"
    with open(os.path.join(out_dir, name), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
