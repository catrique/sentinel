import logging
import re

from pydantic import ValidationError

logger = logging.getLogger(__name__)

ERROR_REASONS = {
    1040: 'limite de conexões atingido',
    1044: 'acesso ao banco recusado',
    1045: 'autenticação recusada; verificar usuário, senha e host no servidor',
    1064: 'consulta incompatível com a sintaxe do servidor',
    1142: 'permissão da consulta recusada',
    1227: 'privilégio da operação indisponível',
    1698: 'autenticação recusada pelo plugin do servidor',
    2003: 'servidor inacessível ou conexão recusada',
    2006: 'conexão encerrada pelo servidor',
    2013: 'conexão perdida durante a leitura',
}


def safe_error_details(error: Exception) -> str:
    """Describe the cause without copying driver messages, inputs or SQL."""
    if isinstance(error, RuntimeError) and 'cryptography' in str(error):
        reason = 'dependência cryptography ausente; instalar PyMySQL[rsa] no ambiente do backend'
    elif isinstance(error, RuntimeError) and 'pynacl' in str(error).casefold():
        reason = 'dependência PyNaCl ausente para autenticação ed25519'
    elif isinstance(error, ValidationError):
        # Do not stringify ValidationError: it embeds the rejected input.
        kinds = sorted({item['type'] for item in error.errors(include_input=False, include_context=False)})
        reason = 'validação de métricas: ' + ', '.join(kinds)
    elif error.args and type(error.args[0]) is int:
        code = error.args[0]
        reason = f'código={code}; {ERROR_REASONS.get(code, "operação recusada ou não suportada")}'
    elif isinstance(error, KeyError):
        reason = 'coluna esperada ausente na resposta'
    elif isinstance(error, (TypeError, ValueError, OverflowError)):
        reason = 'formato ou valor incompatível na resposta'
    elif isinstance(error, OSError):
        reason = 'falha de comunicação ou acesso ao sistema operacional'
    else:
        reason = 'erro interno; mensagem original omitida para proteger dados'
    trace = error.__traceback__
    if trace is not None:
        while trace.tb_next is not None:
            trace = trace.tb_next
        # Function/line only, never locals, paths, source lines or traceback text.
        function = re.sub(r'[^a-zA-Z0-9_<>]', '', trace.tb_frame.f_code.co_name)
        reason += f'; origem={function}:{trace.tb_lineno}'
    return reason


class MysqlDiagnostics:
    """Log one warning per changed failure and one recovery per operation."""

    def __init__(self) -> None:
        self._failures: dict[str, tuple[str, str]] = {}

    def failed(self, operation: str, error: Exception) -> None:
        signature = (type(error).__name__, safe_error_details(error))
        if self._failures.get(operation) != signature:
            logger.warning('MySQL operation=%s failed: %s: %s', operation, *signature)
            self._failures[operation] = signature

    def succeeded(self, operation: str) -> None:
        if self._failures.pop(operation, None) is not None:
            logger.info('MySQL operation=%s recovered', operation)
