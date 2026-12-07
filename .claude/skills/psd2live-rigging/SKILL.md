---
name: psd2live-rigging
description: 使用 PSD2Live MCP 导入分层 PSD、制作和修改绑定与动作、保存工程并导出 Live2D 模型。适用于新建绑定或修改已有工程；仅检查动作质量时使用 psd2live-motion-review。
---

# PSD2Live 绑定与动作制作

## 工作目录与接入

遵循 [项目目录约定](../live2d-workflow/SKILL.md#项目与目录)：从 `<项目>` 运行脚本，素材、检查点和证据放 `work/`，交付放 `output/`。配置默认随项目保存，也可显式指定共享路径；Python 环境可复用。

先读 [MCP 接入](references/connection.md)，确认服务及当前工程路径，再按需读 [操作速查](references/mcp-recipes.md)。通用客户端及操作脚本在本技能 `scripts/`，审核技能也复用此处实现。不要复制协议包装或沿用上一角色的对象 ID。

面向 dsh-Go 时先核对[实际动作驱动与触发](../live2d-workflow/references/dshgo-actions.md#实际触发与定制边界)，区分参数驱动、模型动作文件及作者曲线；按已确认情绪与动作组合绑定，不仅检查文件存在。

## 新建绑定

1. 检查源 PSD 与需求中确认的动作代表帧，按目标姿态准备绑定副本；代表帧指导关键形，不替代中间形与连续动作验证。先读 [五官素材规则](references/face-parts.md)，需要张嘴时在首次绑定前补齐素材。标准拆层 PSD 不变，绑定副本按独立控制需要拆左右，并排除确认全空的层。
2. 导入备齐的 PSD，读取 `modifier_stack` 的状态和错误，解决失败或缺依赖模块。默认姿态应与原画一致。非人形角色按 [角色案例](../psd2live-motion-review/references/character-cases.md) 判断预设适用性，不能机械关闭全部物理。
3. 仅发现对应眼口问题、且素材和绑定满足前提时使用 `scripts/face_fixes.py`。先检查它会修改的网格与参数，可用 `--dry`；不对所有新建或已有工程无条件运行。
4. 用工程实际参数范围制作用户要求的动作，检查中间形和组合动作。涉及站立、滑脚或循环物理时读 [站立与物理](../psd2live-motion-review/references/grounding-and-physics.md)。先以一个对象验证编辑语义，再批量处理。
5. 使用 [动作审核](../psd2live-motion-review/SKILL.md) 验证姿态及连续动作；根据问题回到素材、绑定或动作阶段修复，再复验。

## 修改已有工程

1. 打开指定工程，保存原版并建立 `history_checkpoint`，记录动作、参数、视口和物理初态；不重新导入覆盖已有绑定。
2. 对照源部件、中立姿态与问题姿态，区分素材、绑定和动作原因。素材缺损或造型不合适时，交由 [image-to-psd](../image-to-psd/SKILL.md#面向动作的局部素材修复) 提供局部候选；已有像素能修好时不强制生图。
3. 修改像素后用 `project_reload_psd` 增量重载。按已验证接口限制，只改像素/透明度或在末尾追加图层，不中间插层，也不为新增单层生成第二套完整绑定。
4. 按 [编辑与复验规则](references/edit-and-verify.md) 修改并检查受影响的部位和动作。连续两轮同一路径无改善时重新判断原因，不无限调参或生图。

## 导出与交付

- 先确定绑定和动作，再批量导出用户要求的格式。保存并重开工程验证持久化；导出检查贴图、物理及动作引用，实际运行时未验证就明确说明。
- 含物理的循环预览需要预热时，用 `scripts/export_warmed_previews.py`。它会临时创建和删除动作，只能用于已授权制作/修改的任务。
- 交付放 `output/`，审核证据放 `work/motion-review/`，更新 `work/HANDOFF.md`。仅重导出时复用未变化的绑定和有效证据。
- dsh-Go 打包只在用户需要时交给 [dshgo-companion-pack](../dshgo-companion-pack/SKILL.md)，不作为所有模型的固定步骤。
