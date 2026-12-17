"""Every rule broken on purpose. The test expects exactly the rule set listed in run-tests.js."""
import pickle
import subprocess


def fetch(self, source, url, user, token, retries):
    subprocess.run("curl " + url, shell=True)
    data = pickle.loads(source)
    page = requests.get(url)
    query = f"SELECT * FROM articles WHERE url = '{url}'"
    try:
        print(query)
    except Exception: pass
    return data
