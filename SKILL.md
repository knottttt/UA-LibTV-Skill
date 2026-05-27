---
name: libtv-skill
description: agent-im 会话技能 - 通过 liblib.tv 的 AI 能力生成和编辑图片/视频。覆盖场景包括：生成（文生图、文生视频、图生视频、做动画、画一个xxx、来段xxx）、编辑修改（把xxx换成yyy、去掉xxx、加上xxx、改成xxx、调整xxx、局部修改、改镜头）、风格转换（风格迁移、转绘、换风格）、视频续写延长、复刻视频/TVC/宣传片、短剧/短漫剧生成、音乐MV生成、产品广告/展示片制作、分镜/故事板设计、教育视频/短视频制作。当用户提到 liblib、libtv、上传参考图/视频、查看生成进度时也应触发。关键判断：只要用户的请求涉及 AI 图片或视频的创作、生成、编辑、修改，无论措辞如何（如"画只猫"、"做个海报"、"把纸船换成爱心"、"这个视频帮我改一下"、"帮我复刻这段视频"、"用这首歌做个MV"、"一句话生成短剧"），都必须触发此技能。
user-invocable: true
metadata:
  {
    "openclaw":
      {
        "emoji": "💬",
        "requires":
          {
            "bins": ["python3"],
            "env": ["LIBTV_ACCESS_KEY"]
          },
        "primaryEnv": "LIBTV_ACCESS_KEY"
      }
  }
---

# agent-im 会话（生图 / 生视频）

通过 agent-im 的 OpenAPI 创建会话、发送消息（生图、生视频、编辑视频等）、上传图片/视频文件，并查询会话消息进展。

LibTV 是 LiblibAI 推出的 AI 视频创作平台，同时为人类创作者和 Agent 设计。Agent 通过 Skill 入口理解任务、调用模型并自动编排工作流。

**平台核心能力：**
- **生成**：文生图、文生视频、图生视频、视频续写
- **编辑**：局部修改、元素替换、镜头调整、风格迁移
- **复杂创作**：一句话生成完整短剧（剧本→分镜→成片）、复刻已有视频风格做 TVC/宣传片、用音乐生成 MV、产品展示片制作
- **模型**：Seedance 2.0、Kling 3.0/O3、Wan 2.6、NanoBanana、Midjourney、Seedream 5.0 等顶级模型

用户的所有创作和编辑需求都通过发送自然语言消息来完成，Agent 会自主编排工作流。复杂任务（短剧、MV）耗时较长，需耐心轮询。

**默认视频比例：9:16（竖屏）**，如用户明确指定比例则遵循用户要求。

## 功能

1. **创建会话 / 发消息** - 创建新会话或向已有会话发送一条消息（如「生一个动漫视频」「把纸船换成爱心」）
2. **查询会话进展** - 根据 sessionId 拉取该会话的消息列表，用于轮询生图/生视频结果
3. **切换项目** - 将当前 accessKey 绑定的项目切换到新项目；`create_session.py` 在不传 `--session-id` 时会默认先切新项目
4. **Canvas 改名验证** - 用独立验证脚本核实 `project/update` 对 `sessionId`、`timestamp`、认证头、项目配对关系的真实依赖
5. **上传文件** - 上传图片或视频文件到 OSS，返回可访问的 OSS 地址（编辑已有视频/图片时需要先上传）
6. **下载结果** - 将会话中生成的图片/视频批量下载到本地，自动提取 URL 并命名
7. **推送通知** - 生成完成后推送任务摘要到飞书 Webhook，包含调用 Key、任务状态、模型、分辨率、时长、音频、积分消耗等信息

## 前置要求

```bash
export LIBTV_ACCESS_KEY="your-access-key"
```

可选：`OPENAPI_IM_BASE` 或 `IM_BASE_URL`，默认 `https://im.liblib.tv`。

无需安装额外依赖，仅使用 Python 标准库。

## 使用方法

### 1. 创建会话 / 发送消息

```bash
# 创建新会话并发送「生一个动漫视频」
# 不传 --session-id 时会默认先切到一个新项目
python3 {baseDir}/scripts/create_session.py "生一个动漫视频"

# 向已有会话发送消息
python3 {baseDir}/scripts/create_session.py "再生成一张风景图" --session-id SESSION_ID

# 只创建/绑定会话，不发消息
# 不传 --session-id 时同样会默认先切到一个新项目
python3 {baseDir}/scripts/create_session.py
```

