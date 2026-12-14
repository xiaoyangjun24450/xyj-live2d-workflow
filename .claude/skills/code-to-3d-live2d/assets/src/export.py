"""从本项目生成的网格和图集导出 Live2D 模型与编辑工程。"""
import json
from pathlib import Path
from subprocess import run

from motions import ACTION_NAMES, ACTIONS, motion_file
from settings import APP_DIR, NAME, SLUG

PROJECT = Path(__file__).resolve().parents[1]
LIB = APP_DIR / "*"
BUILD = PROJECT / "work/encoder"


def export():
    BUILD.mkdir(parents=True, exist_ok=True)
    # 时间线与伙伴包使用同一组贝塞尔段，保证两个版本的动作一致。
    clips = []
    for key, action in ACTIONS.items():
        motion = motion_file(action)
        clips.append({"id": key, "name": ACTION_NAMES[key], "duration": motion["Meta"]["Duration"],
                      "curves": motion["Curves"]})
    # 用数据文件传递项目名和动作，所有角色共用同一份 Java 源码。
    config = {"name": NAME, "slug": SLUG, "clips": clips}
    (BUILD / "export.json").write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")

    run(["javac", "-proc:none", "-cp", LIB, "-d", BUILD, "src/Export.java"], cwd=PROJECT, check=True)
    run(["java", "-cp", f"{BUILD}:{LIB}", "Export"], cwd=PROJECT, check=True)


if __name__ == "__main__":
    export()
