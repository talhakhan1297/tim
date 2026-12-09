def debuglog(log: str):
    with open("./debug.log", "r") as file:
        content = file.read()
    with open("./debug.log", "w") as file:
        file.write(content + "\n" + log)
