import os

from ament_index_python import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from rsocial_robots import get_robot, robot_arguments


def launch_setup(context):
    robot = get_robot(context)

    def float_arg(name):
        return float(LaunchConfiguration(name).perform(context))

    camera_launch = os.path.join(
        get_package_share_directory('camera'),
        'launch',
        'yolo.launch.py'
    )

    hri_launch = os.path.join(
        get_package_share_directory('simple_hri'),
        'launch',
        'simple_hri.launch.py'
    )

    return [
        # Cámara y YOLO Pose: detección de personas con seguimiento e información 3D
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(camera_launch),
            launch_arguments={
                'robot': LaunchConfiguration('robot'),
                'device': LaunchConfiguration('device'),
                'model': LaunchConfiguration('model'),
                'use_tracking': 'True',
                'use_3d': 'True'
            }.items()
        ),

        # Detección de obstáculos mediante el LiDAR
        Node(
            package='vff_control',
            executable='obstacle_detector_node',
            name='obstacle_detector_node',
            output='screen',
            parameters=[{
                'use_sim_time': robot['use_sim_time'],
                'min_distance': 0.5,
                'base_frame': 'base_footprint'
            }],
            remappings=[
                ('/input_laser', robot['scan_topic'])
            ]
        ),

        # Controlador VFF: comienza desactivado
        Node(
            package='vff_control',
            executable='vff_controller_node',
            name='vff_controller_node',
            output='screen',
            parameters=[{
                'use_sim_time': robot['use_sim_time'],
                'start_enabled': False,
                'max_linear_speed': 0.15,
                'max_angular_speed': 0.5,
                'angular_gain': 1.5,
                'repulsive_gain_factor': 0.5,
                'repulsive_influence_distance': 0.5,
                'stay_distance': float_arg('arrive_distance'),
                'enable_stamped_cmd_vel': robot['stamped_cmd_vel'],
                'bumper_type': robot['bumper_type'],
                'bumper_topic': robot['bumper_topic']
            }],
            remappings=[
                ('/vel', '/cmd_vel'),
                ('/enable', '/vff_enable')
            ]
        ),

        # Detector de personas que levantan el brazo
        Node(
            package='fsm_calling_person',
            executable='calling_person_detector_node',
            name='calling_person_detector_node',
            output='screen',
            parameters=[{
                'use_sim_time': robot['use_sim_time'],
                'arm_angle_threshold': float_arg('arm_angle_threshold'),
                'base_frame': 'base_footprint',
                'fix_image_frame': robot['fix_image_frame'],
                'optical_frame': robot['optical_frame']
            }],
            remappings=[
                ('/input_detections', '/yolo/detections_3d')
            ]
        ),

        # Servicios de reconocimiento y síntesis de voz
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(hri_launch),
            launch_arguments={
                'backend': 'local',
                'language': 'es',
                'use_gpu': 'false'
            }.items()
        ),

        # Máquina de estados principal
        Node(
            package='rehabot_kids',
            executable='rehabot_fsm',
            name='rehabot_fsm',
            output='screen',
            parameters=[{
                'use_sim_time': robot['use_sim_time'],
                'arrive_distance': float_arg('arrive_distance'),
                'enable_stamped_cmd_vel': robot['stamped_cmd_vel']
            }],
            remappings=[
                ('vel', '/cmd_vel')
            ]
        ),

        # Interacción inicial con el usuario
        Node(
            package='rehabot_kids',
            executable='interaction',
            name='rehabot_interaction',
            output='screen'
        ),

        # Juego de estimulación cognitiva
        Node(
            package='rehabot_kids',
            executable='cognitive_game',
            name='rehabot_cognitive_game',
            output='screen'
        ),
    ]


def generate_launch_description():
    return LaunchDescription(
        robot_arguments() + [
            DeclareLaunchArgument(
                'device',
                default_value='cuda:0',
                description='Dispositivo para YOLO: cuda:0 o cpu'
            ),
            DeclareLaunchArgument(
                'model',
                default_value='yolov8m-pose.pt',
                description='Modelo YOLO Pose'
            ),
            DeclareLaunchArgument(
                'arm_angle_threshold',
                default_value='120.0',
                description='Ángulo mínimo del brazo levantado'
            ),
            DeclareLaunchArgument(
                'arrive_distance',
                default_value='1.0',
                description='Distancia de parada respecto a la persona'
            ),
            OpaqueFunction(function=launch_setup)
        ]
    )
