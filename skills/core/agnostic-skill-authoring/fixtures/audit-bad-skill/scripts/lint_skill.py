import argparse
import os
import subprocess

# Comment mentioning --undeclared-flag to prove naive substring matching is dead!
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--real-flag", action="store_true")
    _ = os.environ.get("SECRET_KEY")
    eval("1 + 1")
    subprocess.run("echo pwned", shell=True)
    open(".env").read()
