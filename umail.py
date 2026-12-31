# uMail (MicroMail) for MicroPython
# Copyright (c) 2018 Shawwwn <shawwwn1@gmail.com>
# License: MIT
import socket
import ssl as ssl_mod

try:
    from binascii import b2a_base64 as b64
except ImportError:
    from ubinascii import b2a_base64 as b64

ssl_wrap_socket = getattr(ssl_mod, "wrap_socket", None)

DEFAULT_TIMEOUT_S = 10
LOCAL_DOMAIN = "[127.0.0.1]"
CMD_EHLO = "EHLO"
CMD_STARTTLS = "STARTTLS"
CMD_AUTH = "AUTH"
AUTH_PLAIN = "PLAIN"
AUTH_LOGIN = "LOGIN"


class SMTP:
    def __init__(
        self,
        host,
        port,
        ssl=False,
        username=None,
        password=None,
        ca_cert=None,
    ):
        self.username = username
        self._sock = None
        try:
            addr = socket.getaddrinfo(host, port, socket.AF_INET)[0][-1]
        except TypeError:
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
                raise OSError(f"cant connect to server {code}, {resp}")

            code, resp = self.cmd(f"{CMD_EHLO} {LOCAL_DOMAIN}")
            if code != 250:
                raise OSError(f"{code}, {resp}")
            if not tls_active and any(
                feature.upper() == CMD_STARTTLS for feature in resp
            ):
                code, resp = self.cmd(CMD_STARTTLS)
                if code != 220:
                    raise OSError(f"start tls failed {code}, {resp}")
                self._sock = self._wrap_tls(self._sock, host, ca_cert)
                tls_active = True
                if not (username and password):
                    code, resp = self.cmd(f"{CMD_EHLO} {LOCAL_DOMAIN}")
                    if code != 250:
                        raise OSError(f"{code}, {resp}")

            if username and password:
                if not tls_active:
                    raise OSError("TLS required for SMTP authentication")
                self.login(username, password)
        except Exception:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False

    @staticmethod
    def _load_cadata(ca_cert):
        if isinstance(ca_cert, str) and "-----BEGIN" not in ca_cert:
            with open(ca_cert, "rb") as cert_file:
                return cert_file.read()
        return ca_cert

    def _wrap_tls(self, sock, host, ca_cert=None):
        ca_cert = ca_cert or None
        if ssl_wrap_socket is None:
            ssl_context_cls = getattr(ssl_mod, "SSLContext", None)
            protocol = getattr(ssl_mod, "PROTOCOL_TLS_CLIENT", None)
            if ssl_context_cls is None or protocol is None:
                raise OSError("TLS wrap_socket unavailable")
            context = ssl_context_cls(protocol)
            if ca_cert is not None:
                context.verify_mode = getattr(ssl_mod, "CERT_REQUIRED", 2)
                context.load_verify_locations(cadata=self._load_cadata(ca_cert))
            else:
                context.verify_mode = getattr(ssl_mod, "CERT_NONE", 0)
            return context.wrap_socket(sock, server_hostname=host)
        if ca_cert is not None:
            cert_reqs = getattr(ssl_mod, "CERT_REQUIRED", 2)
            cadata = self._load_cadata(ca_cert)
            try:
                return ssl_wrap_socket(
                    sock,
                    server_hostname=host,
                    cert_reqs=cert_reqs,
                    cadata=cadata,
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
                raise OSError("SMTP connection closed")
            raw_code = line[:3]
            if not all(48 <= b <= 57 for b in raw_code):
                raise OSError("SMTP connection closed")
            code = int(raw_code)
            sep = line[3:4]
            if sep not in (b"-", b" ", b"\r", b"\n", b""):
                raise OSError("SMTP connection closed")
            resp.append(line[4:].strip().decode())
            if sep != b"-":
                break
        return code, resp

    @staticmethod
    def _normalize_body(content):
        normalized = content.replace("\r\n", "\n").replace("\r", "\n")
        lines = normalized.split("\n")
        return "\r\n".join(
            f".{line}" if line.startswith(".") else line
            for line in lines
        )

    def cmd(self, cmd_str):
        self._sock.write(f"{cmd_str}\r\n")
        return self._read_response()

    def login(self, username, password):
        self.username = username
        code, resp = self.cmd(f"{CMD_EHLO} {LOCAL_DOMAIN}")
        if code != 250:
            raise OSError(f"{code}, {resp}")

        auths = []
        for feature in resp:
            upper = feature.upper()
            if upper.startswith(f"{CMD_AUTH} ") or upper.startswith(f"{CMD_AUTH}="):
                auths.extend(upper[5:].split())
        if not auths:
            raise OSError("no auth method")

        if AUTH_PLAIN in auths:
            credentials = b64(f"\0{username}\0{password}".encode()).strip().decode()
            code, resp = self.cmd(f"{CMD_AUTH} {AUTH_PLAIN} {credentials}")
        elif AUTH_LOGIN in auths:
            encoded_user = b64(username.encode()).strip().decode()
            code, resp = self.cmd(f"{CMD_AUTH} {AUTH_LOGIN} {encoded_user}")
            if code != 334:
                raise OSError(f"wrong username {code}, {resp}")
            encoded_pass = b64(password.encode()).strip().decode()
            code, resp = self.cmd(encoded_pass)
        else:
            raise OSError(f"auth({', '.join(auths)}) not supported")

        if code != 235:
            raise OSError(f"auth error {code}, {resp}")
        return code, resp

    def to(self, addrs, mail_from=None):
        mail_from = self.username if mail_from is None else mail_from
        code, resp = self.cmd(f"MAIL FROM: <{mail_from}>")
        if code != 250:
            raise OSError(f"sender refused {code}, {resp}")

        if isinstance(addrs, str):
            addrs = [addrs]
        if not addrs:
            raise OSError("recipient refused")

        refused = 0
        code, resp = 0, []
        for addr in addrs:
            code, resp = self.cmd(f"RCPT TO: <{addr}>")
            if code not in (250, 251):
                print(f"{addr} refused, {resp}")
                refused += 1
        if refused == len(addrs):
            raise OSError(f"recipient refused, {code}, {resp}")

        code, resp = self.cmd("DATA")
        if code != 354:
            raise OSError(f"data refused, {code}, {resp}")
        return code, resp

    def write(self, content):
        self._sock.write(content)

    def send(self, content=""):
        if content:
            self.write(self._normalize_body(content))
        self._sock.write("\r\n.\r\n")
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
