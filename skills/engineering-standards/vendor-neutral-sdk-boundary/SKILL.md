---
name: vendor-neutral-sdk-boundary
description: 审查或迁移服务、网关、Web、移动和桌面项目的 SDK 依赖。新增供应商集成、APM、特性开关、编译开关、可选 FluxGate 插件或制定 AGENTS.md 依赖规则时使用。核查源码、依赖图、制品和运行时加载，验证 OTel 与 OFREP 的禁用和降级行为。
---

# Vendor-neutral SDK boundary

## Mandatory rule

No vendor-specific SDK may enter a core repository's kernel, application runtime, shared library, browser bundle, mobile or desktop client, gateway core, or default image. This includes FluxGate itself. A disabled setting does not remove a dependency. Treat transitive linkage, generated bindings, bundled binaries, agents, dynamic imports, remote scripts and runtime injection the same as direct imports.

Use neutral contracts first. For telemetry use OpenTelemetry APIs and SDKs with OTLP. For flags use OpenFeature clients with an OFREP provider and explicit typed defaults. OFREP is a protocol. Do not place vendor SDKs, tokens, endpoint selection or vendor identity semantics in business logic. Derive identity on a trusted service. Treat feature evaluation as separate from authorization.

Applications use standard protocols only. Emit neutral OpenTelemetry signals over OTLP to a trusted Collector and use OpenFeature with OFREP for flag evaluation. Application credentials may authenticate that internal hop. Never inject a telemetry vendor's token, endpoint, header or field mapping into application code, SDK configuration, images or startup hooks.

Only an optional Collector export branch may translate vendor fields and authenticate to the telemetry vendor. Use declarative processors and exporters with a scoped runtime secret. Keep the neutral archive independent. FluxGate may route traffic but must not translate telemetry or supply vendor telemetry credentials.

For non-telemetry integrations only, if a vendor SDK is necessary, its **only** integration point is an optional FluxGate extension. Build, version, package and release its dependency tree separately. The default FluxGate binary and image must build and run without it. Prefer a standard protocol if it provides the required capability. A runtime switch around a linked vendor package, a browser tag loader, a platform-specific wrapper in a core repository or a renamed shim does not satisfy this rule.

## Build and runtime switches

Keep in-process instrumentation in the workload. For example, use OTel for Gin request spans, database/sql driver spans, outgoing HTTP and asynchronous producer/consumer context propagation. A network proxy alone cannot recover internal spans. Apply the same rule to equivalent libraries in other languages.

Provide a documented compile-time option for each supported target to include the neutral SDK or compile it out. Preserve the application interface with a no-op implementation. A runtime disable or exporter failure must not activate any vendor tracer. Test both artifacts and the enabled binary with collection disabled. Verify trace context continuity across HTTP and task boundaries, one span per intended operation and no secrets in attributes. Keep vendor-specific mapping in a separately enabled export branch. Use declarative Collector transforms or an optional FluxGate extension. Vendor SDKs remain restricted to separately packaged FluxGate extensions. Keep flag default values and routing independent of telemetry delivery.

## Telemetry review

Inspect rendered workload and Collector settings with values redacted. Reject vendor OTLP destinations and headers even when the application uses a standard SDK. Compare a synthetic trace and metric before and after fan-out. Require one copy per intended destination, unchanged parent IDs and no vendor fields in the archive. Disable the vendor branch and check neutral delivery and flag defaults. Record ingestion and dashboard results separately.

## Acceptance and migration

1. Name the target product, kernel, artifact and dependency owner. Inspect manifests, resolved production graphs, source imports, startup scripts, dynamically loaded assets and the shipped artifact or SBOM. Distinguish tooling, test-only references and protocol strings from executable dependencies. A lockfile match warrants investigation, not an automatic runtime finding.
2. Reject a change introducing a vendor SDK into any core path. Verify the standard-only build with the extension absent. Compare dependency evidence and browser network requests for both states. Missing evidence is unverified.
3. The optional extension must be explicitly enabled per route or pool, use bounded timeouts and least-privilege credentials held outside clients, and expose only neutral results. Deny client-supplied identity overrides. Keep telemetry payloads free of credentials and personal data.
4. Test absent, disabled, healthy, timed-out, malformed and unavailable provider states. Verify rollback independently of application releases. For example, default the workspace lane to stable and keep its rollout independent from the navigation flag.
5. Inventory existing violations by repository and commit. Remove them incrementally with a tested replacement and reversible rollout. Do not silently disable authentication, purchase processing, telemetry or required platform behavior. Existing violations confer no exception for new dependencies. Report source, build, deployment and live verification separately.

## Review procedure

1. Identify the artifact at a pinned revision. Map the trust boundary from client through application and gateway to any external provider. For an AI, billing, storage or identity integration, define the minimal portable contract, failure behavior and owner before proposing dependencies. If an operation requires native client access that a gateway cannot provide, record the capability gap and block that integration pending design review.
2. Trace each suspect package to its importing path and final artifact. Include indirect dependencies, build variants, generated code, browser script sources, injected launch arguments and image layers. Investigate forks and local replacements. Never print credentials.
   - Go: compare `go list -deps` for the production entrypoint with and without the build tag. Inspect each executable with `go version -m`.
   - Rust: compare `cargo tree --locked -e normal,features` for the release target and the minimal build. Review the shipped image and dynamic libraries.
   - Web and Node: inspect the production dependency graph, server bundle, browser chunks and network requests, including remote tags loaded after consent.
   - Mobile, desktop and managed runtimes: inspect resolved release dependencies, native plugins, release archive and process startup. Check each target independently.
3. Validate a sampled request through HTTP, SQL and a task. Verify parent span IDs or explicit links across process boundaries. Check cancellation, label cardinality and redaction. With instrumentation compiled out and with runtime collection disabled, verify unchanged business results and no export attempts.
4. For flags, compare authenticated evaluation and an anonymous request claiming the same identity. Record the evaluated key, typed result, reason and revision if provided. Forced overrides cannot prove rule matching. Validate independent rollback for navigation and cohort routing. For metrics, correlate a known evaluation with export, ingestion and the target chart separately. A successful evaluation alone cannot prove telemetry delivery.
5. In the project instructions, record the mandatory boundary, specific build switches, supported artifacts, tests and fallback. Report evidence per target, remaining violations, rollback and unverified stages. Keep credentials and raw identities out of reports.

## Go artifact check

From this skill directory run:

```sh
python3 scripts/check_go_builds.py /path/to/otel-on /path/to/otel-off --deny example.org/provider/sdk
```

Use two binaries built from the same clean checkout and target. Supply additional forbidden module prefixes with repeated `--deny`. The script checks disclosed Go build metadata, the OTel SDK module boundary and a small set of known vendor modules. It cannot detect all vendors, renamed packages, agent injection, stripped metadata or prove runtime behavior. Treat missing evidence as a failed check and inspect the build separately.
