# make-3d-timelapse

[English](README_EN.md) · [技能入口](SKILL.md) · [镜头与节奏](references/style.md) · [工具手册](references/toolkit.md)

给 Codex 一个场景，让它把时间的变化拍成一部三维短片。你可以从一句话开始，也可以交给它现成的 Blender 模型、分镜或连续帧。

## Demo · 雷峰塔

**[在小红书观看](https://www.xiaohongshu.com/explore/6b20c5ca000000000f029fd6?xsec_token=YBaXXgumHtn6MhWGZCLS5-3IodKFearCbAvAfj4m7lVs4=&xsec_source=pc_creatormng) · [在 X 观看](https://x.com/Leon920717/status/2132697082670809579)** · [镜头拆解与改编](references/demo.md)

[![《雷峰塔》正片截图，依次为吴越七层塔、夕照中的檐铃、1924 年砖塔倒塌和今日西湖夜景。点击前往小红书观看。](references/leifeng-pagoda.jpg)](https://www.xiaohongshu.com/explore/6b20c5ca000000000f029fd6?xsec_token=YBaXXgumHtn6MhWGZCLS5-3IodKFearCbAvAfj4m7lVs4=&xsec_source=pc_creatormng)

吴越工匠放下镇塔石，千年后，考古人员把它重新吊起。一落一起，串起雷峰塔从初建到重生的故事。

*2 分钟 · 4K 母版 · 24 fps · 原创配乐《暮钟》*

## 安装

在终端运行下列命令，或将 [安装包](https://github.com/LeonEthan/make-3d-timelapse/releases/latest/download/make-3d-timelapse.zip) 解压到 `~/.codex/skills/`。安装后应能找到 `~/.codex/skills/make-3d-timelapse/SKILL.md`。

```sh
git clone https://github.com/LeonEthan/make-3d-timelapse.git "$HOME/.codex/skills/make-3d-timelapse"
python3 "$HOME/.codex/skills/make-3d-timelapse/scripts/film.py" doctor
```

建议使用 Python 3.9 或更新版本。建模与渲染需要 Blender，编码和验片需要 FFmpeg 与 ffprobe。使用内置中文字卡时，再安装 Pillow 并准备覆盖相应字形的字体。若工具不在 `PATH` 中，可设置 `BLENDER_BIN`、`FFMPEG_BIN`、`FFPROBE_BIN`。详见 [环境准备和 Windows 用法](references/toolkit.md)。

## 给 Codex 一句话

打开新会话，任选一条改写。只写题材也可以。

> $make-3d-timelapse 把一条老街从清晨空巷到夜市开张的变化，拍成 30 秒竖屏短片。从摊主打开第一盏灯的特写切入，最后拉高看整条街。交付中文时间字卡、原创配乐、MP4 和可编辑工程。

> $make-3d-timelapse 做一段 45 秒的机械表装配延时，跟着最后一枚齿轮进入机芯。让摆轮启动的那一拍和音乐落点对齐。

> $make-3d-timelapse 用我提供的海岸模型做一日潮汐变化。先检查地形和水位，再出带声预览，修正穿模与反光后渲染正式版。

## 不同场景，怎样复用同一种节奏

从一个具体动作切入，拉开交代空间，再让时间加速。中段用一次停顿或视角切换突出转折。接近完成时放慢，给最后的动作和整体全景留出时间。

| 你想拍什么 | 可选分镜模板 | 镜头里要拍清的变化 |
| --- | --- | --- |
| 地点、城市、建筑 | `place` | 以同一个地标为参照，前后对照 |
| 植物、潮汐、四季 | `nature` | 由微小变化扩展到整个环境 |
| 工艺、机械、制作过程 | `craft` | 加工、对位、连接和首次运行 |
| 市集、演出、人群活动 | `event` | 场地从准备到活跃的过程 |
| 其他自选题材 | `open` | 依据场景重新定义空间和变化规则 |

分镜工具按时长分配镜头、相机运动和声音落点。Codex 再结合资料，为新题材编写建模与动画脚本或编辑已有三维工程。单独运行 `init` 只会建立项目和分镜草稿。只有 `--demo` 会复制内置花田的建模脚本。

## 不渲染也能先看分镜

在希望存放新项目的工作目录运行下列命令。

```sh
F="$HOME/.codex/skills/make-3d-timelapse/scripts/film.py"
python3 "$F" init night-market --title "夜市开张" --arc event --size 1080x1920 --fps 24 --seconds 30
python3 "$F" plan night-market --beats
```

项目中的 `film.json` 统一管理时间线，`sources.csv` 记录资料与素材，`review.csv` 记录对照试验和修正。想先验证本机环境，可跟随 [本地试跑指南](references/toolkit.md#从零试跑的虚构示例) 生成一部带声音的花田短片。

## 制作手册

1. [调研与分镜](references/research.md) 帮你核对事实、素材用途和各阶段的可见变化。
2. [风格与节奏](references/style.md) 给出长短片的时间分配和五种改编示例。
3. [建模与动画](references/scene.md) 讲解尺度、阶段模型、材质、灯光与运动连续性。
4. [后期、迭代与验收](references/finish.md) 覆盖音画同步、转场、断点续渲、逐帧复核和交付。
