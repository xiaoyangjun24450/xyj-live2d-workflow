"""复用官方 MCP 客户端，读取工程、查询契约并保存审核图。直接运行只做查询。"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
from urllib.request import urlopen


# 从角色项目目录运行，让各项目的素材与输出互不混用。
PROJECT_DIR = Path.cwd()
MCP_DIR = PROJECT_DIR / ".psd2live-mcp"  # 已有共享服务时改为其配置目录绝对路径。
CONNECTION_FILE = MCP_DIR / "connection.local.json"
REVIEW_DIR = PROJECT_DIR / "work/motion-review"
CLIENT_FILE = MCP_DIR / "cache/mcp_proxy.py"
# 固定本次验证过的上游版本，避免每次下载 main 后行为悄悄变化。
CLIENT_COMMIT = "7de53d671756aa5c7765f74238e8542e6ba31b29"
CLIENT_SHA256 = "ae6df5898bc9927f2fbad6ce93f22ff14430210164cf080ea5395a093686692c"
CLIENT_URL = f"https://raw.githubusercontent.com/tsunehimatoi/psd2live/{CLIENT_COMMIT}/tools/mcp_proxy.py"


def connect():
    config = json.loads(CONNECTION_FILE.read_text(encoding="utf-8"))
    # 上游关闭会话时会读取模块级端点，所以先设置环境再导入模块。
    os.environ["PSD2LIVE_MCP_ENDPOINT"] = config["endpoint"]
    os.environ["PSD2LIVE_MCP_TOKEN"] = config["token"]
    if CLIENT_FILE.exists():
        content = CLIENT_FILE.read_bytes()
    else:
        with urlopen(CLIENT_URL, timeout=30) as response:
            content = response.read()
    if hashlib.sha256(content).hexdigest() != CLIENT_SHA256:
        raise RuntimeError("上游客户端校验不符，请核对版本；未执行该文件。")
    if not CLIENT_FILE.exists():
        CLIENT_FILE.parent.mkdir(parents=True, exist_ok=True)
        CLIENT_FILE.write_bytes(content)
    spec = importlib.util.spec_from_file_location("psd2live_official_client", CLIENT_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Client(timeout=120)


def contracts(client, names):
    """每批任务只查询一次所需操作，调用方保留返回值，不反复打印整个 Schema。"""
    result = {}
    for name in names:
        value = client.call("workspace_get_operation", {"id": name})[0]
        result[name] = {
            "description": value["description"],
            "request_schema": value["request_schema"],
            "batchable": value["batchable"],
            "job_backed": value["job_backed"],
        }
    return result


def objects(client):
    """按页读取，避免角色对象多于一页时漏掉渲染部件。"""
    items = []
    while True:
        page = client.call("workspace_inspect", {
            "scope": "objects", "offset": len(items), "limit": 64,
        })[0]
        items.extend(page["items"])
        if len(items) >= page["total"] or not page["items"]:
            return items


def render_layer_ids(client):
    # 源图层表含空占位层；真正可渲染的 layerId 来自生成后的网格。
    return list(dict.fromkeys(item["layerId"] for item in objects(client)
                              if item["target"].startswith("mesh:") and "layerId" in item))


def capture(client, operation, request, name):
    data, images = client.call(operation, request)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    record = {"operation": operation, "request": request, "result": data}
    (REVIEW_DIR / f"{name}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    for index, image in enumerate(images):
        (REVIEW_DIR / f"{name}-{index}.png").write_bytes(image)
    print(f"{name}：已保存 {len(images)} 张审核图")
    return data


def render_poses(client, poses, name, viewport, size=1200):
    return capture(client, "view_render_poses", {
        "viewport": viewport, "poses": poses,
        "include_layer_ids": render_layer_ids(client),
        "columns": min(3, len(poses)), "target_long_edge": size,
        "background": "checkerboard",
    }, name)


def preflight(client):
    overview = client.call("workspace_overview", {"limit": 50})[0]
    result = {"loaded": overview["loaded"], "project_id": overview["project_id"]}
    if overview["loaded"]:
        stack = client.call("modifier_stack")[0]
        result.update({
            "canvas": overview["canvas"],
            "parameters": overview["parameters"]["total"],
            "motions": overview["motions"]["total"],
            "render_layers": render_layer_ids(client),
            "binding_problems": [
                {"id": entry["id"], "type": entry["type"],
                 "status": entry["status"], "error": entry.get("error")}
                for entry in stack["entries"]
                if entry["enabled"] and entry["status"] in ("failed", "missing_dependency")
            ],
        })
    return result


if __name__ == "__main__":
    with connect() as client:
        print(json.dumps(preflight(client), ensure_ascii=False, indent=2))
