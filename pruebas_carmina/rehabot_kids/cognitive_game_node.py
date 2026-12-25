import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Empty

from hri_client.hri_client import HRIClient


class CognitiveGameNode(Node):

    def __init__(self):
        super().__init__('cognitive_game_node')

        self.hri = HRIClient(self)

        # Preguntas del juego: enunciado, respuesta correcta y pista.
        self.questions = [
            ("Los perros suelen tener cuatro patas.", "yes",
             "Piensa en las patas de un perro."),
            ("Los peces viven normalmente fuera del agua.", "no",
             "Los peces necesitan agua para vivir."),
            ("Una manzana es una fruta.", "yes",
             "Las manzanas crecen en los árboles."),
            ("El hielo está caliente.", "no",
             "El hielo está muy frío."),
            ("El autobús sirve para transportar personas.", "yes",
             "Muchas personas viajan en autobús.")
        ]

        # Comunicación con interaction_node y la FSM.
        self.activity_sub = self.create_subscription(
            String,
            '/rehabot_kids/activity_request',
            self.activity_callback,
            10
        )

        self.finished_pub = self.create_publisher(
            Empty,
            '/rehabot_kids/activity_finished',
            10
        )

        # Estado inicial: esperar una solicitud de actividad.
        self.state = 'WAIT_REQUEST'
        self.pending_action = None
        self.hri_ready = False
        self.finished_sent = False

        self.index = 0
        self.score = 0

        self.timer = self.create_timer(0.1, self.control_cycle)

        self.get_logger().info('Juego cognitivo preparado.')
        self.get_logger().info(
            'Esperando una solicitud de actividad...'
        )

    # ---------------------------------------------------------
    # RECIBIR SOLICITUD DE ACTIVIDAD
    # ---------------------------------------------------------

    def activity_callback(self, msg):

        # No aceptar nuevas solicitudes mientras haya una actividad
        # en ejecución o pendiente de finalizar.
        if self.state not in ['WAIT_REQUEST']:
            self.get_logger().warning(
                'Solicitud recibida, pero el nodo está ocupado. Ignorando.'
            )
            return

        try:
            data = json.loads(msg.data)
        except json.JSONDecodeError:
            self.get_logger().error(
                f'No se pudo interpretar la solicitud: {msg.data}'
            )
            return

        action = data.get('action', 'start')
        activity = data.get('activity', 'memoria')
        user = data.get('user', 'Juan')

        if action not in ['start', 'show']:
            self.get_logger().error(
                f'Acción de actividad desconocida: {action}'
            )
            return

        self.pending_action = action
        self.index = 0
        self.score = 0
        self.hri_ready = False
        self.finished_sent = False

        self.get_logger().info(
            f'Solicitud recibida: usuario={user}, '
            f'actividad={activity}, acción={action}'
        )

        self.state = 'WAIT_HRI'

    # ---------------------------------------------------------
    # CONTROL PRINCIPAL
    # ---------------------------------------------------------

    def control_cycle(self):

        if self.state == 'WAIT_HRI':
            self.check_hri()

        elif self.state == 'INTRO':
            self.start_intro()

        elif self.state == 'WAIT_INTRO':
            if self.hri.is_speaking_done():
                self.state = 'QUESTION'

        elif self.state == 'SHOW':
            self.show_activity()

        elif self.state == 'WAIT_SHOW':
            if self.hri.is_speaking_done():
                self.finish_activity()

        elif self.state == 'QUESTION':
            self.ask_question()

        elif self.state == 'WAIT_QUESTION':
            if self.hri.is_speaking_done():
                self.hri.start_listening(timeout_sec=10.0)
                self.state = 'WAIT_LISTEN'

        elif self.state == 'WAIT_LISTEN':
            self.check_listening()

        elif self.state == 'WAIT_YESNO':
            self.check_yesno()

        elif self.state == 'WAIT_FEEDBACK':
            if self.hri.is_speaking_done():
                self.index += 1
                self.state = 'QUESTION'

        elif self.state == 'WAIT_SKIP':
            if self.hri.is_speaking_done():
                self.index += 1
                self.state = 'QUESTION'

        elif self.state == 'FINAL':
            self.say_final_result()

        elif self.state == 'WAIT_FINAL':
            if self.hri.is_speaking_done():
                self.finish_activity()

    # ---------------------------------------------------------
    # COMPROBAR DISPONIBILIDAD DE HRI
    # ---------------------------------------------------------

    def check_hri(self):

        if not self.hri_ready:
            self.hri_ready = self.hri.wait_until_ready(timeout_sec=0.1)

        if not self.hri_ready:
            return

        self.get_logger().info('Servicios HRI disponibles.')

        if self.pending_action == 'start':
            self.state = 'INTRO'

        elif self.pending_action == 'show':
            self.state = 'SHOW'

    # ---------------------------------------------------------
    # INTRODUCCIÓN DEL JUEGO
    # ---------------------------------------------------------

    def start_intro(self):

        self.get_logger().info('Comenzando juego cognitivo.')

        self.hri.start_speaking(
            '¡Vamos a empezar! Te voy a hacer cinco preguntas. '
            'Escucha cada una y responde sí o no.'
        )

        self.state = 'WAIT_INTRO'

    # ---------------------------------------------------------
    # PRESENTACIÓN DEL JUEGO SIN INICIARLO
    # ---------------------------------------------------------

    def show_activity(self):

        self.get_logger().info('Presentando la actividad.')

        self.hri.start_speaking(
            'Este juego consiste en responder cinco preguntas '
            'sobre cosas que conocemos. '
            'Yo te haré una pregunta y tú tendrás que decir sí o no. '
            'Después te diré si has acertado y podremos aprender '
            'algo nuevo. ¡Podemos jugar cuando quieras!'
        )

        self.state = 'WAIT_SHOW'

    # ---------------------------------------------------------
    # FORMULAR PREGUNTAS
    # ---------------------------------------------------------

    def ask_question(self):

        if self.index >= len(self.questions):
            self.state = 'FINAL'
            return

        statement = self.questions[self.index][0]

        self.get_logger().info(
            f'Pregunta {self.index + 1}: {statement}'
        )

        self.hri.start_speaking(
            f'Pregunta {self.index + 1}. '
            f'¿Es verdad que {statement} Di sí o no.'
        )

        self.state = 'WAIT_QUESTION'

    # ---------------------------------------------------------
    # ESCUCHAR RESPUESTA
    # ---------------------------------------------------------

    def check_listening(self):

        if not self.hri.is_listening_done():
            return

        answer = self.hri.get_listened_text().strip().lower()

        self.get_logger().info(f'Respuesta del niño: {answer}')

        if any(word in answer for word in [
            'parar', 'terminar', 'descansar',
            'no quiero', 'acabar', 'basta'
        ]):
            self.get_logger().info(
                'El niño ha solicitado terminar el juego.'
            )
            self.state = 'FINAL'
            return

        if not answer:
            self.hri.start_speaking(
                'No he podido escucharte. Pasamos a otra pregunta.'
            )
            self.state = 'WAIT_SKIP'
            return

        self.hri.start_yesno(text=answer, timeout_sec=5.0)
        self.state = 'WAIT_YESNO'

    # ---------------------------------------------------------
    # EVALUAR RESPUESTA
    # ---------------------------------------------------------

    def check_yesno(self):

        if not self.hri.is_yesno_done():
            return

        result = self.hri.get_yesno_result().lower()

        expected = self.questions[self.index][1]
        hint = self.questions[self.index][2]

        self.get_logger().info(
            f'Respuesta clasificada: {result} | '
            f'Respuesta correcta: {expected}'
        )

        if result == expected:
            self.score += 1
            feedback = '¡Muy bien! Has acertado.'

        elif result in ['yes', 'no']:
            feedback = f'No pasa nada. Una pista: {hint}'

        else:
            feedback = (
                'No he entendido la respuesta. '
                'Pasamos a la siguiente pregunta.'
            )

        self.hri.start_speaking(feedback)
        self.state = 'WAIT_FEEDBACK'

    # ---------------------------------------------------------
    # RESULTADO FINAL
    # ---------------------------------------------------------

    def say_final_result(self):

        self.hri.start_speaking(
            f'¡Juego terminado! Has acertado '
            f'{self.score} de {len(self.questions)} preguntas. '
            '¡Gracias por jugar conmigo!'
        )

        self.state = 'WAIT_FINAL'

    # ---------------------------------------------------------
    # AVISAR DE QUE LA ACTIVIDAD HA TERMINADO
    # ---------------------------------------------------------

    def finish_activity(self):

        if self.finished_sent:
            return

        self.finished_pub.publish(Empty())
        self.finished_sent = True

        self.get_logger().info(
            f'Actividad finalizada. Puntuación: '
            f'{self.score}/{len(self.questions)}.'
        )

        self.pending_action = None
        self.hri_ready = False
        self.state = 'WAIT_REQUEST'

        self.get_logger().info(
            'Esperando una nueva solicitud de actividad.'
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

    node = CognitiveGameNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
