import socket
import http.client
import ssl
from io import BytesIO
from protocol import send_message, recv_message, MSG_REQUEST, MSG_RESPONSE

def parse_http_request(request_bytes: bytes):
    stream = BytesIO(request_bytes)
    request_line = stream.readline().decode().strip()
    method, path, version = request_line.split()

    headers = {}
    while True:
        line = stream.readline().decode()
        if line in ("\r\n", "\n", ""):
            break
        key, value = line.split(":", 1)
        headers[key.strip()] = value.strip()

    body = None
    if "Content-Length" in headers:
        length = int(headers["Content-Length"])
        body = stream.read(length)

    host = headers.get("Host")
    if not host:
        raise ValueError("No Host header in request")

    if ":" in host:
        hostname, port = host.split(":", 1)
        port = int(port)
    else:
        hostname, port = host, 80

    return method, hostname, port, path, headers, body

def forward_http(method, hostname, port, path, headers, body):
   
    conn = http.client.HTTPConnection(hostname, port, timeout=10)
    conn.request(method, path, body=body, headers=headers)
    resp = conn.getresponse()
  
    response_bytes = f"HTTP/1.1 {resp.status} {resp.reason}\r\n".encode()
    for k, v in resp.getheaders():
        response_bytes += f"{k}: {v}\r\n".encode()
    response_bytes += b"\r\n"
    response_bytes += resp.read()


    conn.close()
    return response_bytes

def forward_https(hostname, port, request_bytes):
    response = b"HTTP/1.1 200 Connection Established\r\n\r\n"
    return response

def handle_connection(sock: socket.socket):
    print("[SERVER] Offshore proxy connected")

    while True:
        msg_type, payload = recv_message(sock)
        if msg_type is None:
            print("[SERVER] Connection closed by client")
            break

        if msg_type != MSG_REQUEST:
            print("[SERVER] Unexpected message type")
            continue

        try:
            # Parse request
            method, hostname, port, path, headers, body = parse_http_request(payload)

            if method.upper() == "CONNECT":
                # HTTPS tunneling
                print(f"[SERVER] HTTPS CONNECT to {hostname}:{port}")
                response_bytes = forward_https(hostname, port, payload)
            else:
                # Normal HTTP request
                print(f"[SERVER] HTTP {method} {path} -> {hostname}:{port}")
                response_bytes = forward_http(method, hostname, port, path, headers, body)

            # Send response back
            send_message(sock, MSG_RESPONSE, response_bytes)

        except Exception as e:
            print(f"[SERVER] Error handling request: {e}")
            error_resp = b"HTTP/1.1 502 Bad Gateway\r\n\r\n"
            send_message(sock, MSG_RESPONSE, error_resp)


def start_server(host="0.0.0.0", port=9999):
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((host, port))
    server_sock.listen(1)

    print(f"[SERVER] Offshore proxy listening on {host}:{port}")

    while True:
        conn, addr = server_sock.accept()
        print(f"[SERVER] Connection from {addr}")
        handle_connection(conn)
        conn.close()


if __name__ == "__main__":
    start_server()
