---
name: multi-surface-edge-verification
description: >-
  多入口生产发布与双通道验收排障规范：覆盖隔离 worktree 开发、GHCR 不可变镜像 Digest 晋级、GitOps + Flagger Canary 渐进发布、
  Pod 内直连 vs 公网 Nginx / Cloudflare OpenNext Worker 边缘剥离对照定位、DNS-Only 与代理域名诊断边界，以及 curl + 外部扫描器 + CUA 面板三重验收闭环。
---

# 多入口生产发布与双通道边缘验收排障规范

本技能沉淀在混合架构（自建 K3s + Nginx/Ingress + Cloudflare 边缘/OpenNext Worker）中，执行从代码合入到线上验收全链路的标准化验证与快速排障方法，避免“源站已上线但公网/扫描器仍 404 或丢响应头”的隐蔽故障。

---

## 一、标准不可变发布闭环（Worktree → GHCR Digest → GitOps Canary）

1. **隔离开发与合并**：
   - 严禁在存在未提交改动的主检出目录直接修改；始终从最新 `origin/main` 切出干净 `git worktree` 开发并跑通 `typecheck`、单测与构建。
   - PR 全部 CI 变绿后使用 `gh pr merge <PR> --squash --delete-branch` 合并。
2. **不可变 Tag 与 Digest 锁定**：
   - 基于合并后的 `origin/main` 创建并推送 Annotated Release Tag，等待构建流水线完成。
   - 使用 `docker buildx imagetools inspect <image>:<tag>` 获取精确多架构 manifest `@sha256:<digest>`。
3. **GitOps 晋级与 Flagger Canary 观察**：
   - 在干净 GitOps worktree 更新目标环境 `helmrelease.yaml`（同时更新环境变量与镜像字段中的 `tag@sha256:digest`），提 PR 并合并。
   - 在目标集群触发一次 `flux reconcile source git` → `flux reconcile kustomization` → `flux reconcile helmrelease`，观察 `kubectl get canary` 直至状态由 `Progressing` / `Promoting` 进入 **`Succeeded`**。
   - **Flagger Canary 期禁令**：当 `Canary` 已进入非零权重推进（如 `Progressing` / weight > 0）时，**严禁重复执行 `flux reconcile helmrelease`**；否则 `Helm upgrade` 可能在灰度期间将新版 `Deployment` 缩容至 `0`，导致 `flagger-loadtester` 报 `Connection refused` 而失败。若 HelmRelease 已处于 `Ready` 但 Canary 需重启收敛，改用 `kubectl rollout restart deployment/<name> -n <ns>` 触发全新 Canary。

---

## 一点五、弹性灰度卸载与彻底清理闭环（FluxGate + Flagger Canary + Cloud Run Mode A）

针对单节点内存偏紧的 VPS（如 `prod-k3s-v6`，`2 vCPU / 3.8Gi RAM`，可用内存约 `700Mi`），推荐先在 **Cloud Run Mode A** 弹性实例上完成预晋级试错与验证、立即销毁后，再在 VPS 上**单服务串行**执行 Flagger Canary 并 100% 切回 `*-primary`。

### 1. 标准 7 步发布流程
1. **构建不可变制品**：业务仓 `main` CI 产出 `sha-*@sha256:<digest>`（严禁 `:latest`）。
2. **统一镜像分发**：由 `shipyard-kit/distribution`（`mirror-canary-image.yml`）通过 GitHub WIF（限定 `assertion.repository_owner == 'shipyard-kit'`）同步至 `asia-northeast1-docker.pkg.dev/xworktech-canary/serverless/<svc>`（GCP 组织 `astral3100-org` / `556846462145`，项目 `xworktech-canary` / `799190557803`；`haitaopan@xworktech.com` 仅 `roles/viewer` 不跑计算）。
3. **拉起弹性预晋级实例**：调用 `shipyard-kit/.github/.github/workflows/reusable-canary-offload.yml` 部署 `canary-<svc>-<shortsha>`（`min=0, max=1, 512Mi, TTL 15–60m`，`managed-by=canary-offloader`，Unix-epoch `ttl-expires-at`）。
4. **无副作用探测与可选旁路验证**：
   - 运行只读/fail-closed 探针（**严格 secret-free**）。
   - 如需验证前端观测云，可在预晋级实例临时注入 `GUANCE_BYPASS_ENABLED=true`（零硬编码、不进 `package.json`、默认关闭零请求、包裹 `<EmailPrivacyBoundary>`，通过 DevTools `window.__SHIPYARD_GUANCE_BYPASS__.status` 与 `evaluateFlag(...)` 核验）。
