import os

from ament_index_python.packages import get_package_share_directory


from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, ExecuteProcess, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

from launch_ros.actions import Node



def generate_launch_description():


    # Include the robot_state_publisher launch file, provided by our own package. Force sim time to be enabled
    # !!! MAKE SURE YOU SET THE PACKAGE NAME CORRECTLY !!!

    package_name='my_bot' #<--- CHANGE ME

    rsp = IncludeLaunchDescription(
                PythonLaunchDescriptionSource([os.path.join(
                    get_package_share_directory(package_name),'launch','rsp.launch.py'
                )]), launch_arguments={'use_sim_time': 'true'}.items()
    )

    # Which world to open. The default is our own world, with walls and obstacles.
    # For an empty world, add world:=empty.sdf to the launch command.
    world = LaunchConfiguration('world')
    world_arg = DeclareLaunchArgument(
        'world',
        default_value=os.path.join(
            get_package_share_directory(package_name), 'worlds', 'obstacles.world'),
        description='World file to open in Gazebo')

    # Gazebo window layout: the standard one, plus a panel with the robot's camera picture
    gui_config = os.path.join(
        get_package_share_directory(package_name), 'config', 'gazebo_gui.config')

    # Include the Gazebo launch file, provided by the ros_gz_sim package
    # (Jazzy uses the new Gazebo, so this replaces gazebo_ros/gazebo.launch.py from the video)
    gazebo = IncludeLaunchDescription(
                PythonLaunchDescriptionSource([os.path.join(
                    get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')]),
                launch_arguments={'gz_args': ['-r --gui-config ', gui_config, ' ', world], 'on_exit_shutdown': 'true'}.items()
             )

    # Run the spawner node from the ros_gz_sim package (replaces gazebo_ros spawn_entity.py).
    # The entity name doesn't really matter if you only have a single robot.
    spawn_entity = Node(package='ros_gz_sim', executable='create',
                        arguments=['-topic', 'robot_description',
                                   '-name', 'my_bot',
                                   '-z', '0.1'],
                        output='screen')

    # Bridge topics between Gazebo and ROS:
    #   /clock        Gazebo -> ROS  (so use_sim_time works)
    #   /cmd_vel      ROS -> Gazebo  (drive commands)
    #   /odom, /tf    Gazebo -> ROS  (where the robot thinks it is)
    #   /joint_states Gazebo -> ROS  (wheel positions, so the wheels turn in RViz)
    #   /scan         Gazebo -> ROS  (the lidar's distance measurements)
    #   /camera/...   Gazebo -> ROS  (the camera's color picture, depth picture and settings)
    # Gazebo calls the color picture /camera/image. The remapping renames it to
    # /camera/image_raw in ROS, the same name the regular camera used.
    clock_bridge = Node(package='ros_gz_bridge', executable='parameter_bridge',
                        arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
                                   '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
                                   '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
                                   '/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
                                   '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
                                   '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
                                   '/camera/image@sensor_msgs/msg/Image[gz.msgs.Image',
                                   '/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
                                   '/camera/depth_image@sensor_msgs/msg/Image[gz.msgs.Image'],
                        remappings=[('/camera/image', '/camera/image_raw')],
                        parameters=[{'use_sim_time': True}],
                        output='screen')

    # A separate bridge for the depth camera's 3D points.
    # Gazebo measures the points with x pointing forward, like camera_link, but labels them
    # camera_link_optical (where z points forward). override_frame_id fixes the label.
    # Without it, the points would show up rotated in RViz.
    points_bridge = Node(package='ros_gz_bridge', executable='parameter_bridge',
                        name='points_bridge',
                        arguments=['/camera/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked'],
                        parameters=[{'use_sim_time': True,
                                     'override_frame_id': 'camera_link'}],
                        output='screen')

    # Move the Gazebo camera to the robot a few seconds after start (extra, not in the video)
    camera_to_robot = TimerAction(period=6.0, actions=[ExecuteProcess(
        cmd=['gz', 'service', '-s', '/gui/move_to',
             '--reqtype', 'gz.msgs.StringMsg', '--reptype', 'gz.msgs.Boolean',
             '--timeout', '3000', '--req', 'data: "my_bot"'],
        output='screen')])



    # Launch them all!
    return LaunchDescription([
        world_arg,
        rsp,
        gazebo,
        spawn_entity,
        clock_bridge,
        points_bridge,
        camera_to_robot,
    ])
