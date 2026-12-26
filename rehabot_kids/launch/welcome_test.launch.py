from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='rehabot_kids',
            executable='welcome_node',
            name='welcome_node',
            output='screen',
            parameters=[{
                'use_hri': False,
                'response_timeout_sec': 5.0,
            }],
        ),
        Node(
            package='rehabot_kids',
            executable='expression_node',
            name='expression_node',
            output='screen',
        ),
    ])
