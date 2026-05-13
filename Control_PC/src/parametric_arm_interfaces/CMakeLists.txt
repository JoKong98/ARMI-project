cmake_minimum_required(VERSION 3.8)
project(parametric_arm_interfaces)

find_package(ament_cmake REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/ControlTaskEvent.msg"
  "msg/DetectedObject.msg"
  "msg/DetectedObjectArray.msg"
  "msg/GraspCandidate.msg"
  "msg/GraspCandidateArray.msg"
  "srv/ControlTask.srv"
  "srv/GetJointAngles.srv"
  "srv/GoToJointTarget.srv"
  "srv/GoToNamedPose.srv"
  "srv/GoToPose.srv"
  "srv/PickDetectedObject.srv"
  "srv/PickPlaceToPose.srv"
  DEPENDENCIES geometry_msgs std_msgs
)

ament_export_dependencies(rosidl_default_runtime)

ament_package()
