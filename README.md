# 转穹 · 机械星球仪齿隙巡检

转穹为「子午环社区天象厅」四人维护组提供 JSON API。它把正反向编码器触点、额定负载和零负载巡测、齿对更换与独立磨合签收串在同一条版本链上。

## 业务场景

维护组原用纸条和共享表手抄齿隙差值。值班员会错把空载列当负载列，单方向记录也会被记成已完成，更换后的齿对曾误领旧测次的签收记录。新流程由装配工交序号和工单，巡测员录入两种载荷的双向触点，复核员领取模型结果及额定限值，展台值班台凭当前齿对交接包恢复开放标记。

| 角色 | 主要 API | 动作 |
|---|---|---|
| operator | /driveline、/measurements、/bedding | 更换齿对、开巡测票、录本人测次、申请评估 |
| admin | 上述 API 以及签收 | 独立核查磨合结果和额定限值，签发可开放的交接包 |
| viewer | 各模块 GET | 查设备状态、巡测、评估与当前交接包 |

## 一次维护班的流程

1. 08:00，录入 CELEST-02 子午环星球仪更换单，快照显示旧齿对版次 1。
2. 08:05，装配工以序号 CELEST-DEMO-002 安装版次 2，旧件退役，新件进入磨合。
3. 08:10，巡测员以 CELEST-0810 和 Gauge A7 开票。空载与 240 mN·m 额定负载各记录两组双向角度。
4. 08:20，额定反向读数缺失时，系统拒绝评估。补齐后，模型发现约 405 毫度空程，输出调隙。
5. 08:30，调隙后的空载、额定空程约 136、170 毫度。巡测工修正一只表针的读数，之前的评估随之过期。
6. 08:45，新评估通过，复核员引用装配工作卡并签收。系统将版次 2 置为在役，并冻结签收测次。
7. 09:00，值班员读取在役交接包，确认装配序号、巡测票、模型结论和签收记录。

## 快速启动

    cp .env.example .env
    docker compose up -d --build --wait
    curl http://127.0.0.1:18361/health
    curl http://127.0.0.1:18361/openapi.json
    docker compose exec -T backend python -m scripts.seed_demo

网关端口 18361，直连 API 19361，开发库 17861。Compose 管理 FastAPI、后台分类 worker、PostgreSQL、Redis 和只代理 HTTP 接口的网关。API 鉴权先向 /auth/login 提交 username 和 password，随后将返回的访问令牌用作 Bearer token。SDK 可从 /openapi.json 生成。

| 演示用户名 | 密码 |
|---|---|
| admin | admin-hexin-demo |
| operator | operator-hexin-demo |
| viewer | viewer-hexin-demo |

本地开发可先独立运行 docker compose up -d db redis，按 backend/requirements.txt 安装 Python 依赖，并使用 backend 作为工作目录。API 与 worker 的入口和环境变量见 docker-compose.yml。相同数据库配置用于 API、worker 与演示 seed。可在 .env 中设置 SEED_DEMO 控制自动填入演示数据。

## 模型和单位

- 输入是两种载荷下的正反向触点角度，均以毫度 (mdeg) 记录，额定负载使用 mN·m。每种组合要有两次读数，实测负载须在工位额定值的 5% 容差范围内。
- 每种负载的空程为正向触点均值减去反向触点均值，重复性取四组测量的最大组内极差。触点区间交叠时需要复测编码器。
- 各型号独立拟合 scikit-learn 决策树，最大深度 4，叶节点最少 3 例。留出按参考试件组切分。返回混淆矩阵、平衡准确率、特征重要度、叶组概率和参考集摘要。合成参考集返回的概率表示叶节点样本频率。
- 磨合签收要求独立复核、评估状态 ready、测次版次有效及额定空程低于或等于工位工作卡上限。合成校准结果用于演示业务流程。

## 目录与枚举

| 目录 | 功能 |
|---|---|
| backend/domain | 工位及齿对、双向巡测、分类评估、磨合交接、演示数据 |
| backend/migrations | SQL 约束、参考试件和签收记录 |
| backend/core | 会话、数据库、作业队列和审计 |

齿对阶段 bedding、active、retired 出现在 010_driveline.sql、roster.py、roster_views.py、sweeps.py、assessments.py 和 handover.py。巡测的 forward、reverse 及 bench、rated 在 sweep_input.py、traces.py、020_bidirectional_sweeps.sql。分类标签 ready、monitor、adjust 在 references.py、演示参考试件、评估和签收约束中使用。

代码使用 MIT License。
