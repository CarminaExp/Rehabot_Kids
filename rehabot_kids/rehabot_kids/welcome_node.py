from enum import Enum
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class WelcomeState(str, Enum):
    IDLE = 'IDLE'
    GREETING_1 = 'GREETING_1'
    LISTENING_1 = 'LISTENING_1'
    RETRY_PROMPT = 'RETRY_PROMPT'
    LISTENING_2 = 'LISTENING_2'
    DONE = 'DONE'


class WelcomeNode(Node):
    def __init__(self):
        super().__init__('welcome_node')

        self.declare_parameter('use_hri', False)
        self.declare_parameter('response_timeout_sec', 5.0)
        self.declare_parameter('greeting_text', 'Hola, soy Rehabot. ¿Te apetece jugar un ratito?')
        self.declare_parameter('retry_text', 'No pasa nada, te lo repito una vez: ¿quieres participar?')

        self.use_hri = bool(self.get_parameter('use_hri').value)
        self.timeout_sec = float(self.get_parameter('response_timeout_sec').value)
        self.greeting_text = str(self.get_parameter('greeting_text').value)
        self.retry_text = str(self.get_parameter('retry_text').value)

        self.state = WelcomeState.IDLE
        self.listen_deadline = None

        self.cmd_sub = self.create_subscription(
            String, '/rehabot/welcome/command', self._on_command, 10
        )
        self.mock_sub = self.create_subscription(
            String, '/rehabot/welcome/mock_input', self._on_mock_input, 10
        )

        self.result_pub = self.create_publisher(String, '/rehabot/welcome/result', 10)
        self.expr_pub = self.create_publisher(String, '/rehabot/expression', 10)

        self.hri = None
        if self.use_hri:
            self._init_hri_safe()

        self.timer = self.create_timer(0.2, self._tick)
        self._set_expression('neutral')
        self.get_logger().info(
            f'welcome_node listo (use_hri={self.use_hri}, timeout={self.timeout_sec}s)'
        )

    def _init_hri_safe(self):
        try:
            from hri_client.hri_client import HRIClient  # type: ignore
            self.hri = HRIClient(self)
            self.get_logger().info('HRIClient inicializado.')
        except Exception as exc:
            self.get_logger().warning(
                f'No se pudo cargar hri_client ({exc}); continuando en modo log/simulado.'
            )
            self.hri = None

    def _speak(self, text: str):
        self.get_logger().info(f'[TTS] {text}')
        if self.hri is not None and hasattr(self.hri, 'say'):
            try:
                self.hri.say(text)
            except Exception as exc:
                self.get_logger().warning(f'Fallo en HRI say: {exc}')

    def _set_expression(self, expr: str):
        msg = String()
        msg.data = expr
        self.expr_pub.publish(msg)
        self.get_logger().info(f'[EXPRESION] {expr}')

    def _publish_result(self, result: str):
        msg = String()
        msg.data = result
        self.result_pub.publish(msg)
        self.get_logger().info(f'[RESULTADO] {result}')

    def _start_listening(self, next_state: WelcomeState):
        self.state = next_state
        self.listen_deadline = self.get_clock().now().nanoseconds + int(self.timeout_sec * 1e9)
        self._set_expression('listening')

    def _finish(self, result: str, farewell: str, expr: str):
        self._set_expression(expr)
        self._speak(farewell)
        self._publish_result(result)
        self.listen_deadline = None
        self.state = WelcomeState.IDLE

    def _on_command(self, msg: String):
        cmd = msg.data.strip().lower()
        if cmd == 'start':
            self.get_logger().info('Comando START recibido.')
            self.state = WelcomeState.GREETING_1
            self._set_expression('greeting')
            self._speak(self.greeting_text)
            self._start_listening(WelcomeState.LISTENING_1)
        elif cmd == 'cancel':
            self.get_logger().info('Comando CANCEL recibido.')
            self._finish('PAUSED', 'Vale, paramos aquí cuando quieras.', 'calm_bye')
        else:
            self.get_logger().warning(f'Comando desconocido en /rehabot/welcome/command: "{cmd}"')

    def _on_mock_input(self, msg: String):
        if self.state not in (WelcomeState.LISTENING_1, WelcomeState.LISTENING_2):
            self.get_logger().info(f'Mock input ignorado fuera de escucha: "{msg.data}"')
            return

        token = msg.data.strip().lower()
        if token in ('yes', 'si', 'sí', 's'):
            self._finish('ACCEPTED', '¡Genial! Empezamos cuando estés listo.', 'happy')
        elif token in ('no', 'n'):
            self._finish('DECLINED', 'De acuerdo, no pasa nada. Respeto tu decisión.', 'calm_bye')
        elif token in ('pause', 'pausa', 'stop', 'parar'):
            self._finish('PAUSED', 'Vale, hacemos una pausa.', 'calm_bye')
        elif token in ('silence', 'silencio'):
            self._handle_timeout()
        else:
            self.get_logger().warning(f'Mock input no reconocido: "{token}"')

    def _handle_timeout(self):
        if self.state == WelcomeState.LISTENING_1:
            self.get_logger().info('Silencio en primer intento -> reintento único.')
            self.state = WelcomeState.RETRY_PROMPT
            self._set_expression('greeting')
            self._speak(self.retry_text)
            self._start_listening(WelcomeState.LISTENING_2)
        elif self.state == WelcomeState.LISTENING_2:
            self.get_logger().info('Silencio tras reintento -> cierre sin insistir.')
            self._finish('NO_RESPONSE', 'Sin problema, lo dejamos para otro momento.', 'calm_bye')

    def _tick(self):
        if self.state in (WelcomeState.LISTENING_1, WelcomeState.LISTENING_2):
            if self.listen_deadline is not None and self.get_clock().now().nanoseconds >= self.listen_deadline:
                self._handle_timeout()


def main(args=None):
    rclpy.init(args=args)
    node = WelcomeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
