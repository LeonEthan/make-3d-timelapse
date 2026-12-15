# 工具和命令

本手册提供七个命令。`doctor` 检查环境。`init`、`plan` 使用 Python 标准库。`camera` 和 `render` 驱动 Blender。`encode` 和 `verify` 处理画面、声音及抽帧报告。命令按需使用，任何子命令后加 `--help` 可查看选项。

## 一、准备工具

- 建议 Python 3.9 或更新版本。Blender 脚本由 Blender 自带的 Python 执行，示例用到 Blender 4.x 以后提供的节点接口和 AgX。实际以本机试渲为准。
- 从可信发行渠道取得 Blender 和同套 FFmpeg、ffprobe。分享版需要 `libx264`、`aac`，抽帧用 `tile`，响度用 `ebur128`。缺少其中一项先确认构建版本。用 CPU 也能运行示例。
- 仅在需要内置字卡时安装 Pillow 并选用许可范围匹配、覆盖全部文字的字体。建议在项目外的独立环境中运行 `python3 -m venv .film-env`，再用 `.film-env/bin/python -m pip install "Pillow>=10"`。后续把命令中的 `python3` 换成该解释器。Windows 对应 `.film-env\Scripts\python.exe`。
- 先检查已有工具。缺少命令时将可执行文件目录加入当前终端的 `PATH`，也可设置 `BLENDER_BIN`、`FFMPEG_BIN`、`FFPROBE_BIN` 为各自可执行文件的完整路径，值内不带额外参数。不要把某台电脑的路径写进项目。示例中的独立 Blender 命令也应使用找到的同一个可执行文件。
- 工作区、缓存与输出应有写权限。估算峰值内存和空间时计入贴图、几何、模拟缓存、转场余量、画面母版、多个版本和编码临时文件。`doctor` 在当前目录报告可用空间。先在目标盘试写和实测，不用机器型号猜性能。

下列命令用 POSIX shell 表示，`S` 指向技能目录，`P` 指向工作区中尚不存在或为空的项目目录。先按实际位置设置这两个变量。脚本从自身位置加载其余文件，命令可在任意目录执行。

```sh
S="$HOME/.codex/skills/make-3d-timelapse"
F="$S/scripts/film.py"
P="$PWD/river-film"
python3 "$F" doctor
```

若技能位于其他位置，把 `S` 改为实际的 `SKILL.md` 所在目录。Windows PowerShell 可用下列等价写法，后续将 `python3` 换为 `python`，调用变量保存的可执行文件用 `& $env:BLENDER_BIN`。

```powershell
$S = Join-Path $HOME '.codex/skills/make-3d-timelapse'
$F = Join-Path $S 'scripts/film.py'
$P = Join-Path $PWD 'river-film'
python $F doctor
```

## 二、两种起点，选一个执行

### 自己的题材

```sh
python3 "$F" init "$P" --title "合龙" --arc place --size 1920x1080 --fps 24 --seconds 30
python3 "$F" plan "$P" --beats
```

选最接近主体的参数。`place` 适合地点或工程，`nature` 适合自然演变，`craft` 适合工艺制造，`event` 适合人物活动，`open` 用于自由题材。详见 [场景改编](style.md)。省略 `--arc` 可生成单镜头空白清单，适合导入已有时间线。每条 `init` 命令使用独立新目录。

初始化生成的是可改写的分镜与制作单。调研并整理 `brief.md` 和 `sources.csv`，再把 `film.json` 的动作、章节、机位与声音写成这个场景的具体内容。在项目目录编写新的建模脚本，或用 Blender 创建和导入新场景。设置动画、渲染引擎和色彩管理。素材放在 `media`，画面缓存放在 `work`。若已有机位与混音，存到清单指定的文件后直接执行第五节。需要摄影机或配乐初稿时参阅第四节。

### 从零试跑的虚构示例

这段命令可独立执行，只需先设置上面的 `F`。选择新的空目录。示例由几何、程序材质与合成音生成，不需要下载图片或音乐。运行前阅读生成脚本。建场景必须用新的后台进程，它会清空该进程的初始场景。

