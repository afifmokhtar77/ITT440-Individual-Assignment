import socket
import os

#create TCP socket using ipv4
client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

#connect to FTP server using localhost and port 2121
client.connect(("127.0.0.1", 2121))

#read server message
reader = client.makefile("rb")
#initialize data socket(used for file transfers and directory listings)
data_socket = None

#read and display FTP server's welcome message
response = reader.readline()
print(response.decode().strip())

#main loop: continously accept FTP commands from user
while True:
    command = input("FTP> ")

    #check whether user wants to upload a file (STOR command)
    if command.upper().startswith("STOR "):

        #extract local filename from FTP command
        filename = command.split(" ", 1)[1]

        #verify that local file exists before upload
        if not os.path.isfile(filename):
            print("Local file not found")
            continue

    #send FTP command to server
    client.sendall((command + "\r\n").encode())

    #read server's response
    response = reader.readline()

    #exit if server closes the control connection
    if not response:
        break

    print(response.decode().strip())

    #handle FTP passive mode response (227)
    if response.startswith(b"227"):

        #extract server's data connection address and port
        message = response.decode()
        address = message.split("(")[1].split(")")[0]
        parts = address.split(",")

        #convert first 4 values into ipv4 address
        data_ip = ".".join(parts[:4])

        #calculate data port using FTP passive mode formula
        data_port = int(parts[4]) * 256 + int(parts[5])

        #close any existing data connection before creating new one
        if data_socket is not None:
            data_socket.close()

        #create and establish passive data connection
        data_socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        data_socket.connect((data_ip, data_port))

        print("Data connection established")

    #handle preliminary transfer response (150)
    elif response.startswith(b"150"):

        #download file from ftp server(RETR command)
        if command.upper().startswith("RETR "):

            #extract filename and remove any directory path
            filename = os.path.basename(
                command.split(" ", 1)[1]
            )

            #open local file to store downloaded data
            with open(filename, "wb") as file:

                #receive data in chunks until server closes data connection
                while True:
                    data = data_socket.recv(1024)

                    if not data:
                        break

                    file.write(data)

        #upload local file to FTP server (STOR command)
        elif command.upper().startswith("STOR "):

            #Extract local filename
            filename = command.split(" ", 1)[1]

            #open local file in binary read mode
            with open(filename, "rb") as file:

                #send file data in chunks thru data connection
                while True:
                    data = file.read(1024)

                    if not data:
                        break

                    data_socket.sendall(data)

        #handle directory listing or other data-transfer commands
        else:
            listing = b""

            #receive directory listing data from server
            while True:
                data = data_socket.recv(1024)

                if not data:
                    break

                listing += data

            #decode and display directory listing
            print(listing.decode())

        #close data connection after completing transfer
        data_socket.close()
        data_socket = None

        #read and display final FTP transfer response
        response = reader.readline()
        print(response.decode().strip())

        #confirm succesful file transfer (226)
        if response.startswith(b"226"):

            if command.upper().startswith("RETR "):
                print("File downloaded successfully")

            elif command.upper().startswith("STOR "):
                print("File uploaded successfully")

    #handle FTP error (550: file unavailable, 451: local processing error)
    elif response.startswith((b"550", b"451")):

        #close data connection if error occurs
        if data_socket is not None:
            data_socket.close()
            data_socket = None

    #exit command loop when server sends 221 (goodbye)
    if response.startswith(b"221"):
        break

#clean up remaining resources before closing client
if data_socket is not None:
    data_socket.close()

reader.close()
client.close()