5. **立即销毁 Cloud Run**：默认 `cleanup_after_probe: true`，探针完成后立即 `gcloud run services delete` 并执行 `describe` 二次确认不存在（失败则阻断 GitOps Promote PR）；`*/15` reaper + `90m` 硬上限兜底孤儿实例。
6. **VPS 串行晋级并切回 Primary**：单服务串行提 GitOps Promote PR → Flux 调谐 → Flagger Canary `10% → 50%` → 晋级至 `*-primary`（**VPS 承接 100% 流量**），灰度副本归 `0`；FluxGate 始终将 `@agent_origin_only`（SSE/心跳/注册）钉在集群内 Go 服务。
7. **双平面零残留验收**：运行 `shipyard-kit/.github/scripts/verify_canary_cleanup.py`，确认 K3s（`phase=Succeeded`, `canaryWeight=0`, target `replicas=0`）与 Cloud Run（目标 SHA 无残留、无过期/孤儿服务）均通过：
   ```bash
   kubectl -n web-saas-prod get canary -o json > /tmp/canaries.json
   kubectl -n web-saas-prod get deploy -o json > /tmp/deploys.json
   gcloud run services list --project=xworktech-canary --region=asia-northeast1 --format=json > /tmp/cloudrun.json
   python3 scripts/verify_canary_cleanup.py \
     --canaries-json /tmp/canaries.json \
     --deployments-json /tmp/deploys.json \
     --cloudrun-services-json /tmp/cloudrun.json \
     --released-service <svc> --released-sha <shortsha>
   ```

