# 角色素材与动画技能

本项目保留两个技能：

- `.claude/skills/image-to-psd/`：原有 PSD 拆层流程，生图改用独立 Python 脚本。
- `.claude/skills/psd2live-motion-review/`：PSD2Live MCP 操作、动态审核、问题修复及复验。

## 生图

在项目根目录 `image-api.local.json` 填写 `base_url` 和 `api_key`。该文件不提交；新环境从 `image-api.example.json` 复制。默认沿用原接口，按需更改。

在 `.claude/skills/image-to-psd/scripts/generate_image.py` 顶部填写模型、提示词、参考图和输出路径，再执行：

```bash
.venv-image-to-psd/Scripts/python .claude/skills/image-to-psd/scripts/generate_image.py
```

脚本依赖 `openai`，无需命令行参数。PSD 导出依赖保持原样。PSD2Live 默认使用无界面 MCP 服务；连接信息在被 Git 忽略的 `.psd2live-mcp/connection.local.json`，独立工作区在 `.psd2live-mcp/store/`。服务不会自动开机启动，连接设置见新技能，不与生图配置混用。

## 文件与优化基线

日常中间文件在 `work/`，生成输出在 `outputs/`，仍由 Git 忽略。

已筛选、可供后续优化的工程与证据单独保存在 [奶蛙站立版基线 v1](artifacts/baselines/naifu-grounded-v1/README.md)，包括可编辑工程、素材、模型包、轻量预览和校验清单。原站立版保留用于对照。

当前最新角色工程见 [奶蛙捧腹露齿大笑基线 v1](artifacts/baselines/naifu-laugh-v1/README.md)：保留原六段动作，新增 Laugh，并保存新素材、完整模型、预览与审核记录。后续修改优先从此工程增量编辑。
