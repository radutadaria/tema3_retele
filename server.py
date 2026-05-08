import socket
import json
import os
import threading
from datetime import datetime

SERVER_HOST = 'localhost'
SERVER_PORT = 5000
FILES_DIR = 'files'
HISTORY_FILE = 'history.json'
DEFAULT_USER = 'student'
DEFAULT_PASSWORD = '1234'

history_lock = threading.Lock()


def ensure_files_dir():
    if not os.path.exists(FILES_DIR):
        os.makedirs(FILES_DIR)
        print(f"✓ Directory '{FILES_DIR}' created")


def authenticate(username, password):
    return username == DEFAULT_USER and password == DEFAULT_PASSWORD


def safe_filename(filename):
    if not filename:
        return None

    filename = os.path.basename(filename.strip())
    if filename in ('', '.', '..'):
        return None

    return filename


def get_file_path(filename):
    clean_name = safe_filename(filename)
    if not clean_name:
        return None, None

    return clean_name, os.path.join(FILES_DIR, clean_name)


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return {}

    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def save_history(history):
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=4, ensure_ascii=False)


def add_history(filename, operation, user):
    clean_name = safe_filename(filename)
    if not clean_name:
        return

    with history_lock:
        history = load_history()
        if clean_name not in history:
            history[clean_name] = []

        history[clean_name].append({
            'operation': operation,
            'user': user,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })

        save_history(history)


