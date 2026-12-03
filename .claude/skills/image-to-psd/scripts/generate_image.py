"""读取本地接口配置，生成图片或根据参考图编辑图片。"""

import base64
import json
from pathlib import Path
from urllib.request import urlopen

from openai import OpenAI


PROJECT_DIR = Path(__file__).resolve().parents[4]
CONFIG_FILE = PROJECT_DIR / "image-api.local.json"

# 直接修改这些变量；有参考图时走编辑接口，否则走文生图接口。
MODEL = "gpt-image-2"
PROMPT = "绘制一张正面站立的动漫角色立绘，背景纯色，完整保留人物。"
INPUT_IMAGE = None  # 例如 PROJECT_DIR / "work/naifu/reference.png"
OUTPUT_IMAGE = PROJECT_DIR / "work/generated.png"
SIZE = "1024x1024"


def main():
    config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    if not config["base_url"] or not config["api_key"]:
        raise SystemExit("请先在 image-api.local.json 填写 base_url 和 api_key。")

    # 禁用自动重试，避免生图超时后不知情地重复提交付费请求。
    with OpenAI(base_url=config["base_url"], api_key=config["api_key"],
                max_retries=0, timeout=300) as client:
        options = {"model": MODEL, "prompt": PROMPT, "size": SIZE, "n": 1}
        if INPUT_IMAGE is None:
            result = client.images.generate(**options)
        else:
            with Path(INPUT_IMAGE).open("rb") as source:
                result = client.images.edit(image=source, **options)

    # 兼容返回图片内容和临时下载链接的接口，不输出响应或下载链接。
    picture = result.data[0]
    if picture.b64_json:
        content = base64.b64decode(picture.b64_json)
    elif picture.url:
        with urlopen(picture.url, timeout=120) as response:
            content = response.read()
    else:
        raise RuntimeError("接口未返回图片内容或下载链接。")

    OUTPUT_IMAGE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_IMAGE.write_bytes(content)
    print(f"图片已保存：{OUTPUT_IMAGE}")


if __name__ == "__main__":
    main()
