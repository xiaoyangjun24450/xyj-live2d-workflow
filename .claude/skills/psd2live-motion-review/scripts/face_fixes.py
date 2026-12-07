"""眼口标准修复（PSD2Live 3.9 已验证）。可重复运行：已经修好的部分不会重复叠加。

做三件事，全部基于名称自动找网格，不写死对象 ID：
1. 眨眼：眼白不再被程序压扁；EyeOpen 在 0.55→0.43 之间快速切到闭眼图（透明度交叉淡入）。
2. 嘴：闭嘴线随张嘴淡出，张嘴图在 0 时隐藏、微张时淡入。
3. 小开口嘴型：0.05/0.25/0.5 的形状改为“完全张嘴形状按比例压扁”，避免嘴角撕裂。

用法（项目根目录）：
    <python> .claude/skills/psd2live-motion-review/scripts/face_fixes.py            # 应用并出两张小检查图
    <python> .claude/skills/psd2live-motion-review/scripts/face_fixes.py --dry      # 只打印会改什么
    可选：--skip blink,mouth,shape  --line <闭嘴网格名> --open <张嘴网格名>  --size 900
需要先有闭眼图层（名称含 "eye close"）和张嘴图层（含 "mouth open"）。没有就跳过对应步骤并说明。
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_workflow import connect, objects, render_poses  # noqa: E402

BLINK = ((0, 1), (0.06, 1), (0.3, 1), (0.43333334, 1), (0.55, 0), (1, 0))  # EyeOpen -> 闭眼图透明度；0.433 是 eye 模块自带关键帧，切换带只留 0.43–0.55
LINE = ((0, 1), (0.05, 0.3), (0.25, 0), (1, 0))                  # MouthOpenY -> 闭嘴线透明度
OPEN = ((0, 0), (0.05, 0.7), (0.25, 1), (0.5, 1), (1, 1))         # MouthOpenY -> 张嘴图透明度
SHAPE = ((0.05, 0.92, 0.08), (0.25, 0.96, 0.32), (0.5, 0.98, 0.6))  # (开口, 横向, 纵向) 相对完全张嘴
EPS = 0.0005  # author_axis 零位移不会新增关键帧，必须给极小位移


def f32(v):
    return float(np.float32(v))


def inspect(c, mesh):
    return c.call('workspace_inspect', {'target': 'mesh:' + mesh})[0]


def combos(axes, skip):
    """除 skip 以外所有几何轴的取值组合；set/paste/rig_deform 的 key 必须写全这些轴。"""
    other = {k: v for k, v in axes.items() if k != skip}
    names = list(other)
    for vals in itertools.product(*[other[n] for n in names]):
        yield dict(zip(names, vals))


def chunks(seq, n=100):
    seq = list(seq)
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def has_key(values, v):
    return any(abs(x - v) < 1e-4 for x in values)


def ensure_keys(c, mesh, param, wanted, dry, log):
    """给网格在 param 上补齐关键帧（seed 只能在已有关键帧取值，不能新增）。"""
    d = inspect(c, mesh)
    have = d['axes'].get(param, [])
    missing = [v for v in wanted if not has_key(have, v)]
    if not missing:
        return d
    shapes = [{'target': 'mesh:' + mesh, 'value': v, 'key': k,
               'operations': [{'type': 'translate', 'delta': [0, EPS]}]}
              for v in missing for k in combos(d['axes'], param)]
    log.append(f'{mesh}: 在 {param} 新增关键帧 {missing}（{len(shapes)} 个形状）')
    if not dry:  # 同一网格、同一组合的多个新值放进一次 author_axis 会报 deltas size mismatch：按值分批
        for v in missing:
            for part in chunks([s for s in shapes if s['value'] == v], 60):
                c.edit('author_axis', parameter={'id': param}, summary='face_fixes keys', shapes=part)
    return inspect(c, mesh)


def set_opacity(c, mesh, param, table, dry, log):
    """透明度轨道：在每个几何组合上逐个 set，最稳（multi_key 只能写到轨道已有的关键帧上）。"""
    d = ensure_keys(c, mesh, param, [v for v, _ in table], dry, log)
    if dry:
        log.append(f'{mesh}: 透明度 {table}')
        return
    changes = [{'op': 'set', 'target': 'mesh:' + mesh, 'key': dict(k, **{param: v}), 'channels': {'opacity': o}}
               for v, o in table for k in combos(d['axes'], param)]
    for part in chunks(changes):
        c.edit('keyform_apply', changes=part)
    log.append(f'{mesh}: 透明度 {table}（{len(changes)} 个关键形）')


def find(meshes, *words, exclude=()):
    for m in meshes:
        n = (m.get('name') or '').lower()
        if all(w in n for w in words) and not any(x in n for x in exclude):
            return m
    return None


def eye_param(c, mesh):
    for p in inspect(c, mesh)['axes']:
        if p.startswith('ParamEye') and p.endswith('Open'):
            return p
    return None


def layer_bounds(c):
    d = c.call('workspace_inspect', {'scope': 'layers', 'limit': 64})[0]
    return {x['name']: x['bounds'] for x in d['items']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--skip', default='')
    ap.add_argument('--line')
    ap.add_argument('--open')
    ap.add_argument('--size', type=int, default=900)
    a = ap.parse_args()
    skip = set(filter(None, a.skip.split(',')))
    log = []
    with connect() as c:
        meshes = [dict(o, id=o['target'][5:]) for o in objects(c) if o['target'].startswith('mesh:')]
        bounds = layer_bounds(c)
        # ---- 1. 眨眼 ----
        if 'blink' not in skip:
            for side in ('l', 'r'):
                close = find(meshes, 'eye close', f'-{side}') or find(meshes, 'eye close', f' {side}')
                white = find(meshes, 'eyewhite', f'-{side}') or find(meshes, 'eyewhite', f' {side}')
                if not close or not white:
                    log.append(f'眨眼({side})：缺少闭眼图或眼白网格，跳过')
                    continue
                p = eye_param(c, white['id']) or ('ParamEyeLOpen' if side == 'l' else 'ParamEyeROpen')
                log.append(f"{white['id']}: 取消程序压扁（reset all_keys）")
                if not a.dry:
                    c.edit('keyform_apply', changes=[{'op': 'reset', 'target': 'mesh:' + white['id'], 'all_keys': True}])
                set_opacity(c, close['id'], p, BLINK, a.dry, log)
        # ---- 2/3. 嘴 ----
        open_m = find(meshes, a.open.lower()) if a.open else find(meshes, 'mouth open')
        line_m = find(meshes, a.line.lower()) if a.line else find(meshes, 'mouth', exclude=('open',))
        if open_m and 'mouth' not in skip:
            set_opacity(c, open_m['id'], 'ParamMouthOpenY', OPEN, a.dry, log)
            if line_m:
                set_opacity(c, line_m['id'], 'ParamMouthOpenY', LINE, a.dry, log)
        if open_m and 'shape' not in skip:
            d = ensure_keys(c, open_m['id'], 'ParamMouthOpenY', [s[0] for s in SHAPE], a.dry, log)
            ob = bounds.get(open_m.get('name'))
            lb = bounds.get(line_m.get('name')) if line_m else None
            py = 0.38
            if ob and lb:  # 压扁的中心对准闭嘴线
                py = round(min(0.9, max(0.1, ((lb[1] + lb[3]) / 2 - ob[1]) / (ob[3] - ob[1]))), 3)
            ks = list(combos(d['axes'], 'ParamMouthOpenY'))
            paste = [{'op': 'paste', 'target': 'mesh:' + open_m['id'], 'from': dict(k, ParamMouthOpenY=1), 'key': dict(k, ParamMouthOpenY=o)}
                     for o, _, _ in SHAPE for k in ks]
            scale = [{'target': 'mesh:' + open_m['id'], 'key': dict(k, ParamMouthOpenY=o),
                      'operations': [{'type': 'scale', 'factors': [sx, sy], 'pivot': [0.5, py]}]}
                     for o, sx, sy in SHAPE for k in ks]
            log.append(f"{open_m['id']}: 小开口嘴型改为完全张嘴按比例压扁，中心 y={py}（{len(paste)} 个关键形）")
            if not a.dry:  # paste 先回到完全张嘴形状，所以重复运行不会越压越扁
                for part in chunks(paste):
                    c.edit('keyform_apply', changes=part)
                for part in chunks(scale):
                    c.edit('rig_deform', changes=part)
        elif not open_m:
            log.append('嘴：没有找到张嘴网格（名称含 mouth open），跳过')
        print('\n'.join(log))
        if a.dry:
            return
        # ---- 小检查图：眼睛开合 6 帧 + 张嘴 6 帧 ----
        face = [bounds[n] for n in bounds if any(w in n for w in ('eyewhite', 'mouth', 'eye close'))]
        if face:
            l, t = min(b[0] for b in face) - 40, min(b[1] for b in face) - 40
            r, b = max(b[2] for b in face) + 40, max(b[3] for b in face) + 40
            vp = {'mode': 'canvas_rect', 'left': l, 'top': t, 'width': r - l, 'height': b - t}
            eyes = [p for p in ('ParamEyeLOpen', 'ParamEyeROpen')]
            render_poses(c, [{e: v for e in eyes} for v in (1, 0.75, 0.5, 0.35, 0.2, 0)], 'face_eyes', vp, a.size)
            render_poses(c, [{'ParamMouthOpenY': v} for v in (0, 0.05, 0.15, 0.3, 0.6, 1)], 'face_mouth', vp, a.size)
            print('检查图：work/motion-review/face_eyes-0.png、face_mouth-0.png')


if __name__ == '__main__':
    main()
