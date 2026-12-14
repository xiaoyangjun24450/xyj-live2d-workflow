"""把同一套表演曲线写成 Cubism 动作和 dsh-Go 伙伴包。"""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

from rig import HEIGHT
from settings import ACTION_IDS, DSH_GO, EMOTION_IDS, NAME, SLUG, ZONES

OUTPUT = Path(__file__).resolve().parents[1] / 'output'
ACTION_NAMES = {
    'nod': '点头', 'nodSmall': '轻点头', 'shake': '摇头', 'tilt': '歪头',
    'tiltLeft': '向左歪头', 'lookUp': '抬头看', 'recoil': '后缩', 'duck': '捧腹大笑',
    'sway': '左右摇摆', 'stretch': '伸懒腰', 'yawn': '打哈欠', 'wave': '下蹲比心',
}
EMOTION_NAMES = {
    'calm': '平静', 'happy': '开心', 'shy': '害羞', 'sad': '伤心', 'angry': '生气',
    'surprised': '惊讶', 'confused': '困惑', 'smug': '得意', 'sleepy': '困倦', 'worried': '担心',
}

# 这里的时间是动作进度，数值是相对中立姿态的增量。头先动，身子稍晚跟随。
ACTION_LIBRARY = {
    'nod': {'ms': 1100, 'tracks': {
        'ParamAngleY': [[0, 0], [.12, 3], [.38, -22], [.76, 3], [1, 0]],
        'ParamBodyAngleY': [[0, 0], [.18, 0], [.46, -4], [.86, 0], [1, 0]],
    }},
    'nodSmall': {'ms': 700, 'tracks': {
        'ParamAngleY': [[0, 0], [.38, -10], [.82, 1], [1, 0]],
    }},
    'shake': {'ms': 1400, 'tracks': {
        'ParamAngleX': [[0, 0], [.16, 22], [.39, -24], [.62, 18], [.84, -9], [1, 0]],
        'ParamEyeBallX': [[0, 0], [.14, -.32], [.36, .38], [.58, -.27], [.8, .18], [1, 0]],
    }},
    'tilt': {'ms': 1600, 'tracks': {
        'ParamAngleZ': [[0, 0], [.26, 22], [.56, 17], [.69, 18], [1, 0]],
        'ParamBodyAngleZ': [[0, 0], [.35, 3], [.74, 2], [1, 0]],
    }},
    'tiltLeft': {'ms': 1600, 'tracks': {
        'ParamAngleZ': [[0, 0], [.26, -22], [.56, -17], [.69, -18], [1, 0]],
        'ParamBodyAngleZ': [[0, 0], [.35, -3], [.74, -2], [1, 0]],
    }},
    'lookUp': {'ms': 1700, 'tracks': {
        'ParamEyeBallY': [[0, 0], [.16, .75], [.49, .44], [.72, .52], [1, 0]],
        'ParamAngleY': [[0, 0], [.35, 21], [.66, 18], [1, 0]],
    }},
    'recoil': {'ms': 900, 'tracks': {
        'ParamAngleY': [[0, 0], [.20, 17], [.55, -4], [1, 0]],
        'ParamBodyAngleX': [[0, 0], [.25, -6], [.66, 1.5], [1, 0]],
        'ParamBodyAngleY': [[0, 0], [.22, -6], [.64, 1], [1, 0]],
    }},
    # 先吸气收腹，随后每次张嘴带动胸口轻颤。胸口略晚于下巴回落。
    'duck': {'ms': 4000, 'tracks': {
        'ParamLaugh': [[0, 0], [.10, .16], [.26, 1], [.33, .73], [.383, .97],
                       [.449, .75], [.50, 1], [.573, .74], [.638, .94], [.73, .78],
                       [.82, .66], [.96, .06], [1, 0]],
        'ParamBodyAngleY': [[0, 0], [.105, -3], [.275, 2.6], [.345, -1.9],
                            [.40, 2.4], [.46, -1.4], [.52, 2.7], [.59, -1.3],
                            [.66, 1.9], [.77, -1.5], [.93, .7], [1, 0]],
        'ParamBreath': [[0, 0], [.19, .94], [.32, .31], [.396, .68], [.45, .23],
                        [.53, .64], [.60, .16], [.674, .50], [.83, .05], [1, 0]],
    }},
    'sway': {'ms': 2800, 'tracks': {
        'ParamBodyAngleZ': [[0, 0], [.22, 8], [.62, -8], [.89, 1.5], [1, 0]],
        'ParamAngleZ': [[0, 0], [.29, -9], [.69, 9], [1, 0]],
    }},
    'stretch': {'ms': 2300, 'tracks': {
        'ParamBodyAngleY': [[0, 0], [.14, -3], [.47, 10], [.72, 8], [.91, -1], [1, 0]],
        'ParamAngleY': [[0, 0], [.10, -7], [.39, 19], [.66, 17], [.89, -3], [1, 0]],
        'ParamEyeSmile': [[0, 0], [.46, .54], [.68, .6], [1, 0]],
    }},
    'yawn': {'ms': 3000, 'tracks': {
        'ParamMouthForm': [[0, 0], [.28, -.38], [.67, -.38], [1, 0]],
        'ParamMouthOpenY': [[0, 0], [.12, .08], [.39, 1], [.60, .93], [.81, 0], [1, 0]],
        'ParamEyeLOpen': [[0, 0], [.32, -.94], [.64, -.98], [.87, -.30], [1, 0]],
        'ParamEyeROpen': [[0, 0], [.33, -.94], [.64, -.98], [.88, -.30], [1, 0]],
        'ParamAngleY': [[0, 0], [.12, -5], [.43, 21], [.60, 19], [.86, -5], [1, 0]],
    }},
    # 给指尖合拢多留一点时间，定格时只轻轻起伏。
    'wave': {'ms': 4400, 'tracks': {
        'ParamHeart': [[0, 0], [.34, 1], [.44, .988], [.5, 1], [.68, 1], [1, 0]],
    }},
}

