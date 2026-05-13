from moveit_msgs.msg import WorkspaceParameters


DEFAULT_WORKSPACE_X_MIN = -0.250
DEFAULT_WORKSPACE_X_MAX = 0.750
DEFAULT_WORKSPACE_Y_MIN = -0.550
DEFAULT_WORKSPACE_Y_MAX = 0.750
DEFAULT_WORKSPACE_Z_MIN = 0.020
DEFAULT_WORKSPACE_Z_MAX = 0.850


def declare_workspace_parameters(node) -> None:
    node.declare_parameter("workspace_frame", "base_link")
    node.declare_parameter("workspace_x_min", DEFAULT_WORKSPACE_X_MIN)
    node.declare_parameter("workspace_x_max", DEFAULT_WORKSPACE_X_MAX)
    node.declare_parameter("workspace_y_min", DEFAULT_WORKSPACE_Y_MIN)
    node.declare_parameter("workspace_y_max", DEFAULT_WORKSPACE_Y_MAX)
    node.declare_parameter("workspace_z_min", DEFAULT_WORKSPACE_Z_MIN)
    node.declare_parameter("workspace_z_max", DEFAULT_WORKSPACE_Z_MAX)


def make_workspace_from_node(node) -> WorkspaceParameters:
    return make_workspace_parameters(
        frame_id=node.get_parameter("workspace_frame").value,
        x_min=float(node.get_parameter("workspace_x_min").value),
        x_max=float(node.get_parameter("workspace_x_max").value),
        y_min=float(node.get_parameter("workspace_y_min").value),
        y_max=float(node.get_parameter("workspace_y_max").value),
        z_min=float(node.get_parameter("workspace_z_min").value),
        z_max=float(node.get_parameter("workspace_z_max").value),
    )


def add_workspace_arguments(parser) -> None:
    parser.add_argument("--workspace-frame", default="base_link")
    parser.add_argument("--workspace-x-min", type=float, default=DEFAULT_WORKSPACE_X_MIN)
    parser.add_argument("--workspace-x-max", type=float, default=DEFAULT_WORKSPACE_X_MAX)
    parser.add_argument("--workspace-y-min", type=float, default=DEFAULT_WORKSPACE_Y_MIN)
    parser.add_argument("--workspace-y-max", type=float, default=DEFAULT_WORKSPACE_Y_MAX)
    parser.add_argument("--workspace-z-min", type=float, default=DEFAULT_WORKSPACE_Z_MIN)
    parser.add_argument("--workspace-z-max", type=float, default=DEFAULT_WORKSPACE_Z_MAX)


def make_workspace_from_args(args) -> WorkspaceParameters:
    return make_workspace_parameters(
        frame_id=args.workspace_frame,
        x_min=args.workspace_x_min,
        x_max=args.workspace_x_max,
        y_min=args.workspace_y_min,
        y_max=args.workspace_y_max,
        z_min=args.workspace_z_min,
        z_max=args.workspace_z_max,
    )


def make_workspace_parameters(
    frame_id: str,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    z_min: float,
    z_max: float,
) -> WorkspaceParameters:
    if x_min >= x_max:
        raise ValueError("workspace_x_min must be < workspace_x_max")
    if y_min >= y_max:
        raise ValueError("workspace_y_min must be < workspace_y_max")
    if z_min >= z_max:
        raise ValueError("workspace_z_min must be < workspace_z_max")

    workspace = WorkspaceParameters()
    workspace.header.frame_id = frame_id
    workspace.min_corner.x = x_min
    workspace.min_corner.y = y_min
    workspace.min_corner.z = z_min
    workspace.max_corner.x = x_max
    workspace.max_corner.y = y_max
    workspace.max_corner.z = z_max
    return workspace
