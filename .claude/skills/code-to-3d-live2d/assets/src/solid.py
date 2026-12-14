"""用三维距离场融合关节，再提取真正的封闭三角面。坐标为向右、向下、朝相机。"""
from pathlib import Path
import sys
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.interpolate import BSpline

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
sys.path.insert(0, str(WORK/'deps'))
from skimage.measure import marching_cubes


def fade(t):
    t = np.clip(t, 0, 1)
    return t*t*(3-2*t)


def union(a, b, radius):
    # 两个表面接近时才平滑过渡，保持指尖与趾尖的独立轮廓。
    if radius == 0:
        return np.minimum(a, b)
    overlap = np.maximum(0, radius-abs(a-b))
    return np.minimum(a, b) - overlap**2/(4*radius)


class Solid:
    def __init__(self, low, high, step):
        self.origin = np.array(low)
        self.step = step
        shape = np.ceil((np.array(high)-self.origin)/step).astype(int)
        self.field = np.full(shape, 1000, np.float32)

    def region(self, low, high):
        # 只在球或骨段附近计算，避免反复扫描整幅体素。
        first = np.maximum(np.floor((low-self.origin)/self.step).astype(int), 0)
        last = np.minimum(np.ceil((high-self.origin)/self.step).astype(int)+1, self.field.shape)
        sub = tuple(slice(a, b) for a, b in zip(first, last))
        coords = np.ogrid[sub]
        xyz = [v.astype('f')*self.step + base for v, base in zip(coords, self.origin)]
        return sub, xyz

    def ball(self, center, radii, blend):
        r = np.array(radii)
        sub, xyz = self.region(center-r-blend-12, center+r+blend+12)
        d = sum(((v-c)/size)**2 for v,c,size in zip(xyz, center, radii))
        distance = (np.sqrt(d)-1)*min(radii)
        self.field[sub] = union(self.field[sub], distance, blend)

    def bone(self, a, b, r0, r1, blend):
        a, b = np.array(a, 'f'), np.array(b, 'f')
        margin = max(r0, r1)+blend+12
        sub, xyz = self.region(np.minimum(a,b)-margin, np.maximum(a,b)+margin)
        delta = b-a
        # 半径变化时，离表面最近的截面会偏向粗的一端，直接垂直投影会在端部留下折线。
        length2 = np.dot(delta,delta)
        along = sum((v-c)*d for v,c,d in zip(xyz,a,delta))/length2
        radial2 = sum((v-c-along*d)**2 for v,c,d in zip(xyz,a,delta))
        dr = r1-r0
        t = np.clip(along + dr*np.sqrt(radial2/(length2*(length2-dr*dr))), 0, 1)
        distance = np.sqrt(radial2 + (along-t)**2*length2) - (r0+dr*t)
        self.field[sub] = union(self.field[sub], distance, blend)

    def sweep(self, centers, radii, segments):
        # 中心线和半径共用一条三次样条。相邻截面取并集，避免每次接合都额外长出一圈。
        controls = np.column_stack((centers, radii))
        knots = np.r_[np.zeros(3), np.linspace(0,1,len(controls)-2), np.ones(3)]
        samples = BSpline(knots,controls,3)(np.linspace(0,1,segments+1))
        for a,b in zip(samples, samples[1:]):
            self.bone(a[:3], b[:3], a[3], b[3], 0)

    def mesh(self):
        # 限制远离曲面的空白值，避免它们在平滑时把局部曲面压凹。
        field = gaussian_filter(np.clip(self.field, -15, 15), 1.18)
        vertices, faces, _, _ = marching_cubes(field, level=0, gradient_direction='ascent',
                                               allow_degenerate=False)
        # 在等值面上插值距离场梯度，减少不同三角形密度造成的亮斑。
        normals = np.column_stack([map_coordinates(g,vertices.T,order=1) for g in np.gradient(field)])
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        vertices = vertices*self.step+self.origin
        return vertices.astype('f'), faces.astype('i'), normals
