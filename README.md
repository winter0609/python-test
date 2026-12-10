# 心灵港湾 API 自动化测试项目

Python 接口自动化测试工程，使用 Requests + pytest 对本地Spring Boot API 进行测试。

**技术栈：** Python 3.12 / Requests / pytest / Allure / GitHub Actions

## 测试覆盖

- **客户端单元测试：** URL 规范化、登录请求、Bearer Token、超时和请求头。
- **接口冒烟测试：** 健康检查、量表列表、咨询师列表和未登录访问拦截。
- **认证与权限：** Mock 登录、个人信息读取、学生访问管理员接口被拒绝。
- **参数边界：** 空登录 code、无效预约字段、测评量表 ID 缺失、情绪评分越界和非正数趋势天数。
- **报告：** 可选使用 Allure 生成测试报告。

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

显式启用 接口测试。此模式默认只运行不创建登录用户的冒烟与校验场景：

```powershell
pytest --run-mind-haven
```

写入测试会先检查目标 URL 必须是本机地址，并要求确认后端连接独立的测试库。确认已将后端连接到 `mind_haven_test` 等隔离数据库后，再启用 Mock 登录；它会创建或复用 `pytestdemo-local-student` 用户，记录留在测试库中：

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

如果安装并配置了 Allure 命令行工具，可生成并查看报告：

```powershell
pytest --run-mind-haven --alluredir=report
allure serve report
```

## 项目结构

- `api/mind_haven.py`：Mind Haven HTTP API 客户端及业务接口封装。
- `tests/unit/`：不访问网络的客户端单元测试。
- `tests/mind_haven/`：显式启用的本地服务集成测试。
- Mind Haven 地址通过 `MIND_HAVEN_BASE_URL` 环境变量配置。

## 持续集成

GitHub Actions 在 push、pull request 和手动触发时运行离线客户端单元测试。需要真实 Spring Boot、MySQL 和 Redis 的集成测试不在 CI 中自动执行，以免误连外部或生产环境。

## 来源与许可

测试工程的起始仓库为 [wintests/pytestDemo](https://github.com/wintests/pytestDemo)；本仓库不包含其原始 FlaskDemo 代码和数据。原仓库没有随下载源码包提供许可证文件，因此不要再分发其中的原始代码。为本仓库新增代码选择许可证前，请确认你希望授予的使用权限。

## 安全说明

- 不要连接生产库运行 Mock 登录或任何写测试。
- 默认执行 `pytest` 不会请求 Mind Haven，也不会连接 MySQL 或 Redis。
