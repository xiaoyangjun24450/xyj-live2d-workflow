"""为手臂、手指及脚掌设置空间关节。单侧先按画面左侧建模，再计算另一侧。"""
import numpy as np
from scipy.interpolate import CubicSpline
from solid import Solid, fade, union
from settings import PROFILE


def torso():
    # 用光滑的梨形截面绕竖轴旋转，腹部前凸，头部略微前伸。
    t = np.linspace(0, np.pi, 216)
    heights, widths = np.array(PROFILE).T
    y = heights[0]+(heights[-1]-heights[0])*(1-np.cos(t))/2
    radius = np.sqrt(np.maximum(0, CubicSpline(heights, widths**2)(y)))
    theta = np.linspace(-np.pi, np.pi, 256, endpoint=False)
    x = radius[:, None]*np.sin(theta)
    z = radius[:, None]*.91*np.cos(theta) + 30*fade((425-y[:, None])/200)
    yy = np.broadcast_to(y[:, None], x.shape)
    xyz = np.stack([x+512, yy, z], axis=2)
    tangent = np.roll(xyz, -1, axis=1)-np.roll(xyz, 1, axis=1)
    normal = np.cross(tangent, np.gradient(xyz, axis=0))
    normal /= np.maximum(1e-9, np.linalg.norm(normal, axis=2, keepdims=True))
    normal[0], normal[-1] = (0,-1,0), (0,1,0)
    # 两极各共用一个顶点，首尾圆环与极点用扇形连接。
    ids = np.arange(1, 1+(len(y)-2)*len(theta)).reshape(len(y)-2, len(theta))
    next_ids = np.roll(ids, -1, axis=1)
    a, b = ids[:-1], next_ids[:-1]
    middle = np.stack([a,b,b+256,a,b+256,a+256], axis=2).reshape(-1,3)
    top = np.column_stack([np.zeros(len(theta)), next_ids[0], ids[0]])
    bottom = np.column_stack([ids[-1], next_ids[-1], np.full(len(theta), ids.size+1)])
    triangles = np.vstack([top,middle,bottom]).astype('i')
    keep = np.r_[0, len(theta):xyz.shape[0]*len(theta)-len(theta)+1]
    patch = np.hypot(x/(292-.054*(yy-732)), (yy-732)/252)
    cream = np.where(z>0, 1-patch, -1)
    return (xyz.reshape(-1,3)[keep].astype('f'), triangles,
            normal.reshape(-1,3)[keep].astype('f'), cream.ravel()[keep].astype('f'))


def reflect(mesh, right):
    v, f, n, pigment = mesh
    if right:
        v[:, 0] = 1024-v[:, 0]
        n[:, 0] *= -1
        f = f[:, ::-1].copy()
    return v, f, n, pigment


def leg(motion, t, right=False):
    h = t if motion == 'Heart' else 0
    laugh = t if motion == 'Laugh' else 0
    # 下蹲沿腿外侧打开膝盖，后脚跟、脚掌和三根脚趾在同一支撑面。
    hip = [345-10*h+(1 if right else -1)*16*laugh, 955+202*h+34*laugh, -18]
    knee = [312-152*h-58*laugh, 1164+47*h+18*laugh, 32+131*h+58*laugh]
    heel = [281, 1359, -10]
    part = Solid([12,760,-208], [527,1476,352], 3.8)
    hip, knee, heel = np.array([hip,knee,heel])
    # 膝窝随下蹲弯曲，粗细从大腿连续过渡到脚踝。
    centers = [hip, .55*hip+.45*knee, .18*hip+.82*knee,
               knee, .76*knee+.24*heel, .37*knee+.63*heel, heel]
    part.sweep(centers, [133,116,96,88+4*h,81,67,53], 14)
    part.ball([277,1383,8], [60,53,77], 21)
    part.ball([236,1397,68], [79,39,86], 19)
    for base, tip, radius in [
        ([215,1396,63],[120,1406,105], 26),
        ([228,1396,95],[173,1414,180], 27),
        ([259,1398,93],[250,1416,197], 25),
    ]:
        part.bone(base, tip, 31, radius, 7)
    y, z = np.ogrid[:part.field.shape[1],:part.field.shape[2]]
    floor = (y*part.step+760) - (1432+.061*(z*part.step-208))
    part.field = -union(-part.field, -floor.astype('f'), 8)
    vertices, faces, normal = part.mesh()
    x, y, z = vertices.T
    brown = fade((y+z*.095-1319)/57)
    joints = np.array([hip,knee,heel,[178,1414,150],[280,1420,120]])[:, :2]
    return reflect((vertices,faces,normal,brown),right), joints