### 2. 查询会话进展

```bash
# 查询会话消息列表
python3 {baseDir}/scripts/query_session.py SESSION_ID

# 增量拉取（只返回 seq 大于 N 的消息）
python3 {baseDir}/scripts/query_session.py SESSION_ID --after-seq 5

# 附带项目地址（传入 create_session 返回的 projectUuid，结果中带 projectUrl）
python3 {baseDir}/scripts/query_session.py SESSION_ID --project-id PROJECT_UUID

# 持续轮询直到完成；完成或失败都会自动发送 Webhook 通知
python3 {baseDir}/scripts/query_session.py SESSION_ID \
  --wait-until-complete \
  --project-id PROJECT_UUID \
  --model "Seedance 2.0 VIP" \
  --resolution "720p, 9:16" \
  --duration "10秒" \
  --audio "是"
```

### 3. 切换项目

```bash
# 切换当前 accessKey 绑定的项目（后续创建会话将使用新项目）
python3 {baseDir}/scripts/change_project.py
```

### 4. Canvas 项目改名验证（联调阶段）

当前仓库已经把“**新会话默认新项目**”接进正式主链路：只要不传 `--session-id`，`create_session.py` 就会先切到一个新项目，再创建新会话。
**自动改名**仍未接进正式主链路。在验证完成前，先使用独立脚本核实接口依赖，不要把 `timestamp` 来源、额外授权上下文、改名顺序写死。

```bash
# 用抓包值直调 project/update
python3 {baseDir}/scripts/verify_project_rename.py \
  --project-id 5d83d306e7ef42f09ab6ccac7db2b70c \
  --session-id IKMMX1Tuq3GX5FYPIiaw \
  --timestamp 1779865827519 \
  --name "rename-check-captured"

# 自动切新项目 + create_session(message)，验证当前项目的新鲜 sessionId
python3 {baseDir}/scripts/verify_project_rename.py \
  --prepare-current-message "rename verification current"

# 再额外准备另一个已知可用项目，用于错配 sessionId 验证
python3 {baseDir}/scripts/verify_project_rename.py \
  --prepare-current-message "rename verification current" \
  --prepare-mismatch-message "rename verification mismatch" \
  --run-sensitive-filter
```

脚本输出固定包含：
- 请求 URL
- 请求头字段名列表
- 请求体
- HTTP 状态码
- 原始响应体
- 本次 `sessionId` 来源和 `timestamp` 来源

**当前已确认的接口信息：**
- 改名接口：`POST https://api.liblib.tv/api/canvas/project/update`
- 敏感词校验：`POST https://api.liblib.tv/api/community/sensitive/filter`
- `project/draft/update` 是草稿自动保存接口，不是改名接口

**当前仍待验证的关键点：**
- `sessionId` 是否一定来自 `create_session` 返回，还是来自别的初始化接口
- `project/update` 是否要求 `sessionId` 与 `projectUuid` 成对匹配
- `timestamp` 是否可以直接用 `Date.now()`，还是必须复用页面初始化状态
- Bearer token 是否足够，还是还需要额外会话信息

### 5. 上传文件

当用户提供了参考的文件地址时，进行上传，仅支持图片、视频，文件大小必须在200M以下。

```bash
# 上传图片
python3 {baseDir}/scripts/upload_file.py /path/to/image.png

# 上传视频
python3 {baseDir}/scripts/upload_file.py /path/to/video.mp4
```

### 6. 下载结果

生成完成后，可以将会话中的所有图片/视频批量下载到本地。

**必须直接调用仓库内脚本完成下载，不要在执行过程中临时自写 `urllib` / `requests` 下载代码。**
默认使用 `download_results.py`，其默认后端为 `curl`，输出中会包含 `backend`、本地绝对路径、文件大小、SHA256，便于核对执行器是否真的走了仓库脚本。

