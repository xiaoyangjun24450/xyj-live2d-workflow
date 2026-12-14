"""从运行模型还原中立姿态图层，附上闭眼和露齿素材。"""
import ctypes as ct

import numpy as np
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

from motions import OUTPUT
from settings import NAME, SLUG, MAKE_PSD
from native import Model


def save_layers():
    model = Model(OUTPUT/'Live2D'/f'{SLUG}.model3.json')
    neutral = model.render({}, width=1024)
    neutral.save(OUTPUT/f'{NAME}.png')
    if not MAKE_PSD:
        return
    psd = PSDImage.new('RGBA', neutral.size, (0, 0, 0, 0))
    names = model.array('DrawableIds', ct.c_char_p)

    # 先记住中立时实际显示的部件和顺序，单层渲染会改变当前模型的状态。
    order = sorted(range(model.count), key=lambda i: model.order[i])
    visible = {i for i in order if model.flags[i] & 1 and model.opacity[i] > 0}
    saved = []
    for i in order:
        name = names[i].decode()
        param = {}
        if i not in visible:
            if name.startswith('Teeth'):
                param = {'ParamLaugh': 1}
            elif name.startswith('Lash'):
                param = {'ParamEyeSmile': 1}
            else:
                continue
        piece = model.render(param, width=1024, layer=i)
        box = piece.getbbox()
        if not box:
            continue
        layer = PixelLayer.frompil(piece.crop(box), psd, name=name, left=box[0], top=box[1])
        layer.visible = i in visible
        saved.append((name, layer.visible))

    path = OUTPUT/f'{NAME}.psd'
    psd.save(path)
    restored = PSDImage.open(path)
    assert [(layer.name, layer.visible) for layer in restored] == saved
    combined = restored.composite(force=True).convert('RGBA')
    # 预乘后比较，排除完全透明处无意义的颜色差。
    a = np.asarray(combined.convert('RGBa'), dtype=np.int16)
    b = np.asarray(neutral.convert('RGBa'), dtype=np.int16)
    print(f'重开 PSD 共 {len(saved)} 层，逐通道平均误差', np.abs(a-b).mean(axis=(0, 1)))
    combined.save(OUTPUT.parent/'work/psd-check.png')


if __name__ == '__main__':
    save_layers()
