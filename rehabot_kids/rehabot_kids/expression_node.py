import os
import queue
import threading
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


EXPRESSIONS = {
    'neutral': ('Ojos en reposo', '#E8EEF2', '#2B3A42'),
    'greeting': ('Hola, te saludo', '#E6F2EC', '#1F4D3A'),
    'listening': ('Te escucho...', '#E8EEF8', '#24416B'),
    'happy': ('¡Muy bien!', '#EDF6E4', '#335C1E'),
    'calm_bye': ('Hasta luego / pausa', '#F2EFE9', '#4D463D'),
}


class ExpressionRosNode(Node):
    def __init__(self, ui_queue: queue.Queue):
        super().__init__('expression_node')
        self.ui_queue = ui_queue
        self.current_expr = 'neutral'

        self.sub = self.create_subscription(
            String, '/rehabot/expression', self._on_expression, 10
        )
        self._push_expr('neutral')
        self.get_logger().info('expression_node listo escuchando /rehabot/expression')

    def _push_expr(self, expr: str):
        label, bg, fg = EXPRESSIONS.get(expr, EXPRESSIONS['neutral'])
        self.current_expr = expr
        self.ui_queue.put((expr, label, bg, fg))

    def _on_expression(self, msg: String):
        expr = msg.data.strip().lower()
        self.get_logger().info(f'Expresión recibida: {expr}')
        self._push_expr(expr)


def _run_tk_ui(ui_queue: queue.Queue, stop_event: threading.Event):
    import tkinter as tk

    root = tk.Tk()
    root.title('Rehabot Kids - Expresión')
    root.geometry('480x300')
    root.resizable(False, False)

    canvas = tk.Canvas(root, width=480, height=220, highlightthickness=0)
    canvas.pack(fill='both', expand=True)

    status_var = tk.StringVar(value='Ojos en reposo')
    status_label = tk.Label(
        root, textvariable=status_var, font=('DejaVu Sans', 14, 'bold'), pady=12
    )
    status_label.pack(fill='x')

    def draw_face(expr: str, label: str, bg: str, fg: str):
        canvas.configure(bg=bg)
        root.configure(bg=bg)
        status_label.configure(bg=bg, fg=fg)
        status_var.set(f'{label}  [{expr}]')

        canvas.delete('all')
        # Ojos circulares suaves y predecibles (sin animaciones bruscas)
        eye_y = 110
        left_x, right_x = 165, 315
        r = 34

        if expr == 'calm_bye':
            # Párpados cerrados / descanso suave
            canvas.create_line(left_x - r, eye_y, left_x + r, eye_y, width=6, fill=fg, capstyle='round')
            canvas.create_line(right_x - r, eye_y, right_x + r, eye_y, width=6, fill=fg, capstyle='round')
        elif expr == 'listening':
            # Mirada atenta con aro exterior sutil
            for cx in (left_x, right_x):
                canvas.create_oval(cx - r - 8, eye_y - r - 8, cx + r + 8, eye_y + r + 8, outline=fg, width=2)
                canvas.create_oval(cx - r, eye_y - r, cx + r, eye_y + r, fill=fg, outline=fg)
        elif expr == 'happy':
            # Arcos amables
            for cx in (left_x, right_x):
                canvas.create_arc(
                    cx - r, eye_y - r, cx + r, eye_y + r,
                    start=0, extent=180, style='arc', width=6, outline=fg
                )
        else:
            # neutral / greeting
            for cx in (left_x, right_x):
                canvas.create_oval(cx - r, eye_y - r, cx + r, eye_y + r, fill=fg, outline=fg)

    draw_face('neutral', *EXPRESSIONS['neutral'])

    def poll_queue():
        if stop_event.is_set():
            root.destroy()
            return
        try:
            while True:
                item = ui_queue.get_nowait()
                draw_face(*item)
        except queue.Empty:
            pass
        root.after(100, poll_queue)

    def on_close():
        stop_event.set()
        root.destroy()

    root.protocol('WM_DELETE_WINDOW', on_close)
    root.after(100, poll_queue)
    root.mainloop()


def main(args=None):
    rclpy.init(args=args)
    ui_queue = queue.Queue()
    stop_event = threading.Event()
    node = ExpressionRosNode(ui_queue)

    spin_thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    spin_thread.start()

    use_gui = bool(os.environ.get('DISPLAY'))
    if use_gui:
        try:
            _run_tk_ui(ui_queue, stop_event)
        except Exception as exc:
            node.get_logger().warning(f'GUI no disponible ({exc}); modo consola activo.')
            use_gui = False

    if not use_gui:
        try:
            while not stop_event.is_set():
                try:
                    expr, label, _, _ = ui_queue.get(timeout=0.5)
                    node.get_logger().info(f'[PANTALLA] {label} ({expr})')
                except queue.Empty:
                    pass
        except KeyboardInterrupt:
            pass
    else:
        stop_event.set()

    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
