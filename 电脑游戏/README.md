# AimForge · 单机瞄准训练

Windows x64，OpenGL 3.3。仅在自己的窗口内训练鼠标控制，不读写游戏进程，不代替玩家输入。当前版本提供 CS:GO 64 tick 连射参考训练，以及《无畏契约》腰射垂直压枪训练。

## 运行

- **自包含包**　完整解压到可写目录，运行 `AimForge.App.exe`，无需单独安装 .NET。首次启动窗口为 1280 × 720。
- **从仓库启动**　已装 .NET 9 x64 运行时可用 `启动 AimForge.vbs`。开发环境安装 .NET 9 SDK 后可用 `启动 AimForge.bat` 或 `重新编译并启动.bat`。
- **设置**　菜单按 1 选择 CS:GO，按 2 选择无畏契约。先切配置，再填自己鼠标的实际 DPI 和游戏灵敏度。左右方向键每次微调 0.001。默认灵敏度是可调起点，不代表职业选手或游戏默认配置。
- **控制**　F1 至 F5 选择项目，Enter 开始。左键射击，R 清空本轮，F3 内 Tab 切换同一游戏的两把枪。Esc 返回菜单，再按一次退出。切到其他窗口也会回菜单。

## 练习与复盘

| 菜单 | 训练方式 |
| --- | --- |
| F1 甩枪 | 命中矩形靶后刷新，记录从出现到命中的用时 |
| F2 跟枪 | 跟随横向移动靶，点击判定命中，贴合度按持续时间加权 |
| F3 连射 | CS:GO 单次持续连射，或无畏契约垂直压枪、换向保护与装填节奏 |
| F4 预瞄 | 根据场景提示预置准星，等待目标出现 |
| F5 反应 | 等亮靶再点击，抢跑和超时记失误 |

**CS:GO**　对着墙面按住左键。第一发为原点，青、黄、红表示第 1–10、11–20、21–30 发。移动鼠标让弹孔靠近首发。松开或打完整匣后冻结结果，按 R 再来。水平为正表示整体偏右，垂直为正表示整体偏高。平均偏差是每发相对首发的夹角均值。命中圈用半径 0.2、距离 8 的训练角阈值，非游戏人物命中框。靶外弹孔不会被强行挤到边缘。

**无畏契约**　狂徒 9.75 发/秒、25 发，幻影 11 发/秒、30 发。持续按住左键看弹量条，空匣自动进入 2.5 秒换弹计时。按住 Ctrl 练蹲姿。以首发为基准，移动鼠标使青色短横线尽量留在圆心高度。面板的“偏”是垂直偏差，正值偏高，负值偏低。“横”和“散”分别是横向幅度和散布的角度参考。松开显示本组平均绝对垂直偏差，下一组从首发重新开始，弹量延续。未模拟随机左右序列和具体落点，不计命中率。

[Riot 11.08 补丁](https://playvalorant.com/en-us/news/game-updates/valorant-patch-notes-11-08/) 将狂徒和幻影的横向换向保护分别调整为前 6 发、前 8 发，换向时间参数为 0.6 秒。保护期内仍有横向幅度。“可换向”仅表示保护结束，不表示下一发一定换向。

## 数据来源与边界

- [AkiVer 固定版本](https://github.com/akiver/cs-spray-patterns/tree/12acd8b933cc977a8c2a752643496961041fcfdc/output/csgo/csv) 提供 CS:GO 的 AK-47 和 M4A4（weapon_m4a1）两份 CSV。[参数](https://github.com/akiver/cs-spray-patterns/blob/12acd8b933cc977a8c2a752643496961041fcfdc/src/game-data/params-csgo.json) 对应 30 发、0.10 / 0.09 秒周期。[MIT 授权](AimForge.Core/Combat/Data/LICENSE.txt) 随包提供。
- 此为[按游戏参数计算的参考模型](https://github.com/akiver/cs-spray-patterns/blob/12acd8b933cc977a8c2a752643496961041fcfdc/docs/punch.md)，非官方实录。每发使用相对首发的绝对角偏移，水平轴按本程序方向反号。发间插值只用于连续显示，不等同于游戏镜头动作。未建模散布、移动、急停、蹲姿、开镜或断射后回弹。
- [狂徒](https://wiki.playvalorant.com/en-us/Vandal) / [幻影](https://wiki.playvalorant.com/en-us/Phantom) 的标准射速和装填数据来自 VALORANT Wiki。另见 [Riot 对连射影响因素的说明](https://playvalorant.com/en-us/news/dev/valorant-data-drop-phantom-vs-vandal/)。
- 垂直、横向和散布关键点来自第三方数据页 [Vandal](https://valorant.gs/weapons/vandal/) 和 [Phantom](https://valorant.gs/weapons/phantom/)。按第 1 发索引 0、关键点间线性插值、末端保持处理，蹲姿三项乘 0.85。第 8 发站姿垂直参考分别为 7.6° 和 6.4°。连发时训练视角跟随垂直曲线，松开或弹匣打空后按页面恢复时间 0.38 / 0.35 秒线性回正。这是训练显示方式，未验证原版镜头回正、快速断射、开镜和移动射击。
- [灵敏度换算参考](https://sensshift.com/games/)　每鼠标计数的转角为灵敏度乘以 0.022° 或 0.07°，DPI 只用于计算 eDPI 和 cm/360。CS:GO 用 4:3 基准视场角按窗口宽高比换算，默认在 16:9 下约为 106.26°。无畏契约用水平 103°。系统、鼠标驱动和实际输入链路可能影响结果。

## 声音与性能

训练内按 M 静音或恢复，V 隐藏或显示枪模。四把枪共用以下 CC0 素材，均非游戏原版资源。

- qubodup 的 [Rifle Shooting](https://freesound.org/people/qubodup/sounds/238916/) 和 [Assault Rifle Reload](https://freesound.org/people/qubodup/sounds/815879/)。将录音剪辑、降音量并转换成单声道 PCM。三段枪声交替播放，支持尾音重叠，设备打开失败时回退到单通道。换弹声配合无畏契约空匣计时播放。
- Robin Lamb 的 [Low Poly FPS Rifle and Hands](https://opengameart.org/content/low-poly-fps-rifle-and-hands)。从 Blender 动画导出 7 帧手部和步枪网格，逐帧插值。F3 按射击周期调整播放速度，其他训练每次播放 0.25 秒。未提供配套换弹动作或真人动捕。

如有自己录制且有权使用的短音效，在 EXE 旁的 `audio` 目录放入标准 PCM WAV（每个不超过 4 MiB），文件名为 `Ak47.wav`、`M4A4.wav`、`Vandal.wav`、`Phantom.wav`。可选命中混音如 `Ak47.hit.wav`，缺少时用普通射击声。重启加载。自定义录音使用单通道播放，新声打断旧声。其他训练模式使用当前配置的首把武器声音。

界面显示约 0.25 秒窗口内的平均渲染 FPS 和最长帧耗时。测试中的时间序列验证计时逻辑，不能证明设备实际帧率。窗口和垂直同步在 `appsettings.json` 调整。有效成绩退出训练时写入 `data/`，R 重置或切枪会放弃本轮。

## 开发与验证

```powershell
dotnet test AimForge.sln -c Release
dotnet publish AimForge.App/AimForge.App.csproj -c Release -r win-x64 --self-contained true -o out/AimForge
```

核心算法位于 AimForge.Core，统计存储位于 AimForge.Infrastructure，输入和 OpenGL 绘制位于 AimForge.App。Windows 上需另测鼠标原始输入、不同缩放、失焦、声音设备和帧时间。