### 2. 已实测避坑清单（2026-12-25）
- **Cloud Run 保留 `/healthz`**：Google Cloud Run 外层网关会拦截 `/healthz` 并直接返回 Google 404 页面；Mode A 探测 `billing-service` 必须优先探测 **`/api/ping`**（以及连接真实只读库时的 `/readyz`；`standby` 模式下 `/readyz` 返回 `503 fail-closed` 属预期）。
- **Managed Standby DSN 须带 `?sslmode=disable`**：`billing-service` 启用 `BILLING_INGEST_MODE=disabled` + `DATABASE_RUNTIME_ROLE=standby` + `DATABASE_BACKGROUND_WRITERS=false` 时，`dbruntime.ConnectionIdentity` 通过 `pgx.ParseConfig` 校验连接指纹；测试 DSN 必须显式携带 `?sslmode=disable`，否则会因隐式 TLS fallback host 被拒绝启动。
- **清理安全边界**：自动化删除脚本/Reaper 必须同时校验名称前缀 **`canary-`** 与标签 **`managed-by=canary-offloader`**；Phase 2 若启用 FluxGate `hybrid_proxy` 加权灰度，删除前必须确认边缘权重已归 `0%`。
- **权威配套文档**：[`reusable-canary-offload.yml`](https://github.com/shipyard-kit/.github/blob/main/.github/workflows/reusable-canary-offload.yml) · [`2026-12-25-flux-canary-cloudrun-offloading.zh.md`](https://github.com/shipyard-kit/knowledge/blob/main/docs/reference/xconnect-docs/runbooks/2026-12-25-flux-canary-cloudrun-offloading.zh.md)

---

## 二、双通道对照与全量兜底架构原则

1. **VPS `prod-k3s-v6` 全流量兜底不变量（Full-Traffic Fallback vs Edge Offload）**：
   - 自建 VPS（如 `prod-k3s-v6`）上的前端与核心组件**必须具备独立承接全部公开域名的全量流量兜底能力**（Traefik/Ingress `Host()` 规则与 TLS SAN 覆盖全域名、`middleware.ts` 与全部 `/.well-known/*` 完备）。
   - **Traefik Fluxgate、Cloudflare Pages 与 Cloudflare OpenNext Workers 仅承担边缘静态卸载与负载均衡职责**，不可替代源站完整性。
   - **本地 TUN 代理 SNI 劫持避坑**：在开启了本地 TUN 代理（如 macOS 代理客户端）的机器上执行 `curl --resolve <host>:443:<VPS_IP>` 时，请求仍可能按 SNI 被本地代理劫持到 Cloudflare。验收 VPS 兜底能力时，**必须在 VPS 本机使用 `curl --resolve <host>:443:127.0.0.1` 探测**，并核对响应头中的 `server: nginx/...`（非 `cloudflare`）。

当公网探针或外部诊断工具（如 `isitagentready.com`、Cloudflare Diagnostics）报错，但 Canary 已显示 `Succeeded` 时，**第一时间做双通道对照**：

### 1. 通道 A：源站 Pod 内直连（验证应用代码本身）
在 K3s 主 Pod 内直接请求 `http://127.0.0.1:<port>` 并注入 `x-forwarded-host`：
```bash
kubectl exec -n <namespace> <primary-pod> -- node -e '
  (async () => {
    for (const host of ["example.com", "www.platform.example"]) {
      const r = await fetch("http://127.0.0.1:3000/", {
        headers: { "x-forwarded-host": host, "accept": "text/markdown" }
      });
      console.log(host, r.status, r.headers.get("content-type"), "vary=", r.headers.get("vary"), "link=", r.headers.get("link"));
    }
  })();
'
```
- **若 Pod 内返回 `200 text/markdown` + 完整 `Link` / `Vary` 头，但公网返回 `text/html` 且缺失 `Link`**：证明应用代码无误，问题出在**边缘反代/缓存层**（例如 Nginx 对 `/` 开启了未区分 `Accept` 的代理缓存，或静态缓存/改写剥离了 `Link` 响应头）。

### 2. 通道 B：公网 HTTP 响应头与 DNS 归属探测
```bash
dig +short <host> A
curl -sSI "https://<host>/" | grep -iE "^(HTTP/|server:|x-opennext:|x-frontend-route:|cf-cache-status:|vary:|link:)"
curl -sS -D - -o /dev/null -H "Accept: text/markdown" "https://<host>/" | grep -iE "^(HTTP/|content-type:|vary:|x-markdown-tokens:|content-signal:)"
```

### 3. 高频根因速查表与协议避坑清单

| 实测特征 | 根因定位 | 标准处置方向 |
| :--- | :--- | :--- |
| 公网响应含 `x-opennext: 1` / `x-frontend-route: ssr-public`，新端点全 `404`，而 K3s Pod 内全 `200` | 该域名流量实际由独立的 **Cloudflare OpenNext Worker** 承接，未随 K3s HelmRelease 同步部署 | 触发对应 Serverless / OpenNext Worker 重新部署，或在拓扑确认后统一路由入口 |
| OpenNext Worker 页面全 `200`，但 Canonical、`api-catalog`、`oauth-protected-resource` 与 `agent-card.json` **自指回退到其他/默认域名** | `frontend-router` 删除 `host` 并设置 `X-Forwarded-Host`，但 `@opennextjs/aws`（`.open-next/middleware/handler.mjs`）将其覆写为 `headers.host`（`undefined`） | 在 OpenNext 边界构建脚本后处理 `.open-next/middleware/handler.mjs`，优先保留 `headers["x-forwarded-host"] \|\| headers.host \|\| new URL(url).host` |
| 公网 `server: nginx/...`，`/.well-known/*` 全 `200`，唯独 `/` 对 `Accept: text/markdown` 返回 `text/html` 且无 `Link` 头 | 边缘 Nginx `try_files` 命中预构建静态 HTML 跳过 `@frontend_server`，或未将 `Accept` 纳入 Cache Key | 为 `/`、`/products/*` 与 `$prefers_markdown` 绕过 `try_files` 直走 `@frontend_server`，并配置 `proxy_cache_bypass` / `Vary: Accept` 与 `Link` 透传 |
| 控制台域名经 Traefik Fluxgate 静态卸载后，`Accept: text/markdown` 返回 HTML 或首页丢失 `Link` 头 | Fluxgate 路由（如 `prod-console-static-hybrid`）将 `/` 分流到静态 Pages 卸载，绕过应用 Pod `middleware.ts` | 在 Fluxgate 规则中对 `Accept: text/markdown` 绕过静态卸载直达 Pod，并在静态路由挂载 RFC 8288 `Link` + `Vary: Accept` Header 中间件 |
| 连续交替请求 `Accept: text/html` 与 `Accept: text/markdown` 后出现跨格式缓存污染 | `next.config.mjs` 对公开页面统一输出 `s-maxage=3600` 且边缘未按 `Accept` 分片缓存 | 在 `next.config.mjs` 对包含 `Accept: text/markdown` 的请求**豁免 `s-maxage=3600`**（改为 `max-age=0, must-revalidate`），并双端携带 `Vary: Accept` |
| 子域名未出现在 Cloudflare Diagnostics 主机名下拉列表中，且 `/robots.txt` 缺少 `Content-Signal` | `dig +short` 显示该子域为 **DNS-Only（灰云）** 直连源站 IP，绕过 Cloudflare 边缘注入 | 由源站 `/robots.txt` 主动输出 `Content-Signal: search=yes, ai-input=yes, ai-train=no`，并用 `isitagentready.com` API + `curl` 等效验收 |
| `isitagentready.com` 报 `a2aAgentCard` 失败或 `check.authMd.headingMissing` / `agentAuthMetadataMissing` | 1) 仅实现 `/.well-known/agent.json` 而缺 `agent-card.json`（及 `supportedInterfaces`）；2) `/auth.md` 首行缺 `# Auth.md` 或上游 AS 未暴露 `agent_auth` | 同时暴露 `agent.json` + `agent-card.json`（含非空 `supportedInterfaces`）；`/auth.md` 首行以 `# Auth.md` 开头并补齐**自包含注册流端点与 credential markers** |

