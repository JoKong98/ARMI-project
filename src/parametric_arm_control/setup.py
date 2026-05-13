from glob import glob
from setuptools import find_packages, setup

package_name = "parametric_arm_control"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/config", glob("config/*.yaml")),
        (f"share/{package_name}/docs", glob("docs/*.md")),
        (f"share/{package_name}/launch", glob("launch/*.launch.py")),
        (f"share/{package_name}/proto", glob("proto/*.proto")),
    ],
    install_requires=["setuptools", "PyYAML"],
    zip_safe=True,
    maintainer="ascroid",
    maintainer_email="ascroid@example.com",
    description="ROS 2 command bridge for MoveIt and trajectory control of the parametric arm.",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "arm_agent_client = parametric_arm_control.arm_agent_client:main",
            "arm_command_server = parametric_arm_control.arm_command_server:main",
            "arduino_trajectory_bridge = parametric_arm_control.arduino_trajectory_bridge:main",
            "collision_box_client = parametric_arm_control.collision_box_client:main",
            "control_task_e2e_smoke = parametric_arm_control.control_task_e2e_smoke:main",
            "detected_object_pick_server = parametric_arm_control.detected_object_pick_server:main",
            "grasp_dataset_labeler = parametric_arm_control.grasp_dataset_logger:main",
            "grpc_task_client = parametric_arm_control.grpc_task_client:main",
            "grpc_task_server = parametric_arm_control.grpc_task_server:main",
            "grpc_spring_bridge = parametric_arm_control.grpc_spring_bridge_client:main",
            "hybrid_named_pose_client = parametric_arm_control.hybrid_named_pose_client:main",
            "hybrid_obstacle_demo = parametric_arm_control.hybrid_obstacle_demo:main",
            "keyboard_teleop = parametric_arm_control.keyboard_teleop:main",
            "link_z_guard = parametric_arm_control.link_z_guard:main",
            "mock_detected_object_publisher = parametric_arm_control.mock_detected_object_publisher:main",
            "pick_place_gui = parametric_arm_control.pick_place_gui:main",
            "planning_scene_pointcloud_filter = parametric_arm_control.planning_scene_pointcloud_filter:main",
            "pointcloud_obstacle_monitor = parametric_arm_control.pointcloud_obstacle_monitor:main",
            "pointcloud_object_locator = parametric_arm_control.pointcloud_object_locator:main",
            "recognized_object_tf_monitor = parametric_arm_control.recognized_object_tf_monitor:main",
            "servo_twist_keyboard = parametric_arm_control.servo_twist_keyboard:main",
            "static_obstacle_snapshot = parametric_arm_control.static_obstacle_snapshot:main",
            "task_manager = parametric_arm_control.task_manager:main",
            "yolo_depth_detector = parametric_arm_control.yolo_depth_detector:main",
            "robot_health_monitor = parametric_arm_control.robot_health_monitor:main",
        ],
    },
)
