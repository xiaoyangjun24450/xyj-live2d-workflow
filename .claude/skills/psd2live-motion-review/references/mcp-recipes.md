# MCP 操作速查与已知问题

以下来自本项目 PSD2Live 3.9.0 的实际调用。用于少走探索弯路；字段与能力仍以当前服务契约为准。这里只记录会改变操作选择的要点，不复制完整 API 文档。

## 复用入口

从项目根目录运行以下脚本只查询当前工程和失败模块，不启动或改变服务：

```bash
.venv-image-to-psd/Scripts/python .claude/skills/psd2live-motion-review/scripts/mcp_workflow.py   # Linux: .venv-image-to-psd/bin/python
```

首次会缓存固定版本的官方 `mcp_proxy.py`，后续无需下载。连接文件只放 `endpoint`、`token`，不输出凭据。`Client.edit` 自动获取最新 state；`Client.call` 自动等待后台任务并返回 `(data, images)`。不要再次手写 JSON-RPC、轮询和图片解码。

在本次操作脚本中导入工具，一次连接执行一组相依操作：

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path('.claude/skills/psd2live-motion-review/scripts').resolve()))
from mcp_workflow import connect, contracts, render_poses

with connect() as client:
    schemas = contracts(client, ['view_render_poses', 'object_edit_appearance'])
    overview = client.call('workspace_overview', {'limit': 50})[0]
    # 使用实际画布与参数范围；先查默认姿态，避免假设模型一定有人形参数。
    width, height = overview['canvas']
    render_poses(client, [{}], 'neutral', {
        'mode': 'canvas_rect', 'left': 0, 'top': 0,
        'width': width, 'height': height,
    })
