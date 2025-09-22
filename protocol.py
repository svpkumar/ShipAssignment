import socket

MSG_REQUEST = 0
MSG_RESPONSE = 1

def send_message(sock: socket.socket, msg_type: int, payload: bytes) -> None:
    length = len(payload)
    header = length.to_bytes(4, 'big') + msg_type.to_bytes(1, 'big')
    sock.sendall(header + payload)


def recv_message(sock: socket.socket):
    header = b''
    while len(header) < 5:
        chunk = sock.recv(5 - len(header))
        if not chunk:
            return None, None
        header += chunk

    length = int.from_bytes(header[:4], 'big')
    msg_type = header[4]

    payload = b''
    while len(payload) < length:
        chunk = sock.recv(length - len(payload))
        if not chunk:
            return None, None
        payload += chunk

    return msg_type, payload