```sh
P="$PWD/season-demo"
python3 "$F" init "$P" --demo
python3 "$F" plan "$P" --audit --beats
"${BLENDER_BIN:-blender}" --background --factory-startup --python-exit-code 1 --python "$P/build_scene.py"
python3 "$P/sound.py"
python3 "$F" render "$P" --keys --samples 4
python3 "$F" render "$P" --samples 4
python3 "$F" encode "$P" --out "$P/delivery/preview.mp4"
python3 "$F" verify "$P" "$P/delivery/preview.mp4" --sheet "$P/delivery/frames.jpg" --report "$P/delivery/qc.json"
```

默认演示为一段 24 秒、24 fps 的虚构花田短片，含 9 段画面与片名停留。预览长边 640，正式版 960×540。完整渲染耗时取决于机器。要先看构图，可在 `--keys` 后暂停看抽帧。演示为了展示全部镜头功能，缩短时仍保留各阶段。实际用户题材请用 `--arc`，短片会自动合并次要信息。

演示默认合成无字版。用带有 Pillow 的解释器，令 `FONT` 指向可用的中文字体，即可另出角标与片尾版。清单中的 `caption`、`detail` 和 `kind` 控制内容。自行选择已核实的字体文件。制作其他题材时重写场景与声音。重新生成示例前，可以在清单中更换 `scene` 或 `audio` 文件名，已有文件不会被覆盖。

```sh
python3 "$F" encode "$P" --font "$FONT" --out "$P/delivery/with-titles.mp4"
python3 "$F" verify "$P" "$P/delivery/with-titles.mp4" --report "$P/delivery/titles-qc.json"
```

## 三、唯一时间线

`film.json` 为 UTF-8 JSON。下面是一份手工精简为 12 秒的独立示例。时间由末镜头的 `end` 决定。`--seconds` 仅在初始化时按帧率舍入。所有字段中的文件名相对项目根目录，命令行显式传入的路径相对当前工作目录。

```json
{
  "schema": 1,
  "title": "合龙",
  "width": 1920,
  "height": 1080,
  "fps": 24,
  "preview_long_edge": 640,
  "first_frame": 1,
  "scene": "scene.blend",
  "dependencies": [],
  "audio": null,
  "shots": [
    {"id":"s01","start":0,"end":60,"chapter":"两岸","caption":"晨雾","action":"看见河谷","camera":"高处缓推","sources":[]},
    {"id":"s02","start":60,"end":156,"chapter":"支撑","caption":"","action":"立墩安梁","camera":"降到侧面","sources":[]},
    {"id":"s03","start":156,"end":240,"chapter":"","caption":"","action":"铺板合龙","camera":"顺流移动","sources":[]},
    {"id":"s04","start":240,"end":288,"chapter":"通行","caption":"","action":"行人过桥","camera":"拉远","sources":[]}
  ]
}
```

- 宽、高和预览长边用正偶数像素。内置工具支持整帧率。预览按长边缩小到偶数尺寸，不放大。分数帧率、HDR 或高位深母版请保留相应原生流程，别把帧率四舍五入。
- `first_frame` 是影片第零帧在 Blender 中的帧号。`scene` 指向已保存的活动场景文件。`dependencies` 逐项列出未打包并影响画面的贴图、缓存或链接文件。填写文件路径，不填文件夹。`audio` 是相对混音路径或 `null`。
- 镜号与资料代号用字母、数字、连字符和下划线，以字母或数字开头。`[start, end)` 连续且不得重叠，最后一帧为 `end-1`。`sources` 填资料代号。`action` 和 `camera` 是制作提示，实际变换由场景或生成程序实现。
- `beat` 为叙事段落，`light` 与 `sound` 记录灯光和声音设计，`hit` 是本镜最重要的动作或声音所在的全片帧号。调整切点时同步更新 `hit`，运行 `plan --beats` 查看动作秒数与 48 kHz 音频采样位置。
- `chapter` 非空时写入可跳转章节，使用章节时首镜也需填写。`caption` 是主行，`detail` 是可选小字。通常显示在左上角，同一镜头内可按帧更换。`kind` 为 `title` 时显示深色底居中片名，主行为空则使用工程片名。所有叠字只在指定 `--font` 后出现。无字版会保留底层摄影机画面。更复杂的动效与排印单独合成。

在同一个运镜里推进时段，可以向该镜头增加 `stamps`，每个 `at` 用全片帧号，严格递增，位于镜头起点之后和终点之前。新条目覆盖前一条角标。下面的镜头从第 60 帧显示“清晨”，第 96 帧改成“正午”，第 142 帧撤掉文字。

