import logging
import sys
import types
import unittest

from rpclogging import logger as rl


class XMLRPCResponse(object):
    pass


class JsonRPCResponse(object):
    pass


class Request(object):
    environ = {'PATH_INFO': '/x', 'HTTP_HOST': 'h:80'}
    args = (1, 2)
    _client_addr = '1.2.3.4'

    def _authUserPW(self):
        return ('joe', 'pw')


class ListHandler(logging.Handler):
    def __init__(self):
        logging.Handler.__init__(self)
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


def _stub_module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    return mod


class RPCLoggerTests(unittest.TestCase):

    def setUp(self):
        self.handler = ListHandler()
        for proto in ('xmlrpc', 'jsonrpc'):
            lg = logging.getLogger('event.' + proto)
            del lg.handlers[:]
            lg.addHandler(self.handler)
        rl._loggers.clear()

        # stub the response modules so Zope need not be importable
        stubs = {
            'ZPublisher': _stub_module('ZPublisher'),
            'ZPublisher.xmlrpc': _stub_module(
                'ZPublisher.xmlrpc', Response=XMLRPCResponse),
            'zope.jsonrpc': _stub_module('zope.jsonrpc'),
            'zope.jsonrpc.jsonrpc': _stub_module(
                'zope.jsonrpc.jsonrpc', JsonRPCResponse=JsonRPCResponse),
        }
        self._saved = dict((k, sys.modules.get(k)) for k in stubs)
        sys.modules.update(stubs)

    def tearDown(self):
        for name, mod in self._saved.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod

    def test_logger_selected_by_isinstance(self):
        self.assertEqual(
            rl.get_logger_for(XMLRPCResponse()).protocol, 'xmlrpc')
        self.assertEqual(
            rl.get_logger_for(JsonRPCResponse()).protocol, 'jsonrpc')

    def test_other_response_is_ignored(self):
        other = object()
        self.assertIsNone(rl.get_logger_for(other))
        rl.log_before(Request(), 'm', other)
        rl.log_ok(other, 'r')
        rl.log_exception(other, 'e')
        self.assertEqual(self.handler.lines, [])

    def test_full_cycle_per_protocol(self):
        for resp, proto in ((XMLRPCResponse(), 'xmlrpc'),
                            (JsonRPCResponse(), 'jsonrpc')):
            del self.handler.lines[:]
            rl.log_before(Request(), 'm', resp)
            self.assertTrue(hasattr(resp, proto + '_timestamp'))
            rl.log_ok(resp, 'done')
            rl.log_exception(resp, 'boom')
            before, ok, err = self.handler.lines
            self.assertTrue(before.startswith(proto + ' id='))
            self.assertIn('user=joe', before)
            self.assertIn('call=m(1, 2)', before)
            self.assertIn('out-ok, ret=done', ok)
            self.assertIn('out-error, exception=boom', err)

    def test_missing_timestamp(self):
        rl.log_ok(JsonRPCResponse(), 'r')
        self.assertIn('time=-', self.handler.lines[0])


if __name__ == '__main__':
    unittest.main()
