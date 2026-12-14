"""读回 GLB，按不同的相机角度检查手掌、脚面和躯干遮挡。"""
import numpy as np
import cv2
from PIL import Image
from render import project, occlusion
from motions import OUTPUT
import trimesh


def inspect(scene, angle):
    a = np.radians(angle)
    c, s = np.cos(a), np.sin(a)
    rotate = np.array([[c,0,-s],[0,-1,0],[s,0,c]])
    size = (0,0,768,1152)
    depth = np.full((1152,768), -1000, 'f')
    color = np.zeros((1152,768,3),'f')
    for mesh in scene.geometry.values():
        points = mesh.vertices @ rotate * 750 + [384,1081,0]
        normals = mesh.vertex_normals @ rotate
        faces = mesh.faces.astype('i')
        uv = mesh.visual.uv
        tex = np.asarray(mesh.visual.material.baseColorTexture.convert('RGB'))
        layer = project((points,faces,normals,uv[:,0]), size)
        z, nx, ny, nz, u = layer.transpose((2,0,1))
        v = project((points,faces,normals,uv[:,1]),size)[:,:,4]
        base = cv2.remap(tex, u*(tex.shape[1]-1), (1-v)*(tex.shape[0]-1), cv2.INTER_LINEAR)
        key = -.37*nx-.73*ny+.573*nz
        light = .78+.25*key+.08*nz
        shine = np.maximum(0,-.21*nx-.41*ny+.885*nz)**14
        rgb = base*light[:,:,None]+shine[:,:,None]*20
        closer = z>depth
        color[closer] = rgb[closer]
        depth[closer] = z[closer]
    visible = depth>-999
    color *= (1-.44*occlusion(depth,visible,1))[:,:,None]
    color[~visible] = [245,246,242]
    return Image.fromarray(np.clip(color,0,255).astype('uint8'))


if __name__ == '__main__':
    paths = sorted((OUTPUT/'三维姿势').glob('*.glb'), key=lambda path: path.stem != '站立')
    board = Image.new('RGB',(420*len(paths),1260))
    for index,path in enumerate(paths):
        model = trimesh.load_scene(path)
        for row,angle in enumerate([28, -55]):
            im = inspect(model,angle).resize((420,630),Image.Resampling.LANCZOS)
            board.paste(im,(420*index,630*row))
    board.save(OUTPUT/'三维视角.jpg',quality=96)
