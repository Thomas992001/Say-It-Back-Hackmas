"""Launch a local rehearsal without the project's configured API keys or files."""
from __future__ import annotations


def main():
    import os
    import sys

    for name in list(os.environ):
        if name.startswith(("SAYITBACK_", "WORKOS_", "DEEPGRAM_", "ANTHROPIC_", "PINECONE_", "BOX_")):
            os.environ.pop(name)
    os.environ["SAYITBACK_KEYS"] = os.devnull
    from pathlib import Path
    from . import server
    # Only the hand-picked fictional examples ship with this demo.
    # Never search the speech cache, and never request a missing recording.
    base = Path(__file__).resolve().parent.parent
    for folder in (base/"docs"/"voice", base/"review"/"phone", base/"voices"/"preview"):
        if folder.is_dir() and not folder.is_symlink():
            server.voice.PREVIEW = folder
            break
    if any(server.status().values()) or server.diary.FOLDER:
        raise RuntimeError("This local demo requires all services and the diary to be off.")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8799
    with server.Site(("127.0.0.1", port), server.Handler) as site:
        print(f"Local rehearsal at http://127.0.0.1:{site.server_port}/   Ctrl+C to stop", flush=True)
        try:
            site.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
