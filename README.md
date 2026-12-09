# Commutator Bench

A command-line calibration bench for a shared scientific instrument. It accepts worker observations and aggregated work tickets, applies calibration rounds, and serves integer predictions against current or historical model revisions. The request stream and published revision history last for one process session.

From the project root with Python 3.11, run:

```bash
python -m commutator < sample_data/calibrate.jsonl
python -m unittest discover -s tests -v
```

For an offline container using a locally available `python:3.11-slim` base image:

```bash
docker compose build
docker compose run --rm -T bench < sample_data/calibrate.jsonl
```

Send one JSON object per line and read one JSON response before sending the next request if needed. A rejected request returns an error object and the process can continue. See [the operation reference](docs/INTERFACE.md), [the field specification](docs/SPEC.md), and [the design notes](docs/PROJECT-DESIGN.md).
