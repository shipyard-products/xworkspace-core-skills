# Vendor-neutral SDK boundary

## Mandatory rule

No vendor-specific SDK may enter a core repository's kernel, application runtime, shared library, browser bundle, mobile or desktop client, gateway core, or default image. This includes FluxGate itself. A disabled setting does not remove a dependency. Treat transitive linkage, generated bindings, bundled binaries, agents, dynamic imports, remote scripts and runtime injection the same as direct imports.

Use neutral contracts first. For telemetry use OpenTelemetry APIs and SDKs with OTLP. For flags use OpenFeature clients with an OFREP provider and explicit typed defaults. OFREP is a protocol. Do not place vendor SDKs, tokens, endpoint selection or vendor identity semantics in business logic. Derive identity on a trusted service. Treat feature evaluation as separate from authorization.

If a vendor SDK is necessary, its **only** integration point is an optional FluxGate extension. Build, version, package and release its dependency tree separately. The default FluxGate binary and image must build and run without it. Prefer a standard protocol if it provides the required capability. A runtime switch around a linked vendor package, a browser tag loader, a platform-specific wrapper in a core repository or a renamed shim does not satisfy this rule.

## Build and runtime switches

Keep in-process instrumentation in the workload. For example, use OTel for Gin request spans, database/sql driver spans, outgoing HTTP and asynchronous producer/consumer context propagation. A network proxy alone cannot recover internal spans. Apply the same rule to equivalent libraries in other languages.

Provide a documented compile-time option for each supported target to include the neutral SDK or compile it out. Preserve the application interface with a no-op implementation. A runtime disable or exporter failure must not activate any vendor tracer. Test both artifacts and the enabled binary with collection disabled. Verify trace context continuity across HTTP and task boundaries, one span per intended operation and no secrets in attributes. Vendor-specific metric name and label mapping belongs in the optional extension. Keep flag default values and routing independent of telemetry delivery.

## Acceptance and migration

1. Name the target product, kernel, artifact and dependency owner. Inspect manifests, resolved production graphs, source imports, startup scripts, dynamically loaded assets and the shipped artifact or SBOM. Distinguish tooling, test-only references and protocol strings from executable dependencies. A lockfile match warrants investigation, not an automatic runtime finding.
2. Reject a change introducing a vendor SDK into any core path. Verify the standard-only build with the extension absent. Compare dependency evidence and browser network requests for both states. Missing evidence is unverified.
3. The optional extension must be explicitly enabled per route or pool, use bounded timeouts and least-privilege credentials held outside clients, and expose only neutral results. Deny client-supplied identity overrides. Keep telemetry payloads free of credentials and personal data.
4. Test absent, disabled, healthy, timed-out, malformed and unavailable provider states. Verify rollback independently of application releases. For example, default the workspace lane to stable and keep its rollout independent from the navigation flag.
5. Inventory existing violations by repository and commit. Remove them incrementally with a tested replacement and reversible rollout. Do not silently disable authentication, purchase processing, telemetry or required platform behavior. Existing violations confer no exception for new dependencies. Report source, build, deployment and live verification separately.
