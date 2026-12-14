"""将三维部件正交投影，按表面法线、环境遮蔽和深度烘焙透明贴图。"""
import ctypes as ct
from subprocess import run
import cv2
import numpy as np
from PIL import Image
from solid import ROOT, WORK, fade
from settings import BODY_RGB, BELLY_RGB, PAW_RGB

cv2.setNumThreads(1)
library = WORK/'raster.so'
source = ROOT/'src/raster.cpp'
if not library.exists() or source.stat().st_mtime > library.stat().st_mtime:
    run(['g++','-O3','-shared','-fPIC',str(source),'-o',str(library)], check=True)
draw = ct.CDLL(str(library)).render
draw.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_int, ct.c_void_p, ct.c_int, ct.c_int]
draw.restype = None


def project(mesh, box, scale=1):
    vertices, faces, normals, pigment = mesh
    x, y, w, h = box
    points = np.column_stack((vertices, normals, pigment)).astype('f')
    points[:, :2] = (points[:, :2] - [x,y])*scale
    buf = np.zeros((h*scale, w*scale, 5), 'f')
    buf[:, :, 0] = -1000
    draw(points.ctypes.data, faces.ctypes.data, len(faces), buf.ctypes.data, w*scale, h*scale)
    return buf


def occlusion(z, visible, scale):
    # 在缩小的深度图上围绕每点取样，分层柔化，避免手指轮廓重复印在肚皮上。
    h,w = z.shape
    depth = z[::2*scale, ::2*scale]
    result = np.zeros_like(depth)
    for r in (3, 7, 14):
        pad = np.pad(depth, r, constant_values=-1000)
        shade = np.zeros_like(depth)
        for angle in np.arange(8)*np.pi/4:
            x = r + round(r*np.cos(angle))
            y = r + round(r*np.sin(angle))
            step = pad[y:y+len(depth), x:x+depth.shape[1]]-depth
            shade += fade(step/(3*r))*(1-fade((step-75)/100))
        # 同一斜面上也会产生深度差，保留凹处的明暗即可。
        shade = np.maximum(shade/8-.20, 0)
        result += cv2.GaussianBlur(shade, (0,0), r*.46)
    return cv2.resize(result/3,(w,h))*visible


def color(buffer, kind, x, y, scale):
    z, nx, ny, nz, pigment = buffer.transpose(2, 0, 1)
    mask = z>-999
    # 左上大面积柔光、右侧冷色轮廓、地面反光。
    key = np.clip(-.37*nx-.73*ny+.573*nz, -1, 1)
    rim = np.maximum(0, .8*nx-.52*ny-.30*nz)**3
    sheen = np.maximum(0, -.21*nx-.413*ny+.885*nz)**12
    light = .50+.405*key+.11*nz+.17*rim+.09*sheen
    light -= occlusion(z,mask,scale)*.69
    if kind == 'leg':
        light -= .29*fade((1244-y)/255)
        light -= .28*fade((y-1400)/49)
    if kind == 'body':
        # 头下的明暗转折和局部暖反光。
        pigment = fade((pigment+.009)/.018)
        light -= .083*np.exp(-((y-357)/72)**2)
        light += .035*fade((1050-y)/550)
    # 让二维烘焙与 GLB 使用相同的基础配色，再按明暗保留高光。
    tint = pigment[:, :, None]
    accent = BELLY_RGB if kind == 'body' else PAW_RGB
    base = (1-tint)*BODY_RGB + tint*accent
    strength = (.59+.53*light)[:, :, None]
    rgb = base*strength + (25*sheen)[:,:,None]
    rgb += (13*rim+9*(1-nz)**3)[:, :, None]
    return np.clip(rgb,0,255), mask


def crop(mesh, kind):
    v = mesh[0]
    pad = 33 if kind == "arm" else 5
    x0, y0 = np.floor(v[:, :2].min(axis=0)-pad).astype(int)
    x1, y1 = np.ceil(v[:, :2].max(axis=0)+pad).astype(int)
    if kind == 'leg':
        return (42, 796, 464, 660) if x0<512 else (518, 796, 464, 660)
    return x0,y0,x1-x0,y1-y0


def bake(mesh, kind, body_depth=None):
    box = crop(mesh, kind)
    left, top, w, h = box
    scale = 1 if kind == 'body' else 2
    buf = project(mesh, box, scale)
    z = buf[:,:,0]
    y, x = np.ogrid[:z.shape[0],:z.shape[1]]
    y = y.astype('f')/scale+top
    x = x.astype('f')/scale+left
    rgb, visible = color(buf,kind,x,y,scale)
    alpha = visible.astype('f')
    if kind == 'arm':
        # 肩根靠近身体时按表面深度逐渐藏入躯干，前伸的手保持完整。
        base = body_depth[top:top+h, left:left+w]
        depth = cv2.resize(base, (w*scale,h*scale), interpolation=cv2.INTER_LINEAR)
        alpha *= fade((z-depth+49)/76)
    # 把手掌在躯干上的接触阴影一同烘进部件，阴影止于腹部轮廓。
    if kind == 'arm':
        contact = cv2.resize(alpha, (w,h), interpolation=cv2.INTER_AREA)
        contact = cv2.GaussianBlur(contact, (0,0), 10)
        contact = np.roll(contact, 10, axis=0)
        contact[:10] = 0
        shadow = cv2.resize(contact, (w*scale,h*scale))*.43*fade((depth-75)/125)
        total = alpha+(1-alpha)*shadow
        rgb = rgb*alpha[:,:,None] + ((1-alpha)*shadow)[:,:,None]*[106,58,15]
        rgb = np.clip(rgb/np.maximum(.0001,total[:,:,None]),0,255)
        alpha = total
    img = Image.fromarray(np.dstack([rgb, alpha*255]).astype('uint8'))
    if scale > 1:
        img = img.resize((w,h),Image.Resampling.LANCZOS)
    return img, box
