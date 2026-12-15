"""Allocate editable shots and sync cues. Stages describe dramatic function, never a fixed landmark."""
from project import require

# phase, label, share, suggested shot seconds, local action cue, camera, sound, light
BEATS = (
    ("touch", "开端", 6, 3.5, .34, "微距贴近一个动作，沿运动方向跟随", "先听见材料或环境的细响，第一记触音清晰", "侧逆光刻出表面纹理"),
    ("place", "初貌", 10, 5, .62, "后退并升高，交代主体、尺度参照和远景", "拉开环境声场，音乐动机初现", "自然光下保留远近层次"),
    ("build", "渐变", 13, 3.8, .7, "沿主轴侧移，前景经过，固定地标留在画中", "按重复动作加密脉冲，让最后一次落点突出", "时间加速，阴影沿一致方向移动"),
    ("turn", "转折", 6, 5, .41, "收紧到变化原因，运动减缓，短暂留白", "抽掉节拍，保留一次环境或动作声", "收暗或遮挡再显露，避免无故黑场"),
    ("return", "重启", 10, 4.4, .55, "回到可识别的机位，让前后差异自己说话", "原动机换音色回来，节奏重新建立", "恢复层次，保留时段变化的证据"),
    ("inside", "身临其境", 15, 5, .56, "进入主体尺度，从遮挡中穿行，顺光线抬头", "延长乐句，听清近处细微的空间声", "从阴影过渡到透光的细节"),
    ("finish", "最后一步", 20, 3.4, .79, "沿最后一个动作跟拍，接近终点时放慢", "节奏渐密，接触前空一拍，完成时对齐主音", "用轮廓光分离关键物体"),
    ("payoff", "结果", 8, 4, .46, "退到可感受结果的观察者高度，短停", "主音展开，听到结果带来的新声音", "按题材揭示新颜色、光线或使用状态"),
    ("wide", "回望", 12, 6.4, .65, "从完整形态后退至环境全貌，与开头呼应", "删减声部，让持续的环境声接住尾音", "稳定曝光，保住轮廓和远景"),
)
# Adapt every action to visible, researched details before building the actual scene.
ACTIONS = {
    "place": ("材料或工具第一次接触", "场地原貌和进入路径", "支点、骨架或街巷按依赖关系出现",
              "看见一个受限条件或施工停顿", "对照同一地点，周围环境也已改变", "进入结构内部或人的日常尺度",
              "最有辨识度的一处连接或状态改变", "第一次投入使用", "完整场景与周边关系"),
    "nature": ("一粒种子、一滴水或一个微小生物开始运动", "揭示栖息环境和季节起点", "生长、迁移或水位变化由点及面",
               "风向、光照或天气改变节奏", "同一地点的生态层次增加", "进入叶下、水下或生物视角",
               "跟随一次开放、汇流或迁徙完成", "生命与环境发生回应", "退到地貌尺度看整体变化"),
    "craft": ("材料被第一次触碰", "展示零件和工作空间", "各部件加工、传递、对位",
              "停下检查最关键的连接", "已成形的部件和未完成部分同框", "沿内部结构或传动关系穿行",
              "最后一个连接闭合或工序完成", "首次运行或交付使用", "成品回到真实使用环境"),
    "event": ("一个小动作打破安静", "场地尚空，交代入口和路线", "人、物和光逐次汇集",
              "开场前短暂停顿", "回看场地，准备就绪", "进入参与者视点，跟随一次互动",
              "全场注意力汇集到决定性的动作", "观众、空间或环境作出回应", "拉远看活动与地点的关系"),
    "open": ("最能代表主题的细节开始变化", "明确原始状态与空间尺度", "多个相关变化逐步累积",
             "用真实条件或观察视角改变节奏", "重访一个已知参照物", "从最接近变化的位置体验它",
             "决定最终状态的关键动作", "看结果带来的影响", "完整世界与起点对照"),
}

# A short edit drops secondary ideas before it shortens every shot.
def stages(seconds):
    if seconds < 6:
        return [(0, 23), (2, 46), (7, 31)]
    if seconds < 12:
        return [(0, 14), (1, 17), (2, 25), (6, 24), (8, 20)]
    if seconds < 18:
        return [(0, 10), (1, 13), (2, 17), (3, 8), (5, 15), (6, 21), (8, 16)]
    return [(i, stage[2]) for i, stage in enumerate(BEATS)]


def storyboard(arc, total, fps, full_example=False):
    selection = stages(max(18, total/fps) if full_example else total/fps)
    card = round(fps * min(2.0, max(1.15, total/fps*.02))) if total >= 18*fps else 0
    if full_example and not card:
        card = max(1, round(total*.07))
    content = total - card
    require(content >= len(selection), "帧数不足以分配镜头，可提高帧率、延长时长或使用空白分镜")
    cursor = share = 0
    shots = []
    for pos, (idx, weight) in enumerate(selection):
        key, title, _, span, accent, camera, sound, light = BEATS[idx]
        share += weight
        end = round(share*content/sum(value for _, value in selection))
        stop = max(cursor+1, min(end, content-(len(selection)-pos-1)))
        n = min(stop-cursor, max(1, round((stop-cursor)/(span*fps))))
        weights = [1.0 if j == n-1 else (1.04, .78, .92)[j % 3] for j in range(n)]
        if n > 1 and key in ("finish", "wide"):
            weights[-1] = 1.35
        first = cursor
        for j in range(n):
            edge = round(first + (stop-first)*sum(weights[:j+1])/sum(weights))
            edge = max(cursor+1, min(edge, stop-(n-j-1)))
            action = ACTIONS[arc][idx]
            view, cue = camera, sound
            if n > 1:
                if j == n-1:
                    action = "落到结果与下一镜的衔接处 · " + action
                    view = "退到完整轮廓，沿动作方向接下一拍" if key != "wide" else camera
                elif j % 3 == 1 or (n == 2 and key == "finish"):
                    action = "局部动作或观察者的反应 · " + action
                    view, cue = "贴近局部，沿同一方向跟随", "抽出一记同步的细节声"
                elif j % 3 == 2:
                    action = "让背景变化证明时间经过 · " + action
                    view = "换到较高机位，保持地标相对位置"
            hit = cursor + round((edge-cursor-1)*accent)
            shots.append(dict(id=f"s{len(shots)+1:02d}", start=cursor, end=edge, beat=key,
                              chapter=title if j==0 else "", caption="", detail="", action=action,
                              camera=view, light=light, hit=hit, sound=cue, sources=[]))
            cursor = edge
    if card:
        shots.append(dict(id=f"s{len(shots)+1:02d}", start=cursor, end=total, beat="title", kind="title",
                          chapter="", caption="", detail="", action="片名和一行必要说明", camera="保持末镜或另做素底",
                          light="收暗", hit=cursor, sound="尾音自然落下，不硬切", sources=[]))
    return shots
