# 大学英语读写三 · 写实版

## 产品需求说明书

在独立 Mac 工程中保留序幕、六单元 A/B/C 篇、练习、旁白和阅读进度机制。人物按本机授权的男女主三视图制作，使用站姿和坐姿骨骼动作。第一人称隐藏头部，保留低头时可见的身体。室内外按课文补充墙体、门窗、家具、场地和灯光，保留单词和交互对象的标签。

验收以真实引擎内的可玩片段、逐篇走读和分辨率可核对的画面为依据。美术采用三视图拟合的数字人、已有配角及本地模型。缺少可测量的现场扫描、全角度人物数据和每句表演采集，无法据此验证真人或实景的一比一还原。

男主和女主的体态、衣着和发型按各自的正、侧、背三视图定位。面部纹理补充同一套资料中的高清近照。女主穿浅雾蓝细吊带长裙、佩戴细链长坠，男主穿开领卷袖白衬衣和黑西裤。角色共用原地图里的演员位置和动画入口。

第一单元借用烟台大学三元湖、科技馆钟楼和承先图书馆安排课文的校园视角。建筑占地和层数来自工程保存的校园地图，湖岸方向参考[烟台大学校友网校园影像](https://xiaoyou.ytu.edu.cn/info/1055/1203.htm)和[校方对校园景观轴线的记载](https://www.ytu.edu.cn/info/1043/9460.htm)。地图数据 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，按 ODbL 使用。楼高依项目层高估算，窗、屋顶、树木、室内布置及课文地点按现实尺度拟合。阅览区与湖岸相邻，保留课文切换视角的路线。

五幕中的 23 个气泡、涟漪和网络节点改用可见的日常实物，保留各自的词汇、故事层和交互标签。在阅览区和湖边沿用课文中的学生和工程师角色，部分配角使用工程已有带服装的演员。远景楼群供观赏，未制作楼内漫游路线。

餐桌后墙使用有厚度的世界地图，避免单面陆地在正视时消失。取自 [Natural Earth 1:110m 陆地数据](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/)的 127 个多边形用于教学示意，保留主要海岸线和岛屿，不含行政界线。数据遵照 [Natural Earth 的使用说明](https://www.naturalearthdata.com/about/terms-of-use/)。

## 接口文档

这是本机 UE 5.9 工程。照片、参考图、模型、音频、教材、编辑器和编译产物均在授权的工作区内单独管理。

- 将 `Tools/play_realism.command` 放在独立工程根目录。默认从序幕进入，`--cafe` 进入 U01 A 第六幕并隔离存档，`--smooth` 降低渲染负担，`--check` 校验资源与参数，`--stats` 显示帧信息。参数顺序为场景、画质、检查或统计。可用 `WQ_LEVEL=L_U04_A` 直接选择已构建的篇章。
- `WQ_SOURCE` 指向包含 `Tools/run_ue_serial.sh` 的源码工程，`WQ_REALITY` 指向独立工程，`WQ_ENGINE` 指向 UE 根目录。所有编辑器操作串行执行。
- 独立工程沿用完整教学版模块和 Echo 内容。将 `Tools/RW3Realism.ini` 中的设置合入独立工程的 `Config/DefaultGame.ini`。`[RW3.Portraits]` 的 `PlayerMesh`、`IdleMotion` 和 `PlayerYaw` 分别是男主骨骼网格路径、同骨架原地动画路径、偏航角度。缺省沿用项目既有身体。预览跳转仅在 `WQ_TEXTBOOK_ENGINE_QA=1` 时读取 `RW3_PREVIEW_SCENE`。
- `[RW3.Reveal]` 只为原课文缺少切换点的双时空场景补充切换句序。正数指显示现代布景的句序，负数的绝对值指从现代切回过去的句序。第一句显示现代场景时，先选择对应的可见物件，再绘制第一帧。原教材、语音时间轴、逐句书签与练习答案不变。
- `Tools/rw3_realism.py` 由编辑器的 `-ExecutePythonScript` 调用，要求独立 Content 和 `Saved/RW3Reality.local`。从未布景的独立地图副本开始，`WQ_DRESS_DIR` 指向本地美术目录，包含 `male/Sheet`、`female/Sheet`、`sets/Props` 及可选 `campus`。`RW3_BUILD` 接受用逗号分隔的 `surfaces`、`heroes`、`props`、`campus`、`opening` 及篇章名。先导入资产，再构建地图。禁止直接对共用的 Content 执行。
- 要重建烟大北岸，先用 `RW3_BUILD=campus` 导入 `campus/SM_RW3_YTU_North.fbx` 和 `materials.json`，再构建 `L_U01_A`。缺少校园建筑时保留原楼。新网格在地图局部坐标的原点为东向 −252 米、北向 −46 米。场景原点为东向 −246 米、北向 −106 米，UE 场景 X 轴朝西，Y 轴朝北。模型在场景中的枢轴为 (6, 60, 0) 米，湖面用同坐标系定位。房间物件依引擎实际包围盒找支撑面。每幕报告中 `physical` 为实物替换数。
- 单独换装和重建骨架时，仅用 `RW3_BUILD=heroes`。在独立工作副本中保留原角色目录备份，从空的 `Content/Memory/Portraits` 重新导入四套网格、骨架和动作，确认路径与已有地图一致。每个角色的 PNG 由材质清单指向本地同目录，衣物印色使用模型的 UV 坐标。材质分别调节照明和补光，以减少强光下的面部过曝和暗发细节损失。
- Mac 版将脸、皮肤、眼睛、头发使用的颜色贴图设为 BC7 并保持常驻。贴图后缀由 `rw3_art.PORTRAIT_MAPS` 声明。脸和脖子的贴图清晰度不一致时，下颌会露出锯齿状色带。更换美术素材后要在引擎近景复查。女主脸、嘴唇、颈部共用一套明暗曲线，男主眼白、虹膜和瞳孔也共用一张贴图及相同曲线。
- `rw3_art.portrait_fill` 在曝光补偿前读取底色、世界空间法线和相机视线。皮肤与嘴唇按视角调整明暗，眼部用同一方向计算高光。只有 `rw3_art.HAIR_SUFFIXES` 列出的发色材质沿 UV 的 V 方向计算发丝反光，换发型时先核实贴图方向。眉毛和睫毛保持原有双面渲染。
- 使用本次精修人物时，把 `WQ_DRESS_DIR` 指向本机的 `SheetCast08` 目录，按上述 `heroes` 步骤单独导入。两名角色各有站姿和坐姿，男主每套 12 个材质槽，女主每套 23 个。嘴唇内层随模型导入，牙齿与舌头降低补光，保留原有材质绑定。
- 女主的两张眼部贴图沿用同一套反光计算，单独增强原有高光点，保留眼白边缘的明暗过渡。上、下眼睑的骨骼名以 `Lid_upper_` 和 `Lid_lower_` 开头。眨眼时只修改这四根骨骼，修改后核对其余 55 根骨骼的逐帧变换。
- 两个女主动作使用引擎自带的 `/Engine/Animation/DefaultRecorderBoneCompression`，关闭 `allow_frame_stripping`。第 39 帧的闭合变化很短，工程默认压缩下会露出眼白。男主保持原有设置。
- 角色文件沿用 `SK_RW3_<角色>[_Seat].fbx` 与 `materials.json`，动作用参考姿态锁定根骨，防止米制动画和厘米制网格比例不同。桌面和杯具按引擎包围盒底部对齐。布景清单位于 `Saved/Realism`。
- `campus/atlas/SM_RW3_Atlas.fbx` 与 `campus/street/SM_RW3_Street.fbx` 可在 `campus` 步骤一并导入，复用北岸材质。重建 `L_U03_B` 加载地图浮雕，重建 `L_U01_B` 加载街景。缺少哪一项就沿用对应的原模型。街景依课文设定，首层 4.4 米、标准层 3.35 米，窗框、窗台和玻璃分层建模，未做实地测绘。原始图片、FBX、可编辑模型和 UE 大型资源均留在本地美术目录及独立项目。

## 测试

1. 在源码工程运行 `python3 -B -m unittest discover -s Tools -p 'test*.py' -v`，验证人物选择、场地边界、布景和材质。运行教学版的 `Tools/echo_bank.py` 核对旁白与目录。
2. 基础工程与独立写实版分别编译并执行 `Automation RunTests WordQuest`。按各自源码中的测试注册名核对完成记录、成功数量、跳过和退出码。两个工程都有语音控制用例，汇总时按测试全名去重。启动脚本的 `--smoke` 只核对实际游戏入口。
3. 使用 `WQ_TEXTBOOK_ENGINE_QA=1`、`WQ_MANUAL_READING=1` 和独立的 `RW3_REVIEW` 名称，执行 `Tools/rw3_playthrough.py`。全书走读需清空 `RW3_LEVELS`、`RW3_VIEWS`、`RW3_PREVIEW_SCENE`、`RW3_REVIEW_ONLY`。同时核对退出码、`RW3_PLAY_DONE`、18 篇及 132 幕的 `play.json`。
4. 真实画面关闭 NullRHI，使用 `RW3_LEVELS="L_U01_A L_U04_A"` 和 `RW3_VIEWS="living cafe chess"`。设 `RW3_REVIEW_ONLY=1` 在最后一帧后退出。此模式仅产生取帧记录，不能作为全书通过证据。对照骨骼尺寸、人物朝向、坐具、发型、穿插、曝光和交互文字。
5. 咖啡厅人物复拍使用 `RW3_LEVELS=L_U01_A`、`RW3_PREVIEW_SCENE=u01a_s6` 和 `RW3_VIEWS="lin_face me_face lin_turn me_turn"`。正脸特写另用 `RW3_VIEWS="lin_detail me_detail"` 和方形画幅。全书走读检查每个实际加载的角色组件，若存在未绑定的材质槽、旧版裙装或缺少新版衬衣贴图材质，验收会中止。对照三视图时使用站姿 FBX 的正交渲染，按全高和中心对齐，轮廓重合程度仅说明外形覆盖范围。
6. 单独核对面部时设 `RW3_REVIEW_ONLY=1`，且仅选 `lin_` 和 `me_` 开头的近景。在当前预览世界中，两位角色的动作都停在首帧，避免多帧采样混入眨眼。两条 `RW3_REFERENCE_POSE` 记录对应各自的坐姿动作。使用 `cafe` 等场景机位或全书走读时动作照常播放，检查这类记录应为零。比较前后两版要保持机位、分辨率、采样和上述模式一致。
7. 用 `RW3_LEVELS="L_U01_A L_U01_B L_U03_B"` 和 `RW3_VIEWS="u01a_s4.library u01a_s4.campus campus_north campus_library u01b_s1.city u01b_s8.rise u03b_s3.table"` 复拍。检查岸线、远景遮挡、钟面、题匾、人物手里的物品、桌椅、杯具和旧今两层的可见性。配合 `cafe` 核对五幕。
8. 跨篇预览从中途开始时，预览起点必须在所选篇章中，同篇选帧不能早于起点。只取帧时跨篇记录 `RW3_REVIEW_NEXT`，全书走读仍逐幕检查交互、逐篇检查练习。近看浮雕地图可追加 `u03b_s3.map`。
9. 复查正脸和转头画面时，逐个核对发际线、眉梢、内眼角、唇缝和下颌肤色。首帧只能核对睁眼。女主动作长六秒，按每秒 24 帧、首帧为 1 计，第 39 和 108 帧分别对应动作开始后 38/24 秒和 107/24 秒。先对站姿和坐姿回读，检查正面和左右斜侧的眼睑遮挡。再在 UE 内固定同一机位，两个时刻各等单独的截帧完成，检查闭眼时的眼白和相邻帧的过渡。
