"""用本机 PSD2Live 自带的 Cubism Core 计算 MOC3 网格，离屏绘制普通透明图层。"""
import ctypes as ct
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from settings import APP_DIR


# 每帧要给上百万个像素采样。这里只把逐像素循环交给 C，模型和图层仍由 Python 管理。
RASTER = r"""
#include <stdint.h>
#include <math.h>

typedef struct { int x, y; float u, v; } Point;

// 以有向面积求重心坐标。共用边只归其中一片三角形，避免透明边被画两遍。
static long edge(Point a, Point b, int x, int y) {
    return (long)(b.x-a.x)*(y-a.y) - (long)(b.y-a.y)*(x-a.x);
}

static int outside(Point a, Point b, long d) {
    if (d != 0) return d < 0;
    return a.y == b.y ? a.x > b.x : a.y > b.y;
}

void paint(uint8_t *out, int w, int h, uint8_t *tex, int tw, int th,
           float opacity, float *xy, float *uv, int count, uint16_t *indices,
           uint8_t *mask, int inverted) {
    for (int i=0; i<count; i+=3) {
        Point p[3];
        int left=w, top=h, right=0, bottom=0;
        for (int j=0; j<3; j++) {
            int k=2*indices[i+j];
            // 坐标保留 1/64 像素，小数误差不会在三角形之间留下黑缝。
            p[j].x = lroundf(xy[k]*64);
            p[j].y = lroundf(xy[k+1]*64);
            p[j].u = uv[k]*tw-0.5f;
            p[j].v = (1-uv[k+1])*th-0.5f;
            int x=p[j].x/64, y=p[j].y/64;
            if (x<left) left=x;
            if (x>right) right=x;
            if (y<top) top=y;
            if (y>bottom) bottom=y;
        }
        Point a=p[0], b=p[1], c=p[2];
        long area = edge(a,b,c.x,c.y);
        if (!area) continue;
        if (area<0) { b=p[2]; c=p[1]; area=-area; }
        if (left<0) left=0;
        if (top<0) top=0;
        if (right>=w) right=w-1;
        if (bottom>=h) bottom=h-1;
        for (int y=top; y<=bottom; y++) {
            for (int x=left; x<=right; x++) {
                int px=x*64+32, py=y*64+32;
                long wa=edge(b,c,px,py), wb=edge(c,a,px,py), wc=area-wa-wb;
                if (outside(b,c,wa) || outside(c,a,wb) || outside(a,b,wc)) continue;
                float u=(wa*a.u+wb*b.u+wc*c.u)/area;
                float v=(wa*a.v+wb*b.v+wc*c.v)/area;
                u=fmaxf(0, fminf(u,tw-1));
                v=fmaxf(0, fminf(v,th-1));
                int tx=(int)u, ty=(int)v;
                if (tx==tw-1) tx--;
                if (ty==th-1) ty--;
                float dx=u-tx, dy=v-ty;
                uint8_t *row1=tex+(ty*tw+tx)*4, *row2=row1+tw*4;
                uint8_t *dst=out+(y*w+x)*4;
                float src[4];
                // 预乘 alpha 的双线性采样，透明像素的底色不会渗进角色边缘。
                for (int k=0; k<4; k++) {
                    float s=row1[k]*(1-dx)+row1[k+4]*dx;
                    float t=row2[k]*(1-dx)+row2[k+4]*dx;
                    src[k]=(s*(1-dy)+t*dy)*opacity;
                }
                if (mask) {
                    float alpha=mask[(y*w+x)*4+3]/255.0f;
                    for (int k=0; k<4; k++) src[k] *= inverted ? 1-alpha : alpha;
                }
                float remain=1-src[3]/255;
                for (int k=0; k<4; k++) dst[k]=(int)(src[k]+remain*dst[k]+0.5f);
            }
        }
    }
}
"""


def libraries():
    # 库只在本机临时加载，不向角色包中复制运行库。
    cache = Path(__file__).resolve().parents[1] / 'work/native-check'
    cache.mkdir(parents=True, exist_ok=True)
    jar = next(APP_DIR.glob('psd2live-[0-9]*.jar'))
    with tempfile.TemporaryDirectory(dir=cache) as directory:
        engine = Path(directory) / 'cubism.so'
        raster = Path(directory) / 'raster.so'
        with zipfile.ZipFile(jar) as archive:
            engine.write_bytes(archive.read('cubism/linux-x86_64/liblive2d_renderer.so'))
        subprocess.run(['gcc', '-O3', '-fPIC', '-shared', '-x', 'c', '-', '-lm', '-o', raster],
                       input=RASTER, text=True, check=True, cwd=directory)
        return ct.CDLL(str(engine)), ct.CDLL(str(raster)).paint


core, paint = libraries()
pointer = ct.c_void_p
integer = ct.c_int
real = ct.c_float
paint.argtypes = [pointer, integer, integer, pointer, integer, integer,
                  real, pointer, pointer, integer, pointer, pointer, integer]