```json
{"id":"s02","start":60,"end":156,"caption":"清晨","detail":"码头","stamps":[{"at":96,"caption":"正午","detail":"潮水回落"},{"at":142,"caption":""}]}
```

## 四、将运镜和声音接到自己的题材

### 可选的摄影机初稿

已经有精心设计的镜头时，直接使用现有摄影机。需要第一版机位时，准备一个已建模并含主体动画的可信 Blender 文件，例如项目内的 `model.blend`。用 `--arc` 初始化后，在 `film.json` 顶层添加 `framing`。下面是机械装配场景的片段。将对象名、集合名、坐标和尺度换成实际值，没有的条目删掉。

```json
{
  "scene": "directed.blend",
  "framing": {
    "default": {"target": [0, 0, 1.2], "span": 2.8, "azimuth": 12},
    "touch": {"target": "轴心", "span": 0.25, "fstop": 5.6},
    "inside": {"target": [0.4, -0.2, 0.8], "span": 0.5, "lens": 32},
    "finish": {"target": "轴心", "span": 1.5, "fit": "旋转件"},
    "wide": {"fit": "整机"},
    "s03": {"azimuth": -15}
  }
}
```

```sh
python3 "$F" camera "$P" --model "$P/model.blend"
python3 "$F" render "$P" --take blocking01 --keys
```

- 先应用 `default`，再按 `beat` 和镜号覆盖。`target` 为世界坐标或要跟踪的对象原点。可把空物体放到动作中心并绑定父级。`span` 是主体需要占用的空间直径，以场景单位计，工具据画幅短边和焦距计算距离。
- `azimuth` 是朝向偏移角，零度从负 Y 看向正 Y。`lens` 单位为毫米，`fstop` 启用景深并跟焦。默认按阶段设计微距、拉升、侧移、重访、仰拍和全景退镜。
- `fit` 可填写一个关键几何集合名。工具逐帧对其可测量的网格、曲线、曲面和文字包围盒做投影，为整段一次性调整距离，预留约 5% 的画边。只选择需要完整入画的主体，不要含背景、地形或天空。实例集合、体积、运动模糊、遮挡和镜头穿墙需要另外检查。
- 输出到 `scene` 指向的新文件，不能与输入同名。输出副本会按清单调整画幅、帧率和时间范围，解绑原摄影机标记并新建带关键帧的摄影机。源工程保持原样。依赖自动脚本的运动先在可信环境烘焙。按前、中、尾帧与高速动作试拍，针对具体内容继续手调。

### 可选的配乐草稿

`init --arc` 会把 `sound.py` 复制到项目。该脚本用标准库合成双声道器乐，按每镜 `beat` 和 `hit` 安排乐句。项目清单的 `audio` 为空时写 `score.wav`。要复用这份声音，在生成后将 `audio` 设为 `"score.wav"`，或给 `encode` 加 `--audio "$P/score.wav"` 并在 `verify` 加 `--expect-audio`。若 `audio` 已指定，请先确认它是新的 WAV 输出名，已有文件不会覆盖。

```sh
python3 "$F" plan "$P" --beats
python3 "$P/sound.py"
```

项目的 `music.transpose` 设置移调半音数，范围 −12 到 12，`music.air` 控制风声底层，范围 0 到 1。需要时可在某镜填写 `"effect":"tap"` 添加接触音，`rain` 和 `wings` 用于明确匹配的自然事件。要获得题材自己的声音，在项目副本里改和声、动机和音色，补合适的素材或另行混音。声音草稿只用于判断节奏，交付前要实听实际编码文件。

## 五、从灰模到成片

### 抽帧、预算与续跑

```sh
python3 "$F" plan "$P" --audit
python3 "$F" render "$P" --keys --take rough01
python3 "$F" render "$P" --shots s02 --step 4 --take rough01
python3 "$F" render "$P" --take rough01
python3 "$F" encode "$P" --take rough01 --out "$P/delivery/rough01.mp4"
python3 "$F" verify "$P" "$P/delivery/rough01.mp4" --sheet "$P/delivery/rough01.jpg"
```

`--keys` 取每镜首、中、尾帧，`--step` 间隔抽样并保留各镜尾帧。也可用 `--frames 0 1 7` 指定全局帧号。只有完整序列才能合成。默认使用场景采样设置，Cycles 可用 `--samples 8` 覆盖。同一批次的抽帧、全量与断点续跑使用一致的采样设置。

