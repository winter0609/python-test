# 心灵港湾 API 自动化测试项目

Python 接口自动化测试工程，使用 Requests + pytest 对本地Spring Boot API 进行测试。

**技术栈：** Python 3.12+ / Requests / pytest / Allure / GitHub Actions；可选 PyMySQL 数据核验。

## 测试覆盖

- **客户端回归：** URL、Token、请求头、超时、网络异常；使用临时回环 HTTP 服务验证实际的查询参数编码、中文 JSON 序列化与认证信息隔离。
- **业务冒烟：** 健康检查、量表列表、咨询师列表。
- **认证与权限：** 无 Token 访问 6 个受保护接口，异常 Bearer、错误认证方式、学生访问管理接口，以及可配置的管理员正常访问。
- **参数边界：** 缺失／空白登录 code、预约标识缺失、测评量表缺失、评分超限、非正数趋势天数。预约、测评与日记的异常请求从配置的有效请求体中变更指定字段，避免被其他缺失字段掩盖。
- **成功场景：** 学生信息、1／7／30 天情绪趋势，以及配置有效数据后的预约、测评和情绪日记提交。
- **数据库核验：** 可选在成功提交前后执行参数化 `SELECT COUNT(*)`，检查指定测试数据的记录数增量。
- **测试设施自检：** 响应断言、配置校验、写入保护、登录复用、统计结果和数据库检查是否能识别未持久化的响应。
- **报告：** JSON 分层执行统计、CSV 用例清单、JUnit XML；安装依赖后可输出 Allure 结果。

这些是已编写的场景，不代表已连接后端验证通过。新增用例遵循现有测试中的 `code=200/400/401/403` 约定，联调时应以实际接口契约核实。没有对应接口或表结构依据的流程不计入覆盖率。

## 环境准备

1. 使用独立的数据库启动，并准备 MySQL 与 Redis。
2. 在后端启用仅用于本机测试的 `local` profile。Mock 微信登录只应连接测试数据库，切勿对生产环境启用。
3. 安装 Python 依赖：

```powershell
python -m pip install -r requirements.txt
```

默认服务地址为 `http://127.0.0.1:8080`，可用 `MIND_HAVEN_BASE_URL` 覆盖。

## 运行

离线运行客户端单元测试：

```powershell
pytest tests/unit
```

显式启用接口测试。没有 Token 时只运行公共读取与只读鉴权检查；需要身份的用例将跳过：

```powershell
pytest --run-mind-haven
```

所有 POST 测试（包括预期失败的请求）均视为可能写入，要求本机 URL 和独立测试库确认。确认后端已连接隔离测试库后，再启用 Mock 登录；它会创建或复用 `pytestdemo-local-student` 用户，记录留在测试库中：

```powershell
$env:MIND_HAVEN_TEST_DB_ISOLATED = "1"
pytest --run-mind-haven --allow-mind-haven-writes
```

也可以通过环境变量设置地址、启用集成测试，并提供一个已有测试账号的 Token：

```powershell
$env:MIND_HAVEN_BASE_URL = "http://127.0.0.1:8080"
$env:MIND_HAVEN_TEST_ENABLED = "1"
$env:MIND_HAVEN_TEST_TOKEN = "<测试账号 JWT>"
pytest
```

需要自动 Mock 登录时，使用 `--allow-mind-haven-writes`，或设置 `MIND_HAVEN_TEST_ALLOW_WRITES=1`，且必须设置 `MIND_HAVEN_TEST_DB_ISOLATED=1`。可通过 `MIND_HAVEN_TEST_CODE` 修改测试身份标识。该确认变量不会替你创建或验证数据库；只有在后端实际连接隔离测试库后才可设置。

学生 Token 必须属于普通学生；管理员正常访问场景单独使用 `MIND_HAVEN_ADMIN_TOKEN`，未设置时跳过。自动登录结果在同一轮中复用。集成测试会关闭环境代理和自动重定向，避免实际请求偏离配置目标。

## 业务测试数据

复制模板并填写测试环境真实数据：

```powershell
Copy-Item config/business-cases.example.json config/business-cases.local.json
```

模板中的三个 `payload` 故意留空。预约需填写有效咨询师、可用排班及其他必填字段；测评需填写实际量表及答案结构；情绪日记需填写完整有效请求体。字段格式以真实后端为准。可以仅保留已准备好的业务节点，缺少节点会跳过，已配置但格式错误会失败。不要直接把空模板当有效测试数据。

