# uMail (MicroMail) for MicroPython
# Copyright (c) 2018 Shawwwn <shawwwn1@gmail.com>
# License: MIT
import socket
import ssl as ssl_mod

try:
    from binascii import b2a_base64 as b64
except ImportError:
    from ubinascii import b2a_base64 as b64

ssl_wrap_socket = getattr(ssl_mod, 'wrap_socket', None)

DEFAULT_TIMEOUT_S = 10
LOCAL_DOMAIN = '[127.0.0.1]'
CMD_EHLO = 'EHLO'
CMD_STARTTLS = 'STARTTLS'
CMD_AUTH = 'AUTH'
CMD_MAIL = 'MAIL'
AUTH_PLAIN = 'PLAIN'
AUTH_LOGIN = 'LOGIN'


class SMTP:
    def _wrap_tls(self, sock, host, ca_cert=None):
        if ssl_wrap_socket is None:
            raise OSError('TLS wrap_socket unavailable')
        if ca_cert is not None:
            cert_reqs = getattr(ssl_mod, 'CERT_REQUIRED', 2)
            try:
                return ssl_wrap_socket(
                    sock,
                    server_hostname=host,
                    cert_reqs=cert_reqs,
                    cadata=ca_cert,
                )
            except TypeError:
                return ssl_wrap_socket(
                    sock,
                    server_hostname=host,
                    cert_reqs=cert_reqs,
                    ca_certs=ca_cert,
                )
        try:
            return ssl_wrap_socket(sock, server_hostname=host)
        except TypeError:
            return ssl_wrap_socket(sock)

    def _read_response(self):
        resp = []
        code = None
        while True:
            line = self._sock.readline()
            if not line or len(line) < 3:
                raise OSError('SMTP connection closed')
            raw_code = line[:3]
            if not all(48 <= b <= 57 for b in raw_code):
                raise OSError('SMTP connection closed')
            code = int(raw_code)
            sep = line[3:4]
            if sep not in (b'-', b' ', b'\r', b'\n', b''):
                raise OSError('SMTP connection closed')
            resp.append(line[4:].strip().decode())
            if sep != b'-':
                break
        return code, resp

    def cmd(self, cmd_str):
        self._sock.write('%s\r\n' % cmd_str)
        return self._read_response()

    def __init__(self, host, port, ssl=False, username=None, password=None, ca_cert=None):
        self.username = username
        self._sock = None
        addr = socket.getaddrinfo(host, port)[0][-1]
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock = sock
        tls_active = bool(ssl)
        try:
            sock.settimeout(DEFAULT_TIMEOUT_S)
            sock.connect(addr)
            if ssl:
                sock = self._wrap_tls(sock, host, ca_cert)
                self._sock = sock

            code, resp = self._read_response()
            if code != 220:
                raise OSError('cant connect to server %d, %s' % (code, resp))

            code, resp = self.cmd(CMD_EHLO + ' ' + LOCAL_DOMAIN)
            if code != 250:
                raise OSError('%d, %s' % (code, resp))
            if not tls_active and any(f.upper() == CMD_STARTTLS for f in resp):
                code, resp = self.cmd(CMD_STARTTLS)
                if code != 220:
                    raise OSError('start tls failed %d, %s' % (code, resp))
                self._sock = self._wrap_tls(self._sock, host, ca_cert)
                tls_active = True

            if username and password:
                if not tls_active:
                    raise OSError('TLS required for SMTP authentication')
                self.login(username, password)
        except Exception:
            self.close()
            raise

    def login(self, username, password):
        self.username = username
        code, resp = self.cmd(CMD_EHLO + ' ' + LOCAL_DOMAIN)
        if code != 250:
            raise OSError('%d, %s' % (code, resp))

        auths = None
        for feature in resp:
            if feature[:4].upper() == CMD_AUTH:
                auths = feature[4:].strip('=').upper().split()
        if auths is None:
            raise OSError('no auth method')

        if AUTH_PLAIN in auths:
            cren = b64(('\0%s\0%s' % (username, password)).encode()).strip().decode()
            code, resp = self.cmd('%s %s %s' % (CMD_AUTH, AUTH_PLAIN, cren))
        elif AUTH_LOGIN in auths:
            code, resp = self.cmd('%s %s %s' % (CMD_AUTH, AUTH_LOGIN, b64(username.encode()).strip().decode()))
            if code != 334:
                raise OSError('wrong username %d, %s' % (code, resp))
            code, resp = self.cmd(b64(password.encode()).strip().decode())
        else:
            raise OSError('auth(%s) not supported' % ', '.join(auths))

        if code != 235:
            raise OSError('auth error %d, %s' % (code, resp))
        return code, resp

    def to(self, addrs, mail_from=None):
        mail_from = self.username if mail_from is None else mail_from
        code, resp = self.cmd('MAIL FROM: <%s>' % mail_from)
        if code != 250:
            raise OSError('sender refused %d, %s' % (code, resp))

        if isinstance(addrs, str):
            addrs = [addrs]
        if not addrs:
            raise OSError('recipient refused')
        count = 0
        code, resp = 0, []
        for addr in addrs:
            code, resp = self.cmd('RCPT TO: <%s>' % addr)
            if code != 250 and code != 251:
                print('%s refused, %s' % (addr, resp))
                count += 1
        if count == len(addrs):
            raise OSError('recipient refused, %d, %s' % (code, resp))

        code, resp = self.cmd('DATA')
        if code != 354:
            raise OSError('data refused, %d, %s' % (code, resp))
        return code, resp

    def write(self, content):
        self._sock.write(content)

    def send(self, content=''):
        if content:
            normalized = content.replace('\r\n', '\n').replace('\r', '\n')
            lines = normalized.split('\n')
            stuffed = '\r\n'.join(
                ('.' + line if line.startswith('.') else line)
                for line in lines
            )
            self.write(stuffed)
        self._sock.write('\r\n.\r\n')
        return self._read_response()

    def close(self):
        sock = self._sock
        self._sock = None
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass

    def quit(self):
        try:
            if self._sock is not None:
                self.cmd("QUIT")
        finally:
            self.close()
