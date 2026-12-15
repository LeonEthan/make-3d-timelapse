"""Editorial choices for the optional, fictional season study only."""


def customize(doc):
    rows = {
        "touch": ("破土", "早春", "第一片绿", "一颗幼苗从土层中探出", "贴近土粒，微距横移"),
        "place": ("田垄", "春日", "", "田垄上陆续出现绿意", "后退，露出一片同伴"),
        "build": ("抽叶", "暮春", "", "叶片铺展，茎秆争相长高", "沿田垄移动，视线跟随叶片抬高"),
        "turn": ("一阵雨", "雨天", "", "一颗雨珠滑过叶面", "贴近叶面，看水珠和雨丝"),
        "return": ("雨后", "初夏", "", "重返田垄，叶簇上方出现花苞", "低机位沿原来的参照物靠近"),
        "inside": ("叶下", "清晨", "叶影之间", "从低处穿过叶丛，仰望逆光花苞", "沿茎向上，透过叶面看光线"),
        "finish": ("盛放", "盛夏", "", "萼片打开，花瓣依次舒展", "围绕花盘缓移，保留外瓣轮廓"),
        "payoff": ("访客", "", "", "昆虫飞近花盘，在花粉间停下", "放大花盘，焦点追随访客"),
        "wide": ("花田", "傍晚", "", "视野从一朵花退到整片花田", "升高并后退，保留完整地平线"),
        "title": ("", "", "田 野 物 语", "以片名收束", "保持末镜作为无字底图"),
    }
    for shot in doc["shots"]:
        chapter, main, small, action, view = rows[shot["beat"]]
        shot["effect"] = {"turn": "rain", "payoff": "wings", "touch": "leaf",
                          "inside": "leaf", "return": "leaf", "place": "leaf",
                          "finish": "leaf", "build": "leaf"}.get(shot["beat"], "")
        shot.update(chapter=chapter if shot["chapter"] else "", caption=main, detail=small,
                    action=action, camera=view, sources=["M01", "A01"])
