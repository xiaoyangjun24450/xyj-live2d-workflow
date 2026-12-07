"""把 Cubism moc3 导出目录打成 dsh-Go「伙伴房间」可直接导入的角色压缩包，并按官方规则自检。

用法（项目根目录）：
    <python> .claude/skills/dshgo-companion-pack/scripts/pack_dshgo.py \
        --model-dir outputs/Live2D模型 --name 奶蛙 --slug naifu --out outputs/dshgo伙伴/naifu-dshgo.zip \
        --canvas-height 1536 --zones head:235-300,face:300-600,body:600-1121,legs:1121-1445
--zones 用画布像素纵坐标（上-下），脚本换算成 from/to = y / 画布高。不给就不写 zones（应用用默认区）。
也可用 --zones-from-psd outputs/<角色>_rig.psd 自动算（按 face/eyewhite/topwear/legwear/footwear 的实际像素范围）。
可选：--drop-motions Blink（默认丢弃，应用自己眨眼）  --mark 0.3,0.7  --framing 1.0,0
"""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from PIL import Image

ALLOWED = {'.json', '.moc3', '.png', '.jpg', '.jpeg', '.webp', '.wav', '.mp3', '.txt', '.md'}
# 表情文件名关键词 -> 应用的情绪名（应用支持：calm happy shy sad angry surprised confused smug sleepy worried）
EMO = {'smile': ['happy', 'smug'], 'happy': ['happy'], 'joy': ['happy'], 'shy': ['shy'], 'blush': ['shy'],
       'sad': ['sad', 'worried'], 'cry': ['sad'], 'angry': ['angry'], 'mad': ['angry'],
       'surprise': ['surprised'], 'shock': ['surprised'], 'sleep': ['sleepy'], 'confus': ['confused'],
       '微笑': ['happy', 'smug'], '害羞': ['shy'], '悲伤': ['sad', 'worried'], '生气': ['angry'], '惊讶': ['surprised']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model-dir', required=True)
    ap.add_argument('--name', required=True)
    ap.add_argument('--slug', required=True, help='英文文件名前缀')
    ap.add_argument('--out', required=True)
    ap.add_argument('--canvas-height', type=float)
    ap.add_argument('--zones', default='')
    ap.add_argument('--zones-from-psd', default='')
    ap.add_argument('--mark', default='')
    ap.add_argument('--framing', default='')
    ap.add_argument('--drop-motions', default='Blink')
    ap.add_argument('--author', default='')
    a = ap.parse_args()
    src = Path(a.model_dir)
    m3 = next(src.glob('*.model3.json'))
    stage = Path('work/dshgo') / a.slug
    if stage.exists():
        shutil.rmtree(stage)
    for d in ('textures', 'expressions', 'motions'):
        (stage / d).mkdir(parents=True)
    m = json.loads(m3.read_text(encoding='utf-8'))
    fr = m['FileReferences']
    slug = a.slug
    shutil.copy(src / fr['Moc'], stage / f'{slug}.moc3')
    fr['Moc'] = f'{slug}.moc3'
    fr['Textures'] = [_cp(src / t, stage / f'textures/texture_{i:02d}{Path(t).suffix}') for i, t in enumerate(fr['Textures'])]
    for key, ext in (('Physics', 'physics3.json'), ('DisplayInfo', 'cdi3.json'), ('Pose', 'pose3.json')):
        if fr.get(key):
            shutil.copy(src / fr[key], stage / f'{slug}.{ext}')
            fr[key] = f'{slug}.{ext}'
    emotions = {}
    for e in fr.get('Expressions', []):
        stem = Path(e['File']).name.split('.')[-3] if e['File'].count('.') >= 2 else Path(e['File']).stem
        fr_new = f'expressions/{stem}.exp3.json'
        shutil.copy(src / e['File'], stage / fr_new)
        e['File'] = fr_new
        key = (stem + ' ' + e.get('Name', '')).lower()
        for word, emos in EMO.items():
            if word in key:
                for emo in emos:
                    emotions.setdefault(emo, {'expression': e['Name']})
    drop = set(filter(None, a.drop_motions.split(',')))
    motions = {}
    for grp, items in fr.get('Motions', {}).items():
        if grp in drop:
            continue
        out = []
        for i, it in enumerate(items):
            nm = grp.lower() + (f'_{i}' if i else '')
            shutil.copy(src / it['File'], stage / f'motions/{nm}.motion3.json')
            out.append(dict(it, File=f'motions/{nm}.motion3.json'))
        motions[grp] = out
    fr['Motions'] = motions
    (stage / f'{slug}.model3.json').write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding='utf-8')
    char = {'schema': 1, 'model': f'{slug}.model3.json', 'name': a.name}
    if a.author:
        char['author'] = a.author
    if a.mark:
        char['mark'] = [float(v) for v in a.mark.split(',')]
    if a.framing:
        z, y = (float(v) for v in a.framing.split(','))
        char['framing'] = {'zoom': z, 'y': y}
    if a.zones_from_psd and not a.zones:
        a.zones, a.canvas_height = zones_from_psd(a.zones_from_psd)
        print('自动触摸区（画布像素）:', a.zones)
    if a.zones:
        if not a.canvas_height:
            raise SystemExit('--zones 需要 --canvas-height')
        char['zones'] = []
        for part in a.zones.split(','):
            zid, rng = part.split(':')
            top, bot = (float(v) for v in rng.split('-'))
            char['zones'].append({'id': zid, 'from': round(top / a.canvas_height, 3), 'to': round(bot / a.canvas_height, 3)})
    if emotions:
        char['emotions'] = emotions
    (stage / 'character.json').write_text(json.dumps(char, ensure_ascii=False, indent=1), encoding='utf-8')
    check(stage, fr)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in stage.rglob('*') if p.is_file())
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            zf.write(p, p.relative_to(stage).as_posix())
    moc = (stage / fr['Moc']).read_bytes()
    print(json.dumps({'zip': str(out), 'files': len(files), 'zip_MB': round(out.stat().st_size / 2**20, 1),
                      'expanded_MB': round(sum(p.stat().st_size for p in files) / 2**20, 1), 'moc_version': moc[4],
                      'moc_sha256': hashlib.sha256(moc).hexdigest(), 'emotions': emotions,
                      'zones': char.get('zones'), 'motions': list(motions)}, ensure_ascii=False, indent=1))