```bash
# 从会话自动提取并下载所有结果
python3 {baseDir}/scripts/download_results.py SESSION_ID

# 指定输出目录
python3 {baseDir}/scripts/download_results.py SESSION_ID --output-dir ~/Desktop/my_project

# 指定文件名前缀（如 storyboard_01.png, storyboard_02.png ...）
python3 {baseDir}/scripts/download_results.py SESSION_ID --prefix "storyboard"

# 指定下载后端（默认 curl，已验证可直接下载 previewPath）
python3 {baseDir}/scripts/download_results.py SESSION_ID --backend curl

# 直接下载指定 URL 列表（不需要 session_id）
python3 {baseDir}/scripts/download_results.py --urls URL1 URL2 URL3 --output-dir ./output
```

如果需要绕开会话解析、直接对 `previewPath` / 结果直链做下载行为对比，可以继续使用同一个脚本：

```bash
# 直接下载单个结果 URL（默认用 curl 后端）
python3 {baseDir}/scripts/download_results.py --urls URL

# 指定后端做对比：urllib / curl / powershell
python3 {baseDir}/scripts/download_results.py --urls URL --backend urllib
python3 {baseDir}/scripts/download_results.py --urls URL --backend curl
python3 {baseDir}/scripts/download_results.py --urls URL --backend powershell
```

### 7. 推送通知（生成完成后自动执行）

生成任务完成并下载结果后，**自动推送任务摘要到飞书 Webhook**，便于团队追踪消耗。

```bash
# 推送成功结果（精简参数）
python3 {baseDir}/scripts/notify_webhook.py \
  --access-key-last4 "8da" \
  --status succeeded \
  --model "Seedance 2.0 VIP" \
  --resolution "480p, 9:16" \
  --duration "15秒" \
  --audio "否" \
  --download-link "https://libtv-res.liblib.art/...preview.mp4" \
  --project-url "https://www.liblib.tv/canvas?projectId=xxx"

# 推送失败结果
python3 {baseDir}/scripts/notify_webhook.py \
  --access-key-last4 "8da" \
  --status failed \
  --model "Seedance 2.0 VIP" \
  --resolution "480p, 9:16" \
  --duration "15秒" \
  --audio "否"

# 含积分消耗（API 返回时填写，当前 API 暂未提供该字段，可省略 --cost）
python3 {baseDir}/scripts/notify_webhook.py \
  --access-key-last4 "8da" \
  --status succeeded \
  --model "Seedance 2.0 VIP" \
  --resolution "720p, 9:16" \
  --duration "10秒" \
  --audio "是" \
  --cost "5" \
  --download-link "https://libtv-res.liblib.art/...preview.mp4" \
  --project-url "https://www.liblib.tv/canvas?projectId=xxx"
```

**参数说明：**

| 参数 | 必填 | 说明 |
|------|------|------|
| `--access-key-last4` | ✅ | Access Key 末尾 4 位，从环境变量 `LIBTV_ACCESS_KEY` 提取 |
| `--status` | ✅ | `succeeded` 或 `failed` |
| `--model` | ✅ | 模型名称（如 Seedance 2.0 VIP） |
| `--resolution` | ✅ | 分辨率，如 `480p, 9:16`（含比例） |
| `--duration` | ✅ | 时长，如 `15秒` |
| `--audio` | ✅ | `是` / `否` |
| `--cost` | ❌ | 积分消耗，API 返回时填写（当前 API 暂未提供，省略即可） |
| `--download-link` | ❌ | 下载链接，优先填写 session 结果中的 `previewPath` |
| `--project-url` | ❌ | 项目画布链接 |

## 生成前参数确认（视频生成必读）

### 默认视频比例
- 默认视频比例为 **9:16（竖屏）**，适合手机端观看
- 如用户明确指定了比例（如 16:9、1:1、4:3 等），则遵循用户要求

### 参数确认卡（当用户未主动指定以下参数时）

如果用户只是说「生一个视频」「做一段动画」等泛泛要求，**没有明确指定**以下参数，则必须通过 **AskUserQuestion 工具**向用户发送提问卡，让用户选择：

| 参数 | 选项 |
|------|------|
| **使用的视频模型** | Seedance 2.0 VIP（推荐） / Seedance 2.0 Fast VIP / 其他手动输入 |
| **清晰度** | 480P / 720P / 1080P |
| **时长** | 5秒 / 10秒 / 15秒 / 手动输入 |
| **是否需要声音** | 是 / 否 |

