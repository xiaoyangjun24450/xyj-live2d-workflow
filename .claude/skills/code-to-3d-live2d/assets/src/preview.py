"""按实际动作曲线驱动导出的 MOC3，保存连续预览、代表帧和支撑点记录。"""
import json
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from native import Model
from settings import FONT, SLUG
from motions import ACTIONS, ACTION_NAMES, EMOTIONS, EMOTION_NAMES, OUTPUT, pose

WORK = OUTPUT.parent/'work'
WIDTH = 600
FPS = 30
KEY_TIME = {'duck': .5, 'wave': .5, 'nod': .38, 'nodSmall': .38, 'shake': .39,
            'tilt': .26, 'tiltLeft': .26, 'lookUp': .35, 'recoil': .22,
            'sway': .62, 'stretch': .47, 'yawn': .43}


def soles(image):
    # 先去掉低透明度的参考区和抗锯齿边，再量每只脚底部 12 行的左右边界。
    alpha = np.asarray(image.getchannel('A'))
    result = []
    for side, half in enumerate(np.hsplit(alpha, 2)):
        mask = half >= 128
        bottom = int(np.flatnonzero(mask.any(axis=1))[-1])
        xs = np.flatnonzero(mask[bottom-11:bottom+1].any(axis=0))
        offset = side*half.shape[1]
        result.append([int(xs[0])+offset, int(xs[-1])+offset, bottom])
    return result


def stage(neutral, white=False):
    # 投影只放在预览底图里，始终以中立时的接地点为准。
    width, height = neutral.size
    y, x = np.ogrid[:height, :width]
    feet = soles(neutral)
    ground = (feet[0][2]+feet[1][2])/2
    shadow = .25*np.exp(-((x-width*.5)/(width*.35))**2-((y-ground)/(.03*width))**2)
    for left, right, bottom in feet:
        center = (left+right)/2
        radius = (right-left)*.56
        shadow += .65*np.exp(-((x-center)/radius)**2-((y-bottom+2)/(.011*width))**2)
        shadow += .38*np.exp(-((x-center)/(.83*radius))**2-((y-bottom+1)/(.005*width))**2)
    shadow *= np.clip(np.minimum(x, width-1-x)/(.09*width), 0, 1)
    if white:
        color = [255, 255, 255] - (np.sin(np.pi*y/height*.58)**3)[:, :, None] * [5, 6, 9]
    else:
        light = (1-(2*x/width-1)**2)**1.3*np.sin(np.pi*y/height)**1.8
        color = [219, 237, 231]+light[:, :, None]*[36, 17, 9]
    color = color - shadow[:, :, None]*[54, 52, 48]
    return Image.fromarray(color.astype('uint8'))


def triptych(images):
    # 共用中立姿态的画幅和投影，保留真实的下蹲落差。
    count = len(images)
    width, height = images[0].size
    backdrop = stage(images[0], white=True)
    full = Image.new('RGB', (width*count, height))
    detail = Image.new('RGB', ((width+12)*count+12, 1090), '#e5eeea')
    for i, image in enumerate(images):
        frame = backdrop.copy()
        frame.paste(image, mask=image)
        full.paste(frame, (i*width, 0))
        for top, bottom, dest in [(480, 1120, 12), (1120, 1522, 668)]:
            crop = image.crop((0, top, width, bottom))
            tile = Image.new('RGB', crop.size, '#fffefa')
            tile.paste(crop, mask=crop)
            detail.paste(tile, (12+(width+12)*i, dest))
    full.save(OUTPUT/('三姿势.png' if count == 3 else '姿势对照.png'))
    detail.save(WORK/'手足检查.png')