def zones_from_psd(path):
    """图层是全画布 PNG，psd_tools 的 bbox 是整张画布，必须按 alpha 算实际范围。
    head = 头顶 → 双眼中线；face = 双眼中线 → 脸层底；body = 脸层底 → 腿层顶；legs = 腿层顶 → 脚底。"""
    import numpy as np
    from psd_tools import PSDImage
    psd = PSDImage.open(path)
    rng = {}
    for layer in psd.descendants():
        if layer.is_group():
            continue
        im = layer.topil()
        if im is None or 'A' not in im.getbands():
            continue
        a = np.array(im.getchannel('A'))
        ys = np.nonzero(a.max(1) > 8)[0]
        if len(ys):
            top, bot = ys[0] + layer.top, ys[-1] + 1 + layer.top
            rng[layer.name.lower()] = (top, bot)
    def pick(*words):
        hits = [v for k, v in rng.items() if any(w in k for w in words)]
        return (min(h[0] for h in hits), max(h[1] for h in hits)) if hits else None
    allr = (min(v[0] for v in rng.values()), max(v[1] for v in rng.values()))
    eyes, face, legs, feet = pick('eyewhite', 'irides'), pick('face'), pick('legwear'), pick('footwear')
    top = allr[0]
    eye_mid = (eyes[0] + eyes[1]) // 2 if eyes else top + (face[1] - top) // 3
    face_bot = face[1] if face else eye_mid + 100
    leg_top = legs[0] if legs else allr[1] - (allr[1] - face_bot) // 3
    bottom = feet[1] if feet else allr[1]
    z = f'head:{top}-{eye_mid},face:{eye_mid}-{face_bot},body:{face_bot}-{leg_top},legs:{leg_top}-{bottom}'
    return z, float(psd.height)


def _cp(a, b):
    shutil.copy(a, b)
    return b.relative_to(b.parents[1]).as_posix()


def check(stage, fr):
    """按 dsh-Go 安装器规则自检；任何一条不过直接报错。"""
    files = [p for p in stage.rglob('*') if p.is_file()]
    bad = [p.name for p in files if p.suffix.lower() not in ALLOWED]
    assert not bad, f'不允许的文件类型: {bad}'
    rel = [p.relative_to(stage).as_posix() for p in files]
    assert len({r.lower() for r in rel}) == len(rel), '文件名大小写冲突'
    assert len(files) <= 4000 and sum(p.stat().st_size for p in files) <= 400 * 2**20, '超过 400MB/4000 文件'
    refs = [fr['Moc'], *fr['Textures'], *[fr[k] for k in ('Physics', 'DisplayInfo', 'Pose') if fr.get(k)],
            *[e['File'] for e in fr.get('Expressions', [])], *[x['File'] for v in fr['Motions'].values() for x in v]]
    for r in refs:
        assert (stage / r).is_file(), f'model3 引用缺失: {r}'
    for t in fr['Textures']:
        im = Image.open(stage / t)
        im.load()
        assert max(im.size) <= 8192, f'贴图超过 8192: {t}'
    moc = (stage / fr['Moc']).read_bytes()
    assert moc[:4] == b'MOC3' and 1 <= moc[4] <= 6, f'moc3 版本 {moc[4]} 不在 1–6'
    for p in files:
        if p.suffix == '.json':
            json.loads(p.read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
