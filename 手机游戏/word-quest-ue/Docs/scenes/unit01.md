# 单元 1 · The digital age: Are we ready? —— 按真实课文重建的场景设计

数据版（供 UE 搭建脚本读取）：`Content/Data/memory/textbook_scenes/unit01.json`。本文是它的说明。

## 总体做法

- 每篇文章一张关卡：`/Game/Memory/Scenes/U01/L_U01_A`、`L_U01_B`、`L_U01_C`。
- 一篇文章里的多个场景是同一关卡里的多个“记忆布景”，沿 X 轴每隔 60 m 摆一个，四周是暗色记忆虚空。
- 场景之间用“记忆溶解”切换：画面化成光尘，再在下一个布景凝聚。
- 课文按场景显示英文字幕，旁白按句时间轴推进。A 篇第三段分给 A2、A3、A4，依次播放家庭、会议和图书馆三部分。
- 生词附着在场景物件上：走近物件会浮现单词。
- 练习放进对应场景的“断片”里：场景冻结，在画面中作答。
- Text B 是“过去 / 现在”对照文，布景分 `then` 和 `now` 两层：先凝聚 then，读到对应句子时 now 覆写 then（即“记忆覆写”）。

## Text A · Connection or Conversation（8 个场景）

| # | 场景 | 段落 | 地点 · 时间 · 光 | 人物 | 关键物件（附着生词） | 断片 / 练习 |
|---|------|------|------------------|------|---------------------|-------------|
| A1 | 离线日 | 1 | 郊区住宅客厅，周六午后，暖斜阳 | Paul、Maria 在扶手椅读书；Jason、Jack 在对面下棋 | 棋盘（absorbed）、门边装手机的收纳篮（offline）、书、挂历（scenario, convention） | 先进入客厅阅读，再完成课前思考和 Understanding Q1 |
| A2 | 永远在线 | 2–3 | 同一客厅被“覆写”：一家人并排坐，各自低头看屏，冷光 | 同一家人 | 手机屏的诱惑光（lure, immersed）、平板（tablet） | 物件词汇 immerse / lure |
| A3 | 董事会 | 3 | 公司会议室，长桌，百叶窗条纹光 | 高管们在桌下打字 | 长桌、会议材料、桌下发光的手机（executive） | Expressions in use 1–3 |
| A4 | 图书馆与科技园区 | 3–4 | 大学图书馆阅览区 → 科技公司园区草坪，下午 | 学生、员工每人罩在一个半透明气泡里 | 气泡（bubble）、键盘、触屏（identical, furious） | Understanding Q2，观察各自盯着屏幕的人 |
| A5 | 律所驾驶舱 | 5 | 律所开放办公区，清晨冷白光 | 年轻律师戴大耳机；资深合伙人在门口看 | 笔记本 + 平板 + 多部手机（suite）、大耳机、桌面逐渐变成驾驶舱（convert, cockpit, plunge） | Word building 与 Expressions in use 4–8 |
| A6 | 一小口一小口 | 6–9 | 抽象记忆空间：消息光点像水滴落下；中央一张咖啡桌，两人面对面说话 | 两位朋友 | 消息光点（sips, discrete）、咖啡杯（swallow）、语气波纹（nuance, observant） | Banked cloze（整段） |
| A7 | 神圣的谈话空间 | 10–11 | 厨房做家务、餐厅、没有设备的车厢、周四的办公室，四个小布景并排 | 一家人、同事 | 洗碗池（domestic, chore）、餐桌（sacred）、车内收纳盒、白板上的 “Conversational Thursday”（collaborate, consultant） | Words in use |
| A8 | 抬头 | 12 | 回到 A1 客厅，黄昏 | 全家抬头看彼此 | 手机篮、棋盘 | Understanding Q3–8、Critical thinking 和 Structure writing |

## Text B · Living in the digital world（8 个场景，then / now 覆写）

| # | 场景 | 段落 | then | now | 生词 | 练习 |
|---|------|------|------|-----|------|------|
| B1 | 引子：数字浪潮 | 1 | 九十年代末的城市剪影 | 城市被光纤光路织成一张网 | subliminal, ironic, imposition | Reading skills |
| B2 | 教室 | 2 | 粉笔、黑板擦、黑板、装满课本的书包 | 交互式白板、平板电子书、Wi-Fi 信号 | duster, interactive, advent, broadband | MCQ 1–2 |
| B3 | 孩子 | 3 | 窗外操场上孩子在玩 | 室内每个孩子都在玩游戏机 | abreast, savvy | MCQ 3 |
| B4 | 家 | 4 | 厨房旧菜谱、客厅里抢一台电视的兄弟姐妹 | 支在罐子上的平板菜谱、每人一台笔记本 | hectic, recipe, sibling | MCQ 4 |
| B5 | 工作 | 5 | 整排格子间，人人坐到天黑 | 居家办公桌 + 视频会议九宫格 | monitor, arena, align | MCQ 5 |
| B6 | 假期 | 6 | 旅行社柜台、厚厚的宣传册、被美化的度假村海报 | 笔记本上的订票网站和点评、真实照片 | agent, dedicated, brochure, luxurious, discerning, accommodation | Collocation |
| B7 | 一条街的四种日常 | 7 | 银行排队、报摊、录像带店、街机 | 手机银行、新闻应用、下载、联网对战 | practicality, credibility | MCQ 6 |
| B8 | 社交与未来 | 8–9 | 旧相册、朋友名单 | 社交平台光点网络，城市夜景向远方延展 | akin, blackmail, evade, concede, erase, flourish, foreseeable | MCQ 7–8 与 Critical thinking |

## Section C · A smartphone is all you need（6 个场景，北京一天不带钱包）

| # | 场景 | 时间 | 物件 | 机制 |
|---|------|------|------|------|
| C1 | 胡同煎饼摊 | 清晨 | 煎饼摊车、二维码牌、6 元 | 扫码付款交互 |
| C2 | 小超市收银台 | 上午 | 货架、收银台、“Welcome to use mobile payment!” 牌 | 找出提示牌 |
| C3 | 街头出行 | 中午 | 网约车、共享单车（扫码开锁） | 选出行方式 |
| C4 | 餐厅 | 下午 | 三明治、咖啡、服务员、优惠券、虚拟会员卡 | 出示电子优惠券 |
| C5 | 时装店门口与商场 | 傍晚 | 时装店门牌、商场中庭 | 扫描商场收款码 |
| C6 | 夜晚书桌 | 夜 | 手机上缴水电费、信用卡账单、货币基金 | 确认账单，回顾全天，再把“互联网+”逐句译成英文 |

## Unit project

A、B、C 三篇在同一游戏会话内全部完成后，可以回到 2090 公寓。尾声以“一天不用手机”的实验收束，并提供重温第一单元的入口。

## 物件库（Blender 代码建模 → FBX → UE）

扶手椅、沙发、茶几、书架、书、棋盘与棋子、手机收纳篮、手机、平板、笔记本电脑、大耳机、会议长桌、办公椅、百叶窗、图书馆书架、阅览桌、键盘、半透明气泡、驾驶舱仪表盘、咖啡桌、咖啡杯、厨房台面、洗碗池、餐桌、车厢内饰、白板、黑板、粉笔与黑板擦、书包、交互白板、游戏机、电视、旅行社柜台、宣传册架、银行柜台、报摊、录像带架、街机、煎饼摊车、二维码牌、超市货架、收银台、网约车、共享单车、时装店门面。