def board(items, cols, size, path):
    if not items:
        return
    cols = min(cols, len(items))
    w, h = size
    canvas = Image.new('RGB', (cols*w, ((len(items)+cols-1)//cols)*(h+58)), '#f7f6ef')
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(FONT, 24, index=2)
    for i, (name, image) in enumerate(items):
        x, y = (i%cols)*w, (i//cols)*(h+58)
        im = image.resize((w, h), Image.Resampling.LANCZOS)
        canvas.paste(im, (x, y), im)
        draw.text((x+w//2, y+h+16), name, anchor='mm', font=font, fill='#224b3d')
    canvas.save(path)


def key_time(key):
    if key in KEY_TIME:
        return KEY_TIME[key]
    # 自定义曲线的中点可能恰好回到原位，选变化最大的关键帧。
    keys = [point for track in ACTIONS[key]['tracks'].values() for point in track]
    return max(keys, key=lambda point: abs(point[1]))[0]


def stills(model):
    if not ACTIONS and not EMOTIONS:
        return
    samples = OUTPUT/'代表帧'
    samples.mkdir(exist_ok=True)
    expressions = []
    for key, params in EMOTIONS.items():
        image = model.render(params, 1024)
        image.save(samples/f'{key}.png')
        expressions.append((EMOTION_NAMES[key], image.crop((279, 46, 745, 485))))
    board(expressions, 5, (298, 281), OUTPUT/'表情一览.png')
    actions = []
    highlights = []
    for key in ACTIONS:
        image = model.render(pose(key, key_time(key)), 1024)
        image.save(samples/f'{key}.png')
        actions.append((ACTION_NAMES[key], image))
        if key in ('duck', 'wave'):
            highlights.append(image)
    if highlights:
        triptych([model.render({}, 1024)] + highlights)
    board(actions, 4, (336, 504), OUTPUT/'动作一览.png')
    # 只检查本次动作和情绪，基础眨眼、张嘴、呼吸按需叠加。
    combos = []
    pairs = [('duck', 'surprised'), ('wave', 'shy'), ('nodSmall', 'happy')]
    for key, emotion in pairs:
        if key in ACTIONS and emotion in EMOTIONS:
            params = pose(key, key_time(key))
            params.update(EMOTIONS[emotion])
            name = ACTION_NAMES[key]+'与'+EMOTION_NAMES[emotion]
            combos.append((name, model.render(params, 416)))
    for key, label, extra in [
        ('shake', '眨眼', {'ParamEyeLOpen': 0, 'ParamEyeROpen': 0}),
        ('nod', '张嘴', {'ParamMouthOpenY': .85}),
        ('tilt', '呼吸', {'ParamBreath': 1}),
    ]:
        if key in ACTIONS:
            params = pose(key, key_time(key))
            params.update(extra)
            combos.append((ACTION_NAMES[key]+'与'+label, model.render(params, 416)))
    board(combos, 3, (276, 414), WORK/'组合检查.png')


def animate(model):
    if not ACTIONS:
        return
    # 视频按动作时长编码。审核另采最后一帧，用来检查回位。
    command = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', '720x960', '-r', str(FPS), '-i', '-', '-c:v', 'libx264',
               '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(OUTPUT/'动作预览.mp4')]
    writer = subprocess.Popen(command, stdin=subprocess.PIPE)
    font = ImageFont.truetype(FONT, 32, index=2)
    neutral = model.render({}, WIDTH)
    backdrop = stage(neutral)
    planted = np.array(soles(neutral))
    summary = {}
    contacts = {'width': WIDTH, 'alpha_min': 128, 'bottom_rows': 12,
                'xy': ['left', 'right', 'bottom'], 'neutral': planted.tolist(), 'actions': {}}
    highlights = []
    for number, key in enumerate(ACTIONS, start=1):
        count = max(1, round(ACTIONS[key]['ms']*FPS/1000))
        feet = []
        differences = []
        frames = []
        samples = []
        checkpoints = np.round(np.linspace(0, count, 16))
        for i in range(count+1):
            im = model.render(pose(key, i/count), WIDTH)
            feet.append(soles(im))
            frame = backdrop.copy()
            frame.paste(im, mask=im)
            pixels = np.asarray(frame, dtype='int16')
            if i == 0:
                first = pixels
                start_feet = np.array(feet[0])
            else:
                differences.append(float(np.abs(previous-pixels).mean()))
            previous = pixels
            if i in checkpoints:
                samples.append((f'{i/FPS:.2f} s', im))
            if i == count:
                break
            if key in ('duck', 'wave') and i%2 == 0:
                frames.append(frame.resize((350, 525), Image.Resampling.LANCZOS))
            page = Image.new('RGB', (720, 960), '#dbede7')
            page.paste(frame, (60, 60))
            draw = ImageDraw.Draw(page)
            draw.text((360, 49), ACTION_NAMES[key], font=font, fill='#1b493a', anchor='mm')
            draw.rounded_rectangle((53, 49, 181, 54), 3, fill='#b5d6cb')
            draw.rounded_rectangle((53, 49, 58+123*i/count, 54), 3, fill='#247057')
            draw.text((668, 49), f'{number:02d} / {len(ACTIONS):02d}', font=font, anchor='rm', fill='#457667')
            writer.stdin.write(page.tobytes())
        board(samples, 8, (164, 246), WORK/f'{key}-sequence.png')
        if frames:
            highlights.append(frames)
        contacts['actions'][key] = feet
        drift = np.abs(np.array(feet)-planted)
        summary[key] = {
            'samples': count+1,
            'video_frames': count,
            'left_right_bottom': np.unique(np.array(feet)[:, :, 2], axis=0).tolist(),
            'max_foot_delta_px': int(drift.max()),
            'max_horizontal_px': drift[:, :, :2].max(axis=(0, 2)).tolist(),
            'max_vertical_px': drift[:, :, 2].max(axis=0).tolist(),
            'foot_loop_delta_px': int(np.abs(feet[-1]-start_feet).max()),
            'loop_difference': float(np.abs(first-pixels).mean()),
            'peak_mean_change': round(max(differences), 3),
            'peak_frame': int(np.argmax(differences))+1,
        }
        print(key, summary[key], flush=True)
    writer.stdin.close()
    assert writer.wait() == 0
    (WORK/'motion-review.json').write_text(json.dumps(summary, indent=2))
    (WORK/'foot-contact.json').write_text(json.dumps(contacts))
    if not highlights:
        return
    # 单个招牌动作独占一栏，两个动作并排，先结束的保持末帧。
    gif = []
    width = 350*len(highlights)
    for i in range(max(len(frames) for frames in highlights)):
        frame = Image.new('RGB', (width, 525))
        for col, frames in enumerate(highlights):
            frame.paste(frames[min(i, len(frames)-1)], (350*col, 0))
        gif.append(frame)
    # 全片共用一个调色板，小面积的虹膜、舌头也能保持原色。
    filters = 'split[a][b];[a]palettegen=reserve_transparent=0[p];[b][p]paletteuse=dither=bayer:bayer_scale=4'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                    '-s', f'{width}x525', '-r', '15', '-i', '-', '-filter_complex', filters, '-loop', '0',
                    str(OUTPUT/'招牌动作.gif')], input=b''.join(frame.tobytes() for frame in gif), check=True)


if __name__ == '__main__':
    actor = Model(OUTPUT/'Live2D'/f'{SLUG}.model3.json')
    stills(actor)
    animate(actor)
