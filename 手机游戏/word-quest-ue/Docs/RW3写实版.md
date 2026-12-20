# 大学英语读写三 · 写实版

## 产品需求说明书

在独立 Mac 工程中保留序幕、六单元 A/B/C 篇、练习、旁白和阅读进度机制。人物按本机授权的男女主三视图制作，使用站姿和坐姿骨骼动作。第一人称隐藏头部，保留低头时可见的身体。室内外按课文补充墙体、门窗、家具、场地和灯光，保留单词和交互对象的标签。

验收以真实引擎内的可玩片段、逐篇走读和分辨率可核对的画面为依据。美术采用三视图拟合的数字人、已有配角及本地模型。缺少可测量的现场扫描、全角度人物数据和每句表演采集，无法据此验证真人或实景的一比一还原。

## 接口文档

这是本机 UE 5.9 工程。照片、参考图、模型、音频、教材、编辑器和编译产物均在授权的工作区内单独管理。

- 将 `Tools/play_realism.command` 放在独立工程根目录。默认从序幕进入，`--cafe` 进入 U01 A 第六幕并隔离存档，`--smooth` 降低渲染负担，`--check` 校验资源与参数，`--stats` 显示帧信息。参数顺序为场景、画质、检查或统计。可用 `WQ_LEVEL=L_U04_A` 直接选择已构建的篇章。
- `WQ_SOURCE` 指向包含 `Tools/run_ue_serial.sh` 的源码工程，`WQ_REALITY` 指向独立工程，`WQ_ENGINE` 指向 UE 根目录。所有编辑器操作串行执行。
- 独立工程沿用完整教学版模块和 Echo 内容。将 `Tools/RW3Realism.ini` 中的设置合入独立工程的 `Config/DefaultGame.ini`。`[RW3.Portraits]` 的 `PlayerMesh`、`IdleMotion` 和 `PlayerYaw` 分别是男主骨骼网格路径、同骨架原地动画路径、偏航角度。缺省沿用项目既有身体。预览跳转仅在 `WQ_TEXTBOOK_ENGINE_QA=1` 时读取 `RW3_PREVIEW_SCENE`。
- `[RW3.Reveal]` 只为原课文缺少切换点的双时空场景补充切换句序。正数指显示现代布景的句序，负数的绝对值指从现代切回过去的句序。第一句显示现代场景时，先选择对应的可见物件，再绘制第一帧。原教材、语音时间轴、逐句书签与练习答案不变。
- `Tools/rw3_realism.py` 由编辑器的 `-ExecutePythonScript` 调用，要求独立 Content 和 `Saved/RW3Reality.local`。从未布景的独立地图副本开始，`WQ_DRESS_DIR` 指向本地美术目录，包含 `male/v2`、`female/Polished`、`sets/Props`。`RW3_BUILD` 接受用逗号分隔的 `surfaces`、`heroes`、`props`、`opening` 及篇章名。先导入资产，再构建地图。禁止直接对共用的 Content 执行。
- 角色文件沿用 `SK_RW3_<角色>[_Seat].fbx` 与 `materials.json`，动作用参考姿态锁定根骨，防止米制动画和厘米制网格比例不同。桌面和杯具按引擎包围盒底部对齐。布景清单位于 `Saved/Realism`。

## 测试

1. 在源码工程运行 `python3 -B -m unittest discover -s Tools -p 'test*.py' -v`，验证人物选择、场地边界、布景和材质。运行教学版的 `Tools/echo_bank.py` 核对旁白与目录。
2. 编译独立工程，执行 `Automation RunTests WordQuest`，检查完成记录、成功数量和退出码。启动脚本的 `--smoke` 只核对实际游戏入口。
3. 使用 `WQ_TEXTBOOK_ENGINE_QA=1`、`WQ_MANUAL_READING=1` 和独立的 `RW3_REVIEW` 名称，执行 `Tools/rw3_playthrough.py`。全书走读需清空 `RW3_LEVELS`、`RW3_VIEWS`、`RW3_PREVIEW_SCENE`、`RW3_REVIEW_ONLY`。同时核对退出码、`RW3_PLAY_DONE`、18 篇及 132 幕的 `play.json`。
4. 真实画面关闭 NullRHI，使用 `RW3_LEVELS="L_U01_A L_U04_A"` 和 `RW3_VIEWS="living cafe chess"`。设 `RW3_REVIEW_ONLY=1` 在最后一帧后退出。此模式仅产生取帧记录，不能作为全书通过证据。对照骨骼尺寸、人物朝向、坐具、发型、穿插、曝光和交互文字。
