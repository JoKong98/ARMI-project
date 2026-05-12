# Control PC Staged Migration

## Scope

This note documents the deployment migration state only. It does not replace the broader Control PC target contract.

## Current Deployment

- Current deployed gRPC implementation is `parametric_arm.control.v1.ControlBridgeService/OpenControlChannel`.
- This staged migration does not rewrite the proto contract.
- This staged migration does not convert the implementation to `ControlTaskService`, `SubmitTask`, `StreamTaskEvents`, or `Health`.

## Target External Endpoint

- Host: `k14a208.p.ssafy.io`
- Port: `443`
- TLS: `true`
- Required gRPC metadata: `authorization=Bearer <CONTROL_PC_GRPC_TOKEN>`

## Token Policy

- MVP uses one shared `CONTROL_PC_GRPC_TOKEN`, not per-Control-PC tokens.
- Do not commit real token values to code, docs, logs, or env examples.
- Future hardening should consider current/previous token rotation and per-Control-PC token management.

## Migration Rule

Direct `9090` access remains available during this stage and should be removed only after the `443` TLS gRPC path is verified.
