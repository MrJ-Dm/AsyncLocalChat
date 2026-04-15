import asyncio
import json


# Определяем ANSI-коды как переменные
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
RESET = "\033[0m"

# Функция слушания
async def the_receiver(reader):
    try:
        while True:
            data = await reader.read(1024)
            if not data:
                break
            data = data.decode('utf-8')
            print(f'{RED}{data}{RESET}')
    except asyncio.CancelledError:
        pass
    

# Функция отправки
async def the_sender(writer, loop, token):  
    try:
        print('--выход = выйти из чата.')
        while True:
            answer = await loop.run_in_executor(None, input, '')
            if answer:
                print(f'{YELLOW}Вы  >  {answer}{RESET}')

                if answer == "--выход":
                    exit_message = json.dumps({'token': token, 'type': 'exit'})
                    writer.write(exit_message.encode('utf-8'))
                    await writer.drain()
                    break
                else:
                    message_data = json.dumps({"token": token, "text": answer})
                    writer.write(message_data.encode('utf-8'))
                    await writer.drain()
    except asyncio.CancelledError:
        pass


async def task_to_server(reader, writer):
    loop = asyncio.get_running_loop()  # <-- добавил loop
    
    print('''Перед входом, мы просим вас Войти или Зарегистрироваться:
1. Войти.
2. Регистрация.
3. выйти''')
    choice = await loop.run_in_executor(None, input, '< ')
    
    if choice == '3':
        writer.close()
        await writer.wait_closed()
        print('Вы вышли.')
        print('-'*20)
        return  # <-- exit from function
        
    elif choice == '1':
        while True:
            print('            Вход            ')
            user_name = await loop.run_in_executor(None, input, 'Никнейм  < ')
            password = await loop.run_in_executor(None, input, 'Пароль  < ')
            
            entrance = {"type": "entrance", "username": user_name, "password": password}  # <-- убрал {}
            entrance = json.dumps(entrance).encode('utf-8')
            writer.write(entrance)
            await writer.drain()

            answer_data = await reader.read(1024)
            answer_data = answer_data.decode('utf-8')
            answer = json.loads(answer_data)  # answer теперь словарь
            
            # <-- обращаемся по ключам, а не индексам
            if answer.get("status") == "success" and answer.get("code") == 202:
                token = answer.get("token")
                print(f'Вы успешно вошли.')
                while True:
                    print('''Здравствуйте, это базовый интерфейл клиента, вот выбор:
1. Зайти в чат
2. выйти''')
                    choice2 = await loop.run_in_executor(None, input, '< ')
                    print('-'*20)
                    if choice2 == '2':
                        writer.close()
                        await writer.wait_closed()
                        print('Вы успешно разорвали связь')
                        print('-'*20)
                        return  # <-- exit from task_to_server
                    elif choice2 == '1':
                        receiver_tacks = asyncio.create_task(the_receiver(reader))
                        sender_tacks = asyncio.create_task(the_sender(writer, loop, token))
                        await asyncio.wait([receiver_tacks, sender_tacks], return_when=asyncio.FIRST_COMPLETED)
                        if receiver_tacks.done():
                            sender_tacks.cancel()
                        else:
                            receiver_tacks.cancel()
                        writer.close()
                        await writer.wait_closed()




                        await asyncio.sleep(0)
                        # Не закрываем соединение после выхода из чата!
                        # writer.close() - убрал, закрывать не нужно
                        # await writer.wait_closed() - убрал
                        print('-'*10)
                        return
                        # break - убрал, возвращаемся в меню входа/выхода из чата

            elif answer.get("status") == "error" and answer.get("code") == 410:
                print(f'Пароль или никнейм неверны.')
                continue  # <-- продолжаем цикл входа

    elif choice == '2':
        while True:
            print('            Регистрация            ')
            user_name = await loop.run_in_executor(None, input, 'Никнейм  < ')
            password = await loop.run_in_executor(None, input, 'Пароль  < ')
            
            registration_response = {"type": "register", "username": user_name, "password": password}  # <-- убрал {}
            registration_response = json.dumps(registration_response).encode('utf-8')
            writer.write(registration_response)
            await writer.drain()

            answer_data = await reader.read(1024)
            answer_data = answer_data.decode('utf-8')
            answer = json.loads(answer_data)
            
            if answer.get("status") == "error" and answer.get("code") == 409:
                print(f'Ошибочка - {answer.get("message")}')
                continue  # <-- продолжаем цикл регистрации
            elif answer.get("status") == "success" and answer.get("code") == 200:
                print(f'''Вы успешно зарегистрировались!
Теперь вы можете войти в аккаунт.''')
                break  # <-- выходим из цикла регистрации, дальше нужно вернуться к меню входа


async def main():
    ip_server = {'host': '127.0.0.1', 'port': 5555}
    while True:
        print(f'''Здравствуйте, это базовый интерфейл клиента, вот выбор:
1. Подключится к серверу - {ip_server}.
2. Настройки
3. выйти.''')
        loop = asyncio.get_running_loop()
        choice = await loop.run_in_executor(None, input, '< ')
        print('-'*20)
        if choice == '3':
            break
        elif choice == '1':
            try:
                print('Подключение успешно!')
                reader, writer = await asyncio.open_connection(**ip_server)
                await task_to_server(reader, writer)
            except ConnectionRefusedError:
                print('Ошибка - сервер не работает! Подождите пока сервер не заработает или выйдите.')
        elif choice == "2":
            print('''Настройки:
1. Выйти из настроек
2. поменять ip и порт сервера
3. Сбросить настройки
''')
            choice = await loop.run_in_executor(None, input, '< ')
            if choice == "1":
                continue
            elif choice == "2":
                print("Введите ip")
                ip_ser = await loop.run_in_executor(None, input, '< ')
                if ip_ser:
                    print("Введите порт")
                    port_ser = await loop.run_in_executor(None, input, '< ')   
                    if port_ser:
                        ip_server['host'] = ip_ser
                        ip_server['port'] = port_ser 
                        print("Вы успешно поменяли ip")



            elif choice == "3":
                print('''Вы точно хотите сбрасывать айпи?
1. Да.
2. Нет.
''')
                choice = await loop.run_in_executor(None, input, '< ')
                if choice == "1":
                    ip_server['host'] = '127.0.0.1'
                    ip_server['port'] = 5555



asyncio.run(main())