```

角色脚本只组织具体素材、参数和动作。MCP 通用逻辑使用技能脚本；不要复制一个角色的 `m7`、`m21`、图层序号和绝对路径。

## 先用正确操作

| 目的 | 已验证入口与注意点 |
| --- | --- |
| 查生成器配置、失败原因 | `modifier_stack` 的 `entries`，读取 `id/type/status/error/config`；本次没有 `modifier_get` 或 `modifier_inspect` |
| 查对象和图层 | `workspace_inspect(scope='objects', offset=..., limit=64)` 分页；图层对应关系看对象的 `layerId` |
| 搜索操作 | `workspace_list_operations` 使用符合实际 Schema 的分页范围；本次用 `limit=50`，`100` 被拒绝 |
| 网格绑定到变形器 | `object_edit_appearance`：`action='bind', kind='mesh', space='canvas', parent_id=<真实变形器ID>`；保持默认画布位置 |
| 组织层级移动 | `rig_edit_structure` 的 mesh `move` 面向部件组织关系，不能拿它给网格换变形器；否则会报 `Parent part not found` |
| 眼部左右拆分 | 先 `source_get_components` 看每块的画布位置，再 `source_split_components` 设置 names、piece_ids、sides；不要假设分块数组按左右排序 |
| 静态多姿态渲染 | `view_render_poses` 使用 `viewport + poses`，最多 9 个姿态；`include_layer_ids` 从实际生成网格提取，不能直接传源图层表 |
| 原生动作采样 | `view_sample_motion` 使用 `rect + frames[{time,parameters}] + samples + state`，不是 clip ID；frames 2–32 个，samples 1–9 个，时域 0–10 秒；轨迹至少指定一个实际参数，全空字典会被拒绝 |
| 导出 | `project_export_target.settings` 的值为字符串，如 `{'clip': clip_id, 'fps': '24', 'size': '640'}` |

网格换变形器的请求示意（替换真实 ID，再按当前契约调用）：

```python
client.edit('object_edit_appearance', edits=[{
    'action': 'bind', 'kind': 'mesh', 'id': mesh_id,
    'parent_id': deformer_id, 'space': 'canvas',
}])
```

## 避免已发生的返工

- **空层渲染失败**：本次 19 层标准 PSD 的空占位层导致 `Unknown included layer IDs`。静态渲染可由 `render_poses` 自动筛选实际网格。原生采样没有 `include_layer_ids`；已授权制作/修复时，在绑定副本中排除经 Alpha 检查确认全空的源层。只审核既有工程时，不为通过采样而删除层，改用明确图层 ID 的静态渲染和已有 clip 导出取证，并说明原生采样限制。不能删除实际有内容但暂时无网格的层。
- **输入矩形与返回矩形不同**：动作采样输入 `rect` 按 `[left, top, width, height]`；返回 `canvasRect` 为边界坐标。固定视口时核对返回范围，避免把 right/bottom 当宽高而裁掉脚掌。
- **中途新增素材生成第二套 scaffold**：先备齐张嘴等素材，再生成初始绑定。已有工程新增层时查看捕获目标与模块状态，不为该单层重复创建整套人形预设。
- **切换模式残留配置**：直接把 fitted 改为 legacy 却保留 `values.style`，本次导致 `Unknown face/legacy value: style`。模式切换按目标模式重新选择适用字段，别把旧 config 原封不动带过去。
- **参数改了，旧动作还引用它**：disabled 的旧模板仍可能占用动作名，或引用已移除的 `ParamA`，使新动作写入失败。用 `motion_get` 检查现有曲线、参数及重名；只移除被本次替换且已确认失效的模板，保留用户动作。
- **生成器管理的关键形不能 copy**：先改生成器自身设置；确需精修时查询 `modifier_apply_plan(id, scope='prefix')` 的 `can_apply/blockers`，处理真实阻碍并保存检查点后再固化。固化后重读 ID、轴和默认值，再分批修改。不要默认固化全部或把所有非中立形抹成默认形。
- **查询 settings 返回契约错误**：本次 `workspace_inspect(scope='settings')` 报 `drawOrderStep: unknown field`。是当前版本的返回契约问题；查看 `modifier_stack` 和目标对象继续定位，不反复重试同一查询，也不把错误当作工程损坏。

## 已踩过的坑（眼口修复，PSD2Live 3.9）

| 现象 / 报错 | 原因 | 直接这样做 |
| --- | --- | --- |
| 半闭眼时虹膜被削成一片、眼皮成硬黑楔、头轮廓出缺口 | eye 模块在 EyeOpen 中间值把眼白压扁 | `face_fixes.py`：眼白 `reset all_keys` 取消压扁，闭眼图透明度在 0.3→0.55 之间切换 |
| 闭嘴线上方有虚线、嘴周有色块 | 闭嘴线层带肤色补丁，补丁边缘变形 | `clean_face_parts.py --line`：只留嘴缝 |
| 微张嘴时出现两条嘴、嘴角黑色撕裂 | 闭嘴线不消失；小开口形状被模块挤出尖角 | `face_fixes.py`：嘴线淡出、张嘴淡入；0.05/0.25/0.5 用完全张嘴形状 `paste` 后 `rig_deform scale` 压扁 |
| 去掉张嘴毛边后，闭嘴时露出一条嘴缝 | 原来靠肤色毛边遮住压扁后的张嘴图 | 张嘴图在 MouthOpenY=0 透明度设 0（同上脚本） |
| `project_reload_psd` 报“已有图层被删除” | 图层按序号对应，中间插层等于改了结构 | 新层只追加在 PSD 末尾，再用 `layer_reorder`/绘制顺序调整 |
| 往眼睛变形器下导入网格后 eye 模块 failed（`SHARED_FRAME`），眨眼/视线参数消失 | 生成的眼部框架不允许放手动网格 | 不要往生成的眼部变形器里放东西；`layer_delete` 删掉即恢复 |
| 把网格挂到上一级脸部变形器，转头时与眼球错位成重影 | 眼部变形器有自己的转头关键形 | 需要跟眼球走的像素（如眼皮边）留在眼白层里 |
| `keyform_apply set` 报 `KEY_INCOMPLETE` | key 必须写全该对象所有几何轴 | 按 `workspace_inspect(target)` 的 `axes` 列出全部组合逐个写 |
| `seed` 返回 applied False、没有新关键帧 | seed 只在已有关键帧上取值 | 用 `author_axis` 加关键帧，位移给极小值（如 `[0, 0.0005]`）；零位移视为无变化 |
| `multi_key` 报“no keyform matches”，或只写进了 0 和 1 | 透明度写进单独轨道，第一次写入决定轨道有哪些关键帧 | 透明度用 `set` 在每个几何组合上写（`face_fixes.set_opacity`）；`ranges` 里的小数先转 float32 |
| `view_render_poses` 报 poses 长度超限 | 一次最多 9 个姿态 | 分两张图 |
| `author_axis` 一次 shapes 太多 | 上限 64 | 分批（脚本按 60 一批） |
| `author_axis` 报 `position deltas size mismatch: expected N, got 2N` | 网格被重载重建后顶点数与旧关键形不一致（本角色闭眼图 86/172） | 不再给它加新关键帧，改用已有关键帧（如 eye 模块自带的 0.433）写透明度；确需新关键帧时先 `keyform_apply reset all_keys` 或重建该层网格 |
| 重载 PSD 后 `mouth.interior-depth` failed | 张嘴网格被重建过 | 本角色不影响画面，可忽略；记录即可 |

## 动作与交付

只为已有参数创建曲线，范围取实际工程；循环动作核对末值、首值及衔接速度。短促眨眼应包含闭眼时刻，不能只取均匀样本。输入控制轨迹经 `view_sample_motion` 验证，已有完整 clip 用导出 GIF/序列帧检查。

```bash
.venv-image-to-psd/Scripts/python .claude/skills/psd2live-motion-review/scripts/review_gifs.py
```

脚本依赖 Pillow、NumPy；无需命令行参数，默认读取 `outputs/动作预览/`。输出每个 GIF 的重点帧拼图和统计。统计仅辅助发现突变：首尾差小于最大相邻帧差不等于循环自然，静止不动也会得到低差异。

文件名/ID 应在最终批量导出前定好。若使用 `object_convert_id`，以对象表中的真实 ID 建立明确映射并复核冲突；不要假设所有 modifier ID 都能按同一种十六进制格式解码。导出后检查 `.model3.json` 的贴图、物理和动作引用；本次导出把所有动作归到 Idle，按交付用途整理分组。保存重开、一次原生采样和最终文件完整性检查通过后，不重复做无变化的验证。
