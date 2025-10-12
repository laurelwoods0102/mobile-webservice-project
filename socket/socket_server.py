import os
import socket
from datetime import datetime

class SocketServer:
    def __init__(self):
        self.bufsize = 1024 
        try:
            with open('./response.bin', 'rb') as file:
                self.RESPONSE = file.read()
        except FileNotFoundError:
            print("Error: 'response.bin' file not found.")
            self.RESPONSE = b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n"
        
        self.DIR_PATH = './request'
        self.createDir(self.DIR_PATH)
        
        self.IMG_DIR_PATH = './images'
        self.createDir(self.IMG_DIR_PATH)
        
    def createDir(self, path):
        try:
            if not os.path.exists(path):
                os.makedirs(path)
                print(f"Directory created: {path}")
        except OSError:
            print(f"Error: Failed to create the directory {path}.")
    
    def save_request(self, clnt_sock):
        full_request = b""
        
        temp_data = b""
        
        content_length = 0
        
        while True:
            try:
                chunk = clnt_sock.recv(self.bufsize)
            except socket.timeout:
                print("Socket timeout during header reception.")
                break
                
            if not chunk:
                break

            temp_data += chunk
            
            if b'\r\n\r\n' in temp_data:
                header_end = temp_data.find(b'\r\n\r\n') + 4
                headers = temp_data[:header_end]
                body_start_data = temp_data[header_end:]
                
                cl_header_index = headers.find(b'Content-Length: ')
                if cl_header_index != -1:
                    cl_value_start = cl_header_index + len(b'Content-Length: ')
                    cl_value_end = headers.find(b'\r\n', cl_value_start)
                    try:
                        content_length = int(headers[cl_value_start:cl_value_end].decode().strip())
                    except ValueError:
                        content_length = 0 
                
                full_request += headers
                full_request += body_start_data
                
                remaining_body_data = content_length - len(body_start_data)
                
                while remaining_body_data > 0:
                    try:
                        body_chunk = clnt_sock.recv(min(self.bufsize, remaining_body_data))
                    except socket.timeout:
                        print("Socket timeout during body reception.")
                        break
                        
                    if not body_chunk:
                        break
                        
                    full_request += body_chunk
                    remaining_body_data -= len(body_chunk)
                
                break 
            
        if full_request:
            timestamp = datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
            filename = os.path.join(self.DIR_PATH, f"{timestamp}.bin")
            with open(filename, 'wb') as f:
                f.write(full_request)
            print(f"Request saved to {filename}")
            
            content_type = ""
            for line in full_request.split(b'\r\n'):
                if line.lower().startswith(b'content-type:'):
                    try:
                        # Content-Type: multipart/form-data; boundary=------------------------...
                        content_type = line.decode().strip()
                        break
                    except:
                        pass
                        
            if 'multipart/form-data' in content_type:
                self.parse_and_save_multipart(full_request, content_type)

        return full_request
    
    def parse_and_save_multipart(self, request_data, content_type_header):
        print("Attempting to parse multipart data...")
        
        boundary_prefix = 'boundary='
        if boundary_prefix in content_type_header:
            boundary_str = content_type_header.split(boundary_prefix)[-1].strip()
            boundary = b'--' + boundary_str.encode('utf-8')
            
            parts = request_data.split(boundary)
            
            for i, part in enumerate(parts):
                if not part or part == b'--\r\n' or part == b'--':
                    continue
                
                header_end = part.find(b'\r\n\r\n')
                if header_end == -1:
                    continue
                
                part_headers = part[:header_end]
                part_body = part[header_end + 4:] 
                
                if b'filename=' in part_headers:
                    
                    filename_start = part_headers.find(b'filename=') + len(b'filename=')
                    filename_end = part_headers.find(b'\r\n', filename_start)
                    filename = part_headers[filename_start:filename_end].strip(b'"').decode(errors='ignore')
                    
                    mime_type = 'application/octet-stream' 
                    for line in part_headers.split(b'\r\n'):
                        if line.lower().startswith(b'content-type:'):
                            mime_type = line.split(b':')[1].decode().strip().split(';')[0]
                            break
                            
                    ext = '.bin'
                    if 'image/jpeg' in mime_type or 'image/jpg' in mime_type:
                        ext = '.jpg'
                    elif 'image/png' in mime_type:
                        ext = '.png'
                    elif 'image/gif' in mime_type:
                        ext = '.gif'
                        
                    save_filename = os.path.join(self.IMG_DIR_PATH, f"part_{i}_{filename.split('/')[-1].split('\\')[-1]}{ext}")
                    
                    if part_body.endswith(b'\r\n'):
                        part_body = part_body[:-2]

                    try:
                        with open(save_filename, 'wb') as f:
                            f.write(part_body)
                        print(f"Image saved successfully: {save_filename} (MIME: {mime_type})")
                    except Exception as e:
                        print(f"Error saving image file {save_filename}: {e}")
                        
    def run(self, ip, port):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((ip, port))
        self.sock.listen(10)
        print("Start the socket server...")
        print("\"Ctrl+C\" for stopping the server!\r\n")
        
        try:
            while True:
                clnt_sock, req_addr = self.sock.accept()
                print(f"Connection established with {req_addr}")
                clnt_sock.settimeout(5.0) 
                
                print("Request message...\r\n")
                
                self.save_request(clnt_sock)
                
                clnt_sock.sendall(self.RESPONSE)
                
                clnt_sock.close()
                print(f"Connection with {req_addr} closed.")
                
        except KeyboardInterrupt:
            print("\r\nStop the server...")
        
        self.sock.close()
        
if __name__ == "__main__":
    server = SocketServer()
    server.run("127.0.0.1", 8000)