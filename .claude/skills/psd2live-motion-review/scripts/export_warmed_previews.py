"""复用工程里的循环动作，导出预热后的稳定周期。参数直接在下面填写。"""

import copy
from uuid import uuid4

from PIL import Image

from mcp_workflow import PROJECT_DIR, connect


CLIP_IDS = []  # 填写当前工程中需要导出的真实动作 ID，不使用动作显示名猜测。
WARMUP_CYCLES = 1
FPS = 24
SIZE = 768
OUTPUT_DIR = PROJECT_DIR / "outputs/动作预览"
TEMP_DIR = PROJECT_DIR / "work/motion-review/warmed"


def repeat_clip(original, temporary_id):
    clip = copy.deepcopy(original)
    duration = original["duration"]
    clip.update(id=temporary_id, name=temporary_id, duration=duration * (WARMUP_CYCLES + 1),
                loop=False, fade_in=0, fade_out=0)
    for curve in clip["curves"]:
        keys = copy.deepcopy(curve["keys"])
        for cycle in range(1, WARMUP_CYCLES + 1):
            for key in keys:
                # 周期边界只留一个关键帧，要求原曲线首尾已闭合。
                if key["time"] > 0:
                    item = copy.deepcopy(key)
                    item["time"] += duration * cycle
                    curve["keys"].append(item)
    if clip.get("events"):
        raise ValueError("含事件的动作需要单独确认重复播放语义，本脚本不自动重复事件。")
    return clip


def trim_cycle(source, destination, duration):
    start = round(duration * WARMUP_CYCLES * FPS)
    count = round(duration * FPS)
    frames = []
    durations = []
    with Image.open(source) as animation:
        for index in range(start, start + count):
            animation.seek(index)
            frames.append(animation.convert("RGB"))
            durations.append(animation.info.get("duration", round(1000 / FPS)))
    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, optimize=False)
    return count


def main():
    if not CLIP_IDS:
        raise SystemExit("请先在脚本顶部填写 CLIP_IDS；当前没有修改工程。")
    with connect() as client:
        for index, clip_id in enumerate(CLIP_IDS):
            original = client.call("motion_get", {"id": clip_id})[0]["clip"]
            if not original.get("loop") or original["duration"] <= 0:
                raise ValueError(f"不是有效循环动作：{clip_id}")
            temporary_id = "ReviewWarmup_" + uuid4().hex[:12]
            clip = repeat_clip(original, temporary_id)
            client.edit("motion_put", clip=clip)
            try:
                directory = (TEMP_DIR / temporary_id).resolve()
                result = client.edit("project_export_target", target="gif", output_directory=str(directory),
                                     settings={"clip": temporary_id, "fps": str(FPS), "size": str(SIZE),
                                               "physics": "true", "background": "FFF3F0E8"})
                source = directory / next(name for name in result["files"] if name.endswith(".gif"))
                # 文件名不依赖角色名称；列表位置和真实动作 ID 在输出中对应。
                destination = OUTPUT_DIR / f"motion-{index + 1}.gif"
                count = trim_cycle(source, destination, original["duration"])
                print(f"{clip_id} → {destination}，{count} 帧")
            finally:
                client.edit("motion_delete", id=temporary_id)


if __name__ == "__main__":
    main()
