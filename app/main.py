from .config import Config
from .server import serve


def main():
    serve(Config.from_env())


if __name__ == "__main__":
    main()
