"""只编辑项目工作副本。先填角色与范围，再按需要调整下方的造型。"""
from pathlib import Path

NAME = ''               # 角色显示名，也是工程文件名，如「青团」
SLUG = ''               # 小写英文开头，可含数字、下划线、短横线，如 qingtuan
# 可选 nod, nodSmall, shake, tilt, tiltLeft, lookUp, recoil, sway, stretch, yawn。
# 仅在明确要求替换默认入口时选 duck（捧腹大笑）和 wave（下蹲比心）。
ACTION_IDS = []         # 例如 ['nod', 'sway']，空列表表示无动作文件
# 可选 calm, happy, shy, sad, angry, surprised, confused, smug, sleepy, worried。
EMOTION_IDS = []        # 例如 ['calm', 'happy']，空列表表示无情绪文件
DSH_GO = False          # 用户要求伙伴包时才开启
MAKE_PSD = False        # 中立姿态分层副本
MAKE_GLB = False        # 静态三维姿势与侧面检查图

# RGB 分别控制身体、肚皮、手脚和虹膜。造型不同的角色还要调整 sculpt.py。
BODY_RGB = (255, 210, 45)
BELLY_RGB = (255, 240, 196)
PAW_RGB = (106, 90, 59)
IRIS_RGB = (143, 212, 41)

# 正面全身，画布 1024×1536。按「纵坐标、半径」从头顶排到臀部。
PROFILE = [(112,0), (125,81), (174,141), (259,168), (370,215), (500,289),
           (656,349), (787,365), (917,340), (1010,281), (1086,166), (1112,0)]
# 触摸区上、下边界使用中立姿态的画布纵坐标，改造型后重新量取。
ZONES = [('head',112,260), ('face',260,400), ('body',400,1090), ('legs',1090,1450)]

# 模板使用本机 PSD2Live 3.9.0 的库。改路径时同时核实库版本和平台。
APP_DIR = Path('/opt/psd2live/lib/app')
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
