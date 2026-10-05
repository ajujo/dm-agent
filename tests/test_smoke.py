"""Smoke test — el paquete importa y reporta su versión."""

import dm_agent


def test_paquete_importa():
    assert hasattr(dm_agent, "__version__")
    assert isinstance(dm_agent.__version__, str)
    assert dm_agent.__version__.count(".") == 2


def test_cli_main_arranca_y_sale_limpio(monkeypatch, tmp_path, capsys):
    """main([]) sobre el storage legacy embarcado falla cerrado: exit 2 sin traceback.

    R1-06 W4 (W4-A1=A): el storage real (campañas L3 sin `M`) es clase B y no entra en
    gameplay hasta migrar. El borde debe dar mensaje accionable y `return 2`, nunca una traza.
    La cobertura del camino REPL vivo se mantiene en `test_arranque_producto_e2e.py`.
    """
    import builtins

    from dm_agent.cli import main
    from dm_agent.nucleo import bucle

    # Evita escribir sesiones en el storage real del repo durante el test.
    monkeypatch.setattr(bucle, "_dir_sesiones", lambda *a, **k: tmp_path)

    def _eof(_prompt=""):
        raise EOFError

    monkeypatch.setattr(builtins, "input", _eof)
    codigo = main([])
    capturado = capsys.readouterr()
    assert codigo == 2
    assert "Traceback" not in capturado.out
    assert "Traceback" not in capturado.err
