"""绑定副本五官清理（通用版，不写死坐标）。输入、输出都是全画布同坐标的透明 PNG。

解决动作审核里反复出现的三类素材问题：
- 闭嘴线层带一块肤色补丁：补丁边缘变形后出现虚线/色差。改为只保留暗色嘴缝，透明度由暗度决定。
- 张嘴层带一圈肤色毛边：压扁时变成模糊黄边。删除接近肤色的像素，保留 1px 软边。
- 眼白有灰色斑块（抠掉虹膜后的补洞痕迹）：按眼白自身明暗重新平滑上色；接近肤色的眼皮边保留原色。
另外把脸层闭嘴线所在区域的横向补洞条纹抹平。肤色自动取脸层中位色。

用法（项目根目录）：
    <python> .claude/skills/image-to-psd/scripts/clean_face_parts.py --src work/<角色>/rig --dst work/<角色>/rig \
        --face face.png --line mouth.png --open "mouth open.png" --eyewhite eyewhite-l.png eyewhite-r.png
任一参数可省略，只处理给出的层。--src 与 --dst 相同时会先把原图备份到 <src>/_before_clean/。
"""
import argparse
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def load(p):
    return np.array(Image.open(p).convert('RGBA')).astype(np.float32)


def save(p, a):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p)


def bbox(alpha, pad=0, shape=None):
    ys, xs = np.nonzero(alpha > 8)
    if len(xs) == 0:
        return None
    h, w = shape or alpha.shape
    return max(0, xs.min() - pad), max(0, ys.min() - pad), min(w, xs.max() + 1 + pad), min(h, ys.max() + 1 + pad)


def skin_likeness(rgb, skin, tol=70.0):
    d = np.linalg.norm(rgb - skin, axis=-1)
    return np.clip(1 - (d - tol * 0.5) / (tol * 0.5), 0, 1)


def clean_line(a, skin_lum):
    """只保留比肤色明显更暗的嘴缝，取最大连通块。"""
    lum = a[..., :3].mean(-1)
    loc = np.maximum(cv2.GaussianBlur(lum, (0, 0), 6), skin_lum * 0.9)
    dark = np.clip((loc - lum - 12) / 70.0, 0, 1) * (a[..., 3] / 255)
    bw = (dark > 0.25).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(bw)
    if n > 1:
        keep = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
        dark *= cv2.dilate(keep, np.ones((5, 5), np.uint8))
    dark = cv2.GaussianBlur(dark, (0, 0), 0.6)
    out = a.copy()
    col = np.array([70, 32, 8], np.float32)
    out[..., :3] = col * 0.6 + a[..., :3] * 0.4 * (1 - dark[..., None]) + col * 0.4 * dark[..., None]
    out[..., 3] = np.clip(dark * 1.25, 0, 1) * 255
    return out


def clean_open(a, skin):
    s = skin_likeness(a[..., :3], skin)
    out = a.copy()
    out[..., 3] *= cv2.GaussianBlur(1 - s, (0, 0), 0.8)
    return out


def clean_eyewhite(a, skin):
    rim = skin_likeness(a[..., :3], skin, 110)
    white = (a[..., 3] > 128) & (rim < 0.05)
    wm = white.astype(np.float32)
    lum = a[..., :3].mean(-1)
    sh = cv2.GaussianBlur(lum * wm, (0, 0), 9) / (cv2.GaussianBlur(wm, (0, 0), 9) + 1e-4)
    newc = np.clip(sh + 8, 0, 252)[..., None] * np.array([1.0, 0.985, 0.955], np.float32)
    out = a.copy()
    out[..., :3] = newc * (1 - rim[..., None]) + a[..., :3] * rim[..., None]
    return out


def smooth_band(face, box):
    x0, y0, x1, y1 = box
    p = face[y0:y1, x0:x1, :3]
    if p.shape[0] < 16 or p.shape[1] < 24:
        return face
    low = cv2.GaussianBlur(p, (0, 0), 5)
    t = np.linspace(0, 1, p.shape[0])[:, None, None]
    target = low[6:7] * (1 - t) + low[-7:-6] * t
    m = np.zeros(p.shape[:2], np.float32)
    m[4:-4, 10:-10] = 1
    m = cv2.GaussianBlur(m, (0, 0), 4)[..., None]
    face[y0:y1, x0:x1, :3] = p * (1 - m) + (p - low + target) * m
    return face


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--dst', required=True)
    ap.add_argument('--face', required=True, help='脸层，用于取肤色；也会抹平嘴部补洞条纹')
    ap.add_argument('--line')
    ap.add_argument('--open')
    ap.add_argument('--eyewhite', nargs='*', default=[])
    a = ap.parse_args()
    src, dst = Path(a.src), Path(a.dst)
    dst.mkdir(parents=True, exist_ok=True)
    names = [n for n in [a.face, a.line, a.open, *a.eyewhite] if n]
    if src.resolve() == dst.resolve():
        bk = src / '_before_clean'
        if not bk.exists():
            bk.mkdir()
            for n in names:
                shutil.copy(src / n, bk / n)
            print('原图已备份到', bk)
        src = bk
    face = load(src / a.face)
    opaque = face[..., 3] > 200
    skin = np.median(face[..., :3][opaque], axis=0)
    skin_lum = float(skin.mean())
    print('肤色', skin.round(0).tolist())
    if a.line:
        line = load(src / a.line)
        box = bbox(line[..., 3], 12)
        save(dst / a.line, clean_line(line, skin_lum))
        if box:
            face = smooth_band(face, box)
        print('闭嘴线：只保留嘴缝')
    save(dst / a.face, face)
    if a.open:
        save(dst / a.open, clean_open(load(src / a.open), skin))
        print('张嘴：去掉肤色毛边')
    for n in a.eyewhite:
        save(dst / n, clean_eyewhite(load(src / n), skin))
        print('眼白：去灰斑', n)


if __name__ == '__main__':
    main()
