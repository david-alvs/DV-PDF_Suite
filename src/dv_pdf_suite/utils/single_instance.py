"""Comunicação entre instâncias (IPC local) para abrir múltiplos arquivos na mesma janela."""

from __future__ import annotations

import contextlib
import json
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from dv_pdf_suite.utils.logger import get_logger
from dv_pdf_suite.utils.natural_sort import sort_explorer_batch

_log = get_logger("single_instance")

DEFAULT_SERVER_NAME = "DV-PDF-Suite-IPC-v2"
_ACK_PAYLOAD = b"OK\n"
_CONNECT_TIMEOUT_MS = 1200
_READ_TIMEOUT_MS = 2000
_BATCH_DEBOUNCE_MS = 260


@dataclass(frozen=True, slots=True)
class CliLaunchArgs:
    """Argumentos de linha de comando interpretados na inicialização."""

    files: list[Path]
    same_instance: bool = False
    register_context_menu: bool = False
    unregister_context_menu: bool = False


def parse_cli_args(argv: Sequence[str]) -> CliLaunchArgs:
    """Analisa argumentos CLI preservando exatamente a ordem dos arquivos recebidos."""
    same_instance = False
    register_menu = False
    unregister_menu = False
    files: list[Path] = []

    for arg in argv:
        if arg == "--same-instance":
            same_instance = True
            continue
        if arg == "--new-window":
            same_instance = False
            continue
        if arg == "--register-context-menu":
            register_menu = True
            continue
        if arg == "--unregister-context-menu":
            unregister_menu = True
            continue
        if arg.startswith("--"):
            continue
        path = Path(arg)
        if path.is_file():
            files.append(path)

    return CliLaunchArgs(
        files=files,
        same_instance=same_instance,
        register_context_menu=register_menu,
        unregister_context_menu=unregister_menu,
    )


