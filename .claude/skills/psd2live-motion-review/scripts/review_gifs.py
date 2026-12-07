"""流式检查 GIF 全部帧，输出重点帧拼图和变化统计，不自动判断动作是否自然。"""

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


# 从当前角色项目读取预览，审核证据也保存到同一项目。
PROJECT_DIR = Path.cwd()
INPUT_DIR = PROJECT_DIR / "output/动作预览"
OUTPUT_DIR = PROJECT_DIR / "work/motion-review/gif-review"
UNIFORM_SAMPLES = 12
TOP_CHANGES = 3
TILE_WIDTH = 240
TILE_HEIGHT = 320


def review(path, output_dir):
    times = []
    differences = []
    elapsed = 0.0
    previous = None
    with Image.open(path) as animation:
        count = animation.n_frames
        for index in range(count):
            animation.seek(index)
            # 合成到同一底色再比较；透明像素的无效 RGB 不应影响差异统计。
            rgba = animation.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (243, 240, 232, 255))
            frame = Image.alpha_composite(background, rgba).convert("RGB")
            pixels = np.asarray(frame, dtype=np.int16)
            times.append(round(elapsed, 4))
            elapsed += animation.info.get("duration", 0) / 1000
            if previous is None:
                first = pixels.copy()
            else:
                differences.append(float(np.abs(pixels - previous).mean()))
            previous = pixels
        seam = float(np.abs(previous - first).mean())

        indices = {round(i * (count - 1) / (UNIFORM_SAMPLES - 1))
                   for i in range(UNIFORM_SAMPLES)}
        # 均匀抽帧可能漏掉短促眨眼；补看变化最大位置前后的连续帧。
        peaks = sorted(range(len(differences)), key=lambda i: differences[i], reverse=True)[:TOP_CHANGES]
        for peak in peaks:
            indices.update(range(max(0, peak - 1), min(count, peak + 4)))
        indices.update([0, count - 1])
        indices = sorted(indices)
        board = Image.new("RGB", (TILE_WIDTH * 4, TILE_HEIGHT * math.ceil(len(indices) / 4)), (243, 240, 232))
        draw = ImageDraw.Draw(board)
        for slot, index in enumerate(indices):
            animation.seek(index)
            thumbnail = animation.convert("RGBA")
            thumbnail.thumbnail((TILE_WIDTH - 16, TILE_HEIGHT - 34))
            x = (slot % 4) * TILE_WIDTH
            y = (slot // 4) * TILE_HEIGHT
            board.paste(thumbnail, (x + (TILE_WIDTH - thumbnail.width) // 2, y + 26), thumbnail)
            draw.text((x + 8, y + 6), f"#{index}  {times[index]:.2f}s", fill="black")

    result = {
        "source": str(path.resolve()), "frames": count, "duration_seconds": round(elapsed, 4),
        "selected_frames": indices, "frame_times_seconds": times,
        "adjacent_mean_rgb_difference": differences, "loop_seam_difference": seam,
        "largest_adjacent_difference": max(differences, default=0),
        "requires_visual_review": True,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    board.save(output_dir / "frames.jpg")
    (output_dir / "metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main():
    paths = sorted(INPUT_DIR.rglob("*.gif"))
    if not paths:
        raise SystemExit(f"没有找到 GIF：{INPUT_DIR}")
    for path in paths:
        relative = path.relative_to(INPUT_DIR).with_suffix("")
        result = review(path, OUTPUT_DIR / relative)
        print(f"{relative}：{result['frames']} 帧，重点抽取 {len(result['selected_frames'])} 帧；需看图判断")


if __name__ == "__main__":
    main()
