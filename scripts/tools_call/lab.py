import subprocess

def run_system_command(command:str) -> str:
    try:
        result = subprocess.run(
            command , shell =True , capture_output = True , text = True , timeout = 10
        )
        output = result.stdout.strip()
        if result.stderr.strip():
            output += "\n[STDERR]\n" + result.stderr.strip()
        print(output if output else "success withoutput")
    except subprocess.TimeoutExpired:
        print( "[TIMEOUT]" )
    except Exception as e:
        print( "[ERROR]" + str(e) )

if __name__ == "__main__":
    while 1:
        command = input("> ")
        run_system_command(command)


