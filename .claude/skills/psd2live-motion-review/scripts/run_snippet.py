"""一次连接执行一个片段文件，减少每轮重复写连接代码。片段里可直接用：
c（已连接客户端）、ROOT（项目根）、J(x)（截断打印）、objects、render_poses、capture、contracts、preflight。
用法：<python> .claude/skills/psd2live-motion-review/scripts/run_snippet.py work/<角色>/s_xxx.py
把“查询→修改→渲染验证”写进同一个片段，一轮完成，不要拆成多次调用。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_workflow import PROJECT_DIR, capture, connect, contracts, objects, preflight, render_poses  # noqa: E402,F401

ROOT = PROJECT_DIR


def J(x, n=3000):
    print(json.dumps(x, ensure_ascii=False)[:n])


if __name__ == '__main__':
    code = Path(sys.argv[1]).read_text(encoding='utf-8')
    with connect() as c:
        exec(compile(code, sys.argv[1], 'exec'))
