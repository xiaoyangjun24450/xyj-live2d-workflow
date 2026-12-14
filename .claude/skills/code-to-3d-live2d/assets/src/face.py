"""连续头身、可转动眼睛、眼睑和开合嘴型。"""
import numpy as np
import paint
from settings import BODY_RGB

BOTH = [-1, 0, 1]
ON = [0, 1]


def rectangle(cx, cy, rx, ry):
    def shape(u, v, p):
        return cx+u*rx, cy+v*ry, 1
    return shape


def sway(x, y, p):
    # 将脚踝以下的位移衰减为零，支撑面不随转身倾斜。
    weight = paint.fade((1350-y)/860)
    z = p['BodyAngleZ']*.014
    dx = (50*p['BodyAngleX']/10 + (1030-y)*z)*weight
    dy = ((x-512)*z - 6.2*p['BodyAngleY'])*weight
    return x+dx, y+dy, 1


def tilt(x, y, p):
    z = p['AngleZ']*.011
    weight = paint.fade((695-y)/420)
    dx = (np.sin(z)*(391-y) + (np.cos(z)-1)*(x-512) + p['AngleX']*.89)*weight
    dy = (np.sin(z)*(x-512) + (np.cos(z)-1)*(y-391) - p['AngleY']*.8)*weight
    return x+dx, y+dy, 1


def trunk(x, y, p):
    heart, laugh = p['Heart'], p['Laugh']
    # 头和身体围绕腰部同向转动。抬脸时略缩短上身，保留圆润的肚皮。
    lean = min(laugh/.72, 1)
    head = paint.fade((680-y)/555)
    dx = (x-512)*(.055*heart + .03*p['Breath'])
    dx += lean*((820-y)*.135 - .009*(x-512))
    dy = heart*(184+(1110-y)*.11)
    dy += lean*(34 + .135*(x-512) + 59*head) - 17*head*max(0, (laugh-.72)/.28)
    dy -= p['Breath']*15*paint.fade((1110-y)/750)
    return x+dx, y+dy, 1


def turn(x, y, p):
    # 五官沿头部曲面平移，转向时远侧略收窄。
    yaw = p['AngleX']/30
    return x+44*yaw-(x-512)*.105*abs(yaw), y-p['AngleY']*1.3, 1


def torso(rig, image, box):
    rig.add('Balance', None, {k: [-10, 0, 10] for k in ['BodyAngleX', 'BodyAngleY', 'BodyAngleZ']},
            sway, 4, 12)
    rig.add('Lean', 'Balance', {k: [-30, 0, 30] for k in ['AngleX', 'AngleY', 'AngleZ']},
            tilt, 6, 16)
    rig.add('Trunk', 'Lean', {'Heart': ON, 'Laugh': [0, .72, 1], 'Breath': ON}, trunk, 6, 16)
    rig.add('Face', 'Trunk', {'AngleX': [-30, 0, 30], 'AngleY': [-30, 0, 30]}, turn, 8, 24)
    x,y,w,h = box
    rig.add('Body', 'Trunk', {}, rectangle(x+w/2,y+h/2,w/2,h/2), 18, 38, image)


def add_eye(rig, side, name):
    center = 512 + side*91
    opening = 'Eye'+name+'Open'
    height = 'Brow'+name+'Y'
    angle = 'Brow'+name+'Angle'
    axes = {opening: ON, height: BOTH, angle: BOTH, 'EyeSmile': ON, 'Laugh': [0, .52, 1]}

    def eyelid(x, y, p):
        # 眼睛和瞳孔受同一眼睑变形器控制，视线仍可独立移动。
        laugh = min(p['Laugh']/.52, 1)
        happy = max(p['EyeSmile'], laugh)
        openness = .02+.98*p[opening]*(1-happy)
        openness *= 1+min(p[height], 0)*.59+max(p[height], 0)*.19
        slope = side*p[angle]*.36*(x-center)
        bend = (-.0035*(1-p[opening])+.006*happy)*np.minimum(78, abs(x-center))**2
        eye_y = 254+(y-254)*openness+slope+bend-p[height]*12
        return x-side*10*laugh, eye_y-66*laugh, 1

    def gaze(u, v, p):
        x = center-side*3 + 33*u + p['EyeBallX']*9
        y = 255 + 37*v - p['EyeBallY']*10
        return x, y, 1

    def eyelash(u, v, p):
        laugh = min(p['Laugh']/.52, 1)
        happy = max(p['EyeSmile'], laugh)
        closed = max(1-p[opening], happy)
        y = 254+(6+2*laugh)*v+(-9+25*happy)*u*u-66*laugh-12*p[height]
        y += 22*u*side*p[angle]
        return center-side*10*laugh+49*u, y, closed**2

    def blush(u, v, p):
        return 512+side*128+49*u, 308+27*v-48*p['Laugh'], .12+.88*p['Blush']

    def socket(u, v, p):
        return center+74*u, 255+79*v-66*p['Laugh'], 1-.8*p['Laugh']

    rig.add('Cheek'+name, 'Face', {'Blush': ON, 'Laugh': ON}, blush, 3, 3, paint.glow([255, 92, 60], .85))
    rig.add('Socket'+name, 'Face', {'Laugh': ON}, socket, 4, 4, paint.glow(np.array(BODY_RGB)*.6, .35))
    rig.add('Lid'+name, 'Face', axes, eyelid, 24, 14)
    rig.add('Iris'+name, 'Lid'+name, {}, rectangle(center, 254, 54, 60), 14, 3, paint.eye())
    rig.add('Pupil'+name, 'Lid'+name, {'EyeBallX': BOTH, 'EyeBallY': BOTH}, gaze, 12, 3, paint.pupil())
    rig.add('Lash'+name, 'Face', axes, eyelash, 14, 2, paint.lash())


def lips(u, v, p):
    laugh, smile, opened = p['Laugh'], p['MouthForm'], p['MouthOpenY']
    width = 76+18*smile-10*opened
    height = 6+opened*(65-13*smile)
    curve = (15+31*smile)*(1-opened*.82)
    # 笑到一半嘴角已扬起，随后主要是下巴开合，牙齿保持在上唇下方。
    grin = min(laugh/.60, 1)
    jaw = max(0, (laugh-.60)/.40)
    x = 512+u*(width*(1-grin)+grin*(105-17*v))
    y = 327+height*v+curve*(.4-u*u)+27*opened
    y = y*(1-grin) + grin*(279+57*v-10*u*u+33*jaw*(v+1))
    return x, y, 1


def add_face(rig):
    add_eye(rig, -1, 'L')
    add_eye(rig, 1, 'R')

    def grin(u, v, p):
        x, y, _ = lips(u, v, p)
        show = min(p['Laugh']/.60, 1)
        # 牙冠随上唇走，向下露出一点厚度。
        return x, y+show*15*(v+1), show

    def chin(u, v, p):
        x, y, _ = lips(u, 0*v+1, p)
        return x, y+10+18*v, 1

    axes = {'MouthForm': BOTH, 'MouthOpenY': ON, 'Laugh': [0, .60, 1]}
    rig.add('Chin', 'Face', axes, chin, 20, 3, paint.glow(np.array(BODY_RGB)*.5+127, .60))
    rig.add('Mouth', 'Face', axes, lips, 24, 10, paint.mouth())
    rig.add('Teeth', 'Face', axes, grin, 24, 10, paint.teeth())
