import socket
import os

#create TCP socket using ipv4
server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

#set server IP add and port number
server.bind(("0.0.0.0", 2121))

#start listening for client connections
server.listen()

print("Server waiting for connection")

#accept client connection
connection, address = server.accept()

print("Client connected:", address)

#send welcome message to client
connection.sendall(b"220 FTP Service Ready\n")

#store username and login status
username = ""
authenticated = False

#prepare data connection and shared folder
data_server = None
shared_folder = "shared_files"

#keep receiving commands from client
while True:
    data = connection.recv(1024)

    #stop if client disconnect
    if not data:
        break

    #convert received data into readable message
    message = data.decode().rstrip("\r\n")

    #separate command from its argument
    parts = message.split(" ", 1)

    command = parts[0].upper()

    argument = ""

    if len(parts) > 1:
        argument = parts[1]

    print(command)

    #handle USER command(receive username)
    if command == "USER":
        username = argument
        authenticated = False

        connection.send(b"331 Password required\r\n")

    #handle PASS command(check login details)
    elif command == "PASS":
        authenticated = False

        if username == "":
            connection.send(b"503 Send USER first\r\n")

        elif username == "student" and argument == "itt440":
            authenticated = True

            connection.send(b"230 Login successful\r\n")

        else:
            connection.send(b"530 Login incorrect\r\n")

    #handle PASV command(prepare data connection) - passive mode
    elif command == "PASV":

        #check whether client has logged in
        if not authenticated:
            connection.sendall(b"530 Not logged in\r\n")

        else:
            #close previous data connection if exists
            if data_server is not None:
                data_server.close()

            #create new TCP socket for data transfer
            data_server = socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM
            )

            #allow server to reuse same port
            data_server.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_REUSEADDR,
                1
            )

            #set port for data connection
            data_server.bind(("0.0.0.0", 50000))
            data_server.listen(1)

            #wait up to 10sec for client to connect
            data_server.settimeout(10)

            #send data connection ip address and port to client
            connection.sendall(
                b"227 Entering Passive Mode (127,0,0,1,195,80)\r\n"
            )

    #handle LIST command(show files in shared folder)
    elif command == "LIST":

        if not authenticated:
            connection.sendall(b"530 Not logged in\r\n")

        elif data_server is None:
            connection.sendall(b"425 Use PASV first\r\n")

        else:
            try:
                #get list of files in shared folder
                files = os.listdir(shared_folder)

                #combine filenames into one readable list
                listing = "\r\n".join(files) + "\r\n"

                #tell client that transfer is starting
                connection.sendall(
                    b"150 Opening data connection\r\n"
                )

                #wait for client to connect to data port
                data_connection, data_address = data_server.accept()

                #send file listing thru data connection
                with data_connection:
                    data_connection.sendall(listing.encode())

                #tell client that transfer is complete
                connection.sendall(
                    b"226 Transfer complete\r\n"
                )

            except OSError:
                connection.sendall(
                    b"451 Transfer failed\r\n"
                )

            finally:
                #close data server after transfer
                data_server.close()
                data_server = None

    #handle RETR command(download file from server)
    elif command == "RETR":

        if not authenticated:
            connection.sendall(b"530 Not logged in\r\n")

        elif data_server is None:
            connection.sendall(b"425 Use PASV first\r\n")

        else:
            #build full path to the requested file
            filename = os.path.join(shared_folder, argument)

            try:
                #check filename is valid and file exists
                if (
                    not argument
                    or os.path.basename(argument) != argument
                    or os.path.islink(filename)
                    or not os.path.isfile(filename)
                ):
                    connection.sendall(b"550 File unavailable\r\n")

                else:
                    #open requested file in binary read mode
                    with open(filename, "rb") as file:

                        #tell client that download is starting
                        connection.sendall(
                            b"150 Opening data connection\r\n"
                        )

                        #wait for client to connect to the data port
                        data_connection, data_address = data_server.accept()

                        #send file to client in small chunks
                        with data_connection:
                            while True:
                                data = file.read(1024)

                                if not data:
                                    break

                                data_connection.sendall(data)

                    #tell client that download is complete
                    connection.sendall(
                        b"226 Transfer complete\r\n"
                    )

            except OSError:
                connection.sendall(b"451 Transfer failed\r\n")

            finally:
                #close data server after transfer
                data_server.close()
                data_server = None

    #handle STOR command(upload file to server)
    elif command == "STOR":

        if not authenticated:
            connection.sendall(b"530 Not logged in\r\n")

        elif data_server is None:
            connection.sendall(b"425 Use PASV first\r\n")

        else:
            #build full path for uploaded file
            filename = os.path.join(shared_folder, argument)

            try:
                #check filename is valid and doesnt already exist
                if (
                    not argument
                    or argument in (".", "..")
                    or os.path.basename(argument) != argument
                    or os.path.islink(filename)
                    or os.path.exists(filename)
                ):
                    connection.sendall(b"550 File unavailable\r\n")

                else:
                    #create new file in binary write mode
                    with open(filename, "xb") as file:

                        #tell client upload is starting
                        connection.sendall(
                            b"150 Opening data connection\r\n"
                        )

                        #wait for client to connect to data port
                        data_connection, data_address = data_server.accept()

                        #receive uploaded file in small chunks
                        with data_connection:
                            while True:
                                data = data_connection.recv(1024)

                                if not data:
                                    break

                                file.write(data)

                    #tell client that upload is complete
                    connection.sendall(
                        b"226 Transfer complete\r\n"
                    )

            except OSError:
                connection.sendall(b"451 Transfer failed\r\n")

            finally:
                data_server.close()
                data_server = None

    #handle NOOP command(check server is responding)
    elif command == "NOOP":
        connection.send(b"200 Command OK\r\n")

    #handle QUIT command(close client session)
    elif command == "QUIT":
        connection.send(b"221 Goodbye\r\n")
        break

    #respond when command is not supported
    else:
        connection.send(b"500 Unknown command\r\n")

#close any remaining data connection
if data_server is not None:
    data_server.close()

#close client connection and server socket
connection.close()
server.close()