---

## 三、四重验收闭环（缺一不可）

1. **Gate 1 · 公网 `curl` 全量矩阵与交替缓存压测**：覆盖 `/`（默认 HTML + 4/4 `Link` 头与 `Accept: text/markdown`）、`/robots.txt`（含 `Content-Signal`）、`/sitemap.xml`、`/llms.txt`、`/auth.md`（`# Auth.md`）及全部 7 项 `/.well-known/*` 端点（含 `agent.json` + `agent-card.json`），并在 CDN 代理域名连续执行 6 次交替 `text/html` / `text/markdown` 请求验证零缓存污染。
2. **Gate 2 · 第三方开放 API 扫描**：`POST https://isitagentready.com/api/scan` 自动化拉取全量 JSON 状态，覆盖橙云代理与 DNS-Only 子域（目标 `Agent-Native` 且核心发现/鉴权项全 `pass`）。
3. **Gate 3 · 可视化面板复核（可选 CUA）**：通过 `cua-driver` 在浏览器打开对应诊断页点击「重新扫描」，核对各层级得分并保留前后对比证据（若遇宿主机 `screen_locked` 导致 AX 树不可访问，须如实记录阻断状态并结合前序 GUI 得分与 Gate 2 同源引擎结果说明，不得虚构点击成功）。
4. **Gate 4 · VPS 源站全流量兜底直连验收**：在 VPS 本机执行 `curl --resolve <host>:443:127.0.0.1` 覆盖全部公开域名，确认脱离边缘卸载后源站仍可独立返回全部 `200`、协商头与自指 Origin。
