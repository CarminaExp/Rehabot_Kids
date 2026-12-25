import math

import rclpy
from rclpy.node import Node

from geometry_msgs.msg import Twist, TwistStamped, Vector3
from std_msgs.msg import Bool, Empty, String


class RehabotFSM(Node):

    def __init__(self):
        super().__init__('rehabot_fsm')

        # Parámetros de movimiento
        self.declare_parameter('search_angular_speed', 0.15)
        self.declare_parameter('arrive_distance', 1.0)
        self.declare_parameter('lost_timeout', 5.0)
        self.declare_parameter('enable_stamped_cmd_vel', True)

        self.search_speed = float(
            self.get_parameter('search_angular_speed').value
        )
        self.arrive_distance = float(
            self.get_parameter('arrive_distance').value
        )
        self.lost_timeout = float(
            self.get_parameter('lost_timeout').value
        )
        self.stamped = bool(
            self.get_parameter('enable_stamped_cmd_vel').value
        )

        # Suscripciones al detector de personas
        self.create_subscription(
            String, 'calling_person',
            self.person_callback, 10
        )
        self.create_subscription(
            Vector3, 'attractive_vector',
            self.vector_callback, 10
        )

        # Suscripciones a los nodos de interacción y actividad
        self.create_subscription(
            Empty, '/rehabot_kids/interaction_finished',
            self.interaction_finished_callback, 10
        )
        self.create_subscription(
            String, '/rehabot_kids/activity_request',
            self.activity_request_callback, 10
        )
        self.create_subscription(
            Empty, '/rehabot_kids/activity_finished',
            self.activity_finished_callback, 10
        )

        # Publicadores
        self.vel_pub = self.create_publisher(
            TwistStamped if self.stamped else Twist,
            'vel', 10
        )
        self.vff_enable_pub = self.create_publisher(
            Bool, 'vff_enable', 10
        )
        self.detector_reset_pub = self.create_publisher(
            Empty, 'calling_person_reset', 10
        )
        self.interaction_start_pub = self.create_publisher(
            Empty, '/rehabot_kids/interaction_start', 10
        )

        # Variables de la FSM
        self.state = 'SEARCH'
        self.person_id = None
        self.vector = None
        self.last_vector_time = None

        self.interaction_finished = False
        self.activity_requested = False
        self.activity_finished = False

        self.get_logger().info('REHABOT FSM iniciada')
        self.enter_search()

        self.timer = self.create_timer(0.05, self.control_cycle)

    # --------------------------------------------------
    # CALLBACKS
    # --------------------------------------------------

    def person_callback(self, msg):
        self.person_id = msg.data

        if self.state == 'SEARCH':
            self.get_logger().info(
                f'Persona detectada: {self.person_id}'
            )
            self.enter_approach()

    def vector_callback(self, msg):
        self.vector = msg
        self.last_vector_time = self.get_clock().now()

    def interaction_finished_callback(self, msg):
        self.interaction_finished = True

    def activity_request_callback(self, msg):
        self.activity_requested = True
        self.get_logger().info(
            f'Solicitud de actividad recibida: {msg.data}'
        )

    def activity_finished_callback(self, msg):
        self.activity_finished = True

    # --------------------------------------------------
    # MOVIMIENTO Y CONTROL VFF
    # --------------------------------------------------

    def publish_velocity(self, linear=0.0, angular=0.0):
        twist = Twist()
        twist.linear.x = float(linear)
        twist.angular.z = float(angular)

        if self.stamped:
            msg = TwistStamped()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = 'base_link'
            msg.twist = twist
            self.vel_pub.publish(msg)
        else:
            self.vel_pub.publish(twist)

    def enable_vff(self, enabled):
        self.vff_enable_pub.publish(Bool(data=enabled))

    def stop_robot(self):
        self.publish_velocity(0.0, 0.0)

    def reset_detector(self):
        self.detector_reset_pub.publish(Empty())

    def elapsed_since_vector(self):
        if self.last_vector_time is None:
            return float('inf')

        elapsed = (
            self.get_clock().now() - self.last_vector_time
        )
        return elapsed.nanoseconds / 1e9

    # --------------------------------------------------
    # ENTRADA A ESTADOS
    # --------------------------------------------------

    def enter_search(self):
        self.state = 'SEARCH'
        self.vector = None
        self.last_vector_time = None
        self.person_id = None

        self.interaction_finished = False
        self.activity_requested = False
        self.activity_finished = False

        self.enable_vff(False)
        self.reset_detector()

        self.get_logger().info('Estado SEARCH')

    def enter_approach(self):
        self.state = 'APPROACH'
        self.vector = None
        self.last_vector_time = self.get_clock().now()

        self.enable_vff(True)

        self.get_logger().info('Estado APPROACH: acercándose a la persona')

    def enter_interaction(self):
        self.state = 'INTERACTION'

        # Detener el robot antes de iniciar la conversación
        self.enable_vff(False)
        self.stop_robot()

        self.interaction_finished = False
        self.activity_requested = False

        self.get_logger().info(
            'Estado INTERACTION: iniciando conversación'
        )

        self.interaction_start_pub.publish(Empty())

    def enter_wait_activity(self):
        self.state = 'WAIT_ACTIVITY'
        self.activity_finished = False

        self.stop_robot()

        self.get_logger().info(
            'Estado WAIT_ACTIVITY: esperando a que termine la actividad'
        )

    # --------------------------------------------------
    # CICLO DE CONTROL
    # --------------------------------------------------

    def control_cycle(self):

        if self.state == 'SEARCH':
            # Búsqueda mediante giro sobre sí mismo
            self.publish_velocity(
                linear=0.0,
                angular=self.search_speed
            )

        elif self.state == 'APPROACH':
            # El controlador VFF realiza el movimiento
            if self.vector is not None:
                distance = math.hypot(
                    self.vector.x,
                    self.vector.y
                )

                if distance <= self.arrive_distance:
                    self.enter_interaction()
                    return

            if self.elapsed_since_vector() > self.lost_timeout:
                self.get_logger().warning(
                    'Persona perdida. Volviendo a SEARCH'
                )
                self.stop_robot()
                self.enable_vff(False)
                self.enter_search()

        elif self.state == 'INTERACTION':
            self.stop_robot()

            if self.interaction_finished:
                if self.activity_requested:
                    self.enter_wait_activity()
                else:
                    self.get_logger().info(
                        'No se ha solicitado ninguna actividad'
                    )
                    self.enter_search()

        elif self.state == 'WAIT_ACTIVITY':
            self.stop_robot()

            if self.activity_finished:
                self.get_logger().info(
                    'Actividad terminada. Volviendo a SEARCH'
                )
                self.enter_search()

    def destroy_node(self):
        self.stop_robot()
        self.enable_vff(False)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = RehabotFSM()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
