# dsh-Go 伙伴包规则摘要（来自 docs/live2d/README.md）

- 只支持 moc3（Cubism 3+），moc 版本枚举 1–6；Cubism 2 的 .moc/model.json 会被拒绝。
- zip 根目录直接放模型内容（或仅一层顶级文件夹）；必须有 `.model3.json`。
- 白名单扩展名：.json .moc3 .png .jpg .jpeg .webp .wav .mp3 .txt .md；.cmo3/.psd 等会被静默忽略。
- 路径：不能有 `..`、绝对路径、反斜杠、软链接；大小写归一后不能重名。
- 上限：本地导入 400MB / 4000 文件；创意工坊更严：单文件 32MiB、贴图边长 ≤8192、解压 ≤256MiB、压缩 ≤50MiB。
- 不要放 `runtime/`。
- `character.json`（可选但强烈建议）：schema、model、name/author/license/source、framing{zoom,y}、mark[x,y]、tail、zones、emotions、actions。
  - zones：`{id: head|face|body|tail|legs, from, to}`，from=(1-top)/2、to=(1-bottom)/2，模型矩阵空间，0≤from<to≤1。模型高度归一为 2 时等价于 画布y/画布高。
  - emotions：情绪名 → `{expression: exp3 的 Name, face: 标准参数增量, gaze: [x,y]}`；face 里不能写 EyeLOpen/EyeROpen。
- 四个核心参数（ParamAngleX/AngleY/EyeLOpen/MouthOpenY）齐全、zones 和 emotions 都配好后，应用不会触发 AI 适配。