# 分别控制眼睑、嘴角和红晕，表情之间可直接过渡。左右以画面为准。
EMOTION_LIBRARY = {
    'calm': {'ParamBlush': 0},
    'happy': {'ParamEyeSmile': 1, 'ParamMouthForm': 1, 'ParamMouthOpenY': .34, 'ParamBlush': .4},
    'shy': {'ParamBlush': 1, 'ParamMouthForm': .54, 'ParamEyeSmile': .28,
            'ParamEyeBallX': .55, 'ParamEyeBallY': -.45},
    'sad': {'ParamMouthForm': -1, 'ParamBrowLAngle': 1, 'ParamBrowRAngle': 1,
            'ParamBrowLY': -.46, 'ParamBrowRY': -.46, 'ParamEyeBallY': -.48},
    'angry': {'ParamMouthForm': -.87, 'ParamBrowLAngle': -1, 'ParamBrowRAngle': -1,
              'ParamBrowLY': -.34, 'ParamBrowRY': -.34, 'ParamBlush': .28},
    'surprised': {'ParamBrowLY': 1, 'ParamBrowRY': 1, 'ParamMouthOpenY': .48, 'ParamMouthForm': -.32},
    'confused': {'ParamBrowLY': .95, 'ParamBrowRY': -.64, 'ParamBrowRAngle': -.7,
                 'ParamMouthForm': -.42, 'ParamEyeBallX': .5, 'ParamEyeBallY': .32},
    'smug': {'ParamBrowLY': -.56, 'ParamBrowRY': .52, 'ParamMouthForm': 1,
             'ParamEyeBallX': -.62, 'ParamEyeBallY': .2},
    'sleepy': {'ParamBrowLY': -1, 'ParamBrowRY': -1, 'ParamEyeBallY': -.24,
               'ParamMouthOpenY': .13, 'ParamMouthForm': -.18},
    'worried': {'ParamBrowLAngle': .91, 'ParamBrowRAngle': .91, 'ParamMouthForm': -.8,
                'ParamMouthOpenY': .17, 'ParamEyeBallX': -.58, 'ParamEyeBallY': .36},
}
# 配置有误时先列出无法识别的项，避免生成与需求不符的动作集。
for label, selected, library in [('动作', ACTION_IDS, ACTION_LIBRARY), ('情绪', EMOTION_IDS, EMOTION_LIBRARY)]:
    unknown = set(selected) - set(library)
    if unknown:
        raise SystemExit(f'未定义的{label} {sorted(unknown)}，请核对 settings.py，或先在 motions.py 添加曲线和名称。')

