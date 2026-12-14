"""从三维关键姿态生成 Live2D 网格。相邻姿势的同名关节用于对齐过渡。"""
import numpy as np
from PIL import Image

import face
import sculpt
from render import bake, project
from rig import REST
from motions import ACTIONS


def depth(body, motion, t):
    vertices, faces, normals, cream = body
    pts = vertices.copy()
    params = {**REST, motion:t}
    pts[:,0], pts[:,1], _ = face.trunk(vertices[:,0], vertices[:,1], params)
    return project((pts,faces,normals,cream), (0,0,1024,1536))[:,:,0].copy()


def offsets(xy, start, end, leg):
    # 计算关节投影之间的平滑位移场。脚踝以下不移动，避免脚掌打滑。
    # 让网格点跟随附近的关节。投影时多根手指可能靠得很近，避免向外推算过大的位移。
    distance2 = ((xy[:, None, :]-start)**2).sum(axis=2)
    radius = 72 if leg else 34
    weights = (distance2+radius**2)**-2
    weights = weights/weights.sum(axis=1,keepdims=True)
    delta = weights @ (end-start)
    if leg:
        delta *= sculpt.fade((1352-xy[:,1])/135)[:,None]
    return delta


def bind(rig, name, image, box, keys, above, below, joints, leg):
    x0, y0, w, h = box
    cols, rows = (9,14) if leg else (16,22)
    x, y = np.meshgrid(np.linspace(x0,x0+w,cols+1),np.linspace(y0,y0+h,rows+1))
    points = np.column_stack([x.ravel(),y.ravel()])
    axes = {}
    shifts = {}
    opacity = {}
    for motion, center in keys.items():
        states = {0: (0, 0), center: (0, 1)}
        for neighbor in (below, above):
            if motion not in neighbor:
                continue
            other, target = neighbor[motion]
            delta = offsets(points, joints, target, leg)
            # 过渡前先让两个网格在同一投影轮廓相遇，再过渡材质。
            # 上层覆盖后才淡出底层，防止手掌露出半透明的肚皮。
            ramps = [(.505,1),(.535,0)] if center < other else [(.495,1),(.525,0)]
            for progress, alpha in ramps:
                value = round(center+(other-center)*progress, 6)
                states[value] = (delta*progress, alpha)
        # Cubism 的参数必须覆盖全范围，保持捧腹末态到笑声峰值。
        if 1 not in states:
            states[1] = (0, 1 if motion not in above else 0)
        axes[motion] = sorted(states)
        for value, (displacement, alpha) in states.items():
            shifts[motion, value] = displacement
            opacity[motion, value] = alpha

    def form(u, v, p):
        pos = points.copy()
        alpha = 1
        for motion in axes:
            pos += shifts[motion,p[motion]]
            alpha *= opacity[motion,p[motion]]
        return pos[:,0],pos[:,1],alpha

    rig.add(name, 'Balance', axes, form, cols, rows, image)


def build_limbs(rig, body, leg):
    # 捧腹大笑时双手在 0.67 就贴住肚子，余下的笑声只改变口型与胸腹。
    if leg:
        steps = {'Heart': np.linspace(0,1,7), 'Laugh': np.linspace(0,1,4)}
    else:
        steps = {'Heart': np.linspace(0,1,17), 'Laugh': np.linspace(0,.67,11)}
    # 只烘焙所选动作需要的肢体姿势。中立手脚始终保留。
    tracks = {key for action in ACTIONS.values() for key in action['tracks']}
    steps = {key: values for key, values in steps.items() if 'Param'+key in tracks}
    for right in [False, True]:
        prefix = ('Leg' if leg else 'Arm')+('R' if right else 'L')
        poses = {}
        for motion, values in steps.items():
            row = []
            for i,t in enumerate(values):
                if i == 0 and poses:
                    row.append(poses['Heart'][0])
                    continue
                if leg:
                    mesh, joints = sculpt.leg(motion,t,right)
                    image, box = bake(mesh, 'leg')
                    scale = .68
                else:
                    mesh, joints = sculpt.arm(motion,t/values[-1],right)
                    image, box = bake(mesh, 'arm', depth(body,motion,t))
                    scale = .86
                if right:
                    joints[:,0] = 1024-joints[:,0]
                size = tuple(round(d*scale) for d in image.size)
                row.append((image.resize(size,Image.Resampling.LANCZOS), box, joints))
            poses[motion] = row

        if not steps:
            if leg:
                mesh, joints = sculpt.leg('Heart',0,right)
                image, box = bake(mesh,'leg')
            else:
                mesh, joints = sculpt.arm('Heart',0,right)
                image, box = bake(mesh,'arm',depth(body,'Heart',0))
            bind(rig, prefix+'0', image, box, {}, {}, {}, joints, leg)
            continue
        image, box, joints = next(iter(poses.values()))[0]
        following = {key:(steps[key][1],poses[key][1][2]) for key in steps}
        bind(rig, prefix+'0', image, box, dict.fromkeys(steps, 0), following, {}, joints, leg)
        for motion, row in poses.items():
            values = steps[motion]
            for i in range(1,len(row)):
                image, box, joints = row[i]
                following = {}
                if i+1 < len(row):
                    following[motion] = (values[i+1], row[i+1][2])
                previous = {motion:(values[i-1],row[i-1][2])}
                bind(rig, prefix+motion+str(i), image, box, {motion:values[i]},
                     following, previous, joints, leg)
        print(prefix, '投影完成', flush=True)
