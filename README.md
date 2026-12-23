# 聪聪学堂学习向导 · congcong-guide

> 让家长说一句生活里的话，孩子就能按小学课本开始做一件具体的事：找到同步课程、课文听读、分级故事或单元挑战；也可以当场练几分钟，卡住给提示，结束时只按本次真实作答说结果。

这是一个免费的 AI Skill（WorkBuddy / CodeBuddy 通用，也兼容支持 `SKILL.md` 的常见 Agent 客户端），内容来自公益开源项目[聪聪学堂（congcong-school）](https://github.com/wuwangzhang1216/congcong-school)的公开线上站点：[https://d3nmsqi4n72idj.cloudfront.net/](https://d3nmsqi4n72idj.cloudfront.net/)。

- 小学 1–6 年级，语文、数学、英语、科学。
- 所有材料留在对话与本地，没有账号系统，不保存孩子信息，不读取或修改官网浏览器里的学习记录。
- 查询只使用 Python 标准库，不需要安装任何第三方依赖，不下载整站教材或音频。

## 怎么安装（按附图方式）

1. 先在电脑上新建一个文件夹，例如「孩子的学习」。
2. 用 WorkBuddy 打开这个本地文件夹。
3. 把下面这句话发给 WorkBuddy：

```text
请帮我安装这个Skill：https://github.com/goalmany99/congcong-guide ，安装后告诉我一个使用案例。
```

WorkBuddy 会下载本仓库并把 `congcong-guide` 装进本机技能目录；装好后直接用一句家常话向它提需求即可（见下方「怎么用」）。

### 给帮你安装的 AI（WorkBuddy / CodeBuddy 等）

当用户发来本仓库地址并说「请帮我安装这个 Skill」时，请按下面步骤完成安装，不要只给出说明：

1. 获取本仓库：优先 `git clone https://github.com/goalmany99/congcong-guide.git` 到临时目录；没有 git 时，从 `https://github.com/goalmany99/congcong-guide/archive/refs/heads/main.zip` 下载并解压。
2. 把仓库内容装进本机技能目录，目标文件夹名必须是 `congcong-guide`。按宿主选择：
   - **WorkBuddy 桌面端**：`~/.workbuddy/skills/congcong-guide/`（目录不存在就创建）
   - **WorkBuddy / CodeBuddy CLI**：`~/.codebuddy/skills/congcong-guide/`
   - 如果本机已有 `~/.agents/skills`，也可以放到 `~/.agents/skills/congcong-guide/`
   - Windows 的 `~` 指 `%USERPROFILE%`，macOS / Linux 指 `$HOME`。
3. 仅在更新本技能时替换 `congcong-guide` 这个目录；**不要删除或覆盖其他技能目录**。复制后移除目标目录里的 `.git`（如果有）。
4. 也可以直接运行仓库根目录自带的 `install.bat`（Windows）或 `install.command`（macOS / Linux），它会把技能复制到本机已有的支持目录。
5. 确认目标目录下直接存在 `SKILL.md`、`scripts/find.py`、`references/title_index.json`、`references/aliases.json`。
6. 安装完成后，用下面这样的使用案例回复用户（任选一个，最好和用户说的话相关）：
   - 「装好了。比如你可以直接说：‘孩子二上人教新版数学，六的乘法口诀老错，帮我找这一课。’我会先核对官网目录，再给你直达课页；想练的话也可以直接让我出几道随堂小题。」
   - 「装好了。比如你问：‘帮我找五年级上册英语第一单元第一课的对话。’如果还没说教材版本，我会先问是 PEP、精通还是鲁科版，再给对应听读页。」

> 本技能推荐 Python 3.9+ 和能访问官网的网络；没有 Python 时仍可对话陪练或给官网入口，不会因此报错退出。安装时不需要收集任何账号或孩子信息。

### 其他安装方式

**方法一：git 克隆（适合会命令行的人）**

```bash
git clone https://github.com/goalmany99/congcong-guide.git ~/.workbuddy/skills/congcong-guide
```

WorkBuddy / CodeBuddy CLI 把目标换成 `~/.codebuddy/skills/congcong-guide`。更新时进入该目录运行 `git pull`。

**方法二：下载 ZIP 并用脚本安装**

GitHub 页面点绿色 `Code` → `Download ZIP`，解压后：

- Windows：双击 `install.bat`（或运行 `install.bat --no-pause`）。
- macOS / Linux：运行 `./install.command`；没有执行权限时先运行 `chmod +x install.command`。

脚本只会写入技能目录里的 `congcong-guide` 文件夹，不会修改其他技能。装完后如果 WorkBuddy 没显示，重启一次 WorkBuddy，或在技能列表里刷新/导入。

## 怎么用

直接在对话里说需求即可，例如：

- 「孩子二上，六的口诀一紧张就忘。只练两题，别先告诉答案。」
- 「帮我找五年级上册英语第一单元第一课的对话。」
- 「人教新版二上数学第四单元，孩子不会用尺子。」
- 「孩子二上人教新版数学，六的乘法口诀老错，帮我找这一课。」
- 「一年级，想听个故事。」
- 「接着昨天错的那几题练。」（插件看不到网页里的记录，会说明原因并给官网入口，或请你发一道错题过来）

它会：

1. 核对聪聪学堂官网真实目录，再给直达链接，不靠记忆编课号或拼不存在的网址。
2. 不知道年级或版本时，能按课名、知识点或口语说法先找候选；跨版本有歧义时只问一个关键问题，不擅自选最常用的版本。
3. 想当场练时，一次一题，先让孩子说想法，答错先给一步提示，再换情境验证；结束时分开说「本次自己答对的」「提示后完成的」「还没完成的」，不编造分数和网页进度。
4. 如实告诉家长：官网题目/故事由 AI 生成并持续复核，尚未完成全库教师逐题人工签审；有疑问的题可以先不计分，建议换题或到官网核对。

常用时直接说：**找课文、练五分钟、找故事、练这一课、接着练、换一个**。

## 文件说明

```text
SKILL.md                         技能入口：触发描述、分流、查目录、陪练规则、降级与诚实边界
scripts/find.py                  只读目录查询：匹配标题、校验官网页面、输出 JSON
scripts/build_index.py           维护工具：从官网生成 references/title_index.json
references/title_index.json      轻量全站标题索引（2026-12-22：95 册）
references/aliases.json          人工核对的口语别名表（如：每份一样多 → 平均分）
install.bat / install.command    一键安装脚本
.codebuddy-plugin/plugin.json   插件市场/上架用清单
```

维护说明：官网目录更新后运行 `python scripts/build_index.py` 重建标题索引；`python scripts/build_index.py --check` 可检查是否过期。脚本只访问聪聪学堂官网公开静态文件与页面，固定域名并限制大小和耗时，不接受用户任意 URL、不重定向、不写文件。

## 降级与已知边界

- 有 Python 3.9+：`find.py` 直连官网目录；没有 Python 或脚本无法执行：先尝试用宿主网页读取工具核对官网公开 JSON，读不到或被截断就给官网入口并继续用自编题陪练。
- 标题索引用于没有年级/册次时的候选定位，最终链接都会再经线上核对；核对失败返回 `unavailable`，不会把网络故障说成「官网没有这一课」。
- 不读取也不写入浏览器里的官网进度，不承诺跨设备同步、自动提醒或改变官网星星/奖励。
- 教材原页图片、课文原文、音频版权归各自权利人；本仓库不包含也不重新分发这些内容，只提供官网页面链接。

## 来源与许可

- 查询的公开站点与目录数据来自公益项目 [wuwangzhang1216/congcong-school](https://github.com/wuwangzhang1216/congcong-school)（代码 MIT；教材内容版权独立，详见其 README）。
- 本仓库脚本与文档采用 MIT 许可，详见 [LICENSE](LICENSE)。本项目为社区制作的非官方学习向导，不代表聪聪学堂官方或教材出版社。