`render` 在新进程中打开活动场景，禁用自动脚本执行，使用动画摄影机而非视频序列编辑器，输出方形像素、不透明的 8 位 RGB PNG。检查依赖自定义驱动的动画是否需要烘焙，检查合成器的文件输出节点是否指向独立工作目录。不要打开来源不明的工程。

缓存位于 `work/preview/v01` 或 `work/final/v01`。`--take` 可改版本名。同一目录仅允许一个渲染进程写入。每帧先写临时文件，通过尺寸、PNG 数据块和 CRC 校验才进入正式文件名。续跑时复核场景、已列依赖、工作脚本、渲染版本、采样和画幅。输入改变就新开版本。只改字卡或纯后期时可复用原无字帧。校验不识别画面语义或未列出的依赖，切换设备、光照环境或外部缓存后主动换版本。

### 全尺寸、字幕与编码

以下以已有完整时间线的工程为例。将每帧秒数替换为高分辨率连续试渲的实测值。即使场景未改，预览缓存和正式缓存也分开。

```sh
python3 "$F" render "$P" --profile final --take master01 --keys
python3 "$F" plan "$P" --seconds-per-frame 3.2
python3 "$F" render "$P" --profile final --take master01
python3 "$F" encode "$P" --profile final --take master01 --out "$P/delivery/master01.mp4"
python3 "$F" verify "$P" "$P/delivery/master01.mp4" --profile final --report "$P/delivery/master01.json" --sheet "$P/delivery/master01.jpg"
```

- `render`、`encode`、`verify` 都默认 `preview`。正式版三个命令都传 `--profile final`。`verify` 直接检查成片，不接收 `--take`。
- 有字版在 `encode` 中加 `--font "$FONT"`，先把 `FONT` 设为真实的字体文件路径。字体集可加 `--font-index 0`。检查缺字、行宽与安全区。另出小尺寸可加 `--width 1280`，验片时带相同宽度，不能超过本批源帧宽度。
- 输出为 H.264、yuv420p、BT.709 标记和有限范围。默认 `--crf 17`。输入假定已按显示目标调好颜色。矩阵转换与标记无法替代色彩管理。
- 有声音时读取 `audio`，可用 `--audio` 临时指定另一文件，合成 AAC 48 kHz 双声道。过短补静音、过长裁至片尾，先听尾声。显式无声变体的编码和验片都加 `--silent`。清单无声而临时加入混音时，验片加 `--expect-audio`。
- 外部帧通过 `encode --plates` 接入，无需 Blender 或缓存记录。准备连续的 `f000000.png`、`f000001.png` 等，画幅符合对应 profile，8 位 RGB，若带 alpha 请先合成背景。先对照时间线确认帧序与来源。直接使用单独的输出名。

```sh
python3 "$F" encode "$P" --profile final --plates "$P/media/graded" --out "$P/delivery/graded.mp4"
python3 "$F" verify "$P" "$P/delivery/graded.mp4" --profile final
```

### 常见中断

| 现象 | 恢复方式 |
| --- | --- |
| 命令不存在、编码器缺失 | 从 `doctor` 的路径与版本定位，检查当前终端是否用到预期构建 |
| 没有激活摄影机、粉色贴图或静止 | 打开副本核对活动场景、标记、链接文件、模拟缓存和驱动，重渲问题帧 |
| 分镜有空隙、资料缺列 | 检查上一镜 end 和下一镜 start，按初始化的 CSV 表头补齐引用 |
| 帧文件损坏或丢失 | 确认磁盘、权限与日志，原参数重跑 `render`，外部序列回源补帧 |
| 场景或采样改变 | 新建 `--take`，避免同一版本混用不同参数 |
| 输出名已使用 | 选新文件名保留上一版，比较后再决定取舍 |
| 检查命令报错 | 读 `errors` 与解码日志，先排查是否给错 profile、宽度和音轨预期，修好后重新验证 |

`verify` 会做播放格式、帧数、逐帧显示时间、章节关键帧、完整解码和音轨规格检查。`--report` 保存校验值、近黑、近静止、可疑闪帧、帧间突变与可得的响度数据。`--sheet` 导出按时间排列的首中尾抽帧图，超短镜头会合并重复帧。技术检查失败时退出码非零。报告中的候选区间需要人工复核。
