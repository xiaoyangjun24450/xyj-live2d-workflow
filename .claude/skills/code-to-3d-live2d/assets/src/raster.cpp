#include <algorithm>
#include <cmath>

// 正交相机朝向 -Z。每个像素保留最近的三角面、插值法线和材质权重。
struct Vertex { float x, y, z, nx, ny, nz, pigment; };
struct Pixel { float depth, nx, ny, nz, pigment; };

extern "C" void render(const Vertex* points, const int* indices, int count,
                       Pixel* image, int width, int height) {
    for (int k = 0; k < count; k++) {
        const Vertex& a = points[indices[3*k]];
        const Vertex& b = points[indices[3*k+1]];
        const Vertex& c = points[indices[3*k+2]];
        float bx = b.x-a.x, by = b.y-a.y, cx = c.x-a.x, cy = c.y-a.y;
        float area = bx*cy-by*cx;
        if (std::abs(area) < 1e-7f) continue;
        int left = std::max(0, int(std::min({a.x,b.x,c.x})));
        int right = std::min(width-1, int(std::max({a.x,b.x,c.x})));
        int top = std::max(0, int(std::min({a.y,b.y,c.y})));
        int bottom = std::min(height-1, int(std::max({a.y,b.y,c.y})));
        for (int y = top; y <= bottom; y++) {
            for (int x = left; x <= right; x++) {
                float dx = x+.5f-a.x, dy = y+.5f-a.y;
                float u = (dx*cy-dy*cx)/area, v = (dy*bx-dx*by)/area, w = 1-u-v;
                if (u < -1e-5f || v < -1e-5f || w < -1e-5f) continue;
                Pixel& p = image[y*width+x];
                float z = a.z*w+b.z*u+c.z*v;
                if (z <= p.depth) continue;
                p = {z, a.nx*w+b.nx*u+c.nx*v, a.ny*w+b.ny*u+c.ny*v,
                     a.nz*w+b.nz*u+c.nz*v, a.pigment*w+b.pigment*u+c.pigment*v};
            }
        }
    }
}