def rename_history(old_name, new_name, user):
    old_name = safe_filename(old_name)
    new_name = safe_filename(new_name)

    with history_lock:
        history = load_history()
        old_history = history.pop(old_name, [])
        old_history.append({
            'operation': f'rename_file din {old_name} in {new_name}',
            'user': user,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
        history[new_name] = old_history
        save_history(history)


def handle_client(conn, addr):
    print(f"\n🔗 Client connected from {addr}")
    authenticated = False
    current_user = None

    try:
        while True:
            request_data = conn.recv(4096).decode('utf-8')
            if not request_data:
                break

            try:
                request = json.loads(request_data)
                command = request.get('command')

                print(f"📨 Command received: {command}")

                if command == 'login':
                    username = request.get('username')
                    password = request.get('password')

                    if authenticate(username, password):
                        authenticated = True
                        current_user = username
                        response = {'status': 'success', 'message': f'Welcome {username}!'}
                        print(f"✓ User {username} authenticated")
                    else:
                        response = {'status': 'error', 'message': 'Invalid credentials'}
                        print(f"✗ Authentication failed for user {username}")

                elif not authenticated:
                    response = {'status': 'error', 'message': 'Not authenticated. Use login first'}

                elif command == 'create_file':
                    filename, filepath = get_file_path(request.get('filename'))
                    content = request.get('content', '')

                    if not filename:
                        response = {'status': 'error', 'message': 'Nume de fisier invalid'}
                    else:
                        with open(filepath, 'w', encoding='utf-8') as f:
                            f.write(content)
                        add_history(filename, 'create_file', current_user)
                        response = {'status': 'success', 'message': f'File {filename} created on server'}
                        print(f"✓ File created: {filename}")

                elif command == 'upload':
                    filename, filepath = get_file_path(request.get('filename'))
                    content = request.get('content', '')

                    if not filename:
                        response = {'status': 'error', 'message': 'Nume de fisier invalid'}
                    else:
                        with open(filepath, 'w', encoding='utf-8') as f:
                            f.write(content)
                        add_history(filename, 'upload', current_user)
                        response = {'status': 'success', 'message': f'File {filename} uploaded'}
                        print(f"✓ File uploaded: {filename}")

                elif command == 'rename_file':
                    old_name, old_path = get_file_path(request.get('old_name'))
                    new_name, new_path = get_file_path(request.get('new_name'))

                    if not old_name or not new_name:
                        response = {'status': 'error', 'message': 'Nume de fisier invalid'}
                    elif not os.path.exists(old_path):
                        response = {'status': 'error', 'message': f'Fisierul {old_name} nu exista'}
                    elif os.path.exists(new_path):
                        response = {'status': 'error', 'message': f'Exista deja un fisier numit {new_name}'}
                    else:
                        os.rename(old_path, new_path)
                        rename_history(old_name, new_name, current_user)
                        response = {'status': 'success', 'message': f'Fisierul a fost redenumit din {old_name} in {new_name}'}
                        print(f"✓ File renamed: {old_name} -> {new_name}")

                elif command == 'read_file':
                    filename, filepath = get_file_path(request.get('filename'))

                    if not filename:
                        response = {'status': 'error', 'message': 'Nume de fisier invalid'}
                    elif not os.path.exists(filepath):
                        response = {'status': 'error', 'message': f'Fisierul {filename} nu exista'}
                    else:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            content = f.read()
                        add_history(filename, 'read_file', current_user)
                        response = {'status': 'success', 'filename': filename, 'content': content}
                        print(f"✓ File read: {filename}")

                elif command == 'download':
                    filename, filepath = get_file_path(request.get('filename'))

                    if not filename:
                        response = {'status': 'error', 'message': 'Nume de fisier invalid'}
                    elif not os.path.exists(filepath):
                        response = {'status': 'error', 'message': f'Fisierul {filename} nu exista'}
                    else:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            content = f.read()
                        add_history(filename, 'download', current_user)
                        response = {'status': 'success', 'filename': filename, 'content': content}
                        print(f"✓ File downloaded: {filename}")

                elif command == 'edit_file':
                    filename, filepath = get_file_path(request.get('filename'))
                    content = request.get('content', '')

                    if not filename:
                        response = {'status': 'error', 'message': 'Nume de fisier invalid'}
                    elif not os.path.exists(filepath):
                        response = {'status': 'error', 'message': f'Fisierul {filename} nu exista'}
                    else:
                        with open(filepath, 'w', encoding='utf-8') as f:
                            f.write(content)
                        add_history(filename, 'edit_file', current_user)
                        response = {'status': 'success', 'message': f'Fisierul {filename} a fost editat'}
                        print(f"✓ File edited: {filename}")

                elif command == 'see_file_operation_history':
                    filename = safe_filename(request.get('filename'))

                    if not filename:
                        response = {'status': 'error', 'message': 'Nume de fisier invalid'}
                    else:
                        with history_lock:
                            history = load_history()
                            file_history = history.get(filename, [])

                        if not file_history:
                            response = {'status': 'success', 'filename': filename, 'history': [], 'message': f'Nu exista istoric pentru {filename}'}
                        else:
                            response = {'status': 'success', 'filename': filename, 'history': file_history}
                        print(f"✓ History sent for: {filename}")

                elif command == 'list_files':
                    files = os.listdir(FILES_DIR)
                    response = {'status': 'success', 'files': files}
                    print(f"✓ Files listed: {len(files)} files found")

                elif command == 'logout':
                    authenticated = False
                    current_user = None
                    response = {'status': 'success', 'message': 'Logged out'}
                    print("✓ User logged out")

                else:
                    response = {'status': 'error', 'message': f'Unknown command: {command}'}

            except Exception as e:
                response = {'status': 'error', 'message': str(e)}
                print(f"✗ Error: {str(e)}")

            conn.send(json.dumps(response).encode('utf-8'))

    except Exception as e:
        print(f"✗ Connection error: {str(e)}")
    finally:
        conn.close()
        print(f" Client disconnected from {addr}")


def start_server():
    ensure_files_dir()

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((SERVER_HOST, SERVER_PORT))
    server_socket.listen(5)

    print("=" * 60)
    print(" FTP SERVER STARTED")
    print("=" * 60)
    print(f"Host: {SERVER_HOST}")
    print(f"Port: {SERVER_PORT}")
    print(f"Files Directory: {FILES_DIR}")
    print(f"Default User: {DEFAULT_USER}")
    print(f"Default Password: {DEFAULT_PASSWORD}")
    print("=" * 60)

    try:
        while True:
            conn, addr = server_socket.accept()
            client_thread = threading.Thread(target=handle_client, args=(conn, addr))
            client_thread.daemon = True
            client_thread.start()
    except KeyboardInterrupt:
        print("\n\n Serverul se opreste...")
    finally:
        server_socket.close()


if __name__ == '__main__':
    start_server()
