"""将整套技能安装到同一目录；参数直接在下面修改。"""

import shutil
from pathlib import Path


SOURCE_DIR = Path(__file__).resolve().parents[1] / ".claude/skills"
TARGET_DIR = Path.home() / ".claude/skills"  # 也可指定其他工具的技能目录。
SKILL_NAMES = (
    "live2d-workflow", "live2d-image-gen", "live2d-character-art",
    "image-to-psd", "psd2live-rigging", "psd2live-motion-review",
    "dshgo-companion-pack", "code-to-3d-live2d",
)


def main():
    # 先检查全部目标，避免覆盖已有技能或漏装依赖。
    for name in SKILL_NAMES:
        if not (SOURCE_DIR / name / "SKILL.md").is_file():
            raise SystemExit(f"缺少技能：{name}")
        if (TARGET_DIR / name).exists():
            raise SystemExit(f"目标已存在，请备份并移开后重试：{TARGET_DIR / name}")
    for name in SKILL_NAMES:
        shutil.copytree(
            SOURCE_DIR / name, TARGET_DIR / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.local.json", ".env", ".env.*"),
        )
    print(f"已安装 {len(SKILL_NAMES)} 个技能：{TARGET_DIR}")


if __name__ == "__main__":
    main()
