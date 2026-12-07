# MCP 接入与能力确认


1. 默认使用 **无界面 MCP 服务**，不启动桌面窗口。先读取当前项目 `.psd2live-mcp/connection.local.json`（已有共享配置时设置 `mcp_workflow.py` 的 `MCP_DIR` 为其绝对路径） 中的 `endpoint` 和 `token` 并验证初始化；已有服务正常时直接复用。配置只供本地请求使用，不打印令牌。连接配置与生图配置分开。
   - 本机启动器为 `PSD2Live-3.9.0-windows-x64-portable/` 下的启动器（Linux 为 `/opt/psd2live/bin/PSD2Live`），已验证 3.9.0 支持 `mcp`；迁移环境先核对启动器和版本。
   - 服务未运行时执行 `PSD2Live mcp --port 23871 --store <项目绝对路径>/.psd2live-mcp/store --profile core`，以后台进程运行。端口占用时先辨认已有服务，不结束其他进程。
   - 启动输出包含自动生成的令牌：直接重定向到仅当前用户可读的 `.psd2live-mcp/service.log`，不要把原始日志展示到聊天。从日志提取端点和令牌写入 `connection.local.json`（权限 600），记录进程 PID。整个 `.psd2live-mcp/` 加入 Git 忽略。
   - 每次重启可能更换令牌，应刷新连接文件。服务使用独立存储，与桌面工作区隔离；需要处理已有模型时显式打开用户指定工程。
   - 无界面不等于不能渲染。检查启动能力和运行时 Schema；`view_sample_motion` 是否可用以当前服务为准。默认只启动当前所需服务，不自动安装开机自启。
2. 读取 `workspace_overview`、`workspace_inspect`，确认应用版本、当前工程路径、对象 ID、参数范围、动作和物理组，避免操作错工程。用户只要求审核时全程只读；已要求修复时继续完成范围内编辑，不重复索取批准。
3. 同一批任务只查询一次所需操作的实际 Schema，存入变量或本次记录，重点读 `request_schema`；不要把庞大的 `output_schema` 反复打印到对话。工具未知时先 `workspace_list_operations`，不要猜名字。服务重启、升级或契约报错后刷新；对象 ID 在拆分、重新生成、固化后重新读取。
4. 优先使用连接器；缺少连接器时直接复用 [mcp_workflow.py](../scripts/mcp_workflow.py)。它读取本地连接文件，缓存固定版本、校验 SHA-256 的官方 `Client`；该 Client 已处理 core/full 路由、后台等待、状态获取和 PNG 解码，无需重写协议。直接运行该脚本只做工程预检，不修改工程。对官方客户端升级应明确验证版本，不能每次静默下载 main。
5. 未连接或能力缺失时报告具体缺项。可以继续只读查看已导出的素材，但不能把静态检查描述为已完成动态审核。

[上游 MCP 文档](https://github.com/tsunehimatoi/psd2live/blob/master/docs/zh/agent/MCP_AUTHORING.md)；[案例仓库](https://github.com/tsunehimatoi/psd2live-examples)。上游功能不等于本机版本已具备。