# 预览、时间线、运行文件和伙伴包都使用这一份选择，空列表表示本次不制作。
ACTIONS = {key: ACTION_LIBRARY[key] for key in ACTION_IDS}
EMOTIONS = {key: EMOTION_LIBRARY[key] for key in EMOTION_IDS}
REST = {'ParamEyeLOpen': 1, 'ParamEyeROpen': 1}


def pose(action_id, t):
    """按舞台的缓入缓出规则，将动作进度转换成可送给模型的绝对参数。"""
    values = {}
    for name, keys in ACTIONS[action_id]['tracks'].items():
        for (start, a), (end, b) in zip(keys, keys[1:]):
            if t <= end:
                u = (t - start) / (end - start)
                values[name] = REST.get(name, 0) + a + (b - a) * u * u * (3 - 2 * u)
                break
    return values


def motion_file(action):
    duration = action['ms'] / 1000
    curves = []
    count = 0
    for name, keys in action['tracks'].items():
        rest = REST.get(name, 0)
        segments = [0, rest]
        for (start, a), (end, b) in zip(keys, keys[1:]):
            # Cubism 中 1 表示三次贝塞尔段。控制点放在三等分处，与舞台缓动一致。
            left = start * duration
            right = end * duration
            step = (right - left) / 3
            segments.extend([1, round(left + step, 6), rest + a, round(right - step, 6),
                             rest + b, round(right, 6), rest + b])
            count += 1
        curves.append({'Target': 'Parameter', 'Id': name, 'Segments': segments})
    meta = {'Duration': duration, 'Fps': 30, 'Loop': False, 'AreBeziersRestricted': True,
            'CurveCount': len(curves), 'TotalSegmentCount': count, 'TotalPointCount': len(curves) + count * 3,
            'UserDataCount': 0, 'TotalUserDataSize': 0}
    return {'Version': 3, 'Meta': meta, 'Curves': curves, 'UserData': []}


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def package():
    root = OUTPUT / 'Live2D'
    model_path = root / f'{SLUG}.model3.json'
    model = json.loads(model_path.read_text(encoding='utf-8'))
    refs = model['FileReferences']
    # 声明眨眼和口型通道，外部播放器可以自动找到它们。
    model['Groups'] = [
        {'Target': 'Parameter', 'Name': 'EyeBlink', 'Ids': ['ParamEyeLOpen', 'ParamEyeROpen']},
        {'Target': 'Parameter', 'Name': 'LipSync', 'Ids': ['ParamMouthOpenY']},
    ]
    refs['Motions'] = {}
    refs['Expressions'] = []
    if ACTIONS:
        (root / 'motions').mkdir(exist_ok=True)
    if EMOTIONS:
        (root / 'expressions').mkdir(exist_ok=True)
    for key, action in ACTIONS.items():
        path = f'motions/{key}.motion3.json'
        save(root / path, motion_file(action))
        refs['Motions'][ACTION_NAMES[key]] = [{'File': path, 'FadeInTime': .12, 'FadeOutTime': .15}]
    emotions = {}
    for key, values in EMOTIONS.items():
        name = EMOTION_NAMES[key]
        path = f'expressions/{key}.exp3.json'
        params = [{'Id': k, 'Value': v, 'Blend': 'Add'} for k, v in values.items()]
        save(root / path, {'Type': 'Live2D Expression', 'FadeInTime': .25, 'FadeOutTime': .4, 'Parameters': params})
        refs['Expressions'].append({'Name': name, 'File': path})
        # 舞台浅合并默认情绪，清空内置脸部增量和视线，避免与表情文件重复相加。
        emotions[key] = {'expression': name, 'face': {}, 'gaze': None}
    save(model_path, model)
    if not DSH_GO:
        return

    # 触摸区以默认姿态为准，将画布纵坐标换成模型高度的比例。
    zones = []
    for part, top, bottom in ZONES:
        zones.append({'id': part, 'from': round(top / HEIGHT, 5), 'to': round(bottom / HEIGHT, 5)})
    character = {'schema': 1, 'name': NAME, 'model': model_path.name,
                 'zones': zones, 'emotions': emotions, 'actions': ACTIONS}

    # 只收录模型引用的资源，避免把源工程和本地运行库带进角色包。
    files = [refs['Moc'], *refs['Textures']]
    for key in ('Physics', 'DisplayInfo', 'Pose', 'UserData'):
        if refs.get(key):
            files.append(refs[key])
    for group in refs['Motions'].values():
        files.append(group[0]['File'])
    for item in refs['Expressions']:
        files.append(item['File'])
    archive = OUTPUT / f'{NAME}-dshGo.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
        bundle.writestr('character.json', json.dumps(character, ensure_ascii=False, indent=2))
        bundle.write(model_path, character['model'])
        for file in files:
            bundle.write(root / file, file)
    verify(archive)
    print(f'{archive.name} 已检查 {len(ACTIONS)} 个动作和 {len(EMOTIONS)} 种情绪')
    return archive