paint.restype = None
core.csmReviveMocInPlace.restype = pointer
core.csmInitializeModelInPlace.restype = pointer


def aligned(size):
    # Cubism 在调用者的内存上初始化，数组生命周期必须与模型一致。
    buffer = np.empty(size + 63, np.uint8)
    start = -buffer.ctypes.data % 64
    return buffer[start:start + size]


class Model:
    def __init__(self, path):
        path = Path(path)
        refs = json.loads(path.read_text())['FileReferences']
        data = (path.parent / refs['Moc']).read_bytes()
        self.moc = aligned(len(data))
        self.moc[:] = np.frombuffer(data, np.uint8)
        address = pointer(self.moc.ctypes.data)
        if not core.csmHasMocConsistency(address, len(data)):
            raise ValueError('MOC3 文件未通过 Cubism Core 完整性检查')
        moc = pointer(core.csmReviveMocInPlace(address, len(data)))
        size = core.csmGetSizeofModel(moc)
        self.buffer = aligned(size)
        self.model = pointer(core.csmInitializeModelInPlace(moc, pointer(self.buffer.ctypes.data), size))
        dims = np.empty(5, np.float32)
        core.csmReadCanvasInfo(self.model, pointer(dims.ctypes.data), pointer(dims[2:].ctypes.data),
                               pointer(dims[4:].ctypes.data))
        self.width, self.height, self.cx, self.cy, self.ppu = dims.tolist()
        self.textures = []
        for name in refs['Textures']:
            texture = Image.open(path.parent / name).convert('RGBA').convert('RGBa')
            self.textures.append(np.asarray(texture))
        n = core.csmGetParameterCount(self.model)
        names = self.array('ParameterIds', ct.c_char_p)
        self.ids = {names[i].decode(): i for i in range(n)}
        self.values = np.ctypeslib.as_array(self.array('ParameterValues', real), shape=(n,))
        self.defaults = self.values.copy()
        self.count = core.csmGetDrawableCount(self.model)
        self.indices = self.array('DrawableIndices', pointer)
        self.uv = self.array('DrawableVertexUvs', pointer)
        self.positions = self.array('DrawableVertexPositions', ct.POINTER(real))
        self.vertex_counts = self.array('DrawableVertexCounts', integer)
        self.index_counts = self.array('DrawableIndexCounts', integer)
        self.atlas = self.array('DrawableTextureIndices', integer)
        self.opacity = self.array('DrawableOpacities', real)
        self.order = self.array('RenderOrders', integer)
        self.flags = self.array('DrawableDynamicFlags', ct.c_ubyte)
        masks = self.array('DrawableMaskCounts', integer)
        sources = self.array('DrawableMasks', ct.POINTER(integer))
        self.masks = [sources[i][:masks[i]] if masks[i] else [] for i in range(self.count)]
        self.constant = self.array('DrawableConstantFlags', ct.c_ubyte)

    def array(self, field, dtype):
        get = getattr(core, 'csmGet' + field)
        get.restype = ct.POINTER(dtype)
        return get(self.model)

    def render(self, params, width=512, layer=None):
        # 每帧从默认姿态起算，避免上一组动作的参数残留。
        self.values[:] = self.defaults
        for name, value in params.items():
            self.values[self.ids[name]] = value
        core.csmResetDrawableDynamicFlags(self.model)
        core.csmUpdateModel(self.model)
        height = round(width * self.height / self.width)
        scale = 2 if width < self.width else 1
        w, h = width * scale, height * scale
        canvas = np.zeros((h, w, 4), np.uint8)
        def draw(i, target, mask=None):
            tex = self.textures[self.atlas[i]]
            # 原生网格以模型原点为中心，Y 轴向上。换算到画布像素后再光栅化。
            points = np.ctypeslib.as_array(self.positions[i], shape=(self.vertex_counts[i], 2))
            xy = points.copy()
            xy[:, 0] = (self.cx + points[:, 0] * self.ppu) * w / self.width
            xy[:, 1] = (self.cy - points[:, 1] * self.ppu) * h / self.height
            paint(target.ctypes.data, w, h, tex.ctypes.data, tex.shape[1], tex.shape[0],
                  self.opacity[i], xy.ctypes.data, self.uv[i], self.index_counts[i], self.indices[i],
                  mask, self.constant[i] & 8)

        for i in sorted(range(self.count), key=lambda j: self.order[j]):
            if layer is not None and i != layer:
                continue
            if not (self.flags[i] & 1) or self.opacity[i] <= 0:
                continue
            if self.masks[i]:
                mask = np.zeros_like(canvas)
                for source in self.masks[i]:
                    draw(source, mask)
                draw(i, canvas, mask.ctypes.data)
            else:
                draw(i, canvas)
        image = Image.frombytes('RGBa', (w, h), canvas.tobytes())
        if scale > 1:
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        return image.convert('RGBA')
