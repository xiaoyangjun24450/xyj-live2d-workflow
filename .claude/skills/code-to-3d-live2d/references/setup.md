# 本机配置

先核实目标环境，不打印或复制本地密钥。模板已在 Linux x86-64、Python 3.12、JDK 21、PSD2Live 3.9.0 上试用。导出直接链接本机库，预览从本机应用包加载 Cubism Core，均无需启动 MCP、桌面窗口或生图服务。

| 检查 | 用途 |
| --- | --- |
| `java -version`、`javac -version`、`gcc --version`、`g++ --version` | Java 编码器、CPU 投影和模型回读 |
| `APP_DIR` 默认为 `/opt/psd2live/lib/app` | 同一版本的 PSD2Live、Umamo、Kotlin 等 JAR，主 JAR 要有 `cubism/linux-x86_64/liblive2d_renderer.so` |
| NumPy、SciPy、Pillow、opencv-python、scikit-image | 曲面建模、投影和图像处理 |
| psd-tools、trimesh | 分别在开启 PSD、GLB 时使用 |
| FFmpeg 含 libx264、中文字体 | 有动作时编码视频。有动作或情绪时使用字体，默认 `/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc`，索引 2 |

复用具备依赖的解释器。需要补 Python 包时，在项目根目录用同一解释器安装到项目的 `work/deps`，仅安装实际需要的包。举例

```bash
"/Python绝对路径" -m pip install --target work/deps numpy scipy pillow opencv-python scikit-image psd-tools trimesh
```

`run.py` 会把该目录加入本轮 Python 搜索路径。改库或字体路径只改项目副本的 `settings.py`。若换单字体文件，同步调整 `preview.py` 的字体索引。缺少 JDK、原生库或平台不匹配时，说明受影响步骤，保留项目源码，不能自动切换原画路线。不要分发本机运行库或依赖缓存。

## 复现一个候选

收齐该轮 `src/` 后，在新的空目录中保留 `src/` 与 `work/` 同级。使用具备上述依赖的解释器，依次执行 `python -B src/build.py`、`python -B src/preview.py`。需要静态三维姿势时继续执行 `python -B src/poses.py`、`python -B src/views.py`。任一步失败即停。这些底层命令会重写当前目录下的同名文件，日常制作使用技能入口隔离各轮结果。