# 每根手指有一个掌指关节、一个弯曲关节和圆润的指腹。Z 轴决定前后相压的顺序。
REST = [
    [302,463,0],[164,678,55],[136,864,115],[145,912,144],
    [167,893,139],[204,918,138],[204,954,129],
    [170,927,150],[180,974,151],[193,988,132],
    [143,933,151],[145,981,155],[157,1004,136],
    [114,924,136],[106,967,143],[113,989,131],
]
HOLD = [
    [321,486,0],[138,688,141],[224,730,248],[269,711,300],
    [247,685,310],[264,655,306],[291,639,297],
    [281,690,319],[319,676,324],[346,678,317],
    [290,713,323],[328,714,338],[357,722,330],
    [280,735,315],[314,747,330],[334,763,321],
]
HEART = [
    [296,724,0],[156,923,142],[329,855,355],[377,821,390],
    [390,840,406],[446,864,412],[502,902,410],
    [389,798,402],[439,737,402],[504,774,401],
    [367,793,365],[392,769,342],[407,784,302],
    [347,810,368],[364,772,358],[392,780,326],
]
MIDDLE = [
    [295,581,0],[121,814,126],[195,904,281],[243,913,342],
    [240,936,361],[269,958,380],[303,965,365],
    [271,904,364],[309,911,370],[336,923,361],
    [270,887,351],[304,887,354],[328,899,345],
    [263,869,333],[286,868,340],[305,877,330],
]


def arm_pose(motion, t, right):
    first = np.array(REST, float)
    mid = np.array(MIDDLE, float)
    if motion == 'Heart':
        end = np.array(HEART, float)
    else:
        end = np.array(HOLD, float)
        if right:
            end[:2] += [[-83,41,0],[-27,61,0]]
            end[2:] += [2,61,0]
        mid = (first+end)*.5
        mid[1] += [-20,15,19]
        mid[2:] += [-14,17,41]
    # 二次曲线经过抬腕中间姿势，避免手指直接从下垂状态旋到胸口。
    return first*(1-t)+end*t+4*t*(1-t)*(mid-(first+end)*.5)


def arm(motion, t, right=False):
    joints = arm_pose(motion, t, right)
    shoulder, elbow, wrist, palm = joints[:4]
    part = Solid([3,315,-135], [548,1090,510], 3.6)
    # 肩根向躯干内收。前臂和上臂在肘部用同一条弧线连接。
    root = shoulder + [31, 18, 0]
    upper = (root+elbow)*.5 - [27, 6, 0]
    lower = (elbow+wrist)*.5 + [-5, 8, 8]
    centers = [root, upper, .2*upper+.8*elbow, elbow, .68*elbow+.32*lower,
               lower, .25*lower+.75*wrist, wrist, palm]
    part.sweep(centers, [82,76,68,65,63,59,49,44,46], 18)
    for i in range(4):
        base, middle, tip = joints[4+i*3:7+i*3]
        r = [17,16,15,14][i]
        # 曲线沿近节到远节逐渐变细，末端加圆润的蛙指吸盘。
        if motion == 'Heart' and i == 1:
            # 食指的两段弧线连续相接，指腹朝内轻触。
            previous = base
            for u in np.linspace(.125, 1, 8):
                a = (1-u)*base+u*tip
                b = (1-u)*2*u*(2*middle-base-tip)
                point = a+b+np.array([-12*np.sin(2*np.pi*u),-3,0])*t**3
                part.bone(previous, point, r, r, 6 if u == .125 else 0)
                previous = point
        else:
            part.bone(base, middle, r+3, r, 8)
            part.bone(middle, tip, r, r+1, 3)
    vertices, faces, normal = part.mesh()
    direction = palm-wrist
    along = (vertices-wrist) @ direction / np.linalg.norm(direction)
    radial = np.linalg.norm(vertices-palm, axis=1)
    pigment = fade((along+35)/49)*fade((218-radial)/44)
    return reflect((vertices,faces,normal,pigment),right), joints[:, :2]