class SingleInstanceBridge(QObject):
    """Gerencia o servidor IPC local e o encaminhamento seguro para a mesma instância."""

    files_received = Signal(list)  # list[Path]

    def __init__(
        self,
        server_name: str = DEFAULT_SERVER_NAME,
        debounce_ms: int = _BATCH_DEBOUNCE_MS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._server_name = server_name
        self._debounce_ms = max(10, debounce_ms)
        self._server: QLocalServer | None = None
        self._pending_files: list[Path] = []
        self._client_buffers: dict[QLocalSocket, bytearray] = {}
        self._receiver_ready = False

        self._batch_timer = QTimer(self)
        self._batch_timer.setSingleShot(True)
        self._batch_timer.timeout.connect(self._flush_pending_files)

    @property
    def is_listening(self) -> bool:
        return self._server is not None and self._server.isListening()

    def _lock_path(self) -> str:
        safe = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in self._server_name)
        return str(Path(tempfile.gettempdir()) / f"{safe}.lock")

    def _try_send_to_existing(self, files: Sequence[Path]) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._server_name)
        if not socket.waitForConnected(_CONNECT_TIMEOUT_MS):
            return False

        try:
            payload = (
                json.dumps(
                    {"action": "open_files", "files": [str(Path(p)) for p in files]},
                    ensure_ascii=False,
                ).encode("utf-8")
                + b"\n"
            )
            written = socket.write(payload)
            if written != len(payload):
                return False
            socket.flush()
            if socket.bytesToWrite() > 0:
                socket.waitForBytesWritten(_CONNECT_TIMEOUT_MS)
            # Aguarda ACK curto do servidor (mesmo se ocupado no splash, os bytes já estão no pipe)
            socket.waitForReadyRead(800)
            return socket.error() in (
                QLocalSocket.LocalSocketError.UnknownSocketError,
                QLocalSocket.LocalSocketError.PeerClosedError,
                QLocalSocket.LocalSocketError.SocketTimeoutError,
            )
        finally:
            socket.disconnectFromServer()
            socket.close()

    def _start_server(self) -> bool:
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self._server_name):
            QLocalServer.removeServer(self._server_name)
            if not server.listen(self._server_name):
                _log.warning("Não foi possível iniciar servidor IPC '%s'.", self._server_name)
                return False
        server.newConnection.connect(self._on_new_connection)
        self._server = server
        return True

    def try_forward_or_listen(
        self,
        files: Sequence[Path],
        *,
        same_instance: bool,
    ) -> bool:
        """Se ``same_instance=True`` e já houver instância ativa, envia os arquivos e retorna True.

        Caso contrário, tenta assumir como servidor IPC (se nenhum existir) e retorna False para
        que esta janela seja aberta normalmente.
        """
        lock = QLockFile(self._lock_path())
        lock.setStaleLockTime(5000)
        locked = lock.tryLock(4000)
        try:
            if same_instance:
                if self._try_send_to_existing(files):
                    return True
                # Nenhuma instância ativa respondeu: esta instância assume o servidor IPC
                self._start_server()
                return False

            # Modo nova janela: nunca encaminha, mas se não houver servidor ativo, passa a escutar
            # para receber futuras solicitações de "Abrir juntos na mesma janela".
            probe = QLocalSocket()
            probe.connectToServer(self._server_name)
            already_running = probe.waitForConnected(200)
            if already_running:
                probe.disconnectFromServer()
                probe.close()
            else:
                self._start_server()
            return False
        finally:
            if locked:
                lock.unlock()

    def mark_receiver_ready(self) -> list[Path]:
        """Ativa entrega via sinal e devolve arquivos já recebidos durante o carregamento."""
        self._receiver_ready = True
        self._batch_timer.stop()
        buffered = list(self._pending_files)
        self._pending_files.clear()
        return buffered

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            self._handle_client(client)

    def _handle_client(self, client: QLocalSocket) -> None:
        self._client_buffers[client] = bytearray()
        client.readyRead.connect(lambda c=client: self._on_client_ready_read(c))
        client.disconnected.connect(lambda c=client: self._on_client_disconnected(c))
        if client.bytesAvailable() > 0:
            self._on_client_ready_read(client)

    def _on_client_ready_read(self, client: QLocalSocket) -> None:
        buf = self._client_buffers.get(client)
        if buf is None:
            return
        chunk = bytes(client.readAll())
        if not chunk:
            return
        buf.extend(chunk)
        if len(buf) > 2 * 1024 * 1024:
            self._client_buffers.pop(client, None)
            client.disconnectFromServer()
            return
        if b"\n" not in buf:
            return

        self._client_buffers.pop(client, None)
        try:
            raw_line = bytes(buf).split(b"\n", 1)[0].decode("utf-8", errors="ignore").strip()
            if raw_line:
                msg = json.loads(raw_line)
                if isinstance(msg, dict) and msg.get("action") == "open_files":
                    raw_files = msg.get("files", [])
                    if isinstance(raw_files, list):
                        for item in raw_files:
                            if isinstance(item, str):
                                p = Path(item)
                                if p.is_file():
                                    self._pending_files.append(p)
                        if self._receiver_ready and self._pending_files:
                            self._batch_timer.start(self._debounce_ms)

            client.write(_ACK_PAYLOAD)
            client.flush()
        except Exception as exc:
            _log.warning("Erro ao processar mensagem IPC: %s", exc)

    def _on_client_disconnected(self, client: QLocalSocket) -> None:
        self._client_buffers.pop(client, None)
        client.deleteLater()

    def _flush_pending_files(self) -> None:
        if not self._pending_files:
            return
        batch = sort_explorer_batch(self._pending_files)
        self._pending_files.clear()
        self.files_received.emit(batch)

    def close(self) -> None:
        """Encerra o servidor IPC de forma segura ao fechar a janela."""
        self._batch_timer.stop()
        self._client_buffers.clear()
        if self._server is not None:
            with contextlib.suppress(Exception):
                self._server.close()
            self._server = None
