import asyncio
import sqlite3
import json
import secrets


# Определяем ANSI-коды как переменные
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
RESET = "\033[0m"

conn = sqlite3.connect("database.db", check_same_thread=False)
cur = conn.cursor()

cur.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            password TEXT NOT NULL,
            ip TEXT,
            port INTEGER,
            status TEXT DEFAULT "user"
            )
''')


async def add_user(user_name, password, ip, port):
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, 
        lambda: cur.execute('INSERT INTO users (name, password, ip, port) VALUES (?,?,?,?)', 
                            (user_name, password, ip, port))
    )
    await loop.run_in_executor(None, conn.commit)

async def checking_by_username(user_name):
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None,
        lambda: cur.execute('SELECT * FROM users WHERE name = ?', (user_name,)).fetchall()
    )
    if result:
        return 'exists'
    else:
        return 'does not exist'

async def entrance_fund(user, password):
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None,
        lambda: cur.execute('SELECT * FROM users WHERE name = ?', (user,)).fetchone()
    )
    if not result:
        return 'wrong username'
    # result — это кортеж: (id, name, password, ip, port, status)
    if result[2] != password:
        return 'invalid password'
    return 'successfully'


sessions = {}
sessions_lock = asyncio.Lock()

async def handle_client(reader, writer):
    address = writer.get_extra_info('peername')
    print(f'Подключение к - {address}')
    
    while True:
        try:
            answer_data = await reader.read(1024)
            if not answer_data:
                break
            answer_data = answer_data.decode('utf-8')
            answer = json.loads(answer_data)
        except:
            break
        
        # {"type": "register", "username": user_name, "password": password}
        if answer.get("type") == "register":
            username = answer.get("username")
            password_f = answer.get("password")
            answer_db = await checking_by_username(username)
            
            if answer_db == 'does not exist':
                ip = address[0]
                port = address[1]
                await add_user(username, password_f, ip, port)
                
                regist_res = {"status": "success", "code": 200, "message": "Регистрация успешна"}
                regist_res = json.dumps(regist_res).encode('utf-8')
                writer.write(regist_res)
                await writer.drain()
                # После регистрации выходим из цикла? Нет, нужно дать пользователю войти.
                # Лучше отправить сообщение и продолжить цикл, чтобы клиент мог выбрать "Войти"
                continue  # <-- возвращаемся в цикл ожидания команд
                
            elif answer_db == 'exists':
                regist_res = {"status": "error", "code": 409, "message": "Пользователь уже существует"}
                regist_res = json.dumps(regist_res).encode('utf-8')
                writer.write(regist_res)
                await writer.drain()
                continue

        elif answer.get("type") == "entrance":
            username = answer.get("username")
            password_f = answer.get("password")
            answer_db = await entrance_fund(username, password_f)
            
            if answer_db in ('wrong username', 'invalid password'):
                if answer_db == 'invalid password':
                    print(f'{address} ввёл неправильный пароль к пользователю {username}')
                wrong_response = {"status": "error", "code": 410, "message": "Пользователь или пароль не правильные"}
                wrong_response = json.dumps(wrong_response).encode('utf-8')
                writer.write(wrong_response)
                await writer.drain()
                continue  # <-- продолжаем цикл, ждём новую команду
                
            elif answer_db == 'successfully':
                token = secrets.token_hex(32)
                success_response = {"status": "success", "code": 202, "message": "Пользователь успешно вошёл", "token": token}
                success_response = json.dumps(success_response).encode('utf-8')
                writer.write(success_response)
                await writer.drain()
                # Теперь пользователь авторизован, запускаем чат
                async with sessions_lock:
                    sessions[token] = {"writer": writer, "username": username}
                try:
                    async with sessions_lock:
                        copy = list(sessions.values())
                    for data in copy:
                        w = data["writer"]
                        if w != writer:
                            try:
                                # response = f'{address[0]}:{address[1]}  >  {message}'
                                response = f'           {username}  присоединился(ась) к чату'
                                w.write(response.encode('utf-8'))
                                await w.drain()
                            except:
                                pass
                    while True:
                        data = await reader.read(1024)
                        if not data:
                            break

                        try:
                            client_data = json.loads(data.decode("utf-8"))

                            if client_data.get("type") == 'exit':
                                break

                            token = client_data.get("token")
                            message = client_data.get("text")
                            message = message
                            print(f"Получено: {message}")
                        except:
                            break


                        async with sessions_lock:
                            sessions_data = sessions.get(token)
                            if not sessions_data:
                                break
                            username = sessions_data["username"]
                        
                        # async with sessions_lock:
                        #     sender_token = None
                        #     sender_username = None
                        #     for tok, data in sessions.items():
                        #         if data["writer"] == writer:
                        #             sender_token = tok
                        #             sender_username = data["username"]
                        #             break
                        # if sender_username is None:
                        #     pass
                        # else:
                        async with sessions_lock:
                            copy = list(sessions.values())

                        for data in copy:
                            w = data["writer"]
                            if w != writer:
                                try:
                                    # response = f'{address[0]}:{address[1]}  >  {message}'
                                    response = f'{username}  >  {message}'
                                    w.write(response.encode('utf-8'))
                                    await w.drain()
                                except:
                                    pass
                            
                except ConnectionResetError:
                    print(f"Клиент '{address}' оборвал соединение")
                finally:
                    async with sessions_lock:
                        copy = list(sessions.values())
                    for data in copy:
                        w = data["writer"]
                        if w != writer:
                            try:
                                # response = f'{address[0]}:{address[1]}  >  {message}'
                                response = f'           {username}  вышел(а) из чату'
                                w.write(response.encode('utf-8'))
                                await w.drain()
                            except:
                                pass

                    async with sessions_lock:
                        for tok, data in list(sessions.items()):
                            if data["writer"] == writer:
                                del sessions[tok]
                                break
                    writer.close()
                    await writer.wait_closed()
                    print(f'Отключился {address}')
                    break  # <-- выходим из while True, завершаем handle_client


async def main():
    server = await asyncio.start_server(handle_client, '0.0.0.0', 5555)
    print('Сервер запущен.')
    async with server:
        await server.serve_forever()


asyncio.run(main())