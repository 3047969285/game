# 第三单元 Text A 旅行篇

## 产品需求说明书

教材目录进入 Text A 后，按原文顺序经历七幕旅行记忆，沿用游戏内听读、单词交互和篇章练习。机场显示航班与行李设备，咖啡馆及家中用各自的实物道具区分。同行、服务人员及家人使用场记明确分配的在库角色。

## 接口文档

保持教材 JSON 与游戏输入接口。Blender 输出 `SourceArt/Props/SM_<kit>.fbx` 及材质 sidecar。导入脚本保存 `/Game/Memory/Props/Unit03` 下的道具并更新 kit 映射。搭建器读取 `unit03.json` 的 `section_a` 生成 `/Game/Memory/Scenes/U03/L_U03_A`。家具可用可选的 Boolean 字段 `fit_to_size`，启用时搭建器按该实例的 `size`（米）调整尺寸，并把模型底部对齐到 `pos` 的高度。

## 测试

检查七幕教材引用、道具和角色分配；通过 UE 串行锁导入、搭建，并运行现有项目自动化及篇章运行验证。视觉质量以实际渲染为准。

在项目根目录运行以下命令重建 Text A。导入会使用项目 UE 锁。

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --python-exit-code 1 --python Tools/props/kit_travel.py
UE_LOCK_WHO=codex python3 Tools/import_unit03_props.py
python3 Tools/check_textbook_coverage.py
```

已有旅行道具的情况下，可以用 `python3 Tools/build_textbook_scene.py --unit 3 --section section_a` 单独重建地图。

UE 原生项目自动化通过（1 项）；编辑器游玩验证进入七幕，并通过实际练习提交逻辑完成 46 次判题，到达篇章完成状态。这是 Text A 单篇的验证记录。

在可导入 Pillow 的 Python 环境中，运行 `Tools/check_textbook_scene.py --unit 3 --section section_a` 采集机位，然后运行 `Tools/package_textbook_images.py --unit 3 --section section_a` 生成含 2K 原图与九宫格的验收目录。

最终复验生成 14 张 2560×1440 原图。像素检查全部通过，报告未发现机位落进几何体。美术仍缺 MetaHuman 皮肤细节贴图及场景贴花，部分扫描和自制资产仍需验收。手势幕使用两个人物站姿与场景图表，尚无专门的点头和摇头动画。

## Text B 与 Text C

需求覆盖 Text B 八幕与 Text C 六幕，沿用完整课文、教材练习和篇章入口。旅舍、干草车、高山峡谷和营地使用对应原创道具。

接口沿用同一个 kit 映射、现有教材 JSON 和地图路线。导入器支持按篇重建并检查逐篇保存标记。

验证逐篇检查地图、资源和角色动作，使用 UE 编辑器运行场景和练习，并运行项目自动化。

重建 B、C 篇时，先后台运行 Blender 的 `Tools/props/kit_travel_bc.py`，再运行 `python3 Tools/import_unit03_props.py --article b c`。道具已导入时，以 `--maps-only` 重建地图。B 篇旅舍的两组角色复用在库演员，身份及教材章节仍独立。
