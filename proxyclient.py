import socket
import threading
import queue
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from protocol import send_message, recv_message, MSG_REQUEST, MSG_RESPONSE

OFFSHORE_HOST = "127.0.0.1"  
OFFSHORE_PORT = 9999          

request_queue = queue.Queue()

def serialize_request(handler: BaseHTTPRequestHandler) -> bytes:
    out = BytesIO()
    out.write(handler.requestline.encode() + b"\r\n")

    for k, v in handler.headers.items():
        out.write(f"{k}: {v}\r\n".encode())
    out.write(b"\r\n")

    length = int(handler.headers.get("Content-Length", 0))
    if length:
        out.write(handler.rfile.read(length))

    return out.getvalue()

def process_queue(sock: socket.socket):
    while True:
        handler, req_bytes, is_connect, target_host, target_port = request_queue.get()

        try:
            if is_connect:
                connect_str = f"CONNECT {target_host}:{target_port} HTTP/1.1\r\n\r\n".encode()
                send_message(sock, MSG_REQUEST, connect_str)

                msg_type, resp_bytes = recv_message(sock)
                if msg_type != MSG_RESPONSE:
                    handler.send_error(502, "Bad Gateway")
                    continue

                handler.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")

                tunnel_data(handler.connection, sock)

            else:
                send_message(sock, MSG_REQUEST, req_bytes)

                msg_type, resp_bytes = recv_message(sock)
                if msg_type != MSG_RESPONSE:
                    handler.send_error(502, "Bad Gateway")
                    continue

                handler.wfile.write(resp_bytes)

        except Exception as e:
            print(f"[CLIENT] Error: {e}")
            try:
                handler.send_error(502, "Bad Gateway")
            except:
                pass

def tunnel_data(client_sock, offshore_sock):

    def forward(src, dst):
        try:
            while True:
                data = src.recv(4096)
                if not data:
                    break
                dst.sendall(data)
        except:
            pass

    threading.Thread(target=forward, args=(client_sock, offshore_sock), daemon=True).start()
    threading.Thread(target=forward, args=(offshore_sock, client_sock), daemon=True).start()

class ProxyHandler(BaseHTTPRequestHandler):
    def do_CONNECT(self):
        target_host, target_port = self.path.split(":")
        target_port = int(target_port)


        request_queue.put((self, b"", True, target_host, target_port))

    def _handle_http(self):
        req_bytes = serialize_request(self)
        request_queue.put((self, req_bytes, False, None, None))

    def do_GET(self): self._handle_http()
    def do_POST(self): self._handle_http()
    def do_PUT(self): self._handle_http()
    def do_DELETE(self): self._handle_http()
    def do_HEAD(self): self._handle_http()
    def do_OPTIONS(self): self._handle_http()
    def do_PATCH(self): self._handle_http()

def start_client():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((OFFSHORE_HOST, OFFSHORE_PORT))
    print(f"[CLIENT] Connected to offshore {OFFSHORE_HOST}:{OFFSHORE_PORT}")

    threading.Thread(target=process_queue, args=(sock,), daemon=True).start()

    server = HTTPServer(("0.0.0.0", 8080), ProxyHandler)
    print("[CLIENT] Ship proxy listening on port 8080")
    server.serve_forever()

if __name__ == "__main__":
    start_client()