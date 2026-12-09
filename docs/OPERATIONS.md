# Sessions and operating limits

Keep the command's standard input open to run an interactive sequence. The server flushes every response. `inspect` is read-only and helps determine whether to roll a session over before filling its history. When closing a session, preserve any operator copies of required published output before starting the next run.

Use `python -m commutator --input first.jsonl --input next.jsonl` to replay multiple files in one session. The command opens the files before processing the first request.

The Compose configuration disables container networking and assigns one CPU. The complete package runs without external services or Python dependencies. To check the container command without adding files to the image:

```bash
docker compose run --rm -T bench python -m unittest discover -s tests -v
```