def verify(path):
    """重读成品，核对触发映射、模型引用、参数名与贴图。"""
    with ZipFile(path) as bundle:
        assert bundle.testzip() is None
        names = bundle.namelist()
        assert len(set(name.lower() for name in names)) == len(names) <= 4000
        assert sum(item.file_size for item in bundle.infolist()) <= 400 * 2**20
        for name in names:
            assert '..' not in name and '\\' not in name and not name.startswith(('/', 'runtime/'))
            assert Path(name).suffix in {'.json', '.moc3', '.png', '.jpg', '.jpeg', '.webp'}
            if name.endswith('.json'):
                json.loads(bundle.read(name))
        char = json.loads(bundle.read('character.json'))
        refs = json.loads(bundle.read(char['model']))['FileReferences']
        assert char['name'] == NAME and char['model'] == f'{SLUG}.model3.json'
        assert char['actions'] == ACTIONS and set(refs['Motions']) == {ACTION_NAMES[key] for key in ACTIONS}
        assert set(char['emotions']) == set(EMOTIONS)
        for key in ('Physics', 'DisplayInfo', 'Pose', 'UserData'):
            if refs.get(key):
                assert refs[key] in names
        moc = bundle.read(refs['Moc'])
        assert moc[:4] == b'MOC3' and 1 <= moc[4] <= 6
        for tex in refs['Textures']:
            assert bundle.getinfo(tex).file_size <= 32 * 2**20
            with Image.open(bundle.open(tex)) as image:
                image.load()
                assert max(image.size) <= 8192
        for key, action in ACTIONS.items():
            file = refs['Motions'][ACTION_NAMES[key]][0]['File']
            assert json.loads(bundle.read(file)) == motion_file(action)
            for param in action['tracks']:
                assert param.encode() + b'\0' in moc, param
        expressions = {item['Name']: item['File'] for item in refs['Expressions']}
        assert set(expressions) == {EMOTION_NAMES[key] for key in EMOTIONS}
        for key, values in EMOTIONS.items():
            name = char['emotions'][key]['expression']
            params = json.loads(bundle.read(expressions[name]))['Parameters']
            assert {p['Id']: p['Value'] for p in params} == values
            for param in values:
                assert param.encode() + b'\0' in moc, param


if __name__ == '__main__':
    package()