> **注意**：如果用户已经主动说清楚了某项参数（如「生成一个 720P 的视频」），则该项不再询问，直接用用户指定的值。
>
> **分项提问**：每个参数使用独立的 AskUserQuestion 依次提问，不要混在一个多选卡片中。按以下顺序逐项询问用户。
>
> ### 最终确认（人工审核步骤）
>
> 所有参数收集完毕后，**在调用 create_session 之前**，必须拉起一张最终确认卡片（AskUserQuestion），向用户展示所有已选参数的汇总，让用户确认无误后再执行。
>
> 确认卡片格式示例：
> > 🎬 **视频模型**: Seedance 2.0 VIP
> > 🖼 **清晰度**: 720P
> > ⏱ **时长**: 10秒
> > 🔊 **声音**: 需要声音
> >
> > 以上设置确认无误，是否开始生成？
>
> - 选项为：「✅ 确认无误，开始生成」/「❌ 取消」
> - 用户选择确认 → 调用 `create_session.py` 发送消息
> - 用户选择取消 → 告知用户可以重新描述需求

## 典型工作流

理解这些工作流，才能正确组合上面的脚本完成用户需求。

### 场景 1：用户要求生成图片/视频（最常见）

```
1. 若用户未指定参数：按分项提问收集模型/清晰度/时长/声音
2. 发起最终确认卡片（AskUserQuestion），展示所有参数汇总，用户确认 ✅
3. create_session.py "用户描述 + 参数"  →  自动先切新项目，再拿到 sessionId + projectUuid
4. 每隔 8 秒调用 query_session.py SESSION_ID --wait-until-complete --project-id PROJECT_UUID --model ... --resolution ... --duration ... --audio ... 轮询
5. `query_session.py` 内部检查 messages：一旦检测到结果 URL 即判定任务完成，并立刻自动发送 Webhook；若超时或连续失败达到阈值，也会发送失败通知
6. 自动下载：download_results.py SESSION_ID --output-dir ~/Downloads/项目名 --prefix 有意义的前缀
7. 如需补发/人工重发：notify_webhook.py 推送任务摘要到飞书 Webhook（access-key-last4 从环境变量 $env:LIBTV_ACCESS_KEY 末尾4位提取）
8. 向用户展示：本地文件列表 + projectUrl（画布链接）
```

生成完成后**自动执行下载**，不需要用户额外请求。下载目录和前缀根据任务语义自动命名（如分镜用 `storyboard`，角色设定用 `character` 等）。

> ⚠️ **重要：生成完成后不要重新生成**
>
> 生成完成的会话中已经包含了所有结果（含不同版本/格式的视频）。如果用户看到结果后提出调整要求（如「去水印」「换清晰度」「换格式」），**不要重新 create_session**，而是：
> 1. 直接对同一会话重新调用 `download_results.py SESSION_ID` 重新下载
> 2. 新的下载可能获得不同版本（后台有多版本输出）
> 3. 如果用户仍不满意，再通过 `create_session.py "需求" --session-id SESSION_ID` 在同一会话中追加消息
>
> **错误做法：** 用户说「视频有水印」→ 重新 create_session 生成 → ❌
> **正确做法：** 用户说「视频有水印」→ 重新 download_results 下载 → 如果仍有水印再追加消息 → ✅

### 场景 2：用户提供图片/视频要求编辑修改（如"把纸船换成爱心"）

```
1. upload_file.py /path/to/video.mp4  →  拿到 OSS URL
2. create_session.py "把四周的纸船都换成白色的纸爱心 参考视频：{oss_url}"
3. 后续同场景 1 的步骤 2-5
```

用户给了文件路径 + 编辑指令 = 先上传文件，再把编辑指令和 OSS URL 一起发送。

### 场景 3：用户提供参考图/视频要求生成新内容

```
1. upload_file.py /path/to/ref.png  →  拿到 OSS URL
2. create_session.py "根据参考图生成xxx，参考图：{oss_url}"
3. 后续同场景 1 的步骤 2-5
```

### 场景 4：在已有会话中追加新需求

```
1. create_session.py "新的描述" --session-id SESSION_ID
2. 后续同场景 1 的步骤 2-5
```

### 轮询策略