```powershell
python -m pytest tests/mind_haven --run-mind-haven --allow-mind-haven-writes --business-cases=config/business-cases.local.json
```

`expected_data` 可配置需要核对的响应 `data` 顶层字段与预期值。未配置时仅检查成功响应，不能据此声称已验证完整业务结果。实际本地配置已加入 `.gitignore`。

成功写入会保留测试记录。预约场景每轮需使用可预约的测试排班；建议在独立测试库中准备固定账号与数据，并在轮次之间通过已有环境维护方式恢复数据。当前测试工程没有已知的取消／删除接口，不能自动清理业务记录。

## 可选数据库核验

安装 `requirements-db.txt`，配置只读测试账号：

```powershell
python -m pip install -r requirements-db.txt
$env:MIND_HAVEN_DB_HOST = "127.0.0.1"
$env:MIND_HAVEN_DB_PORT = "3306"
$env:MIND_HAVEN_DB_NAME = "mind_haven_test"
$env:MIND_HAVEN_DB_USER = "test_reader"
```

通过本机安全配置设置 `MIND_HAVEN_DB_PASSWORD`。在对应业务节点增加 `db_check`，例如下面的**结构示例**；表名、字段名及用户 ID 必须替换为实际测试库内容：

```json
{
  "query": "SELECT COUNT(*) FROM actual_diary_table WHERE actual_user_id = %s",
  "params": [10001],
  "expected_delta": 1
}
```

查询参数使用驱动绑定，且连接会设置只读会话与 5 秒语句超时。执行时会先读取记录数，再提交接口，最后检查差值。需要避免其他任务同时写入同一批数据；此检查适用于同步落库，只验证指定记录数的变化，不替代全部字段一致性检查。

```powershell
python -m pytest tests/mind_haven/test_business_submissions.py --run-mind-haven --allow-mind-haven-writes --business-cases=config/business-cases.local.json --run-mind-haven-db
```

数据库模式仍要求之前的独立测试库确认。缺少驱动、连接配置或已选业务节点的 `db_check` 会失败，不能把它当成已完成数据库验证。

## 分组执行与数据报告

```powershell
python -m pytest --run-mind-haven -m smoke
python -m pytest --collect-only -q --case-inventory=report/cases.csv
python -m pytest -q --test-metrics=report/metrics.json --junitxml=report/junit.xml
```

可使用 `-m auth`、`-m validation`、`-m business_flow` 选择场景，写入场景仍需写入开关。CSV 导出本次选中的用例；JSON 区分 `business`、`client` 与 `test_harness`，分别统计通过、失败、跳过、设施错误与未执行，并保存逐用例耗时和整轮耗时。数据不包含 Token、请求体、数据库凭据或虚构的人工耗时基线。

默认执行时业务场景跳过，不能把离线通过数量当成业务通过数量。`--collect-only` 产生的统计只表示用例清单，不表示执行结果。对比耗时应使用相同业务用例、相同数据准备范围与相同环境；跳过的场景不能计为通过或用于计算提效比例。

报告写入结束后会自动移除 Allure 的主机／线程标签和 JUnit 的主机名，将项目、用户目录、临时目录及 Python 环境的绝对路径前缀替换为通用标记，保留相对测试位置、执行结果及耗时。这项处理针对本机环境标识，不负责识别任意业务数据中的个人信息；真实业务请求体和账号配置仍应留在本机。

如果安装并配置了 Allure 命令行工具，可生成并查看报告：

```powershell
pytest --run-mind-haven --alluredir=report
allure serve report
```

## 项目结构

- `api/mind_haven.py`：Mind Haven HTTP API 客户端及业务接口封装。
- `tests/unit/`：离线客户端与测试设施检查；其中 HTTP 编码检查仅访问本进程启动的临时回环服务，不访问业务后端。
- `tests/mind_haven/`：显式启用的本地服务集成测试。
- `tests/support/`：业务响应断言、配置加载、只读记录数查询与执行统计。
- `config/business-cases.example.json`：业务有效数据模板。
- Mind Haven 地址通过 `MIND_HAVEN_BASE_URL` 环境变量配置。

## 持续集成

GitHub Actions 在 push、pull request 和手动触发时执行默认离线回归，并归档 JSON、CSV、JUnit 和 Allure 结果。真实业务测试保持跳过，CI 不需要 Spring Boot、MySQL 或 Redis。子进程测试会自建隔离 pytest 工程，验证执行开关和统计，不会运行真实后端。


## 安全说明

- 默认执行 `pytest` 不会请求 Mind Haven，也不会连接 MySQL 或 Redis。
