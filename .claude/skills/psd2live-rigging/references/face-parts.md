# 绑定副本的五官规则

- 绑定副本按控制需要拆左右：`eyewhite-l/r`、`irides-l/r`、`eye close-l/r`、`facedetail mouth line`（闭嘴线）、`mouth open`（张嘴）。
- 闭嘴线层**只放嘴缝**，不要带肤色补丁；张嘴层**不要带肤色毛边**；眼白不能有灰斑。拆好后统一跑：

  ```bash
  <python> <技能目录>/image-to-psd/scripts/clean_face_parts.py --src work/rig --dst work/rig     --face face.png --line "mouth.png" --open "mouth open.png" --eyewhite eyewhite-l.png eyewhite-r.png
  ```
- `--src` 与 `--dst` 可以相同：脚本会先把原图备份到 `<src>/_before_clean/`，重复运行总是从备份重新处理。张嘴层边缘保留约 1px 软边是有意的（防锯齿），不是毛边残留。脸层嘴部补洞条纹只做轻度抹平，若仍明显，局部手修或重画脸层。
- 需要跟眼球一起动的像素（眼皮边、眼包轮廓）留在眼白层里，不要拆成单独图层：PSD2Live 不允许在生成的眼部变形器里放额外网格。
- 闭眼图要能完全盖住睁眼的眼白和虹膜，眨眼靠透明度切换。