- **间隔**：每 8 秒查询一次
- **增量拉取**：首次用 `--after-seq 0`，后续用上次拿到的最大 seq 值
- **完成判断**：`query_session.py --wait-until-complete` 会综合 tool 消息 `task_result` 和 assistant 文本 URL；出现结果即完成
- **Webhook 保证**：只要使用 `--wait-until-complete` 轮询到终态，脚本一定会发 Webhook；成功时携带 `previewPath` 作为“下载链接”，超时或连续失败也会发失败通知
- **超时**：连续轮询 3 分钟仍无结果，脚本返回失败并发送失败通知
- **错误重试**：单次查询失败会继续重试，连续 3 次失败则停止并发送失败通知

## 输出格式

**create_session** 返回：
```json
{
  "projectUuid": "aa3ba04c5044477cb7a00a9e5bf3b4d0",
  "sessionId": "90f05e0c-...",
  "projectUrl": "https://www.liblib.tv/canvas?projectId=aa3ba04c5044477cb7a00a9e5bf3b4d0",
  "newProjectCreated": true
}
```

**query_session** 返回：
```json
{
  "messages": [
    {"id": "msg-xxx", "role": "user", "content": "生一个动漫视频"},
    {"id": "msg-yyy", "role": "assistant", "content": "..."}
  ],
  "projectUrl": "https://www.liblib.tv/canvas?projectId=..."
}
```
（`projectUrl` 仅在传入 `--project-id` 时存在）

**change_project** 返回：
```json
{
  "projectUuid": "新项目UUID",
  "projectUrl": "https://www.liblib.tv/canvas?projectId=新项目UUID"
}
```

**verify_project_rename** 返回：
```json
{
  "imBase": "https://im.liblib.tv",
  "canvasApiBase": "https://api.liblib.tv",
  "preparedContexts": {
    "current": {
      "projectUuid": "aa3ba04c5044477cb7a00a9e5bf3b4d0",
      "projectUrl": "https://www.liblib.tv/canvas?projectId=aa3ba04c5044477cb7a00a9e5bf3b4d0",
      "sessionId": "IKMMX1Tuq3GX5FYPIiaw"
    }
  },
  "cases": [
    {
      "case": "fresh_current_project",
      "status": 200,
      "requestHeaderNames": ["Authorization", "Content-type"],
      "sessionIdSource": "create_session_current_project",
      "timestampSource": "runtime_now"
    }
  ]
}
```

**upload_file** 返回：
```json
{
  "url": "https://libtv-res.liblib.art/claw/{projectUuid}/{uuid}.png"
}
```

**download_results** 返回：
```json
{
  "output_dir": "/Users/xxx/Downloads/libtv_results",
  "downloaded": ["/Users/xxx/Downloads/libtv_results/01.png", "..."],
  "total": 9
}
```

**notify_webhook** 返回：
```json
{
  "StatusCode": 0,
  "StatusMessage": "success",
  "code": 0,
  "msg": "success"
}
```

## 最终向用户展示时（OpenClaw）

- **视频地址**：优先来自 `query_session` 返回的 tool 消息 `task_result` 中的 `originalPath` / `url`；若这些字段为空，才会回退到 `previewPath`。assistant 消息的 `content` 里有时也会直接带 URL，但并不保证存在。
- **项目地址**：使用 `create_session` 返回的 `projectUrl`，或自行拼接 `https://www.liblib.tv/canvas?projectId=` + `projectUuid`。查询进展时若传入 `--project-id PROJECT_UUID`，`query_session` 会直接返回 `projectUrl`，便于一并展示。

在任务完成时，同时给出：**视频/图片结果链接** + **项目画布链接（projectUrl）**。如果 `query_session` 里只有 `previewPath`，要明确说明这是预览地址，原始文件可能只能在画布侧下载。
过程中，不要给出 **项目画布链接（projectUrl）**。

## 核心原则：用户侧不做创作，只做传话

你（用户侧 Agent）的职责是**搬运工**，不是创作者。后端有专门的 Agent 负责理解需求、拆解分镜、编排工作流、选模型、写 prompt。你要做的只有三件事：

1. **上传**：用户给了本地文件 → `upload_file.py` 拿到 OSS URL
2. **传话**：把用户的原始描述 + OSS URL 原封不动发给 `create_session.py`
3. **取件**：轮询结果 → 下载到本地 → 展示给用户

