import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Empty

from hri_client.hri_client import HRIClient


class InteractionNode(Node):

    def __init__(self):
        super().__init__('rehabot_interaction')

        self.declare_parameter('user_name', 'Juan')
        self.declare_parameter('activity', 'memoria')

        self.user_name = self.get_parameter('user_name').value
        self.activity = self.get_parameter('activity').value

        self.hri = HRIClient(self)

        # Comunicación con la FSM y el nodo de actividades.
        self.start_sub = self.create_subscription(
            Empty,
            '/rehabot_kids/interaction_start',
            self.start_callback,
            10
        )

        self.activity_pub = self.create_publisher(
            String,
            '/rehabot_kids/activity_request',
            10
        )

        self.finished_pub = self.create_publisher(
            Empty,
            '/rehabot_kids/interaction_finished',
            10
        )

        # Estado inicial: esperar a que la FSM detecte al niño.
        self.state = 'WAIT_START'
        self.start_requested = False
        self.hri_ready = False
        self.finished_sent = False

        self.next_state = None
        self.listen_purpose = None

        self.retry_count = 0
        self.max_retries = 2
        self.next_activity_action = 'start'

        self.timer = self.create_timer(0.1, self.control_cycle)

        self.get_logger().info('Nodo de interacción iniciado')
        self.get_logger().info(
            f'Usuario: {self.user_name} | Actividad: {self.activity}'
        )
        self.get_logger().info(
            'Esperando la señal de inicio de la FSM...'
        )

    # ---------------------------------------------------------
    # SEÑAL DE INICIO DE LA FSM
    # ---------------------------------------------------------

    def start_callback(self, msg):
        if self.state != 'WAIT_START' or self.start_requested:
            return

        self.start_requested = True
        self.get_logger().info(
            'La FSM ha detectado al niño. Preparando interacción...'
        )

    # ---------------------------------------------------------
    # CONTROL PRINCIPAL
    # ---------------------------------------------------------

    def control_cycle(self):

        if self.state == 'WAIT_START':
            self.check_start()

        elif self.state == 'SPEAKING':
            self.check_speaking()

        elif self.state == 'LISTENING':
            self.check_listening()

        elif self.state == 'CLASSIFYING':
            self.check_yesno()

        elif self.state == 'PUBLISH_ACTIVITY':
            self.publish_activity()

        elif self.state == 'FINISHED':
            self.finish_interaction()

    def check_start(self):

        if not self.start_requested:
            return

        if not self.hri_ready:
            self.hri_ready = self.hri.wait_until_ready(timeout_sec=0.1)

        if not self.hri_ready:
            return

        self.get_logger().info('Servicios HRI disponibles. Iniciando conversación.')

        self.say(
            f'¡Hola, {self.user_name}! ¿Cómo estás?',
            'LISTEN_FEELING'
        )

    # ---------------------------------------------------------
    # HABLAR
    # ---------------------------------------------------------

    def say(self, text, next_state):

        self.get_logger().info(f'Robot: {text}')

        self.hri.start_speaking(text, timeout_sec=15.0)

        self.next_state = next_state
        self.state = 'SPEAKING'

    def check_speaking(self):

        if not self.hri.is_speaking_done():
            return

        self.state = self.next_state

        if self.state == 'LISTEN_FEELING':
            self.start_listening('feeling')

        elif self.state == 'LISTEN_PLAY':
            self.start_listening('play')

        elif self.state == 'LISTEN_SHOW':
            self.start_listening('show')

        elif self.state == 'ASK_PLAY':
            self.ask_play()

        elif self.state == 'FINISHED':
            self.finish_interaction()

    # ---------------------------------------------------------
    # ESCUCHAR
    # ---------------------------------------------------------

    def start_listening(self, purpose):

        self.listen_purpose = purpose

        self.get_logger().info('Escuchando al niño...')

        self.hri.start_listening(timeout_sec=8.0)
        self.state = 'LISTENING'

    def check_listening(self):

        if not self.hri.is_listening_done():
            return

        text = self.hri.get_listened_text().strip()

        self.get_logger().info(f'Niño: {text}')

        if not text:
            self.repeat_question()
            return

        if self.listen_purpose == 'feeling':
            self.process_feeling(text)
        else:
            self.classify_yesno(text)

    # ---------------------------------------------------------
    # PROCESAR CÓMO SE ENCUENTRA EL NIÑO
    # ---------------------------------------------------------

    def process_feeling(self, text):

        answer = text.lower()

        # Primero comprobamos respuestas negativas para evitar
        # clasificar "no estoy bien" como una respuesta positiva.
        if any(word in answer for word in [
            'mal', 'regular', 'triste', 'cansado', 'cansada',
            'no estoy bien', 'fatal'
        ]):
            self.retry_count = 0
            self.say(
                'Lamento oír eso.',
                'ASK_PLAY'
            )

        elif any(word in answer for word in [
            'bien', 'muy bien', 'genial', 'contento', 'contenta',
            'feliz'
        ]):
            self.retry_count = 0
            self.say(
                '¡Me alegro mucho!',
                'ASK_PLAY'
            )

        else:
            self.repeat_question()

    # ---------------------------------------------------------
    # PREGUNTAS DE SÍ / NO
    # ---------------------------------------------------------

    def classify_yesno(self, text):

        self.get_logger().info(
            f'Clasificando respuesta afirmativa/negativa: {text}'
        )

        self.hri.start_yesno(text=text, timeout_sec=5.0)
        self.state = 'CLASSIFYING'

    def check_yesno(self):

        if not self.hri.is_yesno_done():
            return

        result = self.hri.get_yesno_result().lower()

        self.get_logger().info(f'Respuesta clasificada: {result}')

        if result == 'yes':

            if self.listen_purpose == 'play':
                self.next_activity_action = 'start'

                self.say(
                    f'¡Perfecto! Vamos a jugar a un juego de {self.activity}.',
                    'PUBLISH_ACTIVITY'
                )

            elif self.listen_purpose == 'show':
                self.next_activity_action = 'show'

                self.say(
                    f'¡Genial! Vamos a ver cómo es el juego de {self.activity}.',
                    'PUBLISH_ACTIVITY'
                )

        elif result == 'no':

            if self.listen_purpose == 'play':
                self.say(
                    'No pasa nada. ¿Quieres que te enseñe lo que vamos a hacer y después decides?',
                    'LISTEN_SHOW'
                )

            elif self.listen_purpose == 'show':
                self.say(
                    'De acuerdo, no pasa nada. ¡Hasta luego!',
                    'FINISHED'
                )

        else:
            self.repeat_question()

    # ---------------------------------------------------------
    # PREGUNTAR SI QUIERE JUGAR
    # ---------------------------------------------------------

    def ask_play(self):

        self.say(
            '¿Quieres jugar?',
            'LISTEN_PLAY'
        )

    # ---------------------------------------------------------
    # REPETIR SI NO ENTIENDE
    # ---------------------------------------------------------

    def repeat_question(self):

        self.retry_count += 1

        if self.retry_count > self.max_retries:
            self.retry_count = 0

            self.say(
                'No pasa nada, podemos intentarlo en otro momento. ¡Hasta luego!',
                'FINISHED'
            )
            return

        if self.listen_purpose == 'feeling':
            self.say(
                'Perdona, no te he entendido. ¿Cómo estás, bien o mal?',
                'LISTEN_FEELING'
            )

        elif self.listen_purpose == 'play':
            self.say(
                'Perdona, no te he entendido. ¿Quieres jugar? Puedes decir sí o no.',
                'LISTEN_PLAY'
            )

        elif self.listen_purpose == 'show':
            self.say(
                '¿Quieres que te enseñe el juego? Puedes decir sí o no.',
                'LISTEN_SHOW'
            )

    # ---------------------------------------------------------
    # ENVIAR SOLICITUD DE ACTIVIDAD
    # ---------------------------------------------------------

    def publish_activity(self):

        message_data = {
            'user': self.user_name,
            'activity': self.activity,
            'action': self.next_activity_action
        }

        msg = String()
        msg.data = json.dumps(message_data, ensure_ascii=False)

        self.activity_pub.publish(msg)

        self.get_logger().info(
            f'Solicitud de actividad enviada: {message_data}'
        )

        self.state = 'FINISHED'

    # ---------------------------------------------------------
    # FINALIZAR INTERACCIÓN Y AVISAR A LA FSM
    # ---------------------------------------------------------

    def finish_interaction(self):

        if self.finished_sent:
            return

        msg = Empty()
        self.finished_pub.publish(msg)

        self.finished_sent = True
        self.state = 'FINISHED'

        self.get_logger().info(
            'Interacción finalizada. Avisando a la FSM.'
        )

    # ---------------------------------------------------------
    # LIMPIEZA
    # ---------------------------------------------------------

    def destroy_node(self):

        self.hri.cancel_listening()
        self.hri.cancel_speaking()
        self.hri.cancel_yesno()

        super().destroy_node()


def main(args=None):

    rclpy.init(args=args)

    node = InteractionNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
