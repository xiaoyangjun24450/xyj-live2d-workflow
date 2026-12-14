"""用距离、光照和渐变生成所有材质。每张图都是独立透明部件。"""
import numpy as np
from PIL import Image
from settings import BODY_RGB, IRIS_RGB


def grid(w, h):
    return np.meshgrid(np.linspace(-1, 1, w, dtype='f'), np.linspace(-1, 1, h, dtype='f'))


def fade(value):
    t = np.clip(value, 0, 1)
    return t*t*(3-2*t)


def mix(a, b, weight):
    t = np.clip(weight, 0, 1)[:, :, None]
    return np.array(a, 'f')*(1-t) + np.array(b, 'f')*t


def spot(x, y, cx, cy, rx, ry):
    return np.exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)


def rgba(rgb, alpha, grain=0):
    if grain:
        noise = np.random.default_rng(32).normal(0, grain, alpha.shape)
        rgb = rgb + noise[:, :, None]
    data = np.dstack((rgb, 255*np.clip(alpha, 0, 1)))
    return Image.fromarray(np.clip(data + .5, 0, 255).astype('uint8'))


def eye():
    x, y = grid(190, 208)
    r = np.hypot(x, y)
    angle = np.arctan2(y, x)
    fiber = (np.cos(angle*55)+np.sin(angle*31+r*8))*.042
    light = .52+.39*y+.31*(1-r)+fiber
    base = np.array(IRIS_RGB)
    iris = mix(base*.22, base, light)
    iris = mix(iris, base*.58+103, spot(x, y, .05, .66, .58, .18)*.72)
    iris = mix(iris, base*.24, fade((r-.76)*10))
    skin = np.array(BODY_RGB)
    rim = mix(skin*.58, skin*.8+51, .49+.48*y-.25*x)
    return rgba(mix(iris, rim, fade((r-.85)*40)), fade((.982-r)*42))


def pupil():
    x, y = grid(136, 156)
    r = np.hypot(x, y)
    color = mix([12, 10, 19], [40, 57, 55], spot(x, y, -.1, -.7, .95, .57))
    color = mix(color, [217, 246, 232], .47*spot(x, y, -.36, -.46, .42, .31))
    for cx, cy, radius in [(-.35, -.46, .218), (.36, .37, .081), (.12, -.63, .062)]:
        color = mix(color, [255, 255, 251], fade((radius-np.hypot(x-cx, y-cy))*36))
    return rgba(color, fade((.95-r)*32))


def glow(color, strength):
    x, y = grid(150, 100)
    alpha = fade(1-x*x-y*y)*strength
    return rgba(np.broadcast_to(color, (*x.shape, 3)), alpha)


def mouth():
    # 口腔纹理固定在唇形网格内，闭嘴时只剩一条弧线。
    x, y = grid(350, 272)
    r = np.hypot(x, y)
    color = mix([49, 13, 22], [142, 42, 37], (y+.27)*.88)
    tongue = np.hypot(x/.8, (y-.97)/.50)
    pink = mix([167, 45, 59], [255, 145, 130], .98-.63*x*x-1.5*(y-.63)**2)
    pink = mix(pink, [255, 202, 175], spot(x, y, -.25, .59, .19, .044))
    color = mix(color, pink, fade((1-tongue)*38))
    color = mix(color, [85, 34, 19], fade((r-.90)*19))
    return rgba(color, fade((.978-r)*52))


def teeth():
    x, y = grid(332, 246)
    # 分开牙冠，保留上缘连贯的牙龈弧度。
    u = (x+.10) % .20 - .10
    edge = -.53-.32*x*x-.065*(u/.10)**4
    light = .98-.43*x*x-.34*(u/.12)**4-1.35*abs(y+.62)
    color = mix([181, 116, 84], [255, 255, 247], light)
    alpha = fade((.907-np.hypot(x, y))*28)*fade((edge-y)*54)
    return rgba(color, alpha)


def lash():
    x, y = grid(160, 40)
    alpha = fade((.97-np.hypot(x, y))*12)
    return rgba(np.broadcast_to([57, 31, 19], (*x.shape, 3)), alpha)
