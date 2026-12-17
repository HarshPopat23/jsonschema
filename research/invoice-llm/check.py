"""Run the pipeline against a counting local mock, without provider credentials."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from threading import Thread


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    args = parser.parse_args()
    binary = str(args.binary.resolve())
    directory = Path(__file__).resolve().parent
    received = []
    document = {"invoiceNumber": "INV-001", "currency": "USD", "total": 102}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append(request)
            answer = dict(document)
            if self.path == "/invalid-output":
                answer["total"] = "102"
            elif self.path == "/wrong-but-valid":
                answer["total"] = 120
            payload = json.dumps({"choices": [{"finish_reason": "stop", "message": {
                "content": json.dumps(answer)
            }}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()

    def run(input_name, endpoint):
        return subprocess.run(
            [sys.executable, str(directory / "run.py"), str(directory / input_name),
             "--binary", binary, "--url", f"http://127.0.0.1:{server.server_port}/{endpoint}",
             "--model", "offline-mock"],
            capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
        )

    try:
        invalid = run("invalid-input.json", "valid")
        assert invalid.returncode == 2, invalid.stderr
        assert invalid.stdout == ""
        assert len(received) == 0
        # validate also emits its instance identifier on stderr. The wrapper
        # retains both streams, so their combination is not one JSON document.
        assert '"valid": false' in invalid.stderr
        assert '"instanceLocation": "/invoiceText"' in invalid.stderr

        valid = run("valid-input.json", "valid")
        assert valid.returncode == 0, valid.stderr
        assert json.loads(valid.stdout) == document
        assert len(received) == 1
        assert received[0]["model"] == "offline-mock"
        assert received[0]["response_format"]["type"] == "json_schema"
        prompt = received[0]["messages"][0]["content"]
        assert prompt.endswith((directory / "valid-input.json").read_text(encoding="utf-8"))

        bad = run("valid-input.json", "invalid-output")
        assert bad.returncode == 2, bad.stderr
        assert bad.stdout == ""
        assert len(received) == 2
        assert json.loads(bad.stderr)["valid"] is False

        # A deliberate control: ordinary schema validation cannot establish
        # whether the model copied the source invoice total correctly.
        wrong = run("valid-input.json", "wrong-but-valid")
        assert wrong.returncode == 0, wrong.stderr
        assert json.loads(wrong.stdout)["total"] == 120
        assert len(received) == 3
        print("INVOICE_CHECKS_PASSED: invalid input=0 calls; valid=1; invalid output=1; "
              "wrong-but-schema-valid control=1")
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


if __name__ == "__main__":
    main()
