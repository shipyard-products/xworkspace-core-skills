# OTel Collector 可选求值指标出口

应用仅使用标准协议。应用通过 OTLP 向受信 Collector 发送中立遥测，通过 OpenFeature 和 OFREP 求值。应用可以使用内部接入身份，但不得持有遥测厂商的目标地址、令牌、专用请求头或字段映射。只有 Collector 的可选导出分支负责厂商字段转换和遥测出口鉴权。凭据按出口从运行时秘密引用注入，禁止写入 URL、日志或遥测属性。FluxGate 可代理流量，不承担遥测转换和厂商鉴权。

## 出口核对

观测云分支使用 OTLP/HTTP Protobuf。核对 Metrics 和 Traces 的最终路径分别为 `/otel/v1/metrics` 和 `/otel/v1/traces`，避免重复拼接。仅在该分支设置 `X-Token` 和 `To-Headless: true`。使用同一工作空间的 Client Token，禁止复用业务身份或把请求头传给归档出口。其他厂商按各自协议配置。

用相同样本检查中立出口和厂商出口。按服务分流时，匹配服务的请求父链与求值 Span 一起转发，其他服务和缺失服务名的样本保持原路径。核对每个出口只收到预期的一份数据。检查目标站点能否解析实际入库的 Trace 字段，再验证三张图。无样本不能记作零错误率。

## 本机验证

使用已核对校验和的 `otelcol-contrib 0.167.0`，在本目录运行以下命令。

```sh
python3 verify_collector.py /path/to/otelcol-contrib
```

脚本校验 [配置](gfeature-metrics.yaml)，仅监听临时回环端口，向其发送合成 OTLP/HTTP JSON，检查临时文件后删除。它不读取生产凭据，不发送到云端。测试覆盖累计计数和直方图从 4 到 7 的增量、已是 delta 的错误、304 缓存、其他后端、缺少 key 的样本和非白名单属性。文件出口仅供合成测试，禁止用于真实载荷。

## 输入契约

| 输入 | 可选出口 | 核查 |
| --- | --- | --- |
| `ofrep_evaluations_total` | `gfeature.evaluations` | 单调 Sum，每个真实求值一次，成功和失败均计入 |
| `ofrep_evaluation_duration_ms` | `gfeature.evaluation.duration` | Histogram，单位 ms，必须有逐 Flag 的真实计时 |
| `feature_flag.key`、`feature_flag.result.variant` | 保留 | 仅允许注册的 Flag 和变体，禁止使用原始值代替变体 |
| `feature_flag.result.reason`、`error.type` | `gfeature.outcome` | 错误为 error，其余为 success。false 是有效结果 |
| `feature_flag.version` | `gfeature.flag_version` | 取实际规则版本，缺失时不可按当前发布版本补写 |
| 可信管线绑定的 `FLAGS_ENVIRONMENT` | `gfeature.environment` | 每个环境独立配置，禁止接收用户提交的环境 |

示例只接受 `feature_flag.provider.name=guance` 且带 Key 和 reason 的样本。输入名称属于项目的约定，字段语义参考 [OTel Feature Flag 属性](https://opentelemetry.io/docs/specs/semconv/registry/attributes/feature-flag/)。已有 Span 事件不能代替未采样的计数器，缺少 Key 的直方图无法按 Flag 拆分。

## 生产接入前检查

1. 在应用安装中立 MeterProvider 和 OTLP exporter。按实际求值记录次数、结果与毫秒直方图，复用请求 Span 上下文。批量请求只对每项真实求值计一次，禁止把批次耗时复制成逐项时延。避免入口、代理与后端重复计数。
2. 集中接收时使用受控内网、认证、加密及来源隔离。限制属性、资源、scope、exemplar 和描述中的敏感内容。示例的标签白名单不覆盖任意 OTLP 载荷。按需禁用 exemplar，限制队列、内存、超时及重试。把本地文件出口替换为受管 OTLP 出口，凭证仅通过部署侧密钥引用注入。
3. 优先由源端发送 delta。累计输入需按原始时间序列保持同一 Collector 实例，保留唯一 `service.instance.id`。本例 [cumulativetodelta](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/cumulativetodeltaprocessor) 采用 drop，启动或状态过期后首个累计样本用于建立基线，原生 delta 直接通过。确保收窄标签后不会生成冲突序列。
4. 对齐同一工作空间、环境、时间窗与发布版本，在 `otel_service` 过滤 `gfeature_environment`、`feature_flag_key`、`gfeature_flag_version`、`__temporality=delta` 后对求值次数求和。检查请求、导出、入库和图表四处证据。单独在控制台测试规则无法证明业务遥测接入。
5. 错误与延迟图需额外 APM 链路。让可选 trace 出口将真实求值子 Span 映射为 `gfeature.evaluate`，携带 `feature_flag.result.variant`。在同一 Trace 内直接或经一个中间 Span 关联业务入口，核对入口的错误状态与耗时。求值耗时直方图只反映 SDK 开销。本示例只验证指标。
6. 回滚仅移除可选管线，保持默认 OTLP、业务开关和流量策略独立。通过断开可选出口测试业务结果与中立出口，评估共享实例的背压风险，必要时拆分独立进程。

参见观测云 [SDK 接入](https://docs.guance.com/en/feature-flags/sdk/)、[Flag 详情](https://docs.guance.com/en/feature-flags/flag-details/) 和 [官方 Go 埋点](https://github.com/GuanceCloud/gfeature-go/blob/main/pkg/gfeature/telemetry_operations.go)。
