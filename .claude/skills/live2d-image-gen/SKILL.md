---
name: live2d-image-gen
description: 为 Live2D 原画、部件参考和局部补画提供统一生图接口与脚本。由原画或拆层技能按需使用；不负责需求确认、拆层或绑定。
---

# 公共生图

唯一接口实现为 [generate_image.py](scripts/generate_image.py)，原画与拆层技能共同使用，不复制实现。依赖 `openai`；从角色项目目录运行，用实际 Python 和技能绝对路径。

## 配置

- 默认读取 `<项目>/image-api.local.json`，格式见 [配置样例](assets/image-api.example.json)。已有仓库共享配置可通过 `CONFIG_FILE` 指定绝对路径，不自动搜索、复制或切换凭据。
- 未配置时请用户在本地填写 `base_url` 和 `api_key`；不在聊天索取、打印或提交凭据及签名链接。示例地址和默认模型沿用本项目配置，实际支持以用户接口为准。
- 不自动换服务/模型或重试失败请求。失败时说明情况，避免重复计费。

## 调用

参数用 Python 变量，不增加命令行参数。单次任务脚本保存在 `<项目>/work/`，只设置参数并调用公共实现，避免修改已安装脚本影响其他项目：

```python
from pathlib import Path
import sys

# 填写实际安装路径；多个技能共用这一份实现。
sys.path.insert(0, "/实际技能目录/live2d-image-gen/scripts")
import generate_image as gen

PROJECT_DIR = Path.cwd()
gen.CONFIG_FILE = PROJECT_DIR / "image-api.local.json"
gen.MODEL = "gpt-image-2"
gen.PROMPT = "填写本次已确认的绘制要求"
gen.INPUT_IMAGE = None  # 编辑时填写参考图的绝对路径
gen.OUTPUT_IMAGE = PROJECT_DIR / "work/character-art/candidate-01.png"
gen.SIZE = "1024x1024"
gen.main()
```

原画候选放 `work/character-art/`，拆层参考与补画放 `work/parts/`；每轮用新文件名保留旧版。脚本支持一张参考图；多参考需求可先整理成一张参考板，但不把参考板当最终原画。

返回文件后实际查看画面、尺寸和透明度；扩展名不证明背景透明。生成成功不代表原画已获用户确认或部件已通过静态/动态验收，交回调用技能检查。
