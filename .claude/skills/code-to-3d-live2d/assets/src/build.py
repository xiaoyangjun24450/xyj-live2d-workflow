"""先建模、投影和绑定，再导出 Cubism、PSD 与 dsh-Go 成品。"""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'

from rig import Rig
from bake import build_limbs, bake, sculpt, face
from export import export
from motions import package
from layers import save_layers


def build():
    rig = Rig()
    body = sculpt.torso()
    build_limbs(rig, body, True)
    image, box = bake(body, 'body')
    face.torso(rig, image, box)
    face.add_face(rig)
    build_limbs(rig, body, False)
    rig.save()
    export()
    package()
    save_layers()


if __name__ == '__main__':
    build()
