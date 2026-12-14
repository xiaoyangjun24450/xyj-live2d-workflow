"""输出三个可以旋转检查的 GLB 静态姿势。复用建模函数，脸部贴花取自同版参数。"""
import ctypes as ct
import numpy as np
from PIL import Image, ImageDraw
import sculpt
import face
import trimesh
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial
from rig import REST
from native import Model
from motions import OUTPUT, ACTIONS, pose
from settings import SLUG, BODY_RGB, BELLY_RGB, PAW_RGB


def expression(model, params):
    # 面部各部件独立投影到头身正面，背面不重复眼睛和嘴。
    result = Image.new('RGBA', (1024,1536))
    names = model.array('DrawableIds', ct.c_char_p)
    for i in range(model.count):
        if names[i].startswith((b'Arm', b'Leg', b'Body')):
            continue
        result.alpha_composite(model.render(params,1024,layer=i))
    return result


def make_pose(model, name, action, motion):
    t = int(bool(action))
    values = pose(action,.5) if action else {}
    params = REST.copy()
    for key, value in values.items():
        params[key[5:]] = value

    scene = trimesh.Scene()
    pieces = {'Body': sculpt.torso()}
    for right,side in [(False,'L'),(True,'R')]:
        pieces['Arm'+side] = sculpt.arm(motion,t,right)[0]
        pieces['Leg'+side] = sculpt.leg(motion,t,right)[0]

    for part, (v,indices,normal,pigment) in pieces.items():
        if part == 'Body':
            v[:,0],v[:,1],_ = face.trunk(v[:,0], v[:,1], params)
        v[:,0],v[:,1],_ = face.sway(v[:,0],v[:,1],params)
        if part == 'Body':
            # 将立体肚皮和五官绘到前半球的 UV，背面采样纯色的另一区域。
            texture = Image.new('RGB', (1024,1536), BODY_RGB)
            theta = np.linspace(0,2*np.pi,200)
            y = 732+252*np.sin(theta)
            x = 512+(292-.054*(y-732))*np.cos(theta)
            px,py = face.trunk(x,y,params)[:2]
            px,py = face.sway(px,py,params)[:2]
            ImageDraw.Draw(texture).polygon(list(zip(px,py)),fill=BELLY_RGB)
            decal = expression(model,values)
            texture.paste(decal,mask=decal)
            uv = v[:,:2]/[1024,1536]
            uv[:,1] = 1-uv[:,1]
            far = normal[:,2]<0
            uv[far,0] = np.where(v[far,0]<512, .012, .988)
            uv[far,1] = .99
            material = PBRMaterial(baseColorTexture=texture, metallicFactor=0, roughnessFactor=.77)
            visual = TextureVisuals(uv=uv, material=material)
            # GLB 中 Y 朝上，翻转三角形朝向。
            faces = indices[:, ::-1]
        else:
            ramp = np.linspace(0,1,128)[:,None]
            palette = (np.array(BODY_RGB)*(1-ramp)+np.array(PAW_RGB)*ramp).astype('uint8')
            texture = Image.fromarray(np.tile(palette[None,:,:],(8,1,1)))
            uv = np.column_stack([.01+.98*pigment,np.full(len(v),.5)])
            material = PBRMaterial(baseColorTexture=texture, metallicFactor=0, roughnessFactor=.72)
            visual = TextureVisuals(uv=uv,material=material)
            faces = indices
        xyz = (v-[512,1441,0])*[.001,-.001,.001]
        mesh = trimesh.Trimesh(xyz,faces,visual=visual,process=False)
        scene.add_geometry(mesh, geom_name=part, node_name=part)
    path = OUTPUT/'三维姿势'/f'{name}.glb'
    path.parent.mkdir(exist_ok=True)
    # 在最终姿势上生成共享顶点法线，外部查看器也能得到连续的曲面明暗。
    scene.export(path, include_normals=True)
    check = trimesh.load_scene(path)
    assert len(check.geometry) == len(pieces)
    for part in check.geometry.values():
        assert part.is_watertight and part.is_winding_consistent
        assert np.allclose(np.linalg.norm(part.vertex_normals, axis=1), 1, atol=1e-4)
    print(path.name, sum(len(m.faces) for m in check.geometry.values()), '个三角面')


if __name__ == '__main__':
    model = Model(OUTPUT/'Live2D'/f'{SLUG}.model3.json')
    make_pose(model, '站立', None, 'Heart')
    if 'duck' in ACTIONS:
        make_pose(model, '捧腹大笑', 'duck', 'Laugh')
    if 'wave' in ACTIONS:
        make_pose(model, '下蹲比心', 'wave', 'Heart')
