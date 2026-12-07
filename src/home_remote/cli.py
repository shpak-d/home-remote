import argparse
import getpass
import json
import sys
import urllib.request
from pathlib import Path

from .config import Config
from .storage import Store


def main(argv=None):
    parser = argparse.ArgumentParser(description="Home Remote v0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve")
    commands.add_parser("admin-create")
    backup = commands.add_parser("backup")
    backup.add_argument("destination", type=Path)
    commands.add_parser("healthcheck")
    args = parser.parse_args(argv)
    config = Config.from_env()
    if args.command == "serve":
        import uvicorn

        from .app import create_app

        uvicorn.run(
            create_app(config),
            host="0.0.0.0",
            port=config.port,
            workers=1,
            proxy_headers=False,
            access_log=False,
            server_header=False,
            ws="websockets",
            ws_max_size=4096,
            ws_max_queue=8,
            ws_per_message_deflate=False,
            limit_concurrency=32,
            timeout_keep_alive=5,
            timeout_graceful_shutdown=8,
        )
        return 0
    if args.command == "healthcheck":
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{config.port}/health/ready",
                headers={"Host": config.authority},
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                return 0 if json.load(response)["ready"] else 1
        except (OSError, ValueError, KeyError):
            return 1
    store = Store(config.database)
    try:
        if args.command == "admin-create":
            password = getpass.getpass("Парольна фраза Home Remote (12–256 символів): ")
            if password != getpass.getpass("Повторіть парольну фразу: "):
                raise ValueError("парольні фрази не збігаються")
            store.create_admin(password)
            print("Адміністратора створено. Увійдіть у вебінтерфейсі.")
        elif args.command == "backup":
            if args.destination.exists():
                raise ValueError("файл призначення вже існує")
            store.backup(args.destination)
            print("Резервну копію SQLite створено.")
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        store.close()
    return 0
