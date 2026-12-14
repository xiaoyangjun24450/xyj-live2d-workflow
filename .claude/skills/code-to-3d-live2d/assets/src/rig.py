"""把可计算的轮廓转换成 Live2D 的变形器、三角网格和关键形。"""
import itertools
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
WIDTH, HEIGHT = 1024, 1536
RANGES = {}
for axis in 'XYZ':
    RANGES['Angle'+axis] = [-30, 0, 30]
    RANGES['BodyAngle'+axis] = [-10, 0, 10]
for name in ['MouthForm', 'EyeBallX', 'EyeBallY', 'BrowLY', 'BrowRY', 'BrowLAngle', 'BrowRAngle']:
    RANGES[name] = [-1, 0, 1]
for name in ['EyeLOpen', 'EyeROpen', 'Breath', 'MouthOpenY', 'EyeSmile', 'Blush', 'Laugh', 'Heart']:
    RANGES[name] = [0, 1 if name.endswith('Open') else 0, 1]
REST = {name: values[1] for name, values in RANGES.items()}


def points(x, y):
    return np.stack([x, y], axis=-1).round(4).ravel().tolist()


def triangles(cols, rows):
    result = []
    for row in range(rows):
        for col in range(cols):
            a = row*(cols+1)+col
            b = a+cols+1
            result.extend([a, a+1, b, b, a+1, b+1])
    return result


def place_tiles(images, width, height):
    # 记录每一列被占到的高度，优先填入上一排大部件留下的凹槽。
    skyline = np.zeros(width, dtype=int)
    boxes = {}
    for image in images:
        w, h = image.width + 12, image.height + 12
        best = None
        starts = [0] + (np.flatnonzero(np.diff(skyline) < 0) + 1).tolist()
        for x in starts:
            if x + w > width:
                continue
            y = int(skyline[x:x+w].max())
            if y + h <= height and (best is None or y < best[0]):
                best = (y, x)
        if best is None:
            return None
        y, x = best
        boxes[id(image)] = (x + 6, y + 6)
        skyline[x:x+w] = y + h
    return boxes


def pack_atlas(images):
    # 同一对象只排一次，复用的网格共享 UV。先放大图块，必要时才增加图集面积。
    unique = {id(image): image for image in images}
    tiles = sorted(unique.values(), key=lambda im: (im.height, im.width), reverse=True)
    for width, height in [(4096, 4096), (4096, 8192), (8192, 8192)]:
        boxes = place_tiles(tiles, width, height)
        if boxes is None:
            by_width = sorted(tiles, key=lambda im: (im.width, im.height), reverse=True)
            boxes = place_tiles(by_width, width, height)
        if boxes is not None:
            break
    else:
        raise ValueError('部件总尺寸超出单张图集的容量')
    atlas = Image.new('RGBA', (width, height))
    area = 0
    for tile in tiles:
        atlas.paste(tile, boxes[id(tile)])
        area += tile.width * tile.height
    path = WORK / 'atlas.png'
    atlas.save(path)
    # dsh-Go 工坊限制单文件 32 MiB。超限时只降低 RGB 位深，保留分辨率和透明度。
    limit = 32 * 2**20
    for bits in (7, 6, 5):
        if path.stat().st_size <= limit:
            break
        levels = 2**bits - 1
        channel = [round(round(i*levels/255)*255/levels) for i in range(256)]
        atlas.point(channel*3 + list(range(256))).save(path, compress_level=9)
        print(f'为满足贴图体积限制，将 RGB 降至每通道 {bits} 位精度')
    if path.stat().st_size > limit:
        raise ValueError('贴图超过 32 MiB，需减小材质尺寸')
    size = path.stat().st_size / 2**20
    print(f'图集 {width}×{height}，{len(tiles)} 个独立图块，矩形占用 {area/(width*height):.1%}，PNG {size:.2f} MiB')
    return atlas.size, boxes


class Rig:
    def __init__(self):
        self.layers = []
        self.warps = []
        self.images = {}

    def add(self, name, parent, axes, shape, cols, rows, image=None):
        u, v = np.meshgrid(np.linspace(-1, 1, cols+1), np.linspace(-1, 1, rows+1))
        if image is None:
            u, v = (u+1)*WIDTH/2, (v+1)*HEIGHT/2
        obj = {'id': name, 'axes': {}, 'forms': []}
        if parent:
            obj['parent'] = parent
        for key, values in axes.items():
            obj['axes']['Param'+key] = values
        # 对每个参数组合独立求解网格，同一部件始终共用相同的顶点和三角形编号。
        for values in itertools.product(*axes.values()):
            params = REST.copy()
            params.update(zip(axes, values))
            x, y, opacity = shape(u, v, params)
            form = {'vertices': points(x, y), 'opacity': float(opacity)}
            obj['forms'].append(form)
            if params == REST:
                obj['vertices'] = form['vertices']
        if image is None:
            obj.update(cols=cols, rows=rows)
            self.warps.append(obj)
        else:
            obj['indices'] = triangles(cols, rows)
            obj['uv'] = points((u+1)/2, (v+1)/2)
            self.images[name] = image
            self.layers.append(obj)

    def save(self):
        WORK.mkdir(parents=True, exist_ok=True)
        size, boxes = pack_atlas(self.images.values())
        meshes = []
        for layer in self.layers:
            image = self.images[layer['id']]
            uv = np.array(layer['uv']).reshape(-1, 2)
            uv = (uv*(np.array(image.size)-1) + .5 + boxes[id(image)]) / size
            # 保持原网格的局部 UV，重复导出时仍然从原始坐标计算。
            mesh = layer.copy()
            mesh['uv'] = uv.ravel().tolist()
            meshes.append(mesh)
        data = {'width': WIDTH, 'height': HEIGHT, 'texture': 'work/atlas.png',
                'parameters': {'Param'+k: v for k, v in RANGES.items()},
                'warps': self.warps, 'meshes': meshes}
        (WORK/'rig.json').write_text(json.dumps(data, separators=(',', ':')))
        print(f'{len(self.layers)} 个网格，{len(self.warps)} 个变形器，{len(RANGES)} 个参数')
