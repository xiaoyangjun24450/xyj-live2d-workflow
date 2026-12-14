# 角色素材与动画技能

本包包含 8 个协作技能。

| 技能 | 职责 |
| --- | --- |
| live2d-workflow | 确认需求，推荐制作路线并等待用户选择，分配任务与验收 |
| code-to-3d-live2d | 代码建模、三维投影、Live2D 绑定导出与回读，按需生成 PSD、GLB 和伙伴包 |
| live2d-character-art | 原画检查、生成、迭代及用户确认 |
| live2d-image-gen | 原画与拆层共用的生图接口和脚本 |
| image-to-psd | 拆层、局部补形、静态检查和 PSD 导出 |
| psd2live-rigging | 绑定、动作制作、工程修改和模型导出 |
| psd2live-motion-review | 只读动态审核与修复后复验 |
| dshgo-companion-pack | dsh-Go 适配、打包与文件自检 |

## 新建时如何选路线

从 [live2d-workflow](.claude/skills/live2d-workflow/SKILL.md) 开始。需求确认后，模型结合原画保真、动作难度和交付要求给出一个推荐，说明取舍，等用户选定 A 或 B 后再制作。

- **A · image-to-psd-live2d** 为原有技能组合。原画确认 → 拆层 → 绑定与动作 → 动态审核 → 导出与按需打包。适合保留手绘细节。
- **B · code-to-3D-live2d** 使用 [code-to-3d-live2d](.claude/skills/code-to-3d-live2d/SKILL.md)。三维建模 → 分姿势渲染 → 网格绑定 → 模型回读与审核。内置全身双足吉祥物模板，换体型需改造型代码。运行环境见[三渲二配置](.claude/skills/code-to-3d-live2d/references/setup.md)。

已有项目按源工程续作。单项任务可直接使用对应技能。

## 整包安装

仓库内入口为 `.claude/skills/<技能名>/SKILL.md`。安装时将全部 8 个技能放在同一目录，保留目录名及相对引用。引用不会自动安装依赖。

编辑 `scripts/install_skills.py` 顶部 `TARGET_DIR` 指定实际技能目录，再运行：

```bash
python3 scripts/install_skills.py
```

默认目标为 `~/.claude/skills`。脚本一次复制全部技能；同名目标存在时停止，不覆盖旧版。仅安装技能资源，不复制项目、凭据或 Python 环境。依赖按需安装：生图 `openai`，图像/PSD `pillow numpy psd-tools`，SVG 输入另需 `cairosvg`；PSD2Live 服务需单独准备。

## 项目目录

```text
工作目录/
├── 奶蛙/
│   ├── input/    # REQUIREMENTS.md、确认原画
│   ├── work/     # 候选、拆层素材、审核证据、HANDOFF.md
│   └── output/   # 最终工程与交付
└── 蓝发少女/
    ├── input/
    ├── work/
    └── output/
```

项目可与技能安装目录分开。从角色项目目录运行脚本，Python 与技能路径均使用实际绝对路径。原画候选放 `work/character-art/`，拆层素材放 `work/parts/`。旧工程不自动搬迁，迁移副本需核对引用并重开验证。仓库忽略项目的 `work/`、`output/` 及本地配置。

## 生图与 MCP 配置

公共生图入口为 `live2d-image-gen/scripts/generate_image.py`。默认读取 `<项目>/image-api.local.json`，配置样例随技能安装；已有仓库配置可通过 `CONFIG_FILE` 指定绝对路径，不需要搬动凭据。原画与拆层技能通过项目任务脚本设置提示词、参考图和输出路径，调用同一实现，见该技能说明。

MCP 默认读取 `<项目>/.psd2live-mcp/connection.local.json`，缓存也在该目录。已有共享服务设置 `mcp_workflow.py` 的 `MCP_DIR` 为现有目录绝对路径；本次不搬迁配置、不重启服务。每次操作须核对当前工程，启动方式见 `psd2live-rigging/references/connection.md`。
