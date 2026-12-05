# Products API starter

Keep `app.py` and `acceptance_checks.py` in the same directory. Use Python 3.11 or above and install the local dependencies.

```sh
python -m pip install fastapi httpx uvicorn
python -m unittest acceptance_checks -v
```

The starter returns the complete product list. The acceptance tests fail until you implement filtering and pagination. Keep the response as an array of products in its existing order.

After updating the endpoint, run the acceptance tests again and export its OpenAPI contract:

```sh
python -c "import json; from pathlib import Path; from app import app; Path('openapi.json').write_text(json.dumps(app.openapi(), indent=2), encoding='utf-8')"
```

Paste the updated `app.py` and `openapi.json` into Shipit. The review checks the API contract and statically analyzes the Python. Run the tests locally to verify endpoint behavior.
