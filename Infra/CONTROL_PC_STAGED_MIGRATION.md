# Control PC Staged Migration

## Current Deployment

- Current deployed gRPC implementation is `parametric_arm.control.v1.ControlBridgeService/OpenControlChannel`.
- Backend HTTP API remains on `8080`.
- Backend gRPC remains published on `9090` during this stage.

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

Direct `9090` access must be removed only after the `443` TLS gRPC path is verified from Control PC.
