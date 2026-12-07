---
name: dshgo-companion-pack
description: 把已导出的 Live2D moc3 模型打成 dsh-Go「伙伴房间」可直接导入的角色压缩包（character.json、触摸区、情绪表、文件白名单与版本自检）。用于“做成 dsh go 伙伴能导入的包”、给 dsh-Go 适配模型、检查伙伴包为什么导入失败。
---

# dsh-Go 伙伴角色包

规则来源：dsh-Go 仓库 `docs/live2d/README.md`（摘要见 [rules.md](references/rules.md)）。规则变化时先重新读该文档，再改脚本。

## 一步完成

按[项目目录约定](../live2d-workflow/SKILL.md#项目与目录)，从当前角色项目目录运行；打包暂存放 `work/dshgo/`，ZIP 放 `output/`。

```bash
<python> <技能目录>/dshgo-companion-pack/scripts/pack_dshgo.py \
  --model-dir output/Live2D模型 --name <显示名> --slug <英文名> --out output/dshgo伙伴/<英文名>-dshgo.zip \
  --zones-from-psd output/<角色>_rig.psd
```

`--zones-from-psd` 按图层实际像素（alpha）自动算触摸区：head = 头顶到双眼中线，face = 双眼中线到脸层底，body = 脸层底到腿层顶，legs = 腿层顶到脚底。角色结构特殊时改用 `--canvas-height <画布高> --zones head:上-下,face:上-下,...` 手写（画布像素纵坐标）。注意 PSD 图层常是全画布大小，`layer.bbox` 会得到整张画布，必须按 alpha 算。

- Windows 下加 `PYTHONIOENCODING=utf-8` 避免中文乱码。
- 表情按文件名/显示名自动映射到应用情绪（smile→happy/smug、shy、sad→sad/worried、angry、surprised…）；映射不到的表情仍会出现在应用的「动作与表情」页。
- 默认丢弃 `Blink` 动作组：应用自己眨眼，留着会多出一个“Blink”动作。`idle` 开头的动作应用默认不开，这是正常的。
- 脚本输出 JSON 摘要（moc 版本、sha256、情绪、触摸区）；任何一条导入规则不满足会直接报错并说明原因。

- 不写 `framing`/`mark`/`actions` 时应用用默认取景、默认表情符号位置和当前舞台已有动作（文档列出的 `wave` 不保证有默认实现）；真机上取景不对再用 `--framing zoom,y`、`--mark x,y` 重打。

## 动作配置与触发

涉及自定义动作、情绪或触摸反馈时，读[触发与定制边界](../live2d-workflow/references/dshgo-actions.md#实际触发与定制边界)。配置触摸区域不等于修改触发映射。

当前 `pack_dshgo.py` 会重建 `character.json`，不保留源目录的自定义 `actions`，情绪也只是按名称推断。需求包含自定义曲线、精确情绪配置或尾巴登记时，须将确认配置写入打包暂存目录后重新自检、压缩并检查 ZIP 内实际内容，或针对需求补充打包支持；不能声称现脚本会自动保留。重新运行脚本会重建暂存目录，避免丢掉补充配置。

## 交付时说明

- 包只含角色（character-only），手机上需先装过应用自带/官方资源包。
- 只做了文件级自检；真机上的取景（framing）和触摸区需要用户导入后实测，必要时用 `--framing zoom,y` 重新打包。
