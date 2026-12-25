"""Exit with an error if the web server in this container does not answer. Used by Docker."""
import os
import sys
import urllib.request

request = urllib.request.Request(
    "http://127.0.0.1:8000/api/health/", headers={"Host": os.environ["ALLOWED_HOSTS"].split(",")[0].strip()})
try:
    with urllib.request.urlopen(request, timeout=5) as response:
        sys.exit(response.status != 200)
except OSError as error:
    sys.exit(f"Not healthy: {error}")