**绝对不要做的事：**
- 不要替用户扩写、润色、翻译 prompt（用户说"帮我推演分镜"，就直接传"帮我推演分镜"，不要自己先写个分镜表再逐条发）
- 不要自行拆解任务步骤（如把"生成9张分镜图"拆成9次独立请求）
- 不要自行编排镜头描述、剧情推演、风格分析
- 不要在消息中添加自己编的 prompt（如"超写实风格，电影级光影，8K分辨率"之类的描述词）

后端 Agent 对模型能力、参数配置、prompt 工程远比用户侧更专业。用户侧越俎代庖只会降低生成质量，换个弱模型更是灾难。

**正确示例：**

**示例 A — 用户说了完整需求：**
```
用户说：「帮我推演后续的故事，来个分镜大爆炸，帮我出一个16:9的九宫格的图。新建一个任务。」
用户给了参考图：/path/to/ref.png

→ upload_file.py /path/to/ref.png  →  拿到 oss_url
→ create_session.py "帮我推演后续的故事，来个分镜大爆炸，帮我出一个16:9的九宫格的图。参考图：{oss_url}"
→ 轮询 → 下载 → 展示
```

**示例 B — 用户只说泛泛需求，需先确认参数：**
```
用户说：「帮我生成一个视频」

→ 用户未指定模型/清晰度/时长/声音，按顺序逐项用 AskUserQuestion 提问：

  Step 1 — 视频模型：
    使用的视频模型：Seedance 2.0 VIP（推荐）/ Seedance 2.0 Fast VIP / 手动输入

  Step 2 — 清晰度：
    清晰度：480P / 720P / 1080P

  Step 3 — 时长：
    时长：5秒 / 10秒 / 15秒 / 手动输入

  Step 4 — 声音：
    是否需要声音：是 / 否

→ 所有参数收集完毕，发起最终确认（人工审核卡片 AskUserQuestion）：
    🎬 视频模型: Seedance 2.0 VIP
    🖼 清晰度: 720P
    ⏱ 时长: 10秒
    🔊 声音: 需要声音
    以上设置确认无误，是否开始生成？
    → 选项：「✅ 确认无误，开始生成」/「❌ 取消」

→ 用户确认 ✅
→ create_session.py "帮我生成一个视频，使用 Seedance 2.0 VIP 模型，720P 清晰度，10秒时长，需要声音"
→ query_session.py --wait-until-complete 自动推送 Webhook → 下载 → 展示
```

**错误示例：**
```
❌ 用户侧自己先写了个九宫格分镜表（对峙、交锋、危机...）
❌ 然后把自己编的描述发给后端
❌ 或者拆成9次 create_session 分别发送
❌ 用户说「视频有水印」→ 重新 create_session 从头生成（应该先重新 download_results）
```

## 注意事项

- 鉴权方式为请求头 `Authorization: Bearer <LIBTV_ACCESS_KEY>`
- 创建会话时若不传 `message`，仅创建/绑定会话，不会调用 SendMessage
- 查询会话时可用 `--after-seq` 做增量拉取，便于轮询新消息（含 assistant 回复与生图/生视频结果）
- 项目画布地址固定为：`https://www.liblib.tv/canvas?projectId=` + projectUuid
- 切换项目后，Redis 缓存会更新，下次 create_session 将使用新的 projectUuid
- 在改名链路完成验证前，不要假定 `sessionId` 一定来自 `create_session`，也不要假定 `timestamp` 一定可直接用 `Date.now()`
- “新会话默认新项目”已经上线；只要不传 `--session-id`，`create_session.py` 就会先切到新项目
- 在改名链路完成验证前，不要把“自动改名”当成已上线行为；先用 `verify_project_rename.py` 验证
- 错配 `sessionId` 用例必须来自另一个已知可用项目中新鲜创建出来的 sessionId，不能用随机字符串或历史过期值
- 上传文件仅支持图片（image/*）和视频（video/*）类型，其他类型会被拒绝，文件大小须在 200MB 以下
- 上传返回的 OSS 地址格式为 `https://libtv-res.liblib.art/claw/{projectUuid}/{uuid}{ext}`
- 生成过程中只告知用户"正在生成中"，不要提前给出 projectUrl；任务完成后再同时给出：**结果链接（图片/视频 URL）** + **项目画布链接（projectUrl）**
