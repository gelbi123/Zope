import logging
import logging.handlers
import sys
import time

try:
    import thread  # py2
except ImportError:
    import threading as thread  # py3

from zope.component import Interface
from zope.component import queryAdapter


def _syslog_handler():
    try:
        return logging.handlers.SysLogHandler('/dev/log')
    except (IOError, OSError):
        return logging.StreamHandler(sys.stderr)


def _stdout_handler():
    return logging.StreamHandler(sys.stdout)


# protocol -> default handler factory (xmlrpc: syslog, jsonrpc: stdout)
DEFAULT_HANDLERS = {
    'xmlrpc': _stdout_handler,
    'jsonrpc': _stdout_handler,
}


class RPCLogger(object):
    """Logs call, result and error of one RPC protocol.

    Timestamp and id string are stored on the response as
    ``<protocol>_timestamp`` / ``<protocol>_idstring``.
    """

    def __init__(self, protocol, handler=None):
        self.protocol = protocol
        self.logger = logging.getLogger('event.%s' % protocol)
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:  # avoid duplicate lines on re-creation
            if handler is None:
                handler = DEFAULT_HANDLERS.get(protocol, _stdout_handler)()
            self.logger.addHandler(handler)

    def log_before(self, request, method, response):
        path = request.environ.get('PATH_INFO')
        host_port = request.environ.get('HTTP_HOST')
        user = request._authUserPW()  # (user, pw) tuple or None
        if user:
            user = user[0]
        # without an adapter only stringify args
        arg_suppresser = queryAdapter(
            request, Interface, 'arg_suppresser',
            lambda method: request.args)
        argstr = arg_suppresser(method)
        timestamp = time.time()
        idstring = '%s id=%u:%.6f:%ld, client=%s, user=%s, inst=%s' % (
            self.protocol, id(response), timestamp, thread.get_ident(),
            request._client_addr, user, host_port)
        self.logger.info("%s, path=%s, call=%s%s" % (
            idstring, path, method, argstr))
        setattr(response, self.protocol + '_timestamp', timestamp)
        setattr(response, self.protocol + '_idstring', idstring)

    def get_info(self, response):
        ts = getattr(response, self.protocol + '_timestamp', None)
        if ts:
            t = '%.2fms' % ((time.time() - ts) * 1000,)
        else:
            t = '-'
        idstring = (getattr(response, self.protocol + '_idstring', None) or
                    '%s %u' % (self.protocol, id(response)))
        return idstring, t

    def log_ok(self, response, ret):
        idstring, t = self.get_info(response)
        self.logger.info("%s, time=%s, out-ok, ret=%s" % (idstring, t, ret))

    def log_exception(self, response, errortext):
        idstring, t = self.get_info(response)
        self.logger.info("%s, time=%s, out-error, exception=%s" % (
            idstring, t, errortext))


_loggers = {}


def get_logger(protocol):
    """Return the (cached) RPCLogger for ``protocol``."""
    try:
        return _loggers[protocol]
    except KeyError:
        return _loggers.setdefault(protocol, RPCLogger(protocol))


def get_logger_for(response):
    """Return the RPCLogger matching the response type, or None.

    Imports are lazy: both response modules import this package.
    """
    from ZPublisher.xmlrpc import Response as XMLRPCResponse
    if isinstance(response, XMLRPCResponse):
        return get_logger('xmlrpc')
    from zope.jsonrpc.jsonrpc import JsonRPCResponse
    if isinstance(response, JsonRPCResponse):
        return get_logger('jsonrpc')
    return None


def log_before(request, method, response):
    logger = get_logger_for(response)
    if logger is not None:
        logger.log_before(request, method, response)


def log_ok(response, ret):
    logger = get_logger_for(response)
    if logger is not None:
        logger.log_ok(response, ret)


def log_exception(response, errortext):
    logger = get_logger_for(response)
    if logger is not None:
        logger.log_exception(response, errortext)
