# Electronics, Oh My!

EV1 provides an offline engineering verification framework for authored electronic-system models. B1–B6 cover registry and evidence, physical and dependency graphs, exact propagation, declared checks, and a versioned CLI. Results describe the supplied model and evidence. Hardware qualification requires separate validation.

Python 3.11 or newer is required. JSON needs only the standard library. Install the pinned test dependency to exercise YAML:

```sh
python -m pip install -r Engineering-Verification/EV1/B1/requirements-test.txt
python Engineering-Verification/EV1/B6/cli.py --help
python Engineering-Verification/EV1/run_contract_tests.py B6
```

- [B6 CLI and API](Engineering-Verification/EV1/B6/README.md)
- [Standalone import, evidence replay and licensing](docs/ev1/standalone-import.md)
- [Manufacturer source inventory and retrieval](evidence/ev1/datasheets/README.md)

B6 has an independent audit recommendation. Lead acceptance and the formal Phase B checkpoint are pending.
