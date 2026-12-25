# 游戏与英语学习项目

想练瞄准，从 AimForge 开始。想在三维场景中学英语，可以先试网页端的《词场冒险》。维护课程或开发 Unreal 客户端时，分别进入对应工程。

| 项目 | 当前内容 | 入口 |
| --- | --- | --- |
| AimForge | CS:GO 连射参考模型与无畏契约双轴压枪参考训练，使用 .NET 9 和 OpenGL | [Mac 和 Windows 启动与按键](电脑游戏/README.md) |
| 词场冒险 | 六个单元的三维探索、词汇收集和读写练习 | [网页端说明](手机游戏/word-quest-game/README.md) |
| Word Quest UE | Unreal Engine 5.9，面向 macOS，从 2090 序幕进入第一单元 | [编译与启动](手机游戏/word-quest-ue/README.md) |
| Word Quest 内容库 | 四级 4543 词、六级 3991 词、读写教程 3 共 6 个单元 130 词 | [课程模板与数据结构](手机游戏/word-quest/README.md) |

## 先体验一次

**练枪** · Apple 芯片 Mac 解压后双击 AimForge.app。在 Windows 上进入 [电脑游戏](电脑游戏/)，查看运行环境后使用 `启动 AimForge.bat`。按 `1` 或 `2` 切换游戏配置，`F1` 到 `F5` 依次选择甩枪、跟枪、压枪、预瞄和反应。`R` 重置，`Esc` 保存退出。CS:GO 使用 64 tick 参考模型，无畏契约支持狂徒和幻影的双轴压枪参考、蹲姿和随机换向训练。训练内按 M 静音、V 隐藏持枪模型。

**网页学英语** · 安装 Node.js 和 npm 后，从仓库根目录运行以下命令。

```sh
cd 手机游戏/word-quest-game
npm install
npm run dev
```

打开 Vite 输出的地址。进入一个单元，沿路线收集词汇光球，查看释义与例句，再回到学习圣所进行阅读、翻译或写作练习。

**Mac 客户端** · 先按 [UE 工程说明](手机游戏/word-quest-ue/README.md) 确认引擎路径、挂载资源盘并编译编辑器模块，再运行 `Tools/play_mac.command`。课程库中的四六级词表与各客户端已接入的课程范围分开维护。

## 资源与目录

大文件存放遵循 [数据存放约定](AGENTS.md)。仅克隆源码可能缺少外部资源。[微信游戏](微信游戏/) 目前为预留目录。
