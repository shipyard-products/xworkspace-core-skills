# 项目约束模板 · SDK 与可选扩展

在项目根目录的 `AGENTS.md` 采用以下规则。根据项目技术栈补上实际构建命令、目标制品、开关默认值和回滚步骤。审查流程和 Go 双制品检查工具见 [vendor-neutral-sdk-boundary](../vendor-neutral-sdk-boundary/SKILL.md)。

## SDK 边界（强制）

- 核心服务、共享库、客户端、FluxGate 内核及默认镜像禁止引入厂商 SDK。直接和传递依赖、代码生成、动态加载、远程脚本、启动时注入及预打包二进制均纳入审查。运行时关闭仍须核查实际链接。
- 默认采用中立协议和 SDK。进程内 HTTP、SQL、异步任务用 OpenTelemetry 采集并通过 OTLP 导出，支持编译裁剪和运行时关闭。其他语言和框架遵循同一原则。业务开关通过 OpenFeature 和 OFREP 求值，提供类型一致的安全默认值。凭证与可信身份留在服务端，授权独立执行。
- 应用仅使用标准协议。应用通过 OTLP 向受信 Collector 发送中立遥测，通过 OpenFeature 和 OFREP 求值。应用可以使用内部接入身份，但不得持有遥测厂商的目标地址、令牌、专用请求头或字段映射。只有 Collector 的可选导出分支负责厂商字段转换和遥测出口鉴权。凭据按出口从运行时秘密引用注入，禁止写入 URL、日志或遥测属性。FluxGate 可代理流量，不承担遥测转换和厂商鉴权。
- 非遥测集成所需的厂商 SDK 只能由独立构建、版本、制品及发布的可选 FluxGate 扩展持有。默认关闭，按路由或资源池启用。扩展缺失、超时、响应异常和关闭时均须有明确回退。遥测失败不得改变业务求值。跳转与泳道分别回滚，泳道异常回到稳定版。
- PR 须说明依赖来源、核心与扩展制品边界、开关测试及回滚路径。检查源码、解析后的依赖图、最终制品和运行时加载。历史违规逐项登记并渐进迁移，禁止新增。分别记录已验证与未验证的构建、部署、业务和遥测结果。

## 可移植性与选型

| 边界 | 默认选择 | 验收证据 |
| --- | --- | --- |
| 跨服务上下文 | W3C Trace Context，按需白名单传递 Baggage | 入口、下游与异步任务的父子关系或 Span Link，拒绝用 Baggage 授权 |
| 埋点、字段和导出 | OpenTelemetry API/SDK、Semantic Conventions、OTLP | 记录语义版本、单位、基数和聚合时态，保留原始中立出口 |
| 特性决策 | OpenFeature API、Provider 与 OFREP | 类型、默认值、可信身份、命中原因、错误和独立回滚 |
| 集中接收和转换 | OTel Collector 独立管线，按需附加声明式厂商映射 | 单一转换点，验证计数守恒、重启、限流和出口故障隔离 |
| 代理与分流 | FluxGate 可选插件按路由、池选择上游 | 稳定分桶、超时回退、可独立下线，不重复计算同一次求值 |
| 服务间通信 | TLS，按信任边界选择 mTLS；HTTP API 用 OpenAPI，RPC 用 gRPC/Protobuf | 校验对端身份、版本兼容、超时与幂等性 |

协议用于互操作。Collector 和 FluxGate 是本项目的实现选择。厂商映射只在独立可选出口执行一次，Collector 仅使用声明式转换。非遥测集成需要厂商 SDK 时仍须单独打包为 FluxGate 可选扩展。

## 按边界补充的通用契约

按项目已有协议选择，避免为满足目录而引入依赖。

- 信号传输遵循 [OTLP](https://opentelemetry.io/docs/specs/otlp/)，字段遵循 [OTel Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)。跨服务用 [W3C Trace Context](https://www.w3.org/TR/trace-context/)。已有 Prometheus 拉取端按需保留 [OpenMetrics](https://prometheus.io/docs/specs/om/open_metrics_spec/)，同一指标避免双重采集。
- 特性求值遵循 [OpenFeature 与 OFREP](https://openfeature.dev/specification/appendix-c/)。先验证 provider 的请求、错误、类型与降级契约，独立验证遥测出口。参考 [Collector 本地验收](../../operations-management/unified-observability-architecture/examples/README.md)。
- HTTP 契约可采用 [OpenAPI](https://www.openapis.org/)，通用错误可用 [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)。已有专用协议继续使用原错误格式。RPC 可用 [gRPC 和 Protobuf](https://grpc.io/docs/what-is-grpc/introduction/)，异步事件可用 [CloudEvents](https://cloudevents.io/) 统一事件信封。业务幂等、顺序与重试另行定义。
- 登录身份可用 [OpenID Connect](https://openid.net/specs/openid-connect-core-1_0.html)，委托访问用 OAuth 2.0。服务端校验受信身份与权限，分流头、开关结果和 trace 元数据均不能作为权限凭据。
