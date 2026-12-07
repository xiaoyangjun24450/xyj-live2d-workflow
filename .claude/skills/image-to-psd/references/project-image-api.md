# 本地配置与独立生图脚本

在项目根目录的 `image-api.local.json` 填写 `base_url` 和 `api_key`。该文件已被 Git 忽略；迁移项目时从 `image-api.example.json` 复制一份。配置只用于本脚本，不修改全局 OpenAI 设置。

默认 URL 沿用 `https://moacode.org/v1`；如需 OpenAI 官方直连，填写 `https://api.openai.com/v1` 及对应密钥。不要自动替用户切换服务。

编辑 `scripts/generate_image.py` 顶部变量：

- `MODEL`：接口实际支持的模型，默认沿用 `gpt-image-2`。
- `PROMPT`：本次生图或补画要求。
- `INPUT_IMAGE`：无参考图设为 `None`；参考图编辑填写本地图片路径。
- `OUTPUT_IMAGE`、`SIZE`：输出路径及接口支持的尺寸。

从项目根目录运行，无需命令行参数：

```bash
.venv-image-to-psd/Scripts/python .claude/skills/image-to-psd/scripts/generate_image.py   # Linux: bin/python
```

依赖为 `openai`。脚本分别调用 Images 的生成/编辑接口，支持 base64 和 URL 图片响应。第三方接口兼容性以实际调用为准；失败时不自动更换接口或重复请求。不要打印、提交或把本地配置复制进报告，反馈 API 错误时隐去凭据与签名链接。

图片生成成功只代表获得素材；仍按现有技能执行真实分割、补形、透明度检查与 PSD 导出。PNG 文件扩展名不能证明背景透明。

PSD 导出仍使用原脚本和项目虚拟环境，依赖 `pillow numpy psd-tools`，SVG 输入时才需要 `cairosvg`。
