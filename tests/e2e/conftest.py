import pytest


@pytest.fixture(autouse=True)
def sin_aviso_previo(request, monkeypatch):
    """«En 5 minutos: <tarea>» (decisión 0009) se abre solo encima de cualquier pantalla del
    estudiante y se queda con el foco. Los datos de prueba tienen tareas a horas fijas, así que
    entre las 16:55 y las 17:00, por ejemplo, tapaba lo que se estaba probando y fallaba la CI.
    Solo las pruebas del propio aviso (marca `aviso_previo`) lo dejan, y ellas fijan la hora."""
    if request.node.get_closest_marker("aviso_previo"):
        return
    from apps.agenda import servicios

    monkeypatch.setattr(servicios, "tarea_que_va_a_empezar", lambda *a, **k: None)
