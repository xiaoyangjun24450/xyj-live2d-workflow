"""在角色项目目录运行。首次复制可编辑源码，后续每次在新目录生成候选。"""
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime


PROJECT = Path.cwd()
SKILL = Path(__file__).resolve().parents[1]
WORK = PROJECT / 'work/code-to-3d-live2d'
SRC = WORK / 'src'
DEPS = PROJECT / 'work/deps'


def route():
    file = PROJECT / 'input/REQUIREMENTS.md'
    if not file.is_file():
        raise SystemExit('未找到 input/REQUIREMENTS.md。核对项目目录，返回 live2d-workflow 确认需求。')
    # 只看当前记录，不从历史消息或推荐理由推断用户已选择。
    header = file.read_text(encoding='utf-8-sig').splitlines()[:4]
    status = {}
    for line in header:
        key, _, value = line.partition('=')
        status[key.strip()] = value.strip()
    if not status.get('需求版本') or status.get('需求状态') != '已确认':
        raise SystemExit('需求尚未确认或缺少当前记录。请按 live2d-workflow 核实版本与确认依据。')
    if status.get('制作路线', '').lower() != 'code-to-3d-live2d' or not status.get('路线依据'):
        raise SystemExit('没有已选三渲二的记录。返回 live2d-workflow 核对实际选择，不能按推荐自动执行。')
    return status


def check(cfg):
    if not cfg.NAME.strip() or re.search(r'[\\/:*?"<>|\x00-\x1f]', cfg.NAME) or cfg.NAME in ('.', '..'):
        raise SystemExit('请在项目 settings.py 填写可用作文件名的 NAME。')
    if not re.fullmatch('[a-z][a-z0-9_-]*', cfg.SLUG):
        raise SystemExit('请填写小写英文开头的 SLUG，例如 qingtuan。')
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise SystemExit('此模板的原生预览使用 Linux x86-64 库。请核对当前平台与 native.py。')
    commands = ['java', 'javac', 'gcc', 'g++']
    modules = ['numpy', 'scipy', 'PIL', 'cv2', 'skimage']
    if cfg.ACTION_IDS:
        commands.append('ffmpeg')
    if cfg.MAKE_GLB:
        modules.append('trimesh')
    if cfg.MAKE_PSD:
        modules.append('psd_tools')
    missing = [name for name in commands if not shutil.which(name)]
    missing += [name for name in modules if importlib.util.find_spec(name) is None]
    if not list(cfg.APP_DIR.glob('psd2live-[0-9]*.jar')):
        missing.append(f'PSD2Live 库 {cfg.APP_DIR}')
    if (cfg.ACTION_IDS or cfg.EMOTION_IDS) and not Path(cfg.FONT).is_file():
        missing.append(f'字体 {cfg.FONT}')
    if missing:
        raise SystemExit('请按 references/setup.md 补齐依赖或修改项目配置，缺少 ' + '、'.join(missing))


def main():
    status = route()
    if not SRC.exists():
        shutil.copytree(SKILL/'assets/src', SRC, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        print(f'已初始化。请按已确认需求编辑 {SRC / "settings.py"} 和造型，再运行同一条命令。')
        return

    # 模板始终只读。每次构建都从当前项目副本开始，避免混入上一次的模型、动作或 ZIP。
    sys.path[:0] = [str(SRC), str(DEPS)]
    import settings
    check(settings)
    import motions
    run_dir = WORK / datetime.now().strftime('run-%Y%m%d-%H%M%S-%f')
    print(f'本次候选目录 {run_dir}', flush=True)
    shutil.copytree(SRC, run_dir/'src', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    (run_dir/'work').mkdir()
    env = os.environ.copy()
    env['PYTHONPATH'] = str(DEPS) + os.pathsep + env.get('PYTHONPATH', '')
    steps = ['build.py', 'preview.py']
    if settings.MAKE_GLB:
        steps.extend(['poses.py', 'views.py'])
    for step in steps:
        print(f'运行 {step}', flush=True)
        subprocess.run([sys.executable, '-B', '-u', f'src/{step}'], cwd=run_dir, env=env, check=True)

    result = run_dir/'output'
    model = result/'Live2D'/f'{settings.SLUG}.model3.json'
    files = json.loads(model.read_text(encoding='utf-8'))['FileReferences']
    assert set(files['Motions']) == {motions.ACTION_NAMES[k] for k in settings.ACTION_IDS}
    assert {item['Name'] for item in files['Expressions']} == {motions.EMOTION_NAMES[k] for k in settings.EMOTION_IDS}
    record = dict(status, 角色=settings.NAME, 动作=settings.ACTION_IDS, 情绪=settings.EMOTION_IDS,
                  候选文件=sorted(p.name for p in result.iterdir()), 视觉审核='待检查')
    (run_dir/'RESULT.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'候选已生成，请检查 {result} 和 {run_dir / "work"}。视觉审核前不交付。')


if __name__ == '__main__':
    main()
