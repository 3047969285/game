# Word Quest UE

《大学英语读写3》沉浸式学习游戏，当前工程使用 Unreal Engine 5.9，目标平台为 macOS。

## 游玩与开发

在 Mac 上双击 `Tools/play_mac.command` 可打开游戏窗口，默认从 2090 序幕进入第一单元。外置盘需要保持挂载。

本工程以源码形式保留。首次打开前，在工程根目录通过项目锁编译编辑器模块。构建和启动共用同一个锁。引擎安装目录不同的机器可以调整 `WQ_ENGINE`。

```sh
WQ_ENGINE="/Volumes/Games/Game-Engine/UE_5.9"
UE_LOCK_WHO=local Tools/run_ue_serial.sh "$WQ_ENGINE/Engine/Build/BatchFiles/Mac/Build.sh" \
  WordQuestUEEditor Mac Development "-project=$PWD/WordQuestUE.uproject" \
  -NoPCH -MaxParallelActions=2 -NoHotReloadFromIDE
UE_LOCK_WHO=local Tools/run_ue_serial.sh \
  "$WQ_ENGINE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" \
  "$PWD/WordQuestUE.uproject" -log
```

游戏和编辑器默认进入 2090 序幕。编辑器打开后按 Play。用 `WASD` 行走、鼠标转头（上移抬头、下移低头）、`Enter` 推进课文、`P` 打开或关闭教材目录。左上角显示当前学习任务。听一句跟读一句，按 `R` 重听，注视高亮词查义。旁白读完可以继续走动，按 `Enter` 才进入练习或下一幕。看向角色时按 `E` 开始对话，按 `Esc` 结束。练习和目录开启时暂停场景，可以用鼠标点选空间里的文字。练习中按 `Esc` 暂离，再按 `Enter` 回到原题。目录也可以按 `Esc` 关闭。读完一篇后按 `Enter` 进入下一篇，下一篇地图未制作时打开目录。

[教材世界运行流程](Docs/world/runtime-flow.md)

## 工程目录

| 路径 | 用途 |
| --- | --- |
| `WordQuestUE.uproject`、`Config/` | UE 版本、插件、默认地图与项目配置 |
| `Source/` | C++ 游戏逻辑、编辑器及游戏目标 |
| `Content/` | 可编辑的 UE 地图、蓝图、人物、材质、音频，以及运行时读取的教材和场景数据 |
| `SourceArt/` | Blender/UE 重建所需的模型、贴图、动作及导入源数据 |
| `Tools/` | 导入、教材数据转换、关卡搭建与可复用的验收工具源码 |
| `Docs/` | 需求、数据契约、架构、制作规范及第三方许可 |

教材场景由 `Tools/build_textbook_scene.py --unit N` 读取 `Content/Data/memory/textbook_scenes/` 并生成 `/Game/Memory/Scenes/Uxx/L_Uxx_A/B/C`。生成的截图、报告和诊断记录放在 `Saved/`。编译产物为 `Binaries/` 和 `Intermediate/`，缓存位于 `DerivedDataCache/`。玩家笔记和对话状态放在 `Saved/Player/`。

[运行时架构](Docs/architecture/technical-architecture.md) · [Mac 切片需求](Docs/requirements/mac-learning-slice.md) · [制作规范](Docs/standards/game-production-standard.md) · [UE 串行运行规则](Docs/tasks/ue-run-rules.md) · [素材许可](Docs/licenses/third-party-assets.md